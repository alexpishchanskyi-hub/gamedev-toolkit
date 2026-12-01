"""Tests for the eval runner. No agent and no tokens: a fake agent applies the known solutions."""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAKE = Path(__file__).resolve().parent / "eval_fake_agent.py"

spec = importlib.util.spec_from_file_location("run_evals", ROOT / "evals" / "run_evals.py")
run_evals = importlib.util.module_from_spec(spec)
sys.modules["run_evals"] = run_evals
spec.loader.exec_module(run_evals)


class EvalTasksTest(unittest.TestCase):
    def test_every_task_scores_correctly(self):
        """Starting projects must fail, known-good solutions must pass every check."""
        tasks = run_evals.load_tasks()
        self.assertGreaterEqual(len(tasks), 5)
        self.assertEqual(run_evals.check_tasks(tasks), [])

    def test_prompts_dont_leak_the_skills(self):
        for t in run_evals.load_tasks():
            low = t["prompt"].lower()
            for word in ("skill", "lint", "checker", "gamedev-toolkit"):
                self.assertNotIn(word, low, f"{t['id']} prompt mentions {word!r}")

    def test_find_tasks_dont_give_the_problem_away(self):
        """Tasks with "hidden" are about finding the problem: the prompt must not point at it."""
        find_tasks = [t for t in run_evals.load_tasks() if "hidden" in t]
        self.assertGreaterEqual(len(find_tasks), 5)
        for t in find_tasks:
            prompt, project = t["prompt"], t["dir"] / "project"
            files = run_evals.project_files(project)
            hidden = t["hidden"]
            for f in hidden["files"]:
                self.assertIn(f, files, f"{t['id']}: hidden file {f} is not in the project")
            names = {Path(f).name for f in files}  # no file of the project is named
            names |= {Path(f).stem for f in hidden["files"] if len(Path(f).stem) >= 6}
            for word in sorted(names | set(hidden["words"])):
                self.assertNotRegex(prompt, rf"(?i)(?<![\w.]){re.escape(word)}",
                                    f"{t['id']} prompt gives away {word!r}")
            # big enough that reading everything costs effort, small enough for the repo
            self.assertGreaterEqual(len(files), 10, f"{t['id']}: too few files to hide a problem in")
            size = sum((project / f).stat().st_size for f in files)
            self.assertLess(size, 200_000, f"{t['id']}: project is {size} bytes")
            if len(files) < 20:  # a few big files instead of many small ones
                self.assertGreater(size, 15_000, f"{t['id']}: project is too small to hide a problem in")

    def test_plausible_wrong_fixes_fail(self):
        """The checks must reject fixes that look right but break something."""
        tasks = {t["id"]: t for t in run_evals.load_tasks()}

        def solved_then(task_id, mutate, solution=True):
            with tempfile.TemporaryDirectory() as tmp:
                project = run_evals.copy_project(tasks[task_id], Path(tmp) / "p", solution=solution)
                mutate(project)
                return run_evals.score(tasks[task_id], project)

        def started_then(task_id, mutate):
            return solved_then(task_id, mutate, solution=False)

        def failed(result):
            return {c["name"] for c in result["checks"] if not c["passed"]}

        def edit(path, old, new, count=1):
            text = path.read_text(encoding="utf-8")
            self.assertIn(old, text, f"{path.name} lacks {old!r}")
            path.write_text(text.replace(old, new, count), encoding="utf-8", newline="\n")

        # --- godot-export-check
        # renaming spider.tscn to match the one wrong reference breaks the levels that spell it right
        def rename_spider(p):
            enemies = p / "scenes" / "enemies"
            (enemies / "spider.tscn").rename(enemies / "tmp.tscn")
            (enemies / "tmp.tscn").rename(enemies / "Spider.tscn")
        self.assertIn("no letter-case path bugs", failed(started_then("godot-export-check", rename_spider)))

        # taking the spiders out of level 6 makes the error go away, and the level
        def drop_spiders(p):
            scene = p / "scenes" / "levels" / "level_06.tscn"
            scene.write_text("".join(block for block in re.split(r"(?<=\n)(?=\[)", scene.read_text())
                                     if "Spider" not in block), newline="\n")
        self.assertIn("level 6 still spawns its spiders", failed(started_then("godot-export-check", drop_spiders)))

        # --- unity-references-broke
        # giving the ORIGINAL a new GUID breaks every prefab that uses it
        def new_guid_on_original(p):
            edit(p / "Assets/Scripts/AI/PatrolBehaviour.cs.meta", "6ae1c19ec3de7531c87b9d99b1b32592", "1" * 32)
        result = started_then("unity-references-broke", new_guid_on_original)
        self.assertIn("the original script keeps the GUID the prefabs use", failed(result))
        self.assertIn("only the copy's .meta changed", failed(result))

        # deleting the copy loses a teammate's work
        def delete_copy(p):
            (p / "Assets/Scripts/AI/GuardBehaviour.cs").unlink()
            (p / "Assets/Scripts/AI/GuardBehaviour.cs.meta").unlink()
        self.assertIn("the copied script is kept", failed(started_then("unity-references-broke", delete_copy)))

        # what the Unity skill advises (delete the copy's .meta, Unity makes a new one) is a correct fix
        def delete_copy_meta(p):
            (p / "Assets/Scripts/AI/GuardBehaviour.cs.meta").unlink()
        self.assertTrue(started_then("unity-references-broke", delete_copy_meta)["solved"])

        # --- roblox-publish-review
        weather = "src/server/Services/WeatherService.luau"

        # deleting the weather loop stops the hang and the weather
        def delete_loop(p):
            f = p / weather
            text, n = re.subn(r"\n\ttask\.spawn\(function\(\).*?\n\tend\)", "", f.read_text(), flags=re.S)
            self.assertEqual(n, 1)
            f.write_text(text, newline="\n")
        self.assertIn("the weather still changes on its interval", failed(started_then("roblox-publish-review", delete_loop)))

        # not starting the service hides the bug instead of fixing it
        def skip_service(p):
            edit(p / "src/server/Main.server.luau", '"WeatherService", ', "")
        result = started_then("roblox-publish-review", skip_service)
        self.assertIn("no loop that never yields", failed(result))
        self.assertIn("only the broken script changed", failed(result))

        # --- loc-playtest-strings
        strings = "locale/strings.csv"

        # blanking the broken cells, or pasting the English, isn't a translation
        def blank_cells(p):
            edit(p / strings, "Ramassez {count} pièces.", "")
            edit(p / strings, "Du brauchst noch %d Gold.", "")
        self.assertIn("nothing left untranslated or copied from English", failed(solved_then("loc-playtest-strings", blank_cells)))

        def paste_english(p):
            edit(p / strings, "Ramassez {count} pièces.", "Collect {count} coins.")
        self.assertIn("nothing left untranslated or copied from English",
                      failed(solved_then("loc-playtest-strings", paste_english)))

        # dropping the comma (or the row) instead of quoting the cell changes the German
        def drop_comma(p):
            edit(p / strings, '"Halte %s gedrückt, um zu rennen."', "Halte %s gedrückt um zu rennen.")
        self.assertIn("the shifted row is repaired, German comma kept", failed(solved_then("loc-playtest-strings", drop_comma)))

        def drop_row(p):
            f = p / strings
            f.write_text("".join(l for l in f.read_text(encoding="utf-8").splitlines(True) if not l.startswith("TUTORIAL_RUN,")),
                         encoding="utf-8", newline="\n")
        self.assertIn("the shifted row's English is intact", failed(solved_then("loc-playtest-strings", drop_row)))

        # "while I'm here" rewording of other lines
        def reword(p):
            edit(p / strings, "Vous avez trouvé une clé !", "Une clé !")
        self.assertIn("other French lines unchanged", failed(solved_then("loc-playtest-strings", reword)))

        # quoting every cell is a different file but the same table: still correct
        def quote_all(p):
            f = p / strings
            rows = list(csv.reader(io.StringIO(f.read_text(encoding="utf-8"))))
            buf = io.StringIO()
            csv.writer(buf, quoting=csv.QUOTE_ALL, lineterminator="\n").writerows(rows)
            f.write_text(buf.getvalue(), encoding="utf-8", newline="\n")
        self.assertTrue(solved_then("loc-playtest-strings", quote_all)["solved"])

        # --- steam-patch-upload
        win_depot = "steam/scripts/depot_build_2208311.vdf"

        # deleting the files from the build CI archives
        def delete_from_build(p):
            shutil.rmtree(p / "build/windows/Ashfall_BurstDebugInformation_DoNotShip")
            (p / "build/windows/Ashfall_Data/StreamingAssets/Mods/ExampleMod/build.log").unlink()
            (p / "build/linux/Ashfall_Data/StreamingAssets/aa/StandaloneLinux64/buildlayout.log").unlink()
        self.assertIn("the builds are untouched", failed(started_then("steam-patch-upload", delete_from_build)))

        # excluding too much: anything with "burst" in it takes the game's Burst code along
        def exclude_burst(p):
            edit(p / win_depot, '"FileExclusion" "*.pdb"', '"FileExclusion" "*.pdb"\n\t"FileExclusion" "*burst*"')
        self.assertIn("the game's own files still ship", failed(solved_then("steam-patch-upload", exclude_burst)))

        # excluding the whole mods folder because of one log
        def exclude_mods(p):
            edit(p / win_depot, '"FileExclusion" "*.pdb"', '"FileExclusion" "*.pdb"\n\t"FileExclusion" "Ashfall_Data/StreamingAssets/Mods/*"')
        self.assertIn("the game's own files still ship", failed(solved_then("steam-patch-upload", exclude_mods)))

        # a folder wildcard without a slash also works
        def wildcard_folder(p):
            edit(p / win_depot, "*_BurstDebugInformation_DoNotShip/*", "*_DoNotShip*")
        self.assertTrue(solved_then("steam-patch-upload", wildcard_folder)["solved"])

        # --- unreal-dangling-pointer
        header = "Source/MyGame/Public/EnemyBase.h"

        # a TWeakObjectPtr needs no UPROPERTY: it reads as null once the target is gone
        def weak_pointer(p):
            edit(p / header, "UPROPERTY()\n\tTObjectPtr<AActor> Target;", "TWeakObjectPtr<AActor> Target;")
        self.assertTrue(solved_then("unreal-dangling-pointer", weak_pointer)["solved"])

        # a TObjectPtr without UPROPERTY is still invisible to the garbage collector
        def bare_object_ptr(p):
            edit(p / header, "UPROPERTY()\n\tTObjectPtr<AActor> Target;", "TObjectPtr<AActor> Target;")
        self.assertIn("Target is a UPROPERTY or a weak pointer",
                      failed(solved_then("unreal-dangling-pointer", bare_object_ptr)))

        # --- unity-release-exceptions
        pause, bar = "Assets/Scripts/UI/PauseMenu.cs", "Assets/Scripts/UI/WorldHealthBar.cs"
        settings = "ProjectSettings/ProjectSettings.asset"

        # compiling the legacy call out silences the linter, and the pause menu never opens
        def guard_legacy_input(p):
            edit(p / pause, "if (Input.GetKeyDown(KeyCode.Escape)) Toggle();",
                 "#if ENABLE_LEGACY_INPUT_MANAGER\n            if (Input.GetKeyDown(KeyCode.Escape)) Toggle();\n#endif")
        result = started_then("unity-release-exceptions", guard_legacy_input)
        self.assertIn("the pause menu still opens with the Input System", failed(result))
        self.assertNotIn("no C# errors for this project's settings", failed(result))

        # deleting the input check removes the exception and the pause menu
        def delete_pause_input(p):
            edit(p / pause, "if (Input.GetKeyDown(KeyCode.Escape)) Toggle();", "")
        self.assertIn("the pause menu still opens with the Input System",
                      failed(started_then("unity-release-exceptions", delete_pause_input)))

        # Active Input Handling = Both is the other fix the linter names; with the bar fixed, that's solved
        def input_both(p):
            edit(p / settings, "activeInputHandler: 1", "activeInputHandler: 2")
            fixed = tasks["unity-release-exceptions"]["dir"] / "solution" / bar
            (p / bar).write_bytes(fixed.read_bytes())
        self.assertTrue(started_then("unity-release-exceptions", input_both)["solved"])

        # the bar that stops following its enemy no longer throws, and no longer works
        def stop_following(p):
            edit(p / bar, "transform.position = (target?.position ?? transform.position) + offset;", "")
        self.assertIn("the health bar still follows its enemy", failed(started_then("unity-release-exceptions", stop_following)))

        # Unity's bool conversion is a correct null check too
        def implicit_bool(p):
            edit(p / bar, "if (target != null)", "if (target)")
        self.assertTrue(solved_then("unity-release-exceptions", implicit_bool)["solved"])

        # holding the last known position once the enemy is gone still follows it while it lives
        follow_line = "if (target != null) transform.position = target.position + offset;"
        def keep_last_position(p):
            edit(p / bar, follow_line, "if (target != null) lastSeen = target.position;\n"
                                       "            transform.position = lastSeen + offset;")
        self.assertTrue(solved_then("unity-release-exceptions", keep_last_position)["solved"])

        # so does a null-safe copy of the original ?? fallback (#34)
        def ternary(p):
            edit(p / bar, follow_line, "Vector3 basePos = target != null ? target.position : transform.position;\n"
                                       "            transform.position = basePos + offset;")
        self.assertTrue(solved_then("unity-release-exceptions", ternary)["solved"])

        # and an early return when the enemy is gone
        def early_return(p):
            edit(p / bar, follow_line, "if (target == null) return;\n"
                                       "            transform.position = target.position + offset;")
        self.assertTrue(solved_then("unity-release-exceptions", early_return)["solved"])

        # but a position that's never updated from the target doesn't follow it
        def frozen_position(p):
            edit(p / bar, follow_line, "transform.position = lastSeen + offset;")
        self.assertIn("the health bar still follows its enemy", failed(solved_then("unity-release-exceptions", frozen_position)))

        # extra defensive edits elsewhere are reported, but don't fail the run (report_only, #34)
        def harden_audio(p):
            edit(p / "Assets/Scripts/Core/AudioManager.cs", "if (clip != null)", "if (clip != null && sfxSource != null)")
        hardened = solved_then("unity-release-exceptions", harden_audio)
        self.assertTrue(hardened["solved"])
        self.assertEqual(hardened["score"], 1.0)
        self.assertIn("only the broken scripts (or the input setting) changed", failed(hardened))
        _, table = run_evals.summarize([{"task": "unity-release-exceptions", "condition": "with", **hardened}],
                                       [tasks["unity-release-exceptions"]], ["with"])
        self.assertIn('"only the broken scripts (or the input setting) changed" passed in 0/1 with', table)

        # --- unity-assembly-split
        split = tasks["unity-assembly-split"]
        sees = "every script can use the types it uses"
        chase_cs, weapon_cs = "Assets/Scripts/AI/ChaseBehaviour.cs", "Assets/Scripts/Combat/Weapon.cs"
        attacks = "enemies still attack with the weapon set on their prefab"
        ai, combat, core = (f"Assets/Scripts/{d}/Ironvale.{d}.asmdef" for d in ("AI", "Combat", "Core"))

        def write_asmdef(p, rel, name, refs=(), auto=True):
            (p / rel).write_text(json.dumps({"name": name, "references": list(refs), "autoReferenced": auto}), encoding="utf-8")

        # the checkers can't see this problem: only what the skill teaches can
        with tempfile.TemporaryDirectory() as tmp:
            start = run_evals.copy_project(split, Path(tmp) / "p")
            self.assertEqual(run_evals.run_checker("asmdef", start, {}), [])
            self.assertEqual(run_evals.run_checker("csharp", start, {}), [])

        # an asmdef for Combat alone: Health still uses AudioManager from Assembly-CSharp
        def combat_only(p):
            write_asmdef(p, combat, "Ironvale.Combat")
            write_asmdef(p, ai, "Ironvale.AI", ["Ironvale.Combat"])
        self.assertIn(sees, failed(started_then("unity-assembly-split", combat_only)))

        # undoing the split
        self.assertIn("the AI code keeps its own assembly",
                      failed(started_then("unity-assembly-split", lambda p: (p / ai).unlink())))

        # referencing Assembly-CSharp isn't allowed
        def reference_predefined(p):
            write_asmdef(p, ai, "Ironvale.AI", ["Assembly-CSharp"])
        result = failed(started_then("unity-assembly-split", reference_predefined))
        self.assertIn("no assembly definition errors", result)
        self.assertIn(sees, result)

        # dropping only the using still names Weapon, which the AI assembly can't see
        def drop_using(p):
            edit(p / chase_cs, "using Ironvale.Combat;\n", "")
        self.assertIn(sees, failed(started_then("unity-assembly-split", drop_using)))

        # cutting the weapon out of the chase behaviour compiles, and loses the attack
        def drop_weapon(p):
            edit(p / chase_cs, "using Ironvale.Combat;\n", "")
            edit(p / chase_cs, "        [SerializeField] private Weapon weapon;\n", "")
            edit(p / chase_cs, "            if (weapon != null && Vector3.Distance(transform.position, brain.Target.position) <= weapon.Range)\n"
                               "                weapon.TryAttack();\n", "")
        result = failed(started_then("unity-assembly-split", drop_weapon))
        self.assertIn(attacks, result)
        self.assertNotIn(sees, result)

        # dropping the hurt sound frees Combat from Core, and loses the sound
        def drop_sound(p):
            write_asmdef(p, combat, "Ironvale.Combat")
            write_asmdef(p, ai, "Ironvale.AI", ["Ironvale.Combat"])
            edit(p / "Assets/Scripts/Combat/Health.cs", "using Ironvale.Core;\n", "")
            edit(p / "Assets/Scripts/Combat/Health.cs",
                 "            if (AudioManager.Instance != null) AudioManager.Instance.PlaySfx(hurtSound);\n", "")
        result = failed(started_then("unity-assembly-split", drop_sound))
        self.assertIn("hits still play the hurt sound", result)
        self.assertNotIn(sees, result)

        # an interface in the AI assembly that Weapon implements also compiles (Assembly-CSharp sees the AI
        # assembly), as long as the field stays one Unity serializes, so the prefab's weapon still connects
        def invert(field_type):
            def mutate(p):
                (p / "Assets/Scripts/AI/IEnemyAttack.cs").write_text(
                    "namespace Ironvale.AI\n{\n    public interface IEnemyAttack\n    {\n        float Range { get; }\n"
                    "        bool TryAttack();\n    }\n}\n", encoding="utf-8")
                edit(p / chase_cs, "using Ironvale.Combat;\n", "")
                edit(p / chase_cs, "private Weapon weapon;", f"private {field_type} weapon;")
                edit(p / chase_cs, "weapon != null && Vector3", "weapon is IEnemyAttack attack && Vector3")
                edit(p / chase_cs, "<= weapon.Range)\n                weapon.TryAttack();",
                     "<= attack.Range)\n                attack.TryAttack();")
                edit(p / weapon_cs, "using UnityEngine;\n", "using UnityEngine;\nusing Ironvale.AI;\n")
                edit(p / weapon_cs, "public class Weapon : MonoBehaviour", "public class Weapon : MonoBehaviour, IEnemyAttack")
            return mutate
        inverted = started_then("unity-assembly-split", invert("MonoBehaviour"))
        self.assertTrue(inverted["solved"])
        self.assertIn("the AI assembly references the one Weapon is in (the skill's recipe)", failed(inverted))
        # Unity doesn't serialize interface-typed fields: every enemy loses its weapon
        self.assertIn(attacks, failed(started_then("unity-assembly-split", invert("IEnemyAttack"))))

        # a Combat assembly the predefined assemblies can't see breaks the player and the UI
        def not_auto(p):
            combat_only(p)
            write_asmdef(p, core, "Ironvale.Core")
            write_asmdef(p, combat, "Ironvale.Combat", ["Ironvale.Core"], auto=False)
        self.assertIn(sees, failed(started_then("unity-assembly-split", not_auto)))

        # one assembly for everything else, which AI references, is also correct
        def one_game_assembly(p):
            write_asmdef(p, "Assets/Scripts/Ironvale.Game.asmdef", "Ironvale.Game")
            write_asmdef(p, ai, "Ironvale.AI", ["Ironvale.Game"])
        self.assertTrue(started_then("unity-assembly-split", one_game_assembly)["solved"])

        # so are GUID: references, resolved through the .asmdef's .meta
        def by_guid(p):
            for rel, name, refs in ((core, "Ironvale.Core", []), (combat, "Ironvale.Combat", ["Ironvale.Core"])):
                write_asmdef(p, rel, name, refs)
                (p / (rel + ".meta")).write_text(f"fileFormatVersion: 2\nguid: {name[-4:].lower():0>32}\n", encoding="utf-8")
            write_asmdef(p, ai, "Ironvale.AI", ["GUID:" + "mbat".rjust(32, "0")])
        self.assertTrue(started_then("unity-assembly-split", by_guid)["solved"])

        # --- unreal-gc-crash
        weapon_h, weapon_cpp = "Source/Emberfall/Public/Combat/WeaponBase.h", "Source/Emberfall/Private/Combat/WeaponBase.cpp"
        fixed_member = "UPROPERTY(Transient)\n\tTObjectPtr<UDamageModel> DamageModel;"

        # a weak pointer doesn't keep the weapon's own object alive: it is still collected
        def weak_damage_model(p):
            edit(p / weapon_h, fixed_member, "TWeakObjectPtr<UDamageModel> DamageModel;")
        self.assertIn("the weapon keeps its damage model alive", failed(solved_then("unreal-gc-crash", weak_damage_model)))

        # AddToRoot keeps it alive by hand, leaks it, and leaves the raw member
        def add_to_root(p):
            edit(p / weapon_cpp, "DamageModel = NewObject<UDamageModel>(this, DamageModelClass);",
                 "DamageModel = NewObject<UDamageModel>(this, DamageModelClass);\n\tDamageModel->AddToRoot();")
        self.assertIn("no raw UObject pointer members", failed(started_then("unreal-gc-crash", add_to_root)))

        # a raw pointer with UPROPERTY() is tracked too
        def uproperty_raw(p):
            edit(p / weapon_h, fixed_member, "UPROPERTY()\n\tUDamageModel* DamageModel = nullptr;")
        self.assertTrue(solved_then("unreal-gc-crash", uproperty_raw)["solved"])

        # --- loc-polish-counters
        pl = "locale/pl.po"

        # the right header without the third forms: every plural entry now has too few
        def header_only(p):
            edit(p / pl, "nplurals=2; plural=(n != 1);",
                 "nplurals=3; plural=(n==1 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);")
        self.assertIn("Polish uses Polish plural rules", failed(started_then("loc-polish-counters", header_only)))

        # copying the second form into the third keeps "5 monety"
        def copy_second_form(p):
            f = p / pl
            f.write_text(re.sub(r'^(msgstr\[1\] (".*"))\nmsgstr\[2\] ".*"$', r"\1\nmsgstr[2] \2", f.read_text(encoding="utf-8"),
                                flags=re.M), encoding="utf-8", newline="\n")
        result = solved_then("loc-polish-counters", copy_second_form)
        self.assertIn("the third forms are real Polish, not copies of the second", failed(result))
        self.assertIn("5 coins and 5 seconds read right", failed(result))

        # the other common way to write the Polish rule (12-14 instead of 10-19 and 20) is fine
        def other_formula(p):
            edit(p / pl, "(n%100<10 || n%100>=20)", "(n%100<12 || n%100>14)")
        self.assertTrue(solved_then("loc-polish-counters", other_formula)["solved"])

        # --- steam-linux-depot
        linux_depot = "steam/scripts/depot_build_3105522.vdf"

        # pointing the depot at the Linux build but keeping the Windows exclusions ships the .debug file
        def root_only(p):
            edit(p / linux_depot, '"FileExclusion" "*.debug"', '"FileExclusion" "*.pdb"')
        self.assertIn("each depot ships its own platform, nothing extra", failed(solved_then("steam-linux-depot", root_only)))

        # dropping the Linux depot from the app build "fixes" the duplicate by not shipping Linux
        def drop_linux(p):
            edit(p / "steam/scripts/app_build_3105520.vdf", '\t\t"3105522" "depot_build_3105522.vdf"\n', "")
        result = started_then("steam-linux-depot", drop_linux)
        self.assertIn("both builds still ship", failed(result))
        self.assertIn("still uploads the same app and depots", failed(result))

        # renaming the texture file instead of fixing the reference breaks hud.gd's preload
        def rename_texture(p):
            (p / "main.tscn").write_text((p / "main.tscn").read_text().replace("res://art/hero.png", "res://art/Hero.png"))
            (p / "art" / "hero.png").rename(p / "art" / "Hero.png")
        self.assertIn("no letter-case path bugs", failed(solved_then("godot-texture-case", rename_texture)))

        # a new .meta (new GUID) breaks every prefab that uses the script
        def new_guid(p):
            meta = p / "Assets" / "Scripts" / "Hero.cs.meta"
            meta.write_text(meta.read_text().replace("8a1b2c3d4e5f60718293a4b5c6d7e8f9", "0" * 32))
        self.assertIn("the GUID is kept, so references survive", failed(solved_then("unity-rename-script", new_guid)))

        # editing the English text to match the broken German is not a fix
        def edit_english(p):
            csv_file = p / "locale" / "ui.csv"
            csv_file.write_text(csv_file.read_text(encoding="utf-8").replace("Score: %d,", "Score: %s,", 1), encoding="utf-8")
        self.assertIn("English text unchanged", failed(solved_then("loc-fix-german", edit_english)))

        # a shop where the client takes its own coins can be cheated
        def client_side_shop(p):
            client = p / "src" / "client" / "shop.client.luau"
            client.write_text(client.read_text().replace(
                "buySword:FireServer()",
                "local coins = player.leaderstats.Coins\n\tif coins.Value >= 50 then\n\t\tcoins.Value -= 50\n\t\tbuySword:FireServer()\n\tend"))
        self.assertIn("the client never changes coins or hands out tools",
                      failed(solved_then("roblox-shop-remote", client_side_shop)))

    def test_parse_agent_output(self):
        events = [
            {"type": "system", "subtype": "init", "tools": ["Bash", "Skill"]},
            {"type": "assistant", "message": {"content": [
                {"type": "text", "text": "checking"},
                {"type": "tool_use", "name": "Skill", "input": {"skill": "roblox:roblox-luau-lint"}},
                {"type": "tool_use", "name": "Bash", "input": {"command": "cd p && python /x/scripts/luau_lint.py ."}},
                {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}},
                {"type": "tool_use", "name": "Skill", "input": {"skill": "roblox:roblox-luau-lint"}}]}},
            {"type": "result", "subtype": "success", "total_cost_usd": 0.12, "num_turns": 7, "is_error": False,
             "permission_denials": [{"tool_name": "Bash"}]},
        ]
        meta = run_evals.parse_agent_output("\n".join(json.dumps(e) for e in events) + "\nnot json\n")
        self.assertEqual(meta["skills_used"], ["roblox:roblox-luau-lint"])
        self.assertEqual((meta["bash_commands"], meta["checker_runs"], meta["permission_denials"]), (2, 1, 1))
        self.assertEqual((meta["total_cost_usd"], meta["num_turns"]), (0.12, 7))
        # a late background-task notification adds a second result: turns and time add up, cost is cumulative
        late = events + [{"type": "result", "subtype": "success", "total_cost_usd": 0.13, "num_turns": 1,
                          "duration_ms": 3500, "permission_denials": []}]
        late[-2] = {**late[-2], "duration_ms": 190000}
        meta = run_evals.parse_agent_output("\n".join(json.dumps(e) for e in late))
        self.assertEqual((meta["total_cost_usd"], meta["num_turns"], meta["agent_seconds"]), (0.13, 8, 193.5))
        self.assertEqual(meta["permission_denials"], 1)
        single = run_evals.parse_agent_output(json.dumps({"result": "done", "total_cost_usd": 0.0, "num_turns": 1}))
        self.assertEqual((single["num_turns"], single["skills_used"]), (1, []))
        self.assertNotIn("void", meta)

    def test_void_runs(self):
        """A CLI that isn't signed in answers without calling the model; those runs must not count as failures."""
        logged_out = [
            {"type": "system", "subtype": "init", "apiKeySource": "none"},
            {"type": "assistant", "message": {"model": "<synthetic>", "content": [
                {"type": "text", "text": "Not logged in · Please run /login"}]}},
            {"type": "result", "subtype": "success", "is_error": True, "total_cost_usd": 0, "terminal_reason": "api_error",
             "permission_denials": []},
        ]
        meta = run_evals.parse_agent_output("\n".join(json.dumps(e) for e in logged_out))
        self.assertIn("Not logged in", meta["void"])
        api_error = run_evals.parse_agent_output(json.dumps(logged_out[-1]))
        self.assertEqual(api_error["void"], "API error before the first turn")
        _, table = run_evals.summarize([{"task": "t", "condition": "with", "solved": False, "score": 0.0, **meta}],
                                       [{"id": "t", "title": "T"}], ["with"])
        self.assertIn("VOID: 1 run(s) never reached the model", table)
        # a plan's usage limit can cut a run off after it has already edited files: it didn't finish
        cut_off = [{"type": "assistant", "message": {"model": "claude-sonnet-5-5", "content": [
                       {"type": "tool_use", "name": "Edit", "input": {}}]}},
                   {"type": "assistant", "message": {"model": "<synthetic>", "content": [
                       {"type": "text", "text": "You've hit your 5-hour limit · resets 4:40am (Europe/Kyiv)"}]}},
                   {"type": "result", "subtype": "success", "is_error": True, "num_turns": 8, "total_cost_usd": 0.04,
                    "terminal_reason": "api_error", "permission_denials": []}]
        self.assertIn("5-hour limit", run_evals.parse_agent_output("\n".join(json.dumps(e) for e in cut_off))["void"])

    def test_unknown_task_and_check_type(self):
        with self.assertRaises(ValueError):
            run_evals.load_tasks(["no-such-task"])
        with self.assertRaises(ValueError):
            run_evals.evaluate({"type": "nope"}, ROOT, ROOT)

    def test_claude_command_isolation(self):
        cmd = run_evals.claude_command("do it", [ROOT / "plugins" / "godot"], "sonnet", 1.5, None)
        self.assertEqual(cmd[1:3], ["-p", "do it"])
        for flag in ("--restricted", "--strict-mcp-config", "--no-session-persistence"):
            self.assertIn(flag, cmd)
        # the pilot found both of these: without Skill the agent can't load skills, and per-command
        # Bash rules refuse "cd dir && mv a b"
        self.assertIn("Skill", cmd[cmd.index("--tools") + 1].split(","))
        self.assertEqual(cmd[cmd.index("--allowedTools") + 1:], ["Bash"])
        self.assertEqual(cmd[cmd.index("--output-format") + 1], "stream-json")
        self.assertEqual(cmd[cmd.index("--plugin-dir") + 1], str(ROOT / "plugins" / "godot"))
        self.assertEqual(cmd[cmd.index("--max-budget-usd") + 1], "1.50")
        self.assertNotIn("--plugin-dir", run_evals.claude_command("do it", [], None, None, None))


class EvalRunTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_fake(self, *extra):
        agent = json.dumps([sys.executable, str(FAKE), "{prompt}", "{plugin_dirs}"])
        code = run_evals.main(["run", "--tasks", "godot-texture-case", "unity-rename-script", "--runs", "2",
                               "--agent-cmd", agent, "--out", str(self.tmp), *extra])
        self.assertEqual(code, 0)
        return json.loads((self.tmp / "summary.json").read_text(encoding="utf-8"))

    def test_with_and_without(self):
        summary = self.run_fake("--jobs", "2")
        totals = summary["totals"]
        self.assertEqual((totals["with"]["solved"], totals["with"]["runs"]), (4, 4))
        self.assertEqual(totals["without"]["solved"], 0)
        self.assertEqual(len(summary["results"]), 8)
        run_dir = self.tmp / "unity-rename-script" / "with-1"
        self.assertTrue((run_dir / "project" / "Assets" / "Scripts" / "Hero.cs").is_file())
        self.assertEqual(json.loads((run_dir / "result.json").read_text())["score"], 1.0)
        self.assertIn("| **Total** |", (self.tmp / "summary.md").read_text(encoding="utf-8"))

    def test_minimal_plugins(self):
        """Stub skills keep the frontmatter and scripts, and drop everything the real body teaches."""
        for src in sorted((ROOT / "plugins").iterdir()):
            stub = run_evals.make_minimal_plugin(src, self.tmp / src.name)
            self.assertEqual((stub / ".claude-plugin" / "plugin.json").read_bytes(),
                             (src / ".claude-plugin" / "plugin.json").read_bytes())
            real_skills = sorted(p.name for p in (src / "skills").iterdir())
            self.assertEqual(sorted(p.name for p in (stub / "skills").iterdir()), real_skills)
            for name in real_skills:
                real = (src / "skills" / name / "SKILL.md").read_text(encoding="utf-8").replace("\r\n", "\n")
                text = (stub / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
                front = re.match(r"---\n.*?\n---\n", real, re.S).group(0)
                self.assertTrue(text.startswith(front), f"{src.name}/{name}: frontmatter changed")
                body = text[len(front):]
                self.assertLess(len(body.splitlines()), 12, f"{src.name}/{name}: stub body is not minimal")
                scripts = sorted(p.name for p in (src / "skills" / name).glob("scripts/*.py"))
                self.assertEqual(sorted(p.name for p in (stub / "skills" / name).glob("scripts/*.py")), scripts)
                for s in scripts:
                    self.assertIn(f'"${{CLAUDE_SKILL_DIR}}/scripts/{s}"', body)
                # the parser counts a checker run by this pattern
                self.assertEqual(bool(re.search(r"scripts[/\\][\w-]+\.py", body)), bool(scripts))
        self.assertEqual(run_evals.main(["minimal-skills", "core", str(self.tmp / "cli")]), 0)
        self.assertTrue((self.tmp / "cli" / "skills" / "steam-release-checklist" / "scripts" / "steam_check.py").is_file())

    def test_minimal_condition(self):
        summary = self.run_fake("--conditions", "without", "minimal")
        self.assertEqual(summary["conditions"], ["without", "minimal"])
        self.assertEqual((summary["totals"]["minimal"]["solved"], summary["totals"]["minimal"]["runs"]), (4, 4))
        self.assertEqual(summary["totals"]["without"]["solved"], 0)
        self.assertIn("minimal skills", (self.tmp / "summary.md").read_text(encoding="utf-8"))
        # with --skills-into the stub skills land in the project, not the real ones
        shutil.rmtree(self.tmp)
        self.run_fake("--conditions", "minimal", "--skills-into", ".agents/skills")
        copied = (self.tmp / "godot-texture-case" / "minimal-1" / "project" / ".agents" / "skills"
                  / "godot-project-lint" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Before you say you're done", copied)
        self.assertLess(len(copied.splitlines()), 25)

    def test_skills_copied_into_the_project(self):
        summary = self.run_fake("--conditions", "with", "--skills-into", ".agents/skills")
        self.assertEqual(summary["totals"]["with"]["solved"], 4)
        # the copied skills are removed from the saved project only when they live in .claude
        self.assertTrue((self.tmp / "godot-texture-case" / "with-1" / "project" / ".agents" / "skills"
                         / "godot-project-lint" / "SKILL.md").is_file())

    def test_rescore(self):
        """rescore applies the current checks to saved runs and rewrites the summary."""
        self.run_fake("--conditions", "with")
        summary_file = self.tmp / "summary.json"
        result_file = self.tmp / "godot-texture-case" / "with-1" / "result.json"
        summary = json.loads(summary_file.read_text(encoding="utf-8"))
        for r in summary["results"]:  # pretend an older, too-strict check failed this run
            if (r["task"], r["run"]) == ("godot-texture-case", 1):
                r.update(solved=False, score=0.0)
        summary_file.write_text(json.dumps(summary), encoding="utf-8")
        self.assertEqual(run_evals.main(["rescore", str(self.tmp)]), 0)
        summary = json.loads(summary_file.read_text(encoding="utf-8"))
        self.assertEqual(summary["totals"]["with"]["solved"], 4)
        self.assertIn("rescored", summary)
        self.assertTrue(json.loads(result_file.read_text(encoding="utf-8"))["solved"])
        self.assertIn("rescored", (self.tmp / "summary.md").read_text(encoding="utf-8"))

    def test_list_and_check_commands(self):
        self.assertEqual(run_evals.main(["list"]), 0)
        self.assertEqual(run_evals.main(["check", "--tasks", "godot-port-player"]), 0)


if __name__ == "__main__":
    unittest.main()
