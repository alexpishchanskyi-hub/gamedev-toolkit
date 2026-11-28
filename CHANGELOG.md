# Changelog

All notable changes to this project are documented here. Versions follow
[Semantic Versioning](https://semver.org/); each plugin carries its own version in
`plugin.json`.

## [0.2.0] - Unreleased

### Added
- **core** 0.2.0: `game-localization` with `loc_check.py`. Checks Godot CSV and .po/.pot,
  Unity Localization String Table CSV exports, Unreal .po exports and generic key + locale
  CSVs. It finds placeholder mismatches (`{name}`, `%d`, `%1$s`, Smart Strings), broken
  rich-text tags, missing and fuzzy translations per locale, duplicate and empty keys,
  unquoted commas, non-UTF-8 files, PO plural-form and template drift, Godot translations
  missing from `project.godot`, and (with `--code`) `tr()` keys that no table defines.
- **unity** 0.2.0: `unity-asmdef-graph` with `asmdef_graph.py`. Draws the assembly graph as
  Mermaid or Graphviz and finds cycles, unresolved or mixed name/GUID references, duplicate
  names, player assemblies that reference Editor-only/test assemblies or assemblies built
  for fewer platforms, Editor folders inside runtime asmdef folders, and `UnityEditor` code
  outside `#if UNITY_EDITOR`.
- **core**: `steam-release-checklist` with `steam_check.py`. Checks SteamPipe
  app_build/depot_build scripts and the files each depot ships: `steam_appid.txt`, debug
  symbols, Unity `_DoNotShip` folders, files no depot uploads, `SetLive "default"`. Also
  checks store and library art against Steam's 2024 sizes. The skill covers the release
  timeline and SteamCMD uploads.
- **unity**: `unity-csharp` with `unity_csharp_lint.py`. Lints C# against the project's
  Unity version, Active Input Handling and packages: Unity 6 renames in both directions
  (`linearVelocity`, `PhysicsMaterial`, `FindObjectOfType`, `Awaitable`), legacy `Input` with
  the Input System only, Cinemachine 2/3 namespaces, `using` namespaces from missing
  packages, `?.`/`??` on Unity objects, `new` on MonoBehaviours and ScriptableObjects,
  class/file name mismatches, and GetComponent, Find, forces and allocations in Update.
  The skill covers lifecycle, serialization, Input System, movement and async patterns.
- Fixtures and tests for all four checkers.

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
