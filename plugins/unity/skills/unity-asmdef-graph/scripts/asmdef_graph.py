#!/usr/bin/env python3
"""Check a Unity project's assembly definitions and draw its dependency graph. Standard library only.

Checks:
  * .asmdef / .asmref files that are not valid JSON or have no name / reference
  * duplicate assembly names, and folders with more than one .asmdef / .asmref
  * references that resolve to nothing (by name or GUID:), mixed name/GUID reference lists,
    and references to predefined assemblies (Assembly-CSharp), which Unity does not allow
  * cyclic references between assemblies
  * player assemblies that reference Editor-only or test assemblies, or assemblies built for
    fewer platforms (the editor compiles, the player build fails)
  * includePlatforms and excludePlatforms both set; precompiledReferences without overrideReferences
  * Editor/ folders inside a runtime assembly's folder: Unity compiles them into that assembly
  * UnityEditor API used outside #if UNITY_EDITOR in scripts that end up in player builds

Usage:
  python asmdef_graph.py [PROJECT_DIR] [--format text|json|github | --json] [--graph mermaid|dot] [--max N]
Exit code: 0 = no errors, 1 = errors, 2 = not a Unity project.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

GUID_RE = re.compile(r"^guid:\s*([0-9a-fA-F]{32})\s*$", re.M)
# Test Framework assemblies by name and by the GUIDs Unity writes when "Use GUIDs" is on.
TEST_RUNNER = {
    "UnityEngine.TestRunner": "0acc523941302664db1f4e527237feb3",
    "UnityEditor.TestRunner": "27619889b8ba8c24980f49ee34dbb44a",
}
PREDEFINED = ("Assembly-CSharp", "Assembly-CSharp-Editor",
              "Assembly-CSharp-firstpass", "Assembly-CSharp-Editor-firstpass")
FIRSTPASS_DIRS = ("Plugins", "Standard Assets", "Pro Standard Assets")
EDITOR_SYMBOL = re.compile(r"UNITY_EDITOR(?:_WIN|_OSX|_LINUX|_64)?")
DIRECTIVE = re.compile(r"^\s*#\s*(if|elif|else|endif)\b(.*)$")
EDITOR_API = re.compile(r"(?<![\w.])UnityEditor\b")


@dataclass
class Finding:
    severity: str
    code: str
    path: str
    message: str
    line: int | None = None


@dataclass
class Assembly:
    name: str
    path: str                      # .asmdef path relative to the project ("" for predefined)
    source: str                    # project | package | predefined
    guid: str | None = None
    references: list[str] = field(default_factory=list)
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    defines: list[str] = field(default_factory=list)
    precompiled: list[str] = field(default_factory=list)
    override_refs: bool = False
    kind: str = "runtime"          # runtime | editor | test
    scripts: int = 0
    resolved: list[str] = field(default_factory=list)


def unity_hidden(name: str) -> bool:
    """Unity's import rules: these files/folders are ignored by the asset database."""
    low = name.lower()
    return name.startswith(".") or name.endswith("~") or low == "cvs" or low.endswith(".tmp")


def walk(base: Path):
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if not unity_hidden(d))
        for f in sorted(filenames):
            if not unity_hidden(f):
                yield Path(dirpath) / f


def read_json(path: Path) -> tuple[dict | None, str | None]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError) as e:
        return None, str(e)
    except json.JSONDecodeError as e:
        return None, f"invalid JSON: {e.msg} (line {e.lineno})"
    if not isinstance(data, dict):
        return None, "top level is not a JSON object"
    return data, None


