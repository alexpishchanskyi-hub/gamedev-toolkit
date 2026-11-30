---
name: unity-asmdef-graph
description: Maps and checks a Unity project's assembly definitions (.asmdef/.asmref) without opening Unity - draws the assembly dependency graph (Mermaid or Graphviz) and finds what breaks compiling or player builds - cyclic references, unresolved or mixed name/GUID references, duplicate assembly names, player assemblies that reference Editor-only or test assemblies, platform mismatches, Editor folders inside runtime asmdef folders, and UnityEditor code outside #if UNITY_EDITOR. Use when a build fails with "The type or namespace name 'UnityEditor' could not be found", when code works in the editor but not in the player build, on "cyclic references" errors, after adding the first .asmdef broke compiling, when splitting code into assemblies to cut compile times, or when the user asks how the project's code is organized.
license: MIT
compatibility: Python 3.10+, standard library only. Unity itself is not required. Reads Library/PackageCache if present to resolve package assemblies.
metadata:
  author: gamedev-toolkit
  version: "0.1.0"
---

# Unity assembly definitions: graph and checks

An `.asmdef` file turns its folder (and subfolders without their own `.asmdef`/`.asmref`)
into a separate assembly. Scripts outside any asmdef go to the predefined assemblies:
`Assembly-CSharp`, `Assembly-CSharp-Editor` (scripts in `Editor/` folders) and the
`-firstpass` variants (`Plugins/`). Most "works in the editor, fails in the build" bugs
come from code landing in the wrong assembly.

## Run the checker

`${CLAUDE_SKILL_DIR}` is this skill's folder, where its scripts are. Run the commands from the
project folder as shown, without searching for the script. If the variable was not filled
in, use the base directory shown when the skill loaded.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/asmdef_graph.py" path/to/UnityProject              # report + assembly table
python "${CLAUDE_SKILL_DIR}/scripts/asmdef_graph.py" . --json                         # for parsing
python "${CLAUDE_SKILL_DIR}/scripts/asmdef_graph.py" . --graph mermaid > assemblies.mmd
python "${CLAUDE_SKILL_DIR}/scripts/asmdef_graph.py" . --graph dot | dot -Tsvg -o assemblies.svg
```

Exit code `0` = no errors, `1` = errors, `2` = not a Unity project (needs `Assets/` and
`ProjectSettings/`). Package assemblies are resolved from `Library/PackageCache`. If the
project was never opened in Unity, references into packages show up as
`unresolved-reference` **warnings** instead of errors.

| Code | Severity | Meaning and fix |
| --- | --- | --- |
| `editor-api-in-player-code` | error | A script that ships in player builds uses `UnityEditor` outside `#if UNITY_EDITOR`. Wrap it, or move the file into an Editor assembly |
| `editor-folder-in-runtime-assembly` | error / warning | An `Editor/` folder inside a runtime asmdef folder is **not special**: Unity compiles it into the runtime assembly. Error if its scripts use `UnityEditor`. Add an Editor asmdef in that folder (template below) |
| `editor-only-reference` | error | A player assembly references an Editor-only or test assembly. It compiles in the editor and fails in the build. Move the shared code down into a runtime assembly |
| `platform-mismatch` | error | A references B, but B isn't built for some platforms A is built for. Builds for those platforms fail |
| `cycle` | error | Assemblies reference each other. Move the shared types (often interfaces or events) into a lower assembly both reference, or merge them |
| `unresolved-reference` | error / warning | Reference or `.asmref` target matches no assembly name or GUID. Check spelling, or install the missing package |
| `references-predefined` | error | An asmdef references `Assembly-CSharp`. Not allowed: give that code its own asmdef |
| `duplicate-name` | error | Two asmdefs share a name. Names must be unique across the project and packages |
| `multiple-asmdef` | error | More than one `.asmdef`/`.asmref` in one folder |
| `invalid-asmdef` | error | Not valid JSON (trailing commas break it), or no `name` / `reference` |
| `platform-conflict` | error | `includePlatforms` and `excludePlatforms` are both set. One must be empty |
| `mixed-reference-form` | warning | References mix names and `GUID:` entries. Unity expects one form |
| `precompiled-ignored` | warning | `precompiledReferences` do nothing unless `overrideReferences` is `true` |

The assembly table lists every assembly with its kind (`runtime`, `editor`, `test`), script
count and resolved references. Show the user the Mermaid graph when they ask how the code
is organized or before restructuring. Nodes in a cycle are drawn in red.

## Fix recipes

**Editor folder inside a runtime asmdef.** Create `<that Editor folder>/<Name>.Editor.asmdef`:

```json
{
    "name": "Game.Gameplay.Editor",
    "references": ["Game.Gameplay"],
    "includePlatforms": ["Editor"],
    "excludePlatforms": [],
    "autoReferenced": true
}
```

If the other asmdefs reference by GUID (`"GUID:..."`), use the runtime asmdef's GUID from
its `.meta` file instead of the name. If you need more Editor folders in the same assembly,
add an `.asmref` (`{"reference": "Game.Gameplay.Editor"}`) to each one.

**`#if` guards.** Only an expression that is true *only* in the editor protects the code:

```csharp
#if UNITY_EDITOR                     // safe
#if UNITY_EDITOR && DEBUG            // safe
#if !UNITY_EDITOR ... #else ...      // the #else branch is safe
#if UNITY_EDITOR || DEVELOPMENT_BUILD // NOT safe: development builds compile it
```

Guard the `using UnityEditor;` line too, not only the code that uses it.

**Cycle.** Find the types each side needs from the other (often just one interface or an
event). Move them into the lower-level assembly, or into a new small `Game.Contracts`
assembly that both reference. Don't merge everything back into one assembly unless the
user agrees: that undoes the compile-time win.

**Editor-only or test reference from runtime code.** The runtime assembly must not need
that code. Move what both need into a runtime assembly, or (if the referencing assembly is
really tooling) make it Editor-only with `"includePlatforms": ["Editor"]`.

## Things the checker can't see

- **Code in an asmdef that uses a class from `Assembly-CSharp`.** This is the usual error
  right after adding the first asmdef ("type or namespace could not be found"). Asmdef
  assemblies can't see predefined assemblies, so give that class an asmdef too, starting
  from the lowest-level code.
- Type-level problems in general: it reads asmdef JSON and scans scripts for `UnityEditor`,
  it doesn't compile C#.
- `defineConstraints` and `versionDefines` that disable an assembly at build time.

## Rules for agents

1. **Creating an `.asmdef` moves every script below it into a new assembly.** Run the
   checker before and after, and tell the user that Unity recompiles everything.
2. Write minimal JSON (Unity fills in defaults on save). Keep the project's reference form:
   names or `GUID:`, never both in one file.
3. Never edit or delete an asmdef's `.meta`: its GUID is what `GUID:` references point to.
4. A new asmdef has `autoReferenced: true` by default, so `Assembly-CSharp` scripts can
   still use it. Set it to `false` only if the user asks.
5. Test assemblies: use **Create > Testing > Tests Assembly Folder** in Unity, or copy the
   shape Unity generates (`nunit.framework.dll` with `overrideReferences: true`, references
   to `UnityEngine.TestRunner` and `UnityEditor.TestRunner`, define constraint
   `UNITY_INCLUDE_TESTS`). Test assemblies are not compiled into player builds.
