#!/usr/bin/env python3
"""Audit a Unity project's Addressables setup from the files on disk. Standard library only.

Checks:
  * assets that aren't addressable but are used by addressable assets in two or more groups,
    so every group's bundles get their own copy
  * assets built into the player and into a bundle: addressable assets in Resources/,
    addressable scenes also in the build settings, and assets used by build scenes or
    Resources/ that are also in a bundle
  * group entries whose GUID has no asset, and groups the settings list but no file holds
  * string keys in code (Addressables.LoadAssetAsync("key"), InstantiateAsync, LoadSceneAsync,
    LoadAssetsAsync, ...) that match no address, label or GUID, or only one the catalog leaves out
  * groups whose build path and load path disagree (one local, one remote) in any profile
  * the same address on two entries
  * scripts that load through Addressables and never release (info: a hint, not proof)

Reads text-serialized assets only (Edit > Project Settings > Editor > Asset Serialization: Force Text).

Usage:
  python addressables_audit.py [PROJECT_DIR] [--format text|json|github | --json] [--max N]
Exit code: 0 = no errors, 1 = errors, 2 = not a Unity project.
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

GUID_LINE = re.compile(r"^guid:\s*([0-9a-fA-F]{32})\s*$", re.M)
GUID_REF = re.compile(r"[{,\s]guid:\s*([0-9a-f]{32})\b")
FOLDER_META = re.compile(r"^folderAsset:\s*yes\s*$", re.M)
# Unity's AddressableAssetUtility.IsPathValidForEntry leaves these out of folder entries.
NOT_ENTRY_EXT = {".cs", ".js", ".boo", ".exe", ".dll", ".meta", ".preset", ".asmdef", ".asmref", ".rsp"}
NOT_ASSET_EXT = NOT_ENTRY_EXT
MODEL_EXT = {".fbx", ".obj", ".blend", ".dae", ".3ds", ".max", ".ma", ".mb"}
SPECIAL_ENTRIES = {"Resources", "EditorSceneList"}  # Built In Data group placeholders
LOAD_CALL = re.compile(
    r"\bAddressables\s*\.\s*(LoadAssetAsync|LoadAssetsAsync|InstantiateAsync|LoadSceneAsync|"
    r"DownloadDependenciesAsync|GetDownloadSizeAsync|LoadResourceLocationsAsync|ClearDependencyCacheAsync)"
    r"\s*(?:<[^<>()]*(?:<[^<>()]*>[^<>()]*)*>)?\s*\(\s*@?\"((?:[^\"\\\n]|\\.)*)\"")
LOADS = re.compile(r"\bAddressables\s*\.\s*(LoadAssetAsync|LoadAssetsAsync|InstantiateAsync|LoadSceneAsync)\b"
                   r"|\.\s*(LoadAssetAsync|InstantiateAsync)\s*(?:<[^>]*>)?\s*\(")
RELEASES = re.compile(r"\b(Release|ReleaseInstance|ReleaseAsset|UnloadSceneAsync|ReleaseHandleOnCompletion)\s*\("
                      r"|autoReleaseHandle\s*:\s*true")


@dataclass
class Finding:
    severity: str
    code: str
    file: str
    message: str
    line: int | None = None


@dataclass
class Group:
    name: str
    path: str
    guid: str
    build_id: str | None = None
    load_id: str | None = None
    include_address: bool = True
    include_guid: bool = True
    include_labels: bool = True
    player_data: dict = field(default_factory=dict)
    entries: int = 0
    folder_entries: int = 0


# --- Unity YAML ---------------------------------------------------------------------------

def unquote(v: str) -> str:
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] == "'":
        return v[1:-1].replace("''", "'")
    if len(v) >= 2 and v[0] == v[-1] == '"':
        return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), v[1:-1])
    return v


def scalar(v: str):
    v = v.strip()
    if v == "[]":
        return []
    if v == "{}":
        return {}
    if v.startswith("{") and v.endswith("}"):
        return {k: unquote(x) for k, x in re.findall(r"(\w+):\s*([^,}]*)", v[1:-1])}
    return unquote(v)


def parse_block(lines: list[tuple[int, str]], i: int, indent: int):
    if i < len(lines) and lines[i][0] == indent and (lines[i][1] == "-" or lines[i][1].startswith("- ")):
        out = []
        while i < len(lines) and lines[i][0] == indent and (lines[i][1] == "-" or lines[i][1].startswith("- ")):
            rest = lines[i][1][2:].strip()
            if not rest:
                if i + 1 < len(lines) and lines[i + 1][0] > indent:
                    val, i = parse_block(lines, i + 1, lines[i + 1][0])
                else:
                    val, i = None, i + 1
            elif re.match(r"^[\w.-]+:(\s|$)", rest) and not rest.startswith("{"):
                lines[i] = (indent + 2, rest)  # "- key: v" starts a mapping indented under the dash
                val, i = parse_block(lines, i, indent + 2)
            else:
                val, i = scalar(rest), i + 1
            out.append(val)
        return out, i
    out: dict = {}
    while i < len(lines) and lines[i][0] == indent and not lines[i][1].startswith("- "):
        m = re.match(r"^([^:]+?):(?:\s+(.*))?$", lines[i][1])
        if not m:
            i += 1
            continue
        key, rest = m.group(1).strip(), (m.group(2) or "").strip()
        i += 1
        if rest:
            while i < len(lines) and lines[i][0] > indent:  # long scalars wrap onto indented lines
                rest += " " + lines[i][1]
                i += 1
            out[key] = scalar(rest)
        elif i < len(lines) and (lines[i][0] > indent or
                                 (lines[i][0] == indent and lines[i][1].startswith("- "))):
            out[key], i = parse_block(lines, i, lines[i][0])
        else:
            out[key] = ""
    return out, i


def parse_yaml(text: str) -> list[dict]:
    """Parse Unity's YAML subset (block mappings and sequences, flow maps on one line)."""
    docs, cur = [], []
    for raw in text.splitlines():
        if raw.startswith("%"):
            continue
        if raw.startswith("---"):
            if cur:
                docs.append(cur)
            cur = []
            continue
        if raw.strip():
            cur.append((len(raw) - len(raw.lstrip(" ")), raw.strip()))
    if cur:
        docs.append(cur)
    out = []
    for lines in docs:
        val, _ = parse_block(lines, 0, lines[0][0])
        if isinstance(val, dict):
            out.append(val)
    return out


