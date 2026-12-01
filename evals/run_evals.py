#!/usr/bin/env python3
"""Measure whether the gamedev-toolkit skills help an AI coding agent.

Each task in evals/tasks/<id>/ is a small broken game project plus a prompt. The runner gives
the same prompt to an agent with and without the task's plugins (and, with --conditions
minimal, with stub skills that only say to run the checker) and scores the result with the repo's own checkers (godot_lint, asmdef_graph, luau_lint, ...) and a few file
checks. Every task also ships a known-good solution, so `check` proves the scoring works
without running any agent.

  python evals/run_evals.py list
  python evals/run_evals.py check                       # free: solutions pass, starting projects fail
  python evals/run_evals.py run --runs 3 --model sonnet  # costs API usage or plan limits
  python evals/run_evals.py run --tasks godot-port-player roblox-shop-remote --conditions with
  python evals/run_evals.py run --tasks steam-upload-prep --conditions without minimal with
  python evals/run_evals.py minimal-skills core /tmp/stub  # write the stub plugin to read it

`run` defaults to Claude Code in headless mode, isolated from your own settings, plugins and
MCP servers. The agent can edit files in a temporary copy of the project and run Python
commands there. Use --agent-cmd for other agents. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS_DIR = ROOT / "evals" / "tasks"
RESULTS_DIR = ROOT / "evals" / "results"

CHECKERS = {
    "godot": "plugins/godot/skills/godot-project-lint/scripts/godot_lint.py",
    "unity": "plugins/unity/skills/unity-project-hygiene/scripts/unity_meta_check.py",
    "asmdef": "plugins/unity/skills/unity-asmdef-graph/scripts/asmdef_graph.py",
    "unreal": "plugins/unreal/skills/unreal-project-hygiene/scripts/ue_project_check.py",
    "loc": "plugins/core/skills/game-localization/scripts/loc_check.py",
    "steam": "plugins/core/skills/steam-release-checklist/scripts/steam_check.py",
    "luau": "plugins/roblox/skills/roblox-luau-lint/scripts/luau_lint.py",
    "csharp": "plugins/unity/skills/unity-csharp/scripts/unity_csharp_lint.py",
}
_modules: dict[str, object] = {}


def checker(name: str):
    if name not in _modules:
        spec = importlib.util.spec_from_file_location(f"eval_{name}", ROOT / CHECKERS[name])
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod  # dataclasses resolve annotations through sys.modules
        spec.loader.exec_module(mod)
        _modules[name] = mod
    return _modules[name]


def run_checker(tool: str, project: Path, args: dict) -> list[dict]:
    m = checker(tool)
    if tool in ("godot", "csharp"):
        rep = m.lint_project(project)
    elif tool == "loc":
        rep = m.check([project / p for p in args.get("paths", ["."])],
                      code=project / args["code"] if args.get("code") else None)
    elif tool == "steam":
        rep = m.check([project / s for s in args.get("scripts", [])],
                      builds=[project / b for b in args.get("builds", [])])
    else:
        rep = m.check(project)
    return rep["findings"]


# ---------------------------------------------------------------- tasks

def load_tasks(ids: list[str] | None = None) -> list[dict]:
    tasks = []
    for d in sorted(TASKS_DIR.iterdir()):
        tj = d / "task.json"
        if not tj.is_file():
            continue
        task = json.loads(tj.read_text(encoding="utf-8"))
        task["dir"] = d
        if task.get("id") != d.name:
            raise ValueError(f"{tj}: id {task.get('id')!r} must match the folder name")
        tasks.append(task)
    if ids:
        unknown = sorted(set(ids) - {t["id"] for t in tasks})
        if unknown:
            raise ValueError(f"unknown task(s): {', '.join(unknown)}")
        tasks = [t for t in tasks if t["id"] in ids]
    return tasks


def copy_project(task: dict, dest: Path, solution: bool = False) -> Path:
    shutil.copytree(task["dir"] / "project", dest)
    if solution:
        sol = task["dir"] / "solution"
        if sol.is_dir():
            shutil.copytree(sol, dest, dirs_exist_ok=True)
        for rel in task.get("solution_delete", []):
            target = dest / rel
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
    return dest


# ---------------------------------------------------------------- scoring

def files_matching(project: Path, pattern: str) -> list[Path]:
    return sorted(p for p in project.glob(pattern) if p.is_file())


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig", errors="replace") if p.is_file() else ""


def csv_column(text: str, column: str) -> dict[str, str]:
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or column not in rows[0]:
        return {}
    i = rows[0].index(column)
    # rows with the wrong cell count were broken to begin with; fixing them isn't "changing" them
    return {r[0]: r[i] for r in rows[1:] if len(r) == len(rows[0])}


def project_files(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def steam_shipped(project: Path, scripts: list[str]) -> set[Path]:
    """Every local file that some depot of these app_build scripts uploads."""
    m = checker("steam")
    shipped: set[Path] = set()
    for s in scripts:
        p = project / s
        for script in (sorted(p.glob("app_build*.vdf")) if p.is_dir() else [p]):
            _, depots = m.check_app_script(script, lambda x: Path(x).as_posix(), [])
            shipped |= {f.resolve() for d in depots for f in d.files.values()}
    return shipped


def unity_assemblies(project: Path) -> tuple[dict[Path, dict], list[str]]:
    """Each folder that holds an .asmdef or .asmref -> {name, refs, auto}, as Unity resolves them, plus problems.
    refs are assembly names (GUID: references resolved through the .asmdef's .meta)."""
    defs, refs_to, problems = {}, {}, []
    by_guid = {}
    for f in sorted(project.glob("Assets/**/*.asmdef")) + sorted(project.glob("Assets/**/*.asmref")):
        try:
            data = json.loads(read(f))
        except ValueError as e:
            problems.append(f"{f.relative_to(project).as_posix()}: {e}")
            continue
        if f.suffix == ".asmref":
            refs_to[f.parent] = data.get("reference", "")
            continue
        defs[f.parent] = {"name": data.get("name", ""), "refs": data.get("references", []),
                          "auto": data.get("autoReferenced", True)}
        m = re.search(r"^guid:\s*(\w+)", read(f.with_name(f.name + ".meta")), re.M)
        if m:
            by_guid[m.group(1).lower()] = data.get("name", "")

    def resolve(r: str) -> str:
        return by_guid.get(r[5:].lower(), r) if r.startswith("GUID:") else r

    for d in defs.values():
        d["refs"] = {resolve(r) for r in d["refs"]}
    named = {d["name"]: d for d in defs.values()}
    for folder, target in refs_to.items():
        if resolve(target) in named:
            defs[folder] = named[resolve(target)]
        else:
            problems.append(f"{folder.relative_to(project).as_posix()}: .asmref to unknown {target}")
    return defs, problems


def csharp_type_uses(project: Path) -> list[tuple[str, str]]:
    """[user, used] for every C# file under Assets/ that names a type declared in another file. A word match after
    removing comments and strings: enough for the small eval projects, not a C# parser. Ambiguous names are skipped."""
    code = {}
    for f in sorted(project.glob("Assets/**/*.cs")):
        text = re.sub(r'/\*.*?\*/|//[^\n]*|@?"(?:\\.|[^"\\\n])*"', " ", read(f), flags=re.S)
        code[f.relative_to(project).as_posix()] = text
    declared: dict[str, list[str]] = {}
    for rel, text in code.items():
        for name in set(re.findall(r"\b(?:class|struct|enum|interface|record)\s+(\w+)", text)):
            declared.setdefault(name, []).append(rel)
    uses = set()
    for rel, text in code.items():
        for name, where in declared.items():
            if len(where) == 1 and where[0] != rel and re.search(rf"\b{name}\b", text):
                uses.add((rel, where[0]))
    return sorted(uses)


def assembly_of(project: Path, script: str, defs: dict[Path, dict]) -> dict:
    p = project / script
    for d in p.parents:
        if d in defs:
            return defs[d]
        if d == project:
            break
    name = checker("asmdef").predefined_for(Path(script).relative_to("Assets").parts)
    return {"name": name, "refs": set(), "auto": False, "predefined": True}


def evaluate(check: dict, project: Path, original: Path) -> tuple[bool, str]:
    kind = check["type"]
    if kind == "asmdef_sees":
        # each [user, used] pair: the script `user` compiles in an assembly that can use the types in `used`.
        # "pairs": "scan" derives the pairs from the project's own code, so any fix that compiles passes.
        defs, problems = unity_assemblies(project)
        blind = list(problems)
        pairs = csharp_type_uses(project) if check["pairs"] == "scan" else check["pairs"]
        for user, used in pairs:
            a, b = assembly_of(project, user, defs), assembly_of(project, used, defs)
            if a["name"] == b["name"]:
                continue
            if b.get("predefined"):
                ok = bool(a.get("predefined"))  # an .asmdef can't reference Assembly-CSharp
            elif a.get("predefined"):
                ok = b["auto"] is not False
            else:
                ok = b["name"] in a["refs"]
            if not ok:
                blind.append(f"{user} ({a['name']}) can't see {used} ({b['name']})")
        return not blind, "; ".join(blind[:4])
    if kind == "no_findings":
        sev = set(check.get("severity", ["error"]))
        codes = check.get("codes")
        hits = []
        for f in run_checker(check["tool"], project, check.get("args", {})):
            path = f.get("file") or f.get("path") or ""
            if f["severity"] not in sev and not codes:
                continue
            if codes and not any(fnmatch.fnmatchcase(f["code"], c) for c in codes):
                continue
            if check.get("file") and not fnmatch.fnmatchcase(path, check["file"]):
                continue
            hits.append(f"{f['code']} {path}:{f.get('line') or ''}".rstrip(":"))
        return not hits, "; ".join(hits[:5])
    if kind == "exists":
        missing = [f for f in check["files"] if not (project / f).exists()]
        return not missing, f"missing: {', '.join(missing)}" if missing else ""
    if kind == "missing":
        present = [f for f in check["files"] if (project / f).exists()]
        return not present, f"still present: {', '.join(present)}" if present else ""
    if kind == "unchanged":
        changed = [f for f in check["files"] if (project / f).read_bytes() != (original / f).read_bytes()]
        return not changed, f"changed: {', '.join(changed)}" if changed else ""
    if kind == "unchanged_except":
        # every starting file outside the allowed globs must still exist, byte for byte
        allowed = check.get("files", [])
        changed = []
        for r in project_files(original):
            if any(fnmatch.fnmatchcase(r, g) for g in allowed):
                continue
            now = project / r
            if not now.is_file():
                changed.append(f"{r} (deleted)")
            elif now.read_bytes() != (original / r).read_bytes():
                changed.append(r)
        return not changed, f"changed: {', '.join(changed[:5])}{' ...' if len(changed) > 5 else ''}" if changed else ""
    if kind == "contains":
        text = read(project / check["file"])
        absent = [p for p in check["patterns"] if not re.search(p, text, re.M)]
        return not absent, f"{check['file']} lacks: {', '.join(absent)}" if absent else ""
    if kind == "glob_contains":
        files = files_matching(project, check["glob"])
        ok = any(all(re.search(p, read(f), re.M) for p in check["patterns"]) for f in files)
        return ok, "" if ok else f"no file matching {check['glob']} contains all of: {', '.join(check['patterns'])}"
    if kind == "not_contains":
        files = files_matching(project, check["glob"]) if "glob" in check else [project / check["file"]]
        bad = [f"{f.relative_to(project).as_posix()}: {p}" for f in files for p in check["patterns"]
               if re.search(p, read(f), re.M)]
        return not bad, "; ".join(bad[:5])
    if kind == "meta_guid":
        m = re.search(r"^guid:\s*(\w+)", read(project / (check["file"] + ".meta")), re.M)
        got = m.group(1) if m else None
        return got == check["guid"], "" if got == check["guid"] else f"{check['file']}.meta guid is {got}"
    if kind == "csv_column_unchanged":
        before = csv_column(read(original / check["file"]), check["column"])
        after = csv_column(read(project / check["file"]), check["column"])
        skip = set(check.get("except", []))
        diff = [k for k, v in before.items() if k.strip() and k not in skip and after.get(k) != v]
        return not diff, f"{check['column']} changed for: {', '.join(diff[:5])}" if diff else ""
    if kind == "csv_cell":
        got = csv_column(read(project / check["file"]), check["column"]).get(check["key"])
        ok = got == check["value"]
        return ok, "" if ok else f"{check['key']}/{check['column']} is {got!r}"
    if kind == "steam_ships":
        shipped = steam_shipped(project, check["scripts"])
        missing = [f for f in check["files"] if (project / f).resolve() not in shipped]
        return not missing, f"no depot uploads: {', '.join(missing[:5])}" if missing else ""
    if kind == "any_of":  # more than one correct fix, e.g. new API or a project setting
        details = []
        for sub in check["checks"]:
            ok, detail = evaluate(sub, project, original)
            if ok:
                return True, ""
            details.append(detail)
        return False, " / ".join(d for d in details if d)
    raise ValueError(f"unknown check type {kind!r}")


def score(task: dict, project: Path) -> dict:
    original = task["dir"] / "project"
    results = []
    for c in task["checks"]:
        try:
            ok, detail = evaluate(c, project, original)
        except Exception as e:  # a broken project must not crash the whole eval
            ok, detail = False, f"{type(e).__name__}: {e}"
        results.append({"name": c.get("name", c["type"]), "passed": ok, "detail": detail,
                        **({"report_only": True} if c.get("report_only") else {})})
    # report_only checks are recorded and summarized, but don't decide solved or the score
    gating = [r for r in results if not r.get("report_only")]
    passed = sum(r["passed"] for r in gating)
    return {"solved": passed == len(gating), "score": round(passed / len(gating), 3), "checks": results}


# ---------------------------------------------------------------- check (no agent)

def check_tasks(tasks: list[dict]) -> list[str]:
    problems = []
    for t in tasks:
        for key in ("id", "title", "prompt", "plugins", "checks"):
            if key not in t:
                problems.append(f"{t['dir'].name}: task.json has no {key!r}")
        for p in t.get("plugins", []):
            if not (ROOT / "plugins" / p / ".claude-plugin" / "plugin.json").is_file():
                problems.append(f"{t['id']}: unknown plugin {p!r}")
        with tempfile.TemporaryDirectory() as tmp:
            start = score(t, copy_project(t, Path(tmp) / "start"))
            solved = score(t, copy_project(t, Path(tmp) / "solved", solution=True))
        if start["solved"]:
            problems.append(f"{t['id']}: the starting project already passes every check")
        failed = [f"{c['name']} ({c['detail']})" for c in solved["checks"] if not c["passed"]]
        if failed:
            problems.append(f"{t['id']}: the solution fails {'; '.join(failed)}")
    return problems


# ---------------------------------------------------------------- minimal skills (#25)

MINIMAL_BODY = """
# {title}

Before you say you're done, run this skill's script on the project and fix what it reports:

{commands}

`${{CLAUDE_SKILL_DIR}}` is this skill's folder. If the variable was not filled in, use the base
directory shown when the skill loaded. Run the script with `--help` to see its arguments.
"""
MINIMAL_BODY_NO_SCRIPT = """
# {title}

This skill has no script. Do the task as you normally would.
"""


def make_minimal_plugin(src: Path, dest: Path) -> Path:
    """A copy of plugin `src` whose skills keep their frontmatter (name, description) and scripts,
    but whose body only says to run the script before finishing: no checklist, no rules.
    It tells whether the skills help through what they teach or only through the checker run."""
    shutil.copytree(src / ".claude-plugin", dest / ".claude-plugin")
    for skill in sorted((src / "skills").iterdir()):
        text = (skill / "SKILL.md").read_text(encoding="utf-8")
        m = re.match(r"---\n.*?\n---\n", text, re.S)
        if not m:
            raise ValueError(f"{skill / 'SKILL.md'}: no frontmatter")
        out = dest / "skills" / skill.name
        out.mkdir(parents=True)
        scripts = sorted((skill / "scripts").glob("*.py")) if (skill / "scripts").is_dir() else []
        if scripts:
            shutil.copytree(skill / "scripts", out / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
            commands = "\n".join(f'    python "${{CLAUDE_SKILL_DIR}}/scripts/{s.name}"' for s in scripts)
            body = MINIMAL_BODY.format(title=skill.name, commands=commands)
        else:
            body = MINIMAL_BODY_NO_SCRIPT.format(title=skill.name)
        (out / "SKILL.md").write_text(m.group(0) + body, encoding="utf-8", newline="\n")
    return dest


# ---------------------------------------------------------------- run (agent)

def claude_command(prompt: str, plugin_dirs: list[Path], model: str | None, budget: float | None,
                   effort: str | None) -> list[str]:
    exe = shutil.which("claude") or "claude"
    # Skill must be in --tools, or the agent sees the skills but can't load them.
    # Bash is allowed outright: agents chain commands (cd ... && mv ...), which per-command
    # allow rules refuse, and allowing python already meant arbitrary code in the folder.
    cmd = [exe, "-p", prompt, "--output-format", "stream-json", "--verbose", "--no-session-persistence",
           "--restricted", "--strict-mcp-config",
           "--tools", "Read,Edit,Write,Glob,Grep,Bash,Skill",
           "--permission-mode", "acceptEdits"]
    if model:
        cmd += ["--model", model]
    if effort:
        cmd += ["--effort", effort]
    if budget:
        cmd += ["--max-budget-usd", f"{budget:.2f}"]
    for d in plugin_dirs:
        cmd += ["--plugin-dir", str(d)]
    cmd += ["--allowedTools", "Bash"]
    return cmd


def parse_agent_output(text: str) -> dict:
    """Cost, turns and what the agent did, from Claude Code stream-json (or a single JSON object)."""
    meta: dict = {"skills_used": [], "checker_runs": 0, "bash_commands": 0, "permission_denials": 0}
    events = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                events.append(json.loads(line))
            except ValueError:
                pass
    if not events and text.strip().startswith("{"):
        try:
            events.append(json.loads(text))
        except ValueError:
            pass
    for ev in events:
        if ev.get("type") == "assistant":
            msg = ev.get("message") or {}
            for block in msg.get("content") or []:
                if msg.get("model") == "<synthetic>" and block.get("type") == "text" and not meta.get("void"):
                    # Claude Code answers with a synthetic message when it never reached the model, or
                    # when a plan's usage limit cuts the run off partway: either way it didn't finish
                    if re.search(r"(?i)not logged in|/login|invalid api key|credit balance|hit your .*limit|usage limit",
                                 block.get("text", "")):
                        meta["void"] = block["text"].strip()[:200]
                if block.get("type") != "tool_use":
                    continue
                name, args = block.get("name"), block.get("input") or {}
                if name == "Skill":
                    skill = args.get("skill") or args.get("name")
                    if skill and skill not in meta["skills_used"]:
                        meta["skills_used"].append(skill)
                elif name == "Bash":
                    meta["bash_commands"] += 1
                    if re.search(r"scripts[/\\][\w-]+\.py", str(args.get("command", ""))):
                        meta["checker_runs"] += 1
        if ev.get("type") == "result" or ("type" not in ev and "total_cost_usd" in ev):
            # A background task that finishes after the answer starts another turn and another
            # result event. Cost is cumulative; turns, denials and active time add up.
            for k in ("total_cost_usd", "is_error", "subtype"):
                if k in ev:
                    meta[k] = ev[k]
            if "num_turns" in ev:
                meta["num_turns"] = meta.get("num_turns", 0) + ev["num_turns"]
            if "duration_ms" in ev:
                meta["agent_seconds"] = round(meta.get("agent_seconds", 0) + ev["duration_ms"] / 1000, 1)
            meta["permission_denials"] += len(ev.get("permission_denials") or [])
            if ev.get("terminal_reason") == "api_error" and not meta.get("num_turns") and not meta.get("void"):
                meta["void"] = "API error before the first turn"
    return meta


def custom_command(template: list[str], prompt: str, plugin_dirs: list[Path]) -> list[str]:
    cmd = []
    for part in template:
        if part == "{plugin_dirs}":
            cmd += [str(d) for d in plugin_dirs]
        else:
            cmd.append(part.replace("{prompt}", prompt))
    return cmd


def run_one(task: dict, condition: str, n: int, out: Path, a) -> dict:
    work = out / task["id"] / f"{condition}-{n}"
    work.mkdir(parents=True, exist_ok=True)
    # The agent works in the system temp folder, outside this repo, so it can't find the
    # toolkit's own skills in a parent folder. The finished project is copied back afterwards.
    scratch = Path(tempfile.mkdtemp(prefix=f"gdt-eval-{task['id']}-{condition}-"))
    project = copy_project(task, scratch / "project")
    if condition == "with":
        plugin_dirs = [ROOT / "plugins" / p for p in task["plugins"]]
    elif condition == "minimal":  # generated per run, outside the project, never hand-maintained
        plugin_dirs = [make_minimal_plugin(ROOT / "plugins" / p, scratch / "minimal-plugins" / p) for p in task["plugins"]]
    else:
        plugin_dirs = []
    if a.skills_into and plugin_dirs:
        for pd in plugin_dirs:
            for skill in sorted((pd / "skills").iterdir()):
                shutil.copytree(skill, project / a.skills_into / skill.name)
        plugin_dirs = []
    prompt = task["prompt"]
    cmd = (custom_command(json.loads(a.agent_cmd), prompt, plugin_dirs) if a.agent_cmd
           else claude_command(prompt, plugin_dirs, a.model, a.budget, a.effort))
    started = time.time()
    try:
        proc = subprocess.run(cmd, cwd=project, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=a.timeout, stdin=subprocess.DEVNULL)
        stdout, stderr, exit_code = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as e:
        stdout, stderr, exit_code = e.stdout or "", f"timed out after {a.timeout}s", None
    elapsed = round(time.time() - started, 1)
    (work / "agent_stdout.txt").write_text(stdout if isinstance(stdout, str) else stdout.decode("utf-8", "replace"),
                                           encoding="utf-8")
    (work / "agent_stderr.txt").write_text(stderr if isinstance(stderr, str) else stderr.decode("utf-8", "replace"),
                                           encoding="utf-8")
    meta = parse_agent_output(stdout if isinstance(stdout, str) else stdout.decode("utf-8", "replace"))
    result = {"task": task["id"], "condition": condition, "run": n, "exit_code": exit_code,
              "seconds": elapsed, **meta, **score(task, project)}
    (work / "result.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    shutil.copytree(project, work / "project", ignore=shutil.ignore_patterns(".claude"), dirs_exist_ok=True)
    shutil.rmtree(scratch, ignore_errors=True)
    notes = [f"{elapsed:.0f}s"]
    if meta.get("total_cost_usd"):
        notes.append(f"${meta['total_cost_usd']:.2f}")
    if meta["skills_used"]:
        notes.append("skills: " + ", ".join(meta["skills_used"]))
    if meta["permission_denials"]:
        notes.append(f"{meta['permission_denials']} command(s) refused")
    if meta.get("void"):
        notes.append(f"VOID: {meta['void']}")
    print(f"  {task['id']:<28} {condition:<7} #{n}: {'SOLVED' if result['solved'] else 'failed'} "
          f"({result['score']:.0%}, {', '.join(notes)})", flush=True)
    return result


def summarize(results: list[dict], tasks: list[dict], conditions: list[str]) -> tuple[dict, str]:
    rows, totals = [], {c: {"solved": 0, "runs": 0, "score": 0.0, "cost": 0.0, "skill_runs": 0,
                            "checker_runs": 0, "refused_runs": 0, "void_runs": 0} for c in conditions}
    for t in tasks:
        row = {"task": t["id"], "title": t["title"]}
        for c in conditions:
            rs = [r for r in results if r["task"] == t["id"] and r["condition"] == c]
            if not rs:
                continue
            row[c] = {"solved": sum(r["solved"] for r in rs), "runs": len(rs),
                      "score": round(sum(r["score"] for r in rs) / len(rs), 3)}
            tot = totals[c]
            tot["solved"] += row[c]["solved"]
            tot["runs"] += len(rs)
            tot["score"] += sum(r["score"] for r in rs)
            tot["cost"] += sum(r.get("total_cost_usd") or 0 for r in rs)
            tot["skill_runs"] += sum(bool(r.get("skills_used")) for r in rs)
            tot["checker_runs"] += sum(bool(r.get("checker_runs")) for r in rs)
            tot["refused_runs"] += sum(bool(r.get("permission_denials")) for r in rs)
            tot["void_runs"] += sum(bool(r.get("void")) for r in rs)
        rows.append(row)
    for c in conditions:
        if totals[c]["runs"]:
            totals[c]["score"] = round(totals[c]["score"] / totals[c]["runs"], 3)
        totals[c]["cost"] = round(totals[c]["cost"], 2)
    head = "| Task | " + " | ".join(f"{c} skills" for c in conditions) + " |"
    lines = [head, "| --- |" + " --- |" * len(conditions)]
    for row in rows:
        cells = [f"{row[c]['solved']}/{row[c]['runs']} solved ({row[c]['score']:.0%})" if c in row else "-"
                 for c in conditions]
        lines.append(f"| `{row['task']}` | " + " | ".join(cells) + " |")
    lines.append("| **Total** | " + " | ".join(
        f"**{totals[c]['solved']}/{totals[c]['runs']}** ({totals[c]['score']:.0%})" for c in conditions) + " |")
    lines.append("")
    reported: dict[tuple[str, str], dict[str, list[int]]] = {}  # (task, check) -> condition -> [passed, runs]
    for r in results:
        for chk in r.get("checks", []):
            if chk.get("report_only"):
                count = reported.setdefault((r["task"], chk["name"]), {}).setdefault(r["condition"], [0, 0])
                count[0] += chk["passed"]
                count[1] += 1
    for (task, name), by_cond in reported.items():
        lines.append(f"- report only, not counted in solved: `{task}`, \"{name}\" passed in " + ", ".join(
            f"{by_cond[c][0]}/{by_cond[c][1]} {c}" for c in conditions if c in by_cond))
    if reported:
        lines.append("")
    for c in conditions:
        t = totals[c]
        lines.append(f"- {c} skills: a skill was loaded in {t['skill_runs']}/{t['runs']} runs, a checker script ran in "
                     f"{t['checker_runs']}/{t['runs']}, cost ${t['cost']:.2f}")
        if t["refused_runs"]:
            lines.append(f"  - WARNING: commands were refused in {t['refused_runs']} run(s); those runs couldn't do "
                         "everything they tried. Check agent_stdout.txt.")
        if t["void_runs"]:
            lines.append(f"  - VOID: {t['void_runs']} run(s) never reached the model or were cut off (not logged in, an API error "
                         "or a usage limit) and count as failed. Fix that and run again.")
    return {"tasks": rows, "totals": totals}, "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list the tasks")
    pc = sub.add_parser("check", help="verify every task's scoring without an agent")
    pc.add_argument("--tasks", nargs="*")
    pr = sub.add_parser("run", help="run an agent on the tasks (costs API usage)")
    pr.add_argument("--tasks", nargs="*", help="task ids (default: all)")
    pr.add_argument("--conditions", nargs="+", default=["without", "with"], choices=["without", "minimal", "with"],
                    help="without: no plugins; minimal: stub skills with the same names and descriptions "
                         "whose body only says to run the checker; with: the real plugins")
    pr.add_argument("--runs", type=int, default=1, help="runs per task and condition")
    pr.add_argument("--model", help="model for Claude Code, e.g. sonnet or opus")
    pr.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"])
    pr.add_argument("--budget", type=float, default=2.0, help="max USD per agent run (Claude Code --max-budget-usd)")
    pr.add_argument("--timeout", type=int, default=900, help="seconds per agent run")
    pr.add_argument("--jobs", type=int, default=1, help="agent runs in parallel")
    pr.add_argument("--agent-cmd", help='JSON list for another agent, e.g. \'["mycli","exec","{prompt}"]\'; '
                                        '"{plugin_dirs}" expands to the plugin folders in the "with" and "minimal" conditions')
    pr.add_argument("--skills-into", help="copy the skill folders into this project-relative folder instead of "
                                          "passing plugin dirs, e.g. .claude/skills or .agents/skills")
    pr.add_argument("--out", help="results folder (default: evals/results/<timestamp>)")
    pm = sub.add_parser("minimal-skills", help="write the stub plugin the minimal condition uses, to read it")
    pm.add_argument("plugin", help="plugin name, e.g. core")
    pm.add_argument("dest", help="folder to write it to (must not exist)")
    ps = sub.add_parser("rescore", help="score a results folder again with the current checks (no agent)")
    ps.add_argument("results", help="a folder written by run, e.g. evals/results/<timestamp>")
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")

    if a.cmd == "minimal-skills":
        print(make_minimal_plugin(ROOT / "plugins" / a.plugin, Path(a.dest)))
        return 0
    if a.cmd == "rescore":
        print(rescore(Path(a.results)))
        return 0
    tasks = load_tasks(getattr(a, "tasks", None) or None)
    if a.cmd == "list":
        for t in tasks:
            print(f"{t['id']:<28} [{', '.join(t['plugins'])}] {t['title']}")
        return 0
    if a.cmd == "check":
        problems = check_tasks(tasks)
        for p in problems:
            print(f"  - {p}")
        print(f"{'FAILED' if problems else 'OK'}: {len(tasks)} tasks checked")
        return 1 if problems else 0

    if not a.agent_cmd and not shutil.which("claude"):
        print("error: the claude CLI is not on PATH (or pass --agent-cmd)", file=sys.stderr)
        return 2
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out = Path(a.out) if a.out else RESULTS_DIR / stamp
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(t, c, n) for t in tasks for c in a.conditions for n in range(1, a.runs + 1)]
    print(f"{len(jobs)} agent runs -> {out}")
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
        results = list(pool.map(lambda j: run_one(j[0], j[1], j[2], out, a), jobs))
    agent = "custom agent" if a.agent_cmd else f"Claude Code {a.model or '(default model)'}"
    meta = {"date": stamp, "agent": agent, "runs": a.runs, "conditions": a.conditions}
    print()
    print(write_summary(out, results, tasks, meta))
    void = sum(bool(r.get("void")) for r in results)
    if void:
        print(f"\nerror: {void} of {len(results)} runs never reached the model or were cut off. Sign the claude "
              "CLI in (run `claude`, then /login) or set ANTHROPIC_API_KEY, or wait for a usage limit to reset, "
              "then run those again.", file=sys.stderr)
        return 1
    return 0


def write_summary(out: Path, results: list[dict], tasks: list[dict], meta: dict) -> str:
    summary, table = summarize(results, tasks, meta["conditions"])
    (out / "summary.json").write_text(json.dumps({**meta, **summary, "results": results}, indent=1), encoding="utf-8")
    note = f", rescored {meta['rescored']}" if meta.get("rescored") else ""
    (out / "summary.md").write_text(f"{meta['agent']}, {meta['runs']} run(s) per task, {meta['date']}{note}\n\n{table}\n",
                                    encoding="utf-8")
    return table


def rescore(out: Path) -> str:
    """Score saved runs again with the current checks, e.g. after fixing a check that was too strict."""
    saved = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    tasks = {t["id"]: t for t in load_tasks(sorted({r["task"] for r in saved["results"]}))}
    results = []
    for r in saved["results"]:
        work = out / r["task"] / f"{r['condition']}-{r['run']}"
        stdout = work / "agent_stdout.txt"
        meta = parse_agent_output(stdout.read_text(encoding="utf-8")) if stdout.is_file() else {}
        r = {**r, **meta, **score(tasks[r["task"]], work / "project")}
        (work / "result.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
        results.append(r)
    meta = {k: v for k, v in saved.items() if k not in ("tasks", "totals", "results")}
    meta["rescored"] = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return write_summary(out, results, list(tasks.values()), meta)


if __name__ == "__main__":
    sys.exit(main())
