"""Tests for the deterministic gamedev-toolkit scripts. Run: python -m unittest discover tests"""
from __future__ import annotations

import importlib.util
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures"


def load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod  # dataclasses resolve annotations through sys.modules
    spec.loader.exec_module(mod)
    return mod


godot_lint = load("plugins/godot/skills/godot-project-lint/scripts/godot_lint.py", "godot_lint")
unity_check = load("plugins/unity/skills/unity-project-hygiene/scripts/unity_meta_check.py", "unity_check")
asmdef_graph = load("plugins/unity/skills/unity-asmdef-graph/scripts/asmdef_graph.py", "asmdef_graph")
loc_check = load("plugins/core/skills/game-localization/scripts/loc_check.py", "loc_check")
ue_check = load("plugins/unreal/skills/unreal-project-hygiene/scripts/ue_project_check.py", "ue_check")
gen_repo = load("plugins/core/skills/game-repo-setup/scripts/gen_repo_files.py", "gen_repo")
validator = load("tools/validate_skills.py", "validator")


def codes(report, key="findings"):
    return [(f["code"], f.get("file") or f.get("path"), f.get("line")) for f in report[key]]


class GodotLintTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rep = godot_lint.lint_project(FIX / "godot4_project")
        cls.found = codes(cls.rep)

    def has(self, code, file, line=None):
        return any(c == code and f == file and (line is None or l == line) for c, f, l in self.found)

    def test_detects_godot4(self):
        self.assertEqual(self.rep["godot_major"], 4)

    def test_godot3_syntax(self):
        for code, line in [("gd3-class", 1), ("gd3-export", 3), ("gd3-onready", 4), ("gd3-setget", 5),
                           ("gd3-connect", 11), ("gd3-tween-node", 12), ("gd3-instance", 13),
                           ("gd3-move-and-slide", 17), ("gd3-yield", 18), ("gd3-rect", 20)]:
            self.assertTrue(self.has(code, "scripts/player.gd", line), f"{code} at line {line}")

    def test_reports_every_renamed_function_on_a_line(self):
        funcs = [l for c, f, l in self.found if c == "gd3-func" and f == "scripts/player.gd"]
        self.assertEqual(funcs, [19, 19])

    def test_comments_and_strings_ignored(self):
        self.assertFalse(any(f == "scripts/player.gd" and l in (7, 8) for _, f, l in self.found))

    def test_clean_godot4_script_has_no_findings(self):
        self.assertFalse(any(f == "scripts/game_state.gd" for _, f, _ in self.found))

    def test_addons_skipped_by_default(self):
        self.assertFalse(any(f.startswith("addons/") for _, f, _ in self.found))
        rep = godot_lint.lint_project(FIX / "godot4_project", include_addons=True)
        self.assertTrue(any(f["file"].startswith("addons/") for f in rep["findings"]))

    def test_resource_paths(self):
        self.assertTrue(self.has("missing-resource", "project.godot"))
        self.assertTrue(self.has("missing-resource", "scenes/main.tscn", 6))
        self.assertTrue(self.has("missing-resource", "scripts/player.gd", 13))
        self.assertTrue(self.has("path-case", "scenes/main.tscn", 4))
        self.assertTrue(self.has("stale-path", "scenes/main.tscn", 5))
        # existing, correctly cased references are not reported
        self.assertFalse(self.has("missing-resource", "scenes/main.tscn", 3))
        self.assertFalse(any(f == "scripts/player.gd" and l == 14 for _, f, l in self.found))

    def test_cli_exit_codes(self):
        self.assertEqual(godot_lint.main([str(FIX / "godot4_project"), "--json"]), 1)
        self.assertEqual(godot_lint.main([str(FIX)]), 2)


class UnityCheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rep = unity_check.check(FIX / "unity_project")
        cls.found = {(f["code"], f["path"]) for f in cls.rep["findings"]}

    def test_version(self):
        self.assertEqual(self.rep["unity_version"], "6000.2.10f1")

    def test_meta_problems(self):
        self.assertIn(("missing-meta", "Assets/Textures"), self.found)
        self.assertIn(("missing-meta", "Assets/Textures/hero.png"), self.found)
        self.assertIn(("orphan-meta", "Assets/Scripts/Deleted.cs.meta"), self.found)
        self.assertTrue(any(c == "duplicate-guid" for c, _ in self.found))

    def test_hidden_entries_ignored(self):
        self.assertFalse(any("Docs~" in p or ".DS_Store" in p for _, p in self.found))

    def test_serialization(self):
        self.assertIn(("binary-asset", "Assets/Scenes/Main.unity"), self.found)
        self.assertIn(("serialization-not-text", "ProjectSettings/EditorSettings.asset"), self.found)

    def test_not_unity(self):
        self.assertEqual(unity_check.main([str(FIX / "godot4_project")]), 2)