def body(path: Path) -> dict:
    """The fields of the first document's top-level object (MonoBehaviour: ...)."""
    try:
        docs = parse_yaml(path.read_text(encoding="utf-8-sig", errors="replace"))
    except OSError:
        return {}
    for d in docs:
        for v in d.values():
            if isinstance(v, dict):
                return v
    return {}


def flag(d: dict, key: str, default: bool = True) -> bool:
    v = d.get(key)
    return default if v in (None, "") else str(v).strip() not in ("0", "false")


# --- project files ------------------------------------------------------------------------

def unity_hidden(name: str) -> bool:
    low = name.lower()
    return name.startswith(".") or name.endswith("~") or low == "cvs" or low.endswith(".tmp")


def walk(base: Path):
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if not unity_hidden(d))
        for f in sorted(filenames):
            if not unity_hidden(f):
                yield Path(dirpath) / f


def strip_comments(src: str) -> str:
    """Blank out C# comments, keeping strings, line numbers and columns."""
    out, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if src.startswith("//", i):
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", src[i:j]))
            i = j
        elif c in "\"'":
            verbatim = c == '"' and i > 0 and src[i - 1] == "@"
            j = i + 1
            while j < n and src[j] != "\n":
                if src[j] == "\\" and not verbatim:
                    j += 2
                    continue
                if src[j] == c:
                    if verbatim and j + 1 < n and src[j + 1] == '"':
                        j += 2
                        continue
                    break
                j += 1
            out.append(src[i:j + 1])
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def path_kind(value: str) -> str | None:
    """'local', 'remote' or None (can't tell) for an evaluated build or load path."""
    v = value.replace("\\", "/")
    if "://" in v or "RemoteLoadPath" in v:
        return "remote"
    if "Addressables.RuntimePath" in v or "Addressables.BuildPath" in v or "com.unity.addressables" in v:
        return "local"
    if v.startswith("ServerData") or "RemoteBuildPath" in v:
        return "remote"
    return None