def meta_guid(path: Path) -> str | None:
    meta = path.with_name(path.name + ".meta")
    try:
        m = GUID_RE.search(meta.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    return m.group(1).lower() if m else None


def str_list(v) -> list[str]:
    return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []


def classify(a: Assembly) -> str:
    refs = set(a.references)
    has_runner = all(n in refs or f"GUID:{g}" in refs for n, g in TEST_RUNNER.items())
    nunit = any(p.lower() == "nunit.framework.dll" for p in a.precompiled)
    if "UNITY_INCLUDE_TESTS" in a.defines or (nunit and has_runner):
        return "test"  # "Test assemblies are not compiled as part of the regular build pipeline"
    if (a.include and all(p == "Editor" for p in a.include)) or "UNITY_EDITOR" in a.defines:
        return "editor"
    return "runtime"


def player_platforms(a: Assembly):
    """(mode, platforms) the assembly is compiled for in player builds, or None if never."""
    if a.kind != "runtime":
        return None
    if a.include:
        return ("only", frozenset(p for p in a.include if p != "Editor"))
    return ("except", frozenset(a.exclude))


def missing_platforms(pa, pb):
    """Platforms where A is built but B is not. 'all' = B is never in a player build."""
    if pb is None:
        return "all"
    (ma, sa), (mb, sb) = pa, pb
    if ma == "only" and mb == "only":
        return sorted(sa - sb)
    if ma == "only" and mb == "except":
        return sorted(sa & sb)
    if ma == "except" and mb == "only":
        return ("only", sorted(sb))
    return sorted(sb - sa)


def split_top(expr: str, sep: str) -> list[str]:
    parts, depth, cur, i = [], 0, "", 0
    while i < len(expr):
        c = expr[i]
        depth += c == "("
        depth -= c == ")"
        if depth == 0 and expr.startswith(sep, i):
            parts.append(cur)
            cur, i = "", i + len(sep)
            continue
        cur += c
        i += 1
    return parts + [cur]


def strip_parens(e: str) -> str:
    """Remove parentheses that wrap the whole expression: '((A && B))' -> 'A && B'."""
    e = e.strip()
    while e.startswith("(") and e.endswith(")"):
        depth = 0
        for i, c in enumerate(e):
            depth += (c == "(") - (c == ")")
            if depth == 0 and i < len(e) - 1:
                return e  # '(A) && (B)': the first paren closes early
        e = e[1:-1].strip()
    return e


def implies_editor(expr: str) -> bool:
    """True if the #if expression can only be true inside the editor."""
    expr = strip_parens(expr.split("//")[0])
    ors = split_top(expr, "||")
    if len(ors) > 1:
        return all(implies_editor(d) for d in ors)
    ands = split_top(expr, "&&")
    if len(ands) > 1:
        return any(implies_editor(c) for c in ands)
    return EDITOR_SYMBOL.fullmatch(expr) is not None


def is_not_editor(expr: str) -> bool:
    return re.fullmatch(r"!\s*UNITY_EDITOR", strip_parens(expr.split("//")[0])) is not None


class CodeScanner:
    """Strips comments and string literals from C# lines, tracking block comments."""

    def __init__(self):
        self.in_block = False

    def strip(self, line: str) -> str:
        out, i, n = [], 0, len(line)
        while i < n:
            if self.in_block:
                j = line.find("*/", i)
                if j < 0:
                    return "".join(out)
                self.in_block, i = False, j + 2
                continue
            c = line[i]
            if line.startswith("//", i):
                break
            if line.startswith("/*", i):
                self.in_block, i = True, i + 2
                continue
            if c in "\"'":
                verbatim = c == '"' and i > 0 and line[i - 1] == "@"
                j = i + 1
                while j < n:
                    if line[j] == "\\" and not verbatim:
                        j += 2
                        continue
                    if line[j] == c:
                        if verbatim and j + 1 < n and line[j + 1] == '"':
                            j += 2
                            continue
                        break
                    j += 1
                out.append(c + c)
                i = j + 1
                continue
            out.append(c)
            i += 1
        return "".join(out)


def unguarded_editor_api(text: str) -> list[int]:
    """Line numbers that use the UnityEditor namespace outside #if UNITY_EDITOR."""
    stack: list[dict] = []
    scanner = CodeScanner()
    hits = []
    for no, line in enumerate(text.splitlines(), 1):
        if not scanner.in_block:
            m = DIRECTIVE.match(line)
            if m:
                kw, expr = m.group(1), m.group(2)
                parent = stack[-1]["guarded"] if stack else False
                if kw == "if":
                    stack.append({"parent": parent, "prior": [expr], "guarded": parent or implies_editor(expr)})
                elif stack and kw == "elif":
                    fr = stack[-1]
                    fr["guarded"] = fr["parent"] or implies_editor(expr)
                    fr["prior"].append(expr)
                elif stack and kw == "else":
                    fr = stack[-1]
                    fr["guarded"] = fr["parent"] or any(is_not_editor(e) for e in fr["prior"])
                elif stack and kw == "endif":
                    stack.pop()
                continue
        code = scanner.strip(line)
        if EDITOR_API.search(code) and not (stack and stack[-1]["guarded"]):
            hits.append(no)
    return hits


def predefined_for(rel_parts: tuple[str, ...]) -> str:
    """Predefined assembly for a script outside any asmdef (parts relative to Assets/)."""
    in_editor = "Editor" in rel_parts[:-1]
    firstpass = len(rel_parts) > 1 and rel_parts[0] in FIRSTPASS_DIRS
    return "Assembly-CSharp" + ("-Editor" if in_editor else "") + ("-firstpass" if firstpass else "")


def tarjan(nodes: list[str], edges: dict[str, list[str]]) -> list[list[str]]:
    index, low, on, stack, out, counter = {}, {}, set(), [], [], [0]

    def visit(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on.add(v)
        for w in edges.get(v, []):
            if w not in index:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop()
                on.discard(w)
                comp.append(w)
                if w == v:
                    break
            if len(comp) > 1 or v in edges.get(v, []):
                out.append(sorted(comp))

    sys.setrecursionlimit(max(1000, len(nodes) * 4))
    for v in nodes:
        if v not in index:
            visit(v)
    return out


def cycle_path(comp: list[str], edges: dict[str, list[str]]) -> list[str]:
    start, members = comp[0], set(comp)
    path, seen, cur = [start], {start}, start
    while True:
        nxt = next((w for w in edges.get(cur, []) if w in members and (w == start or w not in seen)), None)
        if nxt is None or nxt == start:
            return path + [start]
        path.append(nxt)
        seen.add(nxt)
        cur = nxt


def check(root: Path) -> dict:
    root = root.resolve()
    if not (root / "Assets").is_dir() or not (root / "ProjectSettings").is_dir():
        raise FileNotFoundError(f"{root} has no Assets/ and ProjectSettings/ - not a Unity project")
    findings: list[Finding] = []

    def rel(p: Path) -> str:
        return p.relative_to(root).as_posix()

    version = None
    pv = root / "ProjectSettings" / "ProjectVersion.txt"
    if pv.is_file():
        m = re.search(r"m_EditorVersion:\s*(\S+)", pv.read_text(encoding="utf-8", errors="replace"))
        version = m.group(1) if m else None

    user_roots = [root / "Assets"]
    pk = root / "Packages"
    if pk.is_dir():
        user_roots += [d for d in sorted(pk.iterdir()) if d.is_dir() and (d / "package.json").is_file()]
    cache = root / "Library" / "PackageCache"
    pkg_roots = sorted(d for d in cache.iterdir() if d.is_dir()) if cache.is_dir() else []

    assemblies: dict[str, Assembly] = {}
    by_guid: dict[str, Assembly] = {}
    folder_owner: dict[Path, str | None] = {}      # folder -> assembly name (None = unresolved asmref)
    asmrefs: list[tuple[Path, str]] = []
    per_folder: dict[Path, list[Path]] = {}
    scripts: list[Path] = []
    names_seen: dict[str, list[str]] = {}

    def load_asmdef(path: Path, source: str, label: str = "") -> None:
        data, err = read_json(path)
        if source == "project":
            per_folder.setdefault(path.parent, []).append(path)
        if data is None or not isinstance(data.get("name"), str) or not data["name"].strip():
            if source == "project":
                findings.append(Finding("error", "invalid-asmdef", rel(path),
                                        err or "No \"name\" field. Unity can't create the assembly; its scripts fall back to Assembly-CSharp."))
            return
        a = Assembly(name=data["name"].strip(), path=rel(path) if source == "project" else path.as_posix(),
                     source=source, guid=meta_guid(path),
                     references=str_list(data.get("references")), include=str_list(data.get("includePlatforms")),
                     exclude=str_list(data.get("excludePlatforms")), defines=str_list(data.get("defineConstraints")),
                     precompiled=str_list(data.get("precompiledReferences")),
                     override_refs=bool(data.get("overrideReferences", False)))
        a.kind = classify(a)
        names_seen.setdefault(a.name, []).append(a.path if source == "project" else f"package:{label}")
        if a.name not in assemblies or (source == "project" and assemblies[a.name].source != "project"):
            assemblies[a.name] = a
        if a.guid:
            by_guid.setdefault(a.guid, a)
        if source == "project":
            folder_owner.setdefault(path.parent, a.name)

    for base in user_roots:
        for path in walk(base):
            if path.suffix == ".asmdef":
                load_asmdef(path, "project")
            elif path.suffix == ".asmref":
                per_folder.setdefault(path.parent, []).append(path)
                data, err = read_json(path)
                ref = data.get("reference") if data else None
                if not isinstance(ref, str) or not ref.strip():
                    findings.append(Finding("error", "invalid-asmdef", rel(path), err or "No \"reference\" field."))
                    continue
                asmrefs.append((path, ref.strip()))
            elif path.suffix == ".cs":
                scripts.append(path)
    for base in pkg_roots:
        for path in walk(base):
            if path.suffix == ".asmdef":
                load_asmdef(path, "package", base.name)

    def resolve(ref: str) -> Assembly | None:
        if ref.startswith("GUID:"):
            return by_guid.get(ref[5:].strip().lower())
        return assemblies.get(ref)

    def known_external(ref: str) -> bool:
        return ref in TEST_RUNNER or ref[5:].lower() in TEST_RUNNER.values()

    unresolved_sev = "error" if pkg_roots else "warning"
    unresolved_hint = ("" if pkg_roots else
                       " Library/PackageCache was not found, so package assemblies can't be checked: if this comes"
                       " from a package, open the project in Unity once and re-run.")

    for name, paths in names_seen.items():
        project_paths = [p for p in paths if not p.startswith("package:")]
        if len(paths) > 1 and project_paths:
            findings.append(Finding("error", "duplicate-name", project_paths[0],
                                    f"Assembly name '{name}' is defined {len(paths)} times: {', '.join(paths)}. Assembly names must be unique across the project."))

    for folder, files in per_folder.items():
        if len(files) > 1:
            findings.append(Finding("error", "multiple-asmdef", rel(folder),
                                    f"Folder has {len(files)} assembly definition files ({', '.join(f.name for f in files)}). "
                                    "Unity allows one .asmdef or .asmref per folder; move one into a subfolder."))

    for path, ref in asmrefs:
        target = resolve(ref)
        folder_owner.setdefault(path.parent, target.name if target else None)
        if target is None and not known_external(ref):
            findings.append(Finding(unresolved_sev, "unresolved-reference", rel(path),
                                    f"Assembly Definition Reference points to '{ref}', which no .asmdef defines. "
                                    f"Its scripts can't be compiled.{unresolved_hint}"))

    for a in assemblies.values():
        if a.source != "project":
            continue
        forms = {r.startswith("GUID:") for r in a.references}
        if len(forms) > 1:
            findings.append(Finding("warning", "mixed-reference-form", a.path,
                                    "References mix assembly names and GUID: entries. Unity requires one form for the whole list; "
                                    "toggle Use GUIDs off and on in the Inspector to rewrite them."))
        if a.include and a.exclude:
            findings.append(Finding("error", "platform-conflict", a.path,
                                    "Both includePlatforms and excludePlatforms are set. One of them must be empty."))
        if a.precompiled and not a.override_refs:
            findings.append(Finding("warning", "precompiled-ignored", a.path,
                                    f"precompiledReferences ({', '.join(a.precompiled)}) are ignored because overrideReferences is false."))
        for ref in a.references:
            target = resolve(ref)
            if target is None:
                if ref in PREDEFINED:
                    findings.append(Finding("error", "references-predefined", a.path,
                                            f"References '{ref}'. Assemblies from an .asmdef can't reference predefined assemblies. "
                                            "Move the needed code into its own .asmdef and reference that."))
                elif not known_external(ref):
                    findings.append(Finding(unresolved_sev, "unresolved-reference", a.path,
                                            f"Reference '{ref}' doesn't match any assembly.{unresolved_hint}"))
                continue
            if target.name not in a.resolved:
                a.resolved.append(target.name)

    # Player assemblies that depend on something missing from (some) player builds.
    for a in assemblies.values():
        pa = player_platforms(a)
        if a.source != "project" or pa is None:
            continue
        for tname in a.resolved:
            t = assemblies[tname]
            miss = missing_platforms(pa, player_platforms(t))
            if miss == "all":
                what = "a test assembly" if t.kind == "test" else "Editor-only"
                findings.append(Finding("error", "editor-only-reference", a.path,
                                        f"Player assembly '{a.name}' references '{t.name}', which is {what} and not in player builds. "
                                        "It compiles in the editor and fails in the build. Move the shared code into a runtime assembly, "
                                        "or make this assembly Editor-only."))
            elif miss:
                if isinstance(miss, tuple):
                    why = f"which is only built for {', '.join(miss[1])}. Builds for every other platform fail"
                else:
                    why = f"which isn't built for {', '.join(miss)}. Builds for those platforms fail"
                findings.append(Finding("error", "platform-mismatch", a.path,
                                        f"'{a.name}' references '{t.name}', {why}. "
                                        "Match the Platforms settings of the two assemblies."))

    edges = {a.name: [r for r in a.resolved if assemblies[r].source == "project"]
             for a in assemblies.values() if a.source == "project"}
    cycles = []
    for comp in tarjan(sorted(edges), edges):
        chain = cycle_path(comp, edges)
        cycles.append(chain)
        findings.append(Finding("error", "cycle", assemblies[comp[0]].path,
                                f"Cyclic references: {' -> '.join(chain)}. Unity won't compile them. Move the shared types "
                                "into a lower-level assembly that both reference, or merge the assemblies."))

    # Assign scripts to assemblies.
    predefined: dict[str, Assembly] = {}
    editor_folders: dict[Path, dict] = {}
    for path in scripts:
        owner, owner_dir = None, None
        d = path.parent
        while True:
            if d in folder_owner:
                owner, owner_dir = folder_owner[d], d
                break
            if d in user_roots or d == root or d.parent == d:
                break
            d = d.parent
        if owner_dir is not None:
            a = assemblies.get(owner) if owner else None
            if a is None:
                continue  # invalid or unresolved asmdef/asmref: reported above
            a.scripts += 1
            is_player = a.kind == "runtime"
            between = path.parent.relative_to(owner_dir).parts
            if is_player and "Editor" in between:
                ed = owner_dir.joinpath(*between[: between.index("Editor") + 1])
                info = editor_folders.setdefault(ed, {"assembly": a.name, "scripts": 0, "api": 0})
                info["scripts"] += 1
                text = path.read_text(encoding="utf-8-sig", errors="replace")
                info["api"] += bool(unguarded_editor_api(text))
                continue
        elif path.is_relative_to(root / "Assets"):
            name = predefined_for(path.relative_to(root / "Assets").parts)
            a = predefined.setdefault(name, Assembly(name=name, path="", source="predefined",
                                                     kind="editor" if "-Editor" in name else "runtime"))
            a.scripts += 1
            is_player = a.kind == "runtime"
        else:
            continue  # script in an embedded package without an asmdef: Unity doesn't compile it
        if is_player:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            hits = unguarded_editor_api(text)
            if hits:
                findings.append(Finding("error", "editor-api-in-player-code", rel(path),
                                        f"Uses the UnityEditor namespace outside #if UNITY_EDITOR ({len(hits)} line(s)) but compiles into "
                                        f"player assembly '{a.name}'. The build fails with 'The type or namespace name could not be found'. "
                                        "Wrap the code in #if UNITY_EDITOR ... #endif or move it to an Editor assembly.",
                                        hits[0]))

    for ed, info in sorted(editor_folders.items()):
        findings.append(Finding("error" if info["api"] else "warning", "editor-folder-in-runtime-assembly", rel(ed),
                                f"{info['scripts']} script(s) in this Editor folder compile into runtime assembly '{info['assembly']}': "
                                "inside an .asmdef folder, Editor folders are not special"
                                + (f", and {info['api']} of them {'uses' if info['api'] == 1 else 'use'} UnityEditor, which breaks player builds"
                                   if info["api"] else "")
                                + ". Add an Editor-only .asmdef here (Platforms: Editor) that references the runtime assembly."))

    order = {"error": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda f: (order[f.severity], f.code, f.path, f.line or 0))
    summary = {s: sum(1 for f in findings if f.severity == s) for s in ("error", "warning", "info")}
    listed = [a for a in assemblies.values() if a.source == "project"] + sorted(predefined.values(), key=lambda a: a.name)
    external = sorted({r for a in listed for r in a.resolved if assemblies[r].source != "project"})
    return {
        "project": str(root), "unity_version": version, "package_cache": bool(pkg_roots),
        "assemblies": [{"name": a.name, "path": a.path, "kind": a.kind, "source": a.source, "scripts": a.scripts,
                        "references": a.resolved} for a in sorted(listed, key=lambda a: (a.source == "predefined", a.name))],
        "external": external, "cycles": cycles,
        "summary": summary, "findings": [asdict(f) for f in findings],
    }


def node_id(name: str) -> str:
    return "n_" + re.sub(r"\W", "_", name)


def render_graph(rep: dict, fmt: str) -> str:
    asm = [a for a in rep["assemblies"] if a["source"] == "project"]
    cyc = {n for chain in rep["cycles"] for n in chain}
    if fmt == "dot":
        lines = ["digraph assemblies {", "  rankdir=LR;", "  node [shape=box, style=rounded];"]
        for a in asm:
            style = {"editor": ", style=\"rounded,dashed\"", "test": ", style=\"rounded,dotted\""}.get(a["kind"], "")
            color = ", color=red" if a["name"] in cyc else ""
            lines.append(f"  {node_id(a['name'])} [label=\"{a['name']}\\n{a['kind']}, {a['scripts']} scripts\"{style}{color}];")
        for e in rep["external"]:
            lines.append(f"  {node_id(e)} [label=\"{e}\", shape=note, color=gray];")
        for a in asm:
            for r in a["references"]:
                lines.append(f"  {node_id(a['name'])} -> {node_id(r)};")
        return "\n".join(lines + ["}"])
    lines = ["graph LR"]
    for a in asm:
        lines.append(f"  {node_id(a['name'])}[\"{a['name']}<br/>{a['kind']}, {a['scripts']} scripts\"]:::{a['kind']}")
    for e in rep["external"]:
        lines.append(f"  {node_id(e)}([\"{e}\"]):::package")
    for a in asm:
        for r in a["references"]:
            lines.append(f"  {node_id(a['name'])} --> {node_id(r)}")
    lines += ["  classDef runtime stroke-width:2px", "  classDef editor stroke-dasharray:5 3",
              "  classDef test stroke-dasharray:2 2", "  classDef package fill:#eee,color:#555"]
    if cyc:
        lines.append("  classDef cycle stroke:#d00,stroke-width:3px")
        lines += [f"  class {node_id(n)} cycle" for n in sorted(cyc)]
    return "\n".join(lines)


def github_annotation(project: Path, finding: dict) -> str:
    """Format one GitHub Actions workflow command for this finding."""
    def escape(value: str) -> str:
        return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")

    def property_value(value: str) -> str:
        return escape(value).replace(":", "%3A").replace(",", "%2C")

    level = {"error": "error", "warning": "warning", "info": "notice"}[finding["severity"]]
    file = (project / finding["path"]).as_posix()  # "" (a predefined assembly) points at the project
    props = [f"file={property_value(file)}"]
    if finding.get("line"):
        props.append(f"line={finding['line']}")
    props.append(f"title={property_value(finding['code'])}")
    return f"::{level} {','.join(props)}::{escape(finding['message'])}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    formats = ap.add_mutually_exclusive_group()
    formats.add_argument("--format", choices=("text", "json", "github"), default="text",
                         help="output format (default: text)")
    formats.add_argument("--json", dest="format", action="store_const", const="json",
                         help="alias for --format json")
    ap.add_argument("--graph", choices=["mermaid", "dot"], help="print the assembly graph instead of the report")
    ap.add_argument("--max", type=int, default=200)
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # Windows consoles: don't crash on CJK keys or paths
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    try:
        rep = check(Path(a.project))
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.graph:
        print(render_graph(rep, a.graph))
    elif a.format == "json":
        print(json.dumps(rep, indent=1))
    elif a.format == "github":
        workspace = Path(os.environ.get("GITHUB_WORKSPACE") or Path.cwd()).resolve()
        project = Path(rep["project"])
        if project.is_relative_to(workspace):
            project = project.relative_to(workspace)
        for finding in rep["findings"]:
            print(github_annotation(project, finding))
    else:
        s = rep["summary"]
        kinds = {}
        for x in rep["assemblies"]:
            if x["source"] == "project":
                kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
        print(f"Unity {rep['unity_version'] or '?'}: {sum(kinds.values())} assembly definitions "
              f"({', '.join(f'{v} {k}' for k, v in sorted(kinds.items())) or 'none'})"
              + ("" if rep["package_cache"] else ", Library/PackageCache not found"))
        print(f"{s['error']} errors, {s['warning']} warnings")
        for f in rep["findings"][: a.max]:
            loc = f"{f['path']}:{f['line']}" if f["line"] else f["path"]
            print(f"  [{f['severity']}] {f['code']}: {loc} - {f['message']}")
        if len(rep["findings"]) > a.max:
            print(f"  ... {len(rep['findings']) - a.max} more (use --json)")
        print("Assemblies:")
        width = max((len(x["name"]) for x in rep["assemblies"]), default=10)
        for x in rep["assemblies"]:
            refs = ", ".join(x["references"]) or "-"
            print(f"  {x['name']:<{width}}  {x['kind']:<7}  {x['scripts']:>4} scripts  -> {refs}")
    return 1 if rep["summary"]["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