class AsmdefGraphTest(unittest.TestCase):
    PROJECT = FIX / "unity_asmdef_project"

    @classmethod
    def setUpClass(cls):
        cls.rep = asmdef_graph.check(cls.PROJECT)
        cls.found = codes(cls.rep)

    def has(self, code, path, line=None):
        return any(c == code and p == path and (line is None or l == line) for c, p, l in self.found)

    def severity(self, code, path):
        return next(f["severity"] for f in self.rep["findings"] if f["code"] == code and f["path"] == path)

    def test_assembly_kinds_and_owners(self):
        asm = {a["name"]: a for a in self.rep["assemblies"]}
        self.assertEqual(asm["Game.Tools.Editor"]["kind"], "editor")
        self.assertEqual(asm["Game.Tests"]["kind"], "test")
        self.assertEqual(asm["Game.Mobile"]["kind"], "runtime")
        self.assertEqual(asm["Game.Core"]["references"], [])
        # Shared/ joins Game.Core through an .asmref with a GUID reference
        self.assertGreaterEqual(asm["Game.Core"]["scripts"], 2)
        self.assertEqual(asm["Assembly-CSharp-Editor"]["scripts"], 1)
        self.assertEqual(asm["Assembly-CSharp-firstpass"]["scripts"], 1)
        self.assertEqual(asm["Assembly-CSharp"]["scripts"], 2)  # Bootstrap.cs + Bad/Thing.cs (invalid asmdef)

    def test_graph_problems(self):
        self.assertTrue(self.has("cycle", "Assets/Game/AI/Game.AI.asmdef"))
        self.assertEqual(self.rep["cycles"], [["Game.AI", "Game.Combat", "Game.AI"]])
        self.assertTrue(self.has("editor-only-reference", "Assets/Game/Gameplay/Game.Gameplay.asmdef"))
        self.assertTrue(self.has("editor-only-reference", "Assets/Game/Combat/Game.Combat.asmdef"))  # -> test assembly
        self.assertTrue(self.has("platform-mismatch", "Assets/Game/Gameplay/Game.Gameplay.asmdef"))
        self.assertTrue(self.has("references-predefined", "Assets/Game/UI/Game.UI.asmdef"))

    def test_file_problems(self):
        self.assertTrue(self.has("duplicate-name", "Assets/Game/Core/Game.Core.asmdef"))
        self.assertTrue(self.has("multiple-asmdef", "Assets/Game/UI"))
        self.assertTrue(self.has("invalid-asmdef", "Assets/Bad/Bad.asmdef"))
        self.assertTrue(self.has("platform-conflict", "Assets/Game/UI/Game.UI.asmdef"))
        self.assertTrue(self.has("precompiled-ignored", "Assets/Game/UI/Game.UI.asmdef"))
        self.assertTrue(self.has("mixed-reference-form", "Assets/Game/Tools/Editor/Game.Tools.Editor.asmdef"))

    def test_unresolved_is_warning_without_package_cache(self):
        self.assertFalse(self.rep["package_cache"])
        for path in ("Assets/Broken/Broken.asmref", "Assets/Game/Tools/Editor/Game.Tools.Editor.asmdef",
                     "Assets/Game/Gameplay/Game.Gameplay.asmdef"):
            self.assertEqual(self.severity("unresolved-reference", path), "warning")

    def test_editor_code_in_player_builds(self):
        self.assertTrue(self.has("editor-api-in-player-code", "Assets/Game/Gameplay/Player.cs", 3))  # || DEVELOPMENT_BUILD
        self.assertTrue(self.has("editor-api-in-player-code", "Assets/Scripts/Bootstrap.cs", 7))
        self.assertTrue(self.has("editor-folder-in-runtime-assembly", "Assets/Game/Gameplay/Editor"))
        self.assertEqual(self.severity("editor-folder-in-runtime-assembly", "Assets/Game/Gameplay/Editor"), "error")
        # files inside that Editor folder are reported once, through the folder
        self.assertFalse(any(p.startswith("Assets/Game/Gameplay/Editor/") for _, p, _ in self.found))

    def test_clean_files_have_no_findings(self):
        clean = ("Assets/Game/Core/Health.cs", "Assets/Game/Core/Game.Core.asmdef", "Assets/Game/Shared",
                 "Assets/Game/Tests", "Assets/Game/Mobile", "Assets/Game/Tools/Editor/LevelTool.cs",
                 "Assets/Scripts/Editor", "Assets/Plugins")
        bad = [(c, p) for c, p, _ in self.found if p.startswith(clean) and c != "duplicate-name"]
        self.assertEqual(bad, [])

    def test_guard_expressions(self):
        imp = asmdef_graph.implies_editor
        for expr in ("UNITY_EDITOR", " (UNITY_EDITOR) ", "UNITY_EDITOR && DEBUG", "DEBUG && (UNITY_EDITOR)",
                     "UNITY_EDITOR_WIN", "(UNITY_EDITOR && A) || (UNITY_EDITOR && B)", "UNITY_EDITOR // comment"):
            self.assertTrue(imp(expr), expr)
        for expr in ("!UNITY_EDITOR", "UNITY_EDITOR || DEVELOPMENT_BUILD", "!(A || B)", "DEBUG",
                     "(UNITY_EDITOR) || (A)", "UNITY_EDITORX", ""):
            self.assertFalse(imp(expr), expr)
        src = "#if !UNITY_EDITOR\nint a;\n#elif DEBUG\nUnityEditor.A();\n#else\nUnityEditor.B();\n#endif\nvar s = @\"x\"\"UnityEditor\";\n"
        self.assertEqual(asmdef_graph.unguarded_editor_api(src), [4])

    def test_package_cache_resolves_and_escalates(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            proj = tmp / "proj"
            shutil.copytree(self.PROJECT, proj)
            tmp_asm = proj / "Library/PackageCache/com.unity.textmeshpro@3.0.6/Scripts/Runtime/Unity.TextMeshPro.asmdef"
            tmp_asm.parent.mkdir(parents=True)
            tmp_asm.write_text('{"name": "Unity.TextMeshPro", "references": []}')
            rep = asmdef_graph.check(proj)
            self.assertTrue(rep["package_cache"])
            self.assertEqual(rep["external"], ["Unity.TextMeshPro"])
            unresolved = [f for f in rep["findings"] if f["code"] == "unresolved-reference"]
            self.assertEqual(sorted(f["path"] for f in unresolved),
                             ["Assets/Broken/Broken.asmref", "Assets/Game/Tools/Editor/Game.Tools.Editor.asmdef"])
            self.assertTrue(all(f["severity"] == "error" for f in unresolved))
        finally:
            shutil.rmtree(tmp)

    def test_cli(self):
        self.assertEqual(asmdef_graph.main([str(self.PROJECT), "--json"]), 1)
        self.assertEqual(asmdef_graph.main([str(FIX / "godot4_project")]), 2)
        graph = asmdef_graph.render_graph(self.rep, "mermaid")
        self.assertIn("n_Game_Gameplay --> n_Game_Tools_Editor", graph)
        self.assertIn("class n_Game_AI cycle", graph)
        self.assertIn("n_Game_AI -> n_Game_Combat;", asmdef_graph.render_graph(self.rep, "dot"))


class LocCheckTest(unittest.TestCase):
    LOC = FIX / "localization"
    UI = "godot_project/locale/ui.csv"
    DE = "godot_project/locale/de.po"
    FR = "godot_project/locale/fr.po"

    @classmethod
    def setUpClass(cls):
        cls.rep = loc_check.check([cls.LOC], code=cls.LOC / "godot_project")
        cls.found = [(f["code"], f["file"], f["line"], f["locale"]) for f in cls.rep["findings"]]

    def has(self, code, file, line=None, locale=None):
        return any(c == code and f == file and (line is None or l == line) and (locale is None or lo == locale)
                   for c, f, l, lo in self.found)

    def finding(self, code, file):
        return next(f for f in self.rep["findings"] if f["code"] == code and f["file"] == file)

    def test_tables_detected(self):
        fmts = {t["file"]: t["format"] for t in self.rep["tables"]}
        self.assertEqual(fmts, {
            self.UI: "godot-csv", self.DE: "po", self.FR: "po", "godot_project/locale/messages.pot": "pot",
            "unity/StringTable.csv": "unity-csv", "unreal/Content/Localization/Game/fr/Game.po": "po"})
        # data tables are skipped: items.csv is imported with "keep", data.csv has one language-like column
        self.assertFalse(any("items.csv" in f or "data.csv" in f for _, f, _, _ in self.found))
        unreal = next(t for t in self.rep["tables"] if t["file"].startswith("unreal/"))
        self.assertEqual(list(unreal["locales"]), ["fr"])  # locale from the folder name, no Language header

    def test_csv_structure(self):
        self.assertTrue(self.has("bad-locale", self.UI, 1))
        self.assertTrue(self.has("duplicate-key", self.UI, 9))
        self.assertTrue(self.has("empty-key", self.UI, 10))
        self.assertTrue(self.has("malformed-row", self.UI, 11))
        self.assertTrue(self.has("key-whitespace", self.UI, 12))
        self.assertTrue(self.has("not-utf8", "generic/excel_ansi.csv"))

    def test_placeholders(self):
        self.assertTrue(self.has("placeholder-mismatch", self.UI, 2, "de"))   # {nom} instead of {name}
        self.assertTrue(self.has("placeholder-mismatch", self.UI, 3, "de"))   # %s instead of %d
        self.assertTrue(self.has("placeholder-mismatch", self.UI, 4, "fr"))   # %s %d reordered
        self.assertTrue(self.has("placeholder-mismatch", "unity/StringTable.csv", 3, "ja"))  # smart string lost {count}
        self.assertTrue(self.has("placeholder-mismatch", "unreal/Content/Localization/Game/fr/Game.po", 8, "fr"))
        self.assertTrue(self.has("placeholder-mismatch", self.DE, 13, "de"))  # %s in an extra plural form
        # correct translations, French spacing and Unity smart-string plurals are fine
        self.assertFalse(self.has("placeholder-mismatch", self.UI, 2, "fr"))
        self.assertFalse(self.has("placeholder-mismatch", "unity/StringTable.csv", 3, "fr"))
        self.assertFalse(self.has("placeholder-mismatch", self.FR))           # fuzzy entries are not checked

    def test_text_warnings(self):
        self.assertTrue(self.has("tag-mismatch", self.UI, 5, "de"))
        self.assertTrue(self.has("tag-mismatch", "unity/StringTable.csv", 4, "fr"))
        self.assertFalse(self.has("tag-mismatch", "unreal/Content/Localization/Game/fr/Game.po"))  # <Bold>..</> intact
        self.assertTrue(self.has("whitespace-mismatch", self.UI, 7, "de"))
        self.assertFalse(self.has("whitespace-mismatch", self.UI, 7, "fr"))
        self.assertTrue(self.has("newline-mismatch", self.UI, 13, "de"))
        self.assertTrue(self.has("same-as-source", self.UI, 8, "fr"))
        self.assertFalse(self.has("same-as-source", "unity/StringTable.csv"))  # 'HP' + tags is too short to flag

    def test_coverage(self):
        self.assertTrue(self.has("missing-translation", self.UI, 8, "de"))
        self.assertTrue(self.has("missing-translation", self.DE, 9, "de"))
        self.assertTrue(self.has("fuzzy", self.FR, 20, "fr"))
        ui = next(t for t in self.rep["tables"] if t["file"] == self.UI)
        self.assertEqual(ui["locales"]["de"], {"translated": 8, "total": 9})
        self.assertEqual(self.finding("missing-translation", self.UI)["severity"], "warning")
        strict = loc_check.check([self.LOC], strict=True)
        self.assertTrue(all(f["severity"] == "error" for f in strict["findings"]
                            if f["code"] in ("missing-translation", "fuzzy", "outdated-po")))

    def test_po_rules(self):
        self.assertTrue(self.has("plural-count", self.DE, 13, "de"))
        self.assertTrue(self.has("duplicate-key", self.DE, 26))
        self.assertTrue(self.has("po-syntax", self.DE, 28))
        self.assertIn("New level", self.finding("outdated-po", self.FR)["message"])
        self.assertTrue(self.has("obsolete-entries", self.FR))
        self.assertFalse(self.has("outdated-po", self.DE))

    def test_godot_project(self):
        self.assertTrue(self.has("not-registered", self.DE))
        self.assertFalse(self.has("not-registered", self.FR))
        self.assertFalse(self.has("not-registered", self.UI))  # registered through ui.*.translation
        self.assertIn("gone.po", self.finding("registered-file-missing", "godot_project/project.godot")["message"])

    def test_code_scan(self):
        unknown = [(f["file"], f["line"], f["key"]) for f in self.rep["findings"] if f["code"] == "unknown-key"]
        self.assertEqual(unknown, [("godot_project/scripts/hud.gd", 8, "MISSING_KEY")])  # commented call ignored
        unused = self.finding("unused-keys", self.UI)["message"]
        self.assertIn("COINS", unused)
        self.assertNotIn("MENU_TITLE", unused)  # used as Label text in menu.tscn
        self.assertNotIn("QUIT", unused)        # tr(&"QUIT")
        self.assertFalse(self.has("unused-keys", "unity/StringTable.csv"))  # outside --code

    def test_explicit_non_table_and_cli(self):
        rep = loc_check.check([self.LOC / "godot_project/locale/items.csv"])
        self.assertEqual([f["code"] for f in rep["findings"]], ["not-a-table"])
        self.assertEqual(loc_check.main([str(self.LOC), "--json"]), 1)
        self.assertEqual(loc_check.main([str(FIX / "unity_project")]), 2)
        self.assertEqual(loc_check.main([str(self.LOC / "nope")]), 2)


class UnrealCheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rep = ue_check.check(FIX / "ue_project")
        cls.found = codes(cls.rep)

    def has(self, code, path=None, line=None):
        return any(c == code and (path is None or p == path) and (line is None or l == line) for c, p, l in self.found)

    def test_project_structure(self):
        self.assertEqual(self.rep["engine"], "5.6")
        self.assertTrue(self.has("module-missing"))
        self.assertTrue(self.has("no-editor-target"))
        self.assertTrue(self.has("plugin-unbuilt"))

    def test_header_lint(self):
        h = "Source/MyGame/Public/EnemyBase.h"
        self.assertTrue(self.has("generated-include-order", h, 4))
        self.assertTrue(self.has("missing-generated-body", h, 27))
        self.assertTrue(self.has("raw-uobject-member", h, 18))
        # UPROPERTY-marked raw pointer, static and function params are fine
        self.assertFalse(self.has("raw-uobject-member", h, 21))
        self.assertFalse(self.has("raw-uobject-member", h, 23))
        self.assertFalse(any(p == "Source/MyGame/Public/GoodActor.h" for _, p, _ in self.found))

    def test_git_setup(self):
        self.assertTrue(self.has("no-lfs"))
        self.assertTrue(self.has("gitignore-incomplete"))


class GenRepoFilesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_write_then_skip_then_merge(self):
        self.assertEqual(gen_repo.main(["--engine", "unreal", "--out", str(self.tmp)]), 0)
        ga = (self.tmp / ".gitattributes").read_text()
        self.assertIn("*.uasset filter=lfs diff=lfs merge=lfs -text lockable", ga)
        self.assertIn("Intermediate/", (self.tmp / ".gitignore").read_text())

        (self.tmp / ".gitignore").write_text("node_modules/\n")
        gen_repo.main(["--engine", "unity", "--out", str(self.tmp)])  # no flag: untouched
        self.assertEqual((self.tmp / ".gitignore").read_text(), "node_modules/\n")

        gen_repo.main(["--engine", "unity", "--out", str(self.tmp), "--merge"])
        merged = (self.tmp / ".gitignore").read_text()
        self.assertTrue(merged.startswith("node_modules/\n"))
        self.assertIn(gen_repo.MARKER, merged)
        self.assertIn("/[Ll]ibrary/", merged)

        before = (self.tmp / ".gitignore").read_text()
        gen_repo.main(["--engine", "unity", "--out", str(self.tmp), "--merge"])  # idempotent
        self.assertEqual((self.tmp / ".gitignore").read_text(), before)

    def test_godot_keeps_import_files(self):
        lines = gen_repo.build_gitignore(["godot"])
        self.assertIn(".godot/", lines)
        self.assertFalse(any("*.import" in l for l in lines))


class ValidatorTest(unittest.TestCase):
    def test_repo_is_valid(self):
        self.assertEqual(validator.main(), 0)

    def test_frontmatter_parser(self):
        fm, body, errs = validator.parse_frontmatter(
            "---\nname: a-b\ndescription: \"x\"\nmetadata:\n  version: \"1.0\"\n---\n# Body\n")
        self.assertEqual(errs, [])
        self.assertEqual(fm["metadata"], {"version": "1.0"})
        self.assertEqual(body.strip(), "# Body")


if __name__ == "__main__":
    unittest.main()