def in_resources(rel: str) -> bool:
    parts = rel.split("/")[:-1]
    return "Resources" in parts and "Editor" not in parts


def audit(root: Path) -> dict:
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

    # GUID index over Assets, embedded packages and the package cache.
    bases = [root / "Assets"]
    for sub in (root / "Packages", root / "Library" / "PackageCache"):
        if sub.is_dir():
            bases += [d for d in sorted(sub.iterdir()) if d.is_dir()]
    by_guid: dict[str, Path] = {}
    folders: set[Path] = set()
    scripts: list[Path] = []
    for base in bases:
        for p in walk(base):
            if p.suffix == ".meta":
                try:
                    head = p.read_text(encoding="utf-8", errors="replace")[:400]
                except OSError:
                    continue
                m = GUID_LINE.search(head)
                if m:
                    target = p.with_name(p.name[:-5])
                    by_guid.setdefault(m.group(1).lower(), target)
                    if FOLDER_META.search(head):
                        folders.add(target)
            elif p.suffix == ".cs" and "PackageCache" not in p.parts:
                scripts.append(p)

    # Build settings: enabled scenes and the Addressables settings asset.
    ebs = body(root / "ProjectSettings" / "EditorBuildSettings.asset")
    build_scenes = []
    for s in ebs.get("m_Scenes") or []:
        if isinstance(s, dict) and flag(s, "enabled", False) and s.get("path"):
            build_scenes.append(s["path"])
    settings_path = None
    cfg = ebs.get("m_configObjects")
    if isinstance(cfg, dict) and isinstance(cfg.get("com.unity.addressableassets"), dict):
        g = cfg["com.unity.addressableassets"].get("guid", "").lower()
        if g in by_guid:
            settings_path = by_guid[g]
    default = root / "Assets" / "AddressableAssetsData" / "AddressableAssetSettings.asset"
    if settings_path is None and default.is_file():
        settings_path = default
    report = {"project": str(root), "unity_version": version, "settings": None, "groups": [],
              "keys": 0, "build_scenes": build_scenes}
    if settings_path is None or not settings_path.is_file():
        report.update(summary={"error": 0, "warning": 0, "info": 0}, findings=[])
        return report
    report["settings"] = rel(settings_path)
    settings = body(settings_path)

    # Profiles: variable id -> name, and each profile's id -> value (with inheritance).
    names = {e.get("m_Id"): e.get("m_Name") for e in (settings.get("m_ProfileSettings") or {}).get("m_ProfileEntryNames") or []
             if isinstance(e, dict)}
    profiles = {}
    for p in (settings.get("m_ProfileSettings") or {}).get("m_Profiles") or []:
        if isinstance(p, dict):
            vals = {v.get("m_Id"): v.get("m_Value", "") for v in p.get("m_Values") or [] if isinstance(v, dict)}
            profiles[p.get("m_Id")] = {"name": p.get("m_ProfileName") or p.get("m_Id"),
                                       "parent": p.get("m_InheritedParent") or "", "values": vals}

    def evaluate(pid: str, var_id: str) -> str:
        seen = set()
        while pid in profiles and pid not in seen:
            seen.add(pid)
            if var_id in profiles[pid]["values"]:
                return profiles[pid]["values"][var_id]
            pid = profiles[pid]["parent"]
        return var_id if var_id not in names else ""  # an id no profile defines is a custom literal path

    # Groups and their schemas.
    groups: list[Group] = []
    entries: dict[Path, tuple[Group, str, list[str], str]] = {}   # asset -> (group, address, labels, guid)
    explicit: list[tuple[Path, Group, str, list[str], str, int]] = []
    address_owners: dict[str, list[tuple[str, str]]] = {}
    for ref in settings.get("m_groupAssets") or []:
        gguid = (ref.get("guid") if isinstance(ref, dict) else "") or ""
        gpath = by_guid.get(gguid.lower())
        if gpath is None or not gpath.is_file():
            findings.append(Finding("error", "missing-group", rel(settings_path),
                                    f"The settings list a group asset with GUID {gguid}, but no file in the project has it. "
                                    "Unity logs an error on every load of the settings and the group's assets aren't built. "
                                    "Restore the group asset and its .meta from version control, or remove the entry "
                                    "with Window > Asset Management > Addressables > Groups."))
            continue
        gtext = gpath.read_text(encoding="utf-8-sig", errors="replace")
        g = body(gpath)
        group = Group(name=str(g.get("m_GroupName") or gpath.stem), path=rel(gpath), guid=gguid)
        for sref in (g.get("m_SchemaSet") or {}).get("m_Schemas") or []:
            spath = by_guid.get((sref.get("guid") if isinstance(sref, dict) else "").lower())
            if spath is None or not spath.is_file():
                continue
            s = body(spath)
            if "m_BuildPath" in s or "m_LoadPath" in s:
                group.build_id = (s.get("m_BuildPath") or {}).get("m_Id") or None
                group.load_id = (s.get("m_LoadPath") or {}).get("m_Id") or None
                group.include_address = flag(s, "m_IncludeAddressInCatalog")
                group.include_guid = flag(s, "m_IncludeGUIDInCatalog")
                group.include_labels = flag(s, "m_IncludeLabelsInCatalog")
            if "m_IncludeResourcesFolders" in s or "m_IncludeBuildSettingsScenes" in s:
                group.player_data = {"resources": flag(s, "m_IncludeResourcesFolders"),
                                     "scenes": flag(s, "m_IncludeBuildSettingsScenes")}
        groups.append(group)
        lines = gtext.splitlines()
        for e in g.get("m_SerializeEntries") or []:
            if not isinstance(e, dict):
                continue
            eguid = str(e.get("m_GUID") or "")
            if eguid in SPECIAL_ENTRIES:
                continue
            address = str(e.get("m_Address") or "")
            labels = [str(x) for x in e.get("m_SerializedLabels") or [] if x not in (None, "")]
            line = next((n for n, t in enumerate(lines, 1) if eguid and eguid in t), None)
            target = by_guid.get(eguid.lower())
            if target is None or not target.exists():
                cache_note = "" if (root / "Library" / "PackageCache").is_dir() or not address.startswith("Packages/") else \
                    " Library/PackageCache wasn't found, so package assets can't be checked."
                findings.append(Finding("warning" if cache_note else "error", "missing-asset", group.path,
                                        f"Entry '{address}' in group '{group.name}' points to GUID {eguid}, which no asset has "
                                        "(deleted, or its .meta was regenerated). The build fails or the address loads nothing. "
                                        "Restore the asset's .meta from version control, or remove the entry." + cache_note,
                                        line))
                continue
            explicit.append((target, group, address, labels, eguid, line or 0))
            address_owners.setdefault(address, []).append((group.path, f"{group.name}: {rel(target)}"))

    for target, group, address, labels, eguid, _ in explicit:
        group.entries += 1
        entries[target] = (group, address, labels, eguid)
    for target, group, address, labels, eguid, _ in explicit:
        if target not in folders:
            continue
        for p in walk(target):
            if p.suffix.lower() in NOT_ENTRY_EXT or "Editor" in p.relative_to(target).parts[:-1] or p in entries:
                continue
            sub = p.relative_to(target).as_posix()
            entries[p] = (group, f"{address}/{sub}", labels, "")
            group.folder_entries += 1

    for address, owners in sorted(address_owners.items()):
        if len(owners) > 1 and address:
            findings.append(Finding("warning", "duplicate-address", owners[0][0],
                                    f"Address '{address}' is on {len(owners)} entries ({'; '.join(o for _, o in owners)}). "
                                    "LoadAssetAsync(\"" + address + "\") returns whichever location comes first. "
                                    "Give each entry its own address, or use a label if loading all of them is intended."))

    # Build and load paths, in every profile.
    for group in groups:
        if not group.build_id or not group.load_id:
            continue
        bad = []
        for pid, prof in profiles.items():
            b, l = evaluate(pid, group.build_id), evaluate(pid, group.load_id)
            kb, kl = path_kind(b), path_kind(l)
            if kb and kl and kb != kl:
                bad.append((prof["name"], b, l, kb))
        if bad:
            pname, b, l, kb = bad[0]
            what = ("bundles are built into the player (StreamingAssets) but the catalog downloads them from a server, "
                    "where nothing was uploaded" if kb == "local" else
                    "bundles are built for upload but the catalog looks for them inside the player, where they aren't")
            findings.append(Finding("warning", "path-mismatch", group.path,
                                    f"Group '{group.name}' builds to '{b}' and loads from '{l}' (profile "
                                    f"{', '.join(repr(x[0]) for x in bad)}): {what}. "
                                    "Use the matching pair, Local.BuildPath with Local.LoadPath or Remote.BuildPath with "
                                    "Remote.LoadPath, in the group's Content Packing & Loading schema."))

    # Dependencies from text-serialized assets.
    dep_cache: dict[Path, list[Path]] = {}

    def deps(p: Path) -> list[Path]:
        if p in dep_cache:
            return dep_cache[p]
        out: list[Path] = []
        sources = []
        if p.suffix.lower() in MODEL_EXT:
            sources.append(p.with_name(p.name + ".meta"))  # remapped materials live in the .meta
        elif p.is_file() and p.suffix.lower() not in NOT_ASSET_EXT:
            try:
                with open(p, "rb") as fh:
                    if fh.read(5) == b"%YAML":
                        sources.append(p)
            except OSError:
                pass
        for src in sources:
            try:
                text = src.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for g in dict.fromkeys(GUID_REF.findall(text)):
                t = by_guid.get(g)
                if t is None or t == p or t in folders or t.suffix.lower() in NOT_ASSET_EXT:
                    continue
                out.append(t)
        dep_cache[p] = out
        return out

    # Implicit dependencies of each group's addressable assets.
    implicit: dict[Path, dict[str, Path]] = {}   # asset -> {group name: addressable asset that pulls it in}
    for group in groups:
        seen: set[Path] = set()
        for asset, (g, *_rest) in entries.items():
            if g is not group:
                continue
            stack = [asset]
            while stack:
                cur = stack.pop()
                for d in deps(cur):
                    if d in entries or d in seen:
                        continue
                    seen.add(d)
                    implicit.setdefault(d, {}).setdefault(group.name, asset)
                    stack.append(d)

    for asset, by_group in sorted(implicit.items()):
        if len(by_group) < 2:
            continue
        via = "; ".join(f"{gn} via {rel(a)}" for gn, a in sorted(by_group.items()))
        findings.append(Finding("warning", "duplicate-dependency", rel(asset),
                                f"Not addressable, but addressable assets in {len(by_group)} groups use it ({via}), so each "
                                "group's bundles get their own copy: more download size and memory, and two separate "
                                "instances at runtime. Make it addressable in one group (a shared group if several use it), "
                                "and the other bundles will load it from there."))

    # Player build: enabled build scenes and Resources/ assets, with everything they use.
    roots: list[tuple[Path, str]] = []
    for s in build_scenes:
        p = root / s
        if p.is_file():
            roots.append((p, "scene"))
    for p in sorted(set(by_guid.values())):
        if p.is_file() and p.suffix.lower() not in NOT_ASSET_EXT and in_resources(rel(p)):
            roots.append((p, "resources"))
    reported: set[Path] = set()
    for start, kind in roots:
        stack, seen = [start], {start}
        while stack:
            cur = stack.pop()
            if cur in reported:
                continue
            origin = (f"build scene {rel(start)}" if kind == "scene" else f"Resources asset {rel(start)}")
            if cur in entries:
                g = entries[cur][0]
                reported.add(cur)
                if cur == start and kind == "resources":
                    findings.append(Finding("warning", "in-resources", rel(cur),
                                            f"Addressable (group '{g.name}', address '{entries[cur][1]}') and inside a Resources "
                                            "folder, so it's built twice: into the player's resources and into the group's "
                                            "bundle, with everything it uses. Move it out of Resources/ and load it only "
                                            "through Addressables."))
                elif cur == start:
                    findings.append(Finding("warning", "player-and-bundle", rel(cur),
                                            f"Scene is addressable (group '{g.name}') and enabled in the build settings, so "
                                            "it's built twice, with everything it uses. Keep only the first scene in the build "
                                            "settings and load the others through Addressables.LoadSceneAsync."))
                else:
                    findings.append(Finding("warning", "player-and-bundle", rel(cur),
                                            f"Addressable (group '{g.name}') and also referenced directly from {origin}, so "
                                            "it's built into the player as well as the bundle, with everything it uses. "
                                            "Reference it through an AssetReference and load it with Addressables, or take "
                                            "it out of the group."))
                continue
            if cur in implicit:
                reported.add(cur)
                gl = ", ".join(f"'{gn}'" for gn in sorted(implicit[cur]))
                where = "In a Resources folder" if cur == start else f"Used by {origin}"
                findings.append(Finding("warning", "player-and-bundle", rel(cur),
                                        f"{where} and by addressable assets in group {gl}, so it's built into the "
                                        "player and into the bundle. Make it addressable and load it through an "
                                        "AssetReference on the player side too (assets in Resources/ and build scenes pull in "
                                        "everything they reference directly), or stop one side from using it."))
                continue
            for d in deps(cur):
                if d not in seen:
                    seen.add(d)
                    stack.append(d)

    # Keys the code loads.
    keys: dict[str, list[tuple[str, bool]]] = {}   # key -> [(kind, in catalog)]
    for asset, (group, address, labels, eguid) in entries.items():
        if address:
            keys.setdefault(address, []).append(("address", group.include_address))
        for lb in labels:
            keys.setdefault(lb, []).append(("label", group.include_labels))
        if eguid:
            keys.setdefault(eguid, []).append(("guid", group.include_guid))
    for group in groups:
        if group.player_data.get("resources"):
            for p in by_guid.values():
                r = rel(p)
                if p.is_file() and in_resources(r):
                    inner = r.split("/Resources/", 1)[-1]
                    keys.setdefault(inner.rsplit(".", 1)[0], []).append(("resources", True))
        if group.player_data.get("scenes"):
            for s in build_scenes:
                keys.setdefault(s, []).append(("scene", True))
                keys.setdefault(Path(s).stem, []).append(("scene", True))
    report["keys"] = len(keys)
    catalog = sorted(k for k, v in keys.items() if any(ok for _, ok in v))
    for script in sorted(scripts):
        try:
            raw = script.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        if "Addressables" not in raw and "AssetReference" not in raw:
            continue
        code = strip_comments(raw)
        for m in LOAD_CALL.finditer(code):
            key, line = m.group(2), code.count("\n", 0, m.start()) + 1
            call = m.group(1)
            if key in keys and any(ok for _, ok in keys[key]):
                continue
            if key in keys:
                kinds = sorted({k for k, _ in keys[key]})
                setting = {"address": "Include Addresses in Catalog", "label": "Include Labels in Catalog",
                           "guid": "Include GUIDs in Catalog"}.get(kinds[0], "the catalog settings")
                findings.append(Finding("error", "key-not-in-catalog", rel(script),
                                        f"{call}(\"{key}\") matches {'an' if kinds[0][0] in 'aeiou' else 'a'} {kinds[0]} in a group whose schema has {setting} off, "
                                        "so the key isn't in the catalog and the call fails with InvalidKeyException. "
                                        f"Turn {setting} on for that group, or load it by another key.", line))
                continue
            close = difflib.get_close_matches(key, catalog, n=1, cutoff=0.75)
            folded = [k for k in catalog if k.lower() == key.lower()]
            hint = (f" Did you mean '{folded[0]}'? Keys are case-sensitive." if folded else
                    f" Did you mean '{close[0]}'?" if close else "")
            findings.append(Finding("error", "unknown-key", rel(script),
                                    f"{call}(\"{key}\"): no address, label or GUID matches this key, so the call fails at "
                                    f"runtime with InvalidKeyException.{hint} Fix the string, or give the asset this address "
                                    "or label.", line))
        load = next((m for m in LOADS.finditer(code) if m.group(1) or "AssetReference" in raw), None)
        if load and not RELEASES.search(code):
            findings.append(Finding("info", "load-without-release", rel(script),
                                    "Loads through Addressables but never calls Release, ReleaseInstance, ReleaseAsset or "
                                    "UnloadSceneAsync. Unless another class releases the handles, the assets and their "
                                    "bundles stay in memory until the app quits. Release each handle when done with it "
                                    "(OnDestroy is the usual place).", code.count("\n", 0, load.start()) + 1))

    order = {"error": 0, "warning": 1, "info": 2}
    findings.sort(key=lambda f: (order[f.severity], f.code, f.file, f.line or 0))
    report["groups"] = []
    for g in groups:
        active = settings.get("m_ActiveProfileId") or next(iter(profiles), "")
        b = evaluate(active, g.build_id) if g.build_id else ""
        l = evaluate(active, g.load_id) if g.load_id else ""
        report["groups"].append({"name": g.name, "path": g.path, "entries": g.entries, "folder_entries": g.folder_entries,
                                 "build_path": b, "load_path": l, "load": path_kind(l) if l else None})
    report["summary"] = {s: sum(1 for f in findings if f.severity == s) for s in ("error", "warning", "info")}
    report["findings"] = [asdict(f) for f in findings]
    return report


