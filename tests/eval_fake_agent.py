"""A stand-in agent for testing evals/run_evals.py without spending tokens.

It finds the task whose prompt it was given. If it got plugin folders (or finds copied skills
in the project), it applies the task's known solution; otherwise it changes nothing. Then it
prints Claude Code-style JSON.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
prompt, plugin_dirs = sys.argv[1], sys.argv[2:]
cwd = Path.cwd()
has_skills = bool(plugin_dirs) or any(p.name == "SKILL.md" for p in cwd.rglob("SKILL.md"))
for tj in sorted((ROOT / "evals" / "tasks").glob("*/task.json")):
    task = json.loads(tj.read_text(encoding="utf-8"))
    if task["prompt"] != prompt:
        continue
    if has_skills:
        sol = tj.parent / "solution"
        if sol.is_dir():
            shutil.copytree(sol, cwd, dirs_exist_ok=True)
        for rel in task.get("solution_delete", []):
            (cwd / rel).unlink(missing_ok=True)
    break
print(json.dumps({"result": "done", "total_cost_usd": 0.0, "num_turns": 1, "is_error": False}))
