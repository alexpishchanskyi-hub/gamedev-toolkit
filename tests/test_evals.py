"""Tests for the eval runner. No agent and no tokens: a fake agent applies the known solutions."""
from __future__ import annotations

import importlib.util
import json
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

    def test_plausible_wrong_fixes_fail(self):
        """The checks must reject fixes that look right but break something."""
        tasks = {t["id"]: t for t in run_evals.load_tasks()}

        def solved_then(task_id, mutate):
            with tempfile.TemporaryDirectory() as tmp:
                project = run_evals.copy_project(tasks[task_id], Path(tmp) / "p", solution=True)
                mutate(project)
                return run_evals.score(tasks[task_id], project)

        def failed(result):
            return {c["name"] for c in result["checks"] if not c["passed"]}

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
        single = run_evals.parse_agent_output(json.dumps({"result": "done", "total_cost_usd": 0.0, "num_turns": 1}))
        self.assertEqual((single["num_turns"], single["skills_used"]), (1, []))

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

    def test_skills_copied_into_the_project(self):
        summary = self.run_fake("--conditions", "with", "--skills-into", ".agents/skills")
        self.assertEqual(summary["totals"]["with"]["solved"], 4)
        # the copied skills are removed from the saved project only when they live in .claude
        self.assertTrue((self.tmp / "godot-texture-case" / "with-1" / "project" / ".agents" / "skills"
                         / "godot-project-lint" / "SKILL.md").is_file())

    def test_list_and_check_commands(self):
        self.assertEqual(run_evals.main(["list"]), 0)
        self.assertEqual(run_evals.main(["check", "--tasks", "godot-port-player"]), 0)


if __name__ == "__main__":
    unittest.main()