def github_annotation(project: Path, finding: dict) -> str:
    """Format one GitHub Actions workflow command for this finding."""
    def escape(value: str) -> str:
        return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")

    def property_value(value: str) -> str:
        return escape(value).replace(":", "%3A").replace(",", "%2C")

    level = {"error": "error", "warning": "warning", "info": "notice"}[finding["severity"]]
    props = [f"file={property_value((project / finding['file']).as_posix())}"]
    if finding["line"]:
        props.append(f"line={finding['line']}")
    props.append(f"title={property_value(finding['code'])}")
    return f"::{level} {','.join(props)}::{escape(finding['message'])}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", nargs="?", default=".")
    formats = ap.add_mutually_exclusive_group()
    formats.add_argument("--format", choices=("text", "json", "github"), default="text",
                         help="output format (default: text)")
    formats.add_argument("--json", dest="format", action="store_const", const="json", help="alias for --format json")
    ap.add_argument("--max", type=int, default=200, help="max findings to print in text mode")
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # Windows consoles: don't crash on non-ASCII addresses
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    try:
        rep = audit(Path(a.project))
    except FileNotFoundError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if a.format == "json":
        print(json.dumps(rep, indent=1))
    elif a.format == "github":
        workspace = Path(os.environ.get("GITHUB_WORKSPACE") or Path.cwd()).resolve()
        project = Path(rep["project"])
        if project.is_relative_to(workspace):
            project = project.relative_to(workspace)
        for finding in rep["findings"]:
            print(github_annotation(project, finding))
    else:
        if rep["settings"] is None:
            print(f"Unity {rep['unity_version'] or '?'}: no Addressables settings found "
                  "(Assets/AddressableAssetsData/AddressableAssetSettings.asset). Nothing to check.")
            return 0
        s = rep["summary"]
        n_entries = sum(g["entries"] for g in rep["groups"])
        n_folder = sum(g["folder_entries"] for g in rep["groups"])
        print(f"Unity {rep['unity_version'] or '?'}: {len(rep['groups'])} Addressables groups, {n_entries} entries"
              + (f" (+{n_folder} assets in addressable folders)" if n_folder else "") + f", {rep['keys']} keys")
        print(f"{s['error']} errors, {s['warning']} warnings, {s['info']} info")
        for f in rep["findings"][: a.max]:
            loc = f"{f['file']}:{f['line']}" if f["line"] else f["file"]
            print(f"  [{f['severity']}] {f['code']}: {loc} - {f['message']}")
        if len(rep["findings"]) > a.max:
            print(f"  ... {len(rep['findings']) - a.max} more (use --json)")
        print("Groups (active profile):")
        width = max((len(g["name"]) for g in rep["groups"]), default=10)
        for g in rep["groups"]:
            print(f"  {g['name']:<{width}}  {g['entries'] + g['folder_entries']:>4} assets  "
                  f"{g['load'] or '?':<6}  {g['build_path'] or '-'} -> {g['load_path'] or '-'}")
    return 1 if rep["summary"]["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
