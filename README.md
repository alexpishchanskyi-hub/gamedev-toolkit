# 🧰 gamedev-toolkit

**The game-dev toolkit for AI coding agents: skills that know your engine, and checks that run on your real project.**

[![ci](https://github.com/flxnsee/gamedev-toolkit/actions/workflows/ci.yml/badge.svg)](https://github.com/flxnsee/gamedev-toolkit/actions/workflows/ci.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![skills: 18](https://img.shields.io/badge/skills-18-8957e5.svg)](#skills)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-2ea44f.svg)](https://agentskills.io/specification)
![Godot 4](https://img.shields.io/badge/Godot-4-478cbf?logo=godotengine&logoColor=white)
![Unity](https://img.shields.io/badge/Unity-2021.3%2B-222c37?logo=unity&logoColor=white)
![Unreal Engine 5](https://img.shields.io/badge/Unreal-5-0e1128?logo=unrealengine&logoColor=white)
![Blender](https://img.shields.io/badge/Blender-4.2%2B-e87d0d?logo=blender&logoColor=white)
![Roblox](https://img.shields.io/badge/Roblox-Luau-00a2ff?logo=roblox&logoColor=white)

Works with Claude Code, Codex, Cursor and any agent that supports
[Agent Skills](https://agentskills.io/specification).

AI coding agents write Godot 3 code in Godot 4 projects, mix Unity 2022 and Unity 6 APIs,
lose Unity `.meta` files, forget `UPROPERTY` on pointers, export Blender models rotated -90°,
and put Roblox LocalScripts where they never run. gamedev-toolkit gives them engine-specific
know-how **plus tested scripts** that examine your actual project, find what is broken and say
how to fix it. No role-play agents, no "you are a senior game designer"
prompts: just tools that work.

<p align="center">
  <img src="docs/demo-godot-lint.svg" alt="godot-project-lint finds Godot 3 leftovers, a path letter-case bug and missing resources in a Godot 4 project" width="920">
</p>

<p align="center"><sub>Real output of <code>godot-project-lint</code> on the test fixture. Regenerate all demo images with <code>python tools/make_demo_svg.py</code>.</sub></p>

**Quick start** (Claude Code):

```bash
claude plugin marketplace add flxnsee/gamedev-toolkit
claude plugin install godot@gamedev-toolkit
```

Then ask: *"check my Godot project before I export it"*. More options in [Install](#install).

## Skills

| Plugin | Skill | What it does | Runs a script |
| --- | --- | --- | :---: |
| **core** | `game-repo-setup` | Engine-correct `.gitignore` + Git LFS `.gitattributes` (lockable `.uasset`/`.umap`), merge-safe | ✅ |
| | `game-feel` | Coyote time, jump buffer, hit stop, trauma screen shake, frame-rate independent smoothing (GDScript, C#, UE notes) | |
| | `game-perf-budget` | Frame budgets, CPU vs GPU bound, profiler workflow and fixes per engine | |
| | `steam-release-checklist` | SteamPipe build-script and depot check (`steam_appid.txt`, debug symbols, unmapped files), store art sizes, release timeline | ✅ |
| | `game-localization` | Translation checker for Godot CSV/PO, Unity String Table CSV and Unreal PO: placeholders, tags, coverage, plurals, unknown `tr()` keys | ✅ |
| **blender** | `blender-scene-audit` | Game-readiness audit: n-gons, negative/unapplied scale, missing UVs, non-manifold, tri budgets, missing textures | ✅ |
| | `blender-export-to-engine` | One command export with the right settings for Godot (.glb), Unity (.fbx, no -90° rotation), Unreal (.fbx) | ✅ |
| **godot** | `godot4-gdscript` | Typed, idiomatic Godot 4 GDScript + full Godot 3 → 4 migration table | |
| | `godot-project-lint` | Static linter: Godot 3 leftovers, missing `res://` files, UID-rescued stale paths, path letter-case bugs | ✅ |
| | `godot-headless-ci` | Headless import/test/export + GitHub Actions template that releases on tags | ✅ |
| **unity** | `unity-project-hygiene` | Missing/orphan `.meta`, duplicate GUIDs, binary scenes, serialization mode, tracked `Library/` | ✅ |
| | `unity-batchmode` | Headless tests and builds with a build script that sets a real exit code | ✅ |
| | `unity-csharp` | Unity C# for the project's real version: Unity 6 renames both ways, legacy Input vs Input System, Cinemachine 2/3, missing packages, fake-null `?.`, `new` MonoBehaviour, per-frame GetComponent/Find | ✅ |
| | `unity-asmdef-graph` | Assembly graph (Mermaid/Graphviz) + checks: cycles, Editor-only references from player code, Editor folders in runtime asmdefs, unguarded `UnityEditor` | ✅ |
| **unreal** | `unreal-cpp-gameplay` | UE5 C++ that compiles first time: GC rules, `TObjectPtr`, Enhanced Input, Build.cs modules, replication | |
| | `unreal-project-hygiene` | `.uproject`/modules/targets check, `.generated.h` order, raw `UObject*` without `UPROPERTY`, LFS | ✅ |
| **roblox** | `roblox-luau` | Modern, secure Luau: where code runs, validated remotes, data stores with `pcall`, typed Luau, Rojo layout | |
| | `roblox-luau-lint` | Rojo project linter: scripts that never run, client/server API mix-ups, loops that never yield, deprecated APIs, `require(assetId)` | ✅ |

The scripts use only the Python standard library (Blender scripts use `bpy`). The Godot,
Unity, Unreal and Roblox checkers **don't need the engine installed**, so they run in CI too.

### What the checkers catch

Each image is the checker's real output on the repo's test projects. CI regenerates the
images and fails if they no longer match what the tools print.

<p align="center">
  <img src="docs/demo-unity-asmdef.svg" alt="unity-asmdef-graph finds UnityEditor code that breaks player builds, an Editor folder compiled into a runtime assembly, an Editor-only reference, a platform mismatch and a cyclic reference" width="920">
</p>

<p align="center">
  <img src="docs/demo-roblox-lint.svg" alt="roblox-luau-lint finds a LocalScript that never runs, LocalPlayer used on the server, a data store used on the client, a loop that never yields and deprecated APIs" width="920">
</p>

## Install

### Claude Code

```bash
claude plugin marketplace add flxnsee/gamedev-toolkit
claude plugin install godot@gamedev-toolkit   # also: unity, unreal, roblox, blender, core
```

Inside a session: `/plugin marketplace add flxnsee/gamedev-toolkit`, then `/plugin`.
Install only the engines you use. Skills trigger automatically from their descriptions.

### Any agent that supports Agent Skills (Codex, Cursor, Gemini CLI, ...)

```bash
npx skills add flxnsee/gamedev-toolkit
```

Or copy a skill folder (for example `plugins/godot/skills/godot-project-lint`)
into your agent's skills directory. For Claude Code without plugins that's
`~/.claude/skills/<skill-name>/`. Every skill follows the open
[Agent Skills specification](https://agentskills.io/specification).

### Just the scripts

In GitHub Actions, pass `--format github` to the Godot linter to annotate findings on the affected files and lines.

```bash
python plugins/godot/skills/godot-project-lint/scripts/godot_lint.py path/to/project
python plugins/unity/skills/unity-project-hygiene/scripts/unity_meta_check.py path/to/project
python plugins/unreal/skills/unreal-project-hygiene/scripts/ue_project_check.py path/to/project
python plugins/unity/skills/unity-asmdef-graph/scripts/asmdef_graph.py path/to/project --graph mermaid
python plugins/unity/skills/unity-csharp/scripts/unity_csharp_lint.py path/to/project
python plugins/core/skills/game-localization/scripts/loc_check.py path/to/locale --code path/to/project
python plugins/core/skills/steam-release-checklist/scripts/steam_check.py path/to/steam/scripts --assets path/to/steam-art
python plugins/roblox/skills/roblox-luau-lint/scripts/luau_lint.py path/to/rojo-project
blender -b model.blend --python plugins/blender/skills/blender-scene-audit/scripts/scene_audit.py
```

## Try asking your agent

- "Check this Godot project before I export it"
- "My Unity references broke after pulling, find out why"
- "Export the selected Blender objects for Unreal"
- "Set up Git LFS for this Unreal project"
- "The jump feels floaty, fix it"
- "Why does my game drop to 40 FPS when enemies spawn?"
- "The Unity build fails but it works in the editor"
- "Write a player controller for my Unity 6 project"
- "Check the French translation the translator sent back"
- "What's left before we can launch on Steam?"
- "My Roblox LocalScript does nothing, why?"

## Works with MCP servers

The Blender skills run headless with the `blender` CLI **or** inside a live Blender through
any MCP server that can execute Python (`execute_blender_code`-style tools). They tell the
agent how to do both. For Roblox games that live only in Studio, `roblox-luau-lint` explains
how to read scripts through a Roblox Studio MCP server and lint them on disk.

## Quality bar

Every skill is checked in CI on Linux, Windows and macOS:

- `tools/validate_skills.py` validates every `SKILL.md` against the Agent Skills spec
  (name, description, size, referenced files exist) and the plugin manifests.
- `tests/` has fixture projects with planted bugs for Godot, Unity, Unreal, Roblox and
  translation files. Each checker must find every one and report nothing on the clean files.
- The Blender audit and all four export presets run against a real Blender in CI.
- [`evals/`](evals/) measures whether the skills help: 17 realistic tasks, each run by an agent
  with and without the skills and scored by these checkers. In the published run (3 runs per
  task), Sonnet solved all 17 either way. Haiku solved 46/51 without the skills and 48/51 with
  them, and the gap is on the Steam tasks (1/6 without, 5/6 with). CI verifies every task's
  scoring (the broken project fails, a known-good fix passes, plausible wrong fixes fail)
  without spending tokens.

## Roadmap

- [ ] `godot-scene-builder`: create scenes and node trees from a spec through Godot's headless API
- [x] `unity-asmdef-graph` (0.2.0)
- [ ] `unity-addressables-audit`
- [ ] `unreal-blueprint-audit` via editor Python
- [ ] `blender-lod-generator`, `blender-collision-from-mesh`, texture baking presets
- [x] `game-localization`: CSV/PO checks for Godot, Unity Localization and Unreal (0.2.0)
- [x] `steam-release-checklist` (0.2.0)
- [ ] `game-save-system`, `game-input-remapping`
- [x] Roblox (Luau) plugin (0.3.0)
- [ ] Bevy, Defold, Phaser, MonoGame plugins
- [x] Eval runner and 12 with/without-skill tasks ([`evals/`](evals/)), first pilot run
- [x] Harder eval tasks where the problem isn't named in the prompt
- [x] Published eval results: 3 runs per task, Sonnet and Haiku ([`evals/`](evals/#results))

Ideas and requests: open an issue. Skills that help most people come first.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). The short version: one skill = one focused job, a
description that says *what and when*, and a script with fixture tests whenever the check
can be automated.

## License

[MIT](LICENSE)
