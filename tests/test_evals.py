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
