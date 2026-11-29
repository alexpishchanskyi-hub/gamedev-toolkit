# Changelog

All notable changes to this project are documented here. Versions follow
[Semantic Versioning](https://semver.org/); each plugin carries its own version in
`plugin.json`.

## [Unreleased]

### Added
- The Godot linter can emit GitHub Actions annotations with `--format github`. The headless CI template uses this format.
- `evals/`: an eval runner (`run_evals.py`) and 12 tasks across Godot, Unity, Unreal,
  localization, Steam and Roblox. Each task is run by an agent with and without the skills
  and scored by the toolkit's checkers. By default it uses headless Claude Code, isolated from
  your settings, plugins and MCP servers, with a per-run budget cap. `check` verifies every
  task's scoring for free, and the unit tests run it in CI with a fake agent.
- First eval pilot (Claude Code 2.1.316, Sonnet, 1 run each): 12/12 solved both with and
  without skills. Skills were loaded in 8 of 12 "with" runs at about the same cost. Results
  are in `evals/README.md`.

### Fixed
- The eval runner now gives the agent the Skill tool and allows chained shell commands.
  Without them, "with skills" runs couldn't load skills or move files. Runs record skills
  loaded, checker scripts run and refused commands.

## [0.3.0] - 2026-11-29

A new Roblox plugin with two skills: 17 skills in 6 plugins. The roblox plugin starts at 0.1.0.

### Added
- **roblox** 0.1.0, a new plugin:
  - `roblox-luau-lint` with `luau_lint.py`. Lints Luau kept on disk in Rojo-style projects. It
    reads `*.project.json` to place each file in the game tree and reports scripts that never
    run where they are placed, client-only APIs in server code and server-only APIs in client
    code, loops that never yield, deprecated APIs with their replacements, remotes fired with
    the player, `InvokeClient` from the server, data store calls outside `pcall`,
    `require(assetId)` and `getfenv`/`setfenv`/`loadstring`.
  - `roblox-luau`: modern, secure Luau. Covers where code runs, validated remotes, player data
    with `pcall`/`UpdateAsync`/`BindToClose`, typed Luau and a Rojo layout.
- Fixture project and tests for the Luau linter.

## [0.2.0] - 2026-11-29

Three new skills: 15 skills in 5 plugins. The core and unity plugins are now 0.2.0.

### Added
- **core**: `game-localization` with `loc_check.py`. Checks Godot CSV and .po/.pot,
  Unity Localization String Table CSV exports, Unreal .po exports and generic key + locale
  CSVs. It finds placeholder mismatches (`{name}`, `%d`, `%1$s`, Smart Strings), broken
  rich-text tags, missing and fuzzy translations per locale, duplicate and empty keys,
  unquoted commas, non-UTF-8 files, PO plural-form and template drift, Godot translations
  missing from `project.godot`, and (with `--code`) `tr()` keys that no table defines.
- **core**: `steam-release-checklist` with `steam_check.py`. Checks SteamPipe
  app_build/depot_build scripts and the files each depot ships: `steam_appid.txt`, debug
  symbols, Unity `_DoNotShip` folders, files no depot uploads, `SetLive "default"`. Also
  checks store and library art against Steam's 2024 sizes. The skill covers the release
  timeline and SteamCMD uploads.
- **unity**: `unity-asmdef-graph` with `asmdef_graph.py`. Draws the assembly graph as
  Mermaid or Graphviz and finds cycles, unresolved or mixed name/GUID references, duplicate
  names, player assemblies that reference Editor-only/test assemblies or assemblies built
  for fewer platforms, Editor folders inside runtime asmdef folders, and `UnityEditor` code
  outside `#if UNITY_EDITOR`.
- Fixtures and tests for all three checkers.

## [0.1.0] - 2026-11-05

### Added
- **core**: `game-repo-setup` (gitignore/LFS generator with merge mode),
  `game-feel`, `game-perf-budget`.
- **blender**: `blender-scene-audit` (read-only JSON audit),
  `blender-export-to-engine` (Godot/glTF/Unity/Unreal presets, version-tolerant options).
- **godot**: `godot4-gdscript`, `godot-project-lint` (Godot 3 leftovers, missing
  and case-mismatched `res://` paths, UID-rescued stale paths), `godot-headless-ci` with a
  GitHub Actions template.
- **unity**: `unity-project-hygiene` (meta/GUID/serialization checker),
  `unity-batchmode` with a build script.
- **unreal**: `unreal-cpp-gameplay`, `unreal-project-hygiene` (uproject, modules,
  targets, header lint, Git LFS).
- Skill validator, fixture-based tests, CI on Linux/Windows/macOS (Python 3.10+), Blender
  smoke test on Blender 4.2 LTS and 5.2 LTS.
- README demo image rendered from real linter output and a social preview image.
