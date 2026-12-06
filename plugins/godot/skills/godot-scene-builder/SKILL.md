---
name: godot-scene-builder
description: Creates Godot 4 scenes (.tscn) from a short JSON spec by running Godot headless, so Godot itself writes the file - no hand-written ext_resource/sub_resource IDs, load_steps or parent paths. Checks every node type, property name, value, script and res:// path against the project's Godot version and saves nothing if anything is wrong. Use when the user asks to create, make, set up or scaffold a scene, prefab, level, player, enemy, UI screen, menu or HUD in a Godot project, or when a hand-written .tscn fails to open ("failed to load resource", "parse error", properties silently dropped).
license: MIT
compatibility: Godot 4.3+ (tested on 4.3 and 4.7) on PATH or given by the user. Creates new scenes; it does not edit existing ones.
metadata:
  author: gamedev-toolkit
  version: "0.1.0"
---

# Godot scene builder

Don't write `.tscn` files by hand. Write a spec and let
[scripts/build_scene.gd](scripts/build_scene.gd) build the node tree inside Godot and save it
with `ResourceSaver`. It reports every problem at once, with close matches for misspelt types
and properties, and saves nothing until the spec is clean.

## Run

`${CLAUDE_SKILL_DIR}` is this skill's folder, where its scripts are. Run the commands from the
project folder as shown, without searching for the script. If the variable was not filled
in, use the base directory shown when the skill loaded.

Find the Godot binary as in `godot-headless-ci` (`godot` on PATH, otherwise ask; on Windows use
the `_console.exe` build to see output). On a fresh clone, or after adding images or models,
import once so textures and `class_name` types resolve:

```bash
godot --headless --path . --import
```

Then build:

```bash
godot --headless --path . --script "${CLAUDE_SKILL_DIR}/scripts/build_scene.gd" -- player.json res://player/player.tscn
```

Options after the two paths: `--check` (validate only, save nothing), `--force` (overwrite an
existing scene: ask the user first), `--json` (also print a report between `SCENE_JSON_BEGIN`
and `SCENE_JSON_END`). Relative paths are relative to the project folder. Exit `0` = saved,
`1` = problems in the spec (each printed as `ERROR <node path>.<property>: ... [code]`),
`2` = bad arguments, unreadable JSON, or the output exists without `--force`.

Write the spec to a temporary file outside the project, or delete it afterwards, unless the
user wants to keep it.

## Spec

The file holds one `"root"` node. Each node has:

| Key | |
| --- | --- |
| `name` | Required. Unique among its siblings. |
| `type` | A Godot class (`Sprite2D`) or a project `class_name` (`Coin`). |
| `scene` | Instead of `type`: a `res://` scene to instance (a prefab). |
| `script` | `res://` script to attach; it must extend the node's type. |
| `properties` | Property name → value. Use the names from the docs/inspector, snake_case. |
| `groups` | Group names, saved with the scene. |
| `children` | Child nodes. Children can be added under instanced scenes too. |

Values are converted to the property's real type:

| Property type | JSON |
| --- | --- |
| `Vector2`, `Vector3`, `Rect2`, `*i` variants | `[x, y]`, `[x, y, z]`, `[x, y, w, h]` |
| `Color` | `"#3a5a40"`, `"red"` or `[r, g, b, a]` from 0 to 1 |
| enum | the inspector name or constant (`"Always"`, `"PROCESS_MODE_ALWAYS"`) or the number |
| resource (`Texture2D`, `Shape2D`, ...) | `"res://path"` to load, or a new one: `{"type": "CircleShape2D", "properties": {"radius": 8}}` |
| exported `Node` reference | path from this node: `"../SpawnPoint"` |
| `PackedVector2Array` (polygons) | `[[x, y], ...]` |

Rotations and transforms: set `position`, `rotation_degrees` and `scale`, not `transform`.
Exported script variables work (`speed` on a node with `player.gd`), including on instanced
scenes; plain `var`s are rejected because scenes don't store them.

Examples, built in CI against a real Godot: [assets/examples/player.json](assets/examples/player.json)
(script, texture, collision shape, enums), [assets/examples/level.json](assets/examples/level.json)
(instanced scenes, a `class_name` type, a node reference, a polygon) and
[assets/examples/pause_menu.json](assets/examples/pause_menu.json) (UI, theme overrides,
`unique_name_in_owner`).

## Fixing errors

Fix every reported error in the spec and rerun; never fall back to editing the `.tscn` by hand.

| Code | Fix |
| --- | --- |
| `unknown-type`, `unknown-property`, `unknown-key` | Use the suggested name, or look it up for this Godot version. |
| `not-stored` | Use the stored property (`position`, not `global_position`), or add `@export` to the script variable. |
| `bad-value`, `wrong-type` | Give the type shown in the message. |
| `missing-resource` | Fix the path, or create the file first (build child scenes before the scenes that instance them). |
| `load-failed` | Run the import command above; for scripts, fix the errors Godot printed. |
| `script-mismatch` | Change the node `type` to what the script `extends`. |
| `duplicate-name` | Rename one sibling; Godot would otherwise rename it silently. |
| `abstract-type`, `editor-only-type`, `unsupported-type` | Pick a concrete runtime class, or set that property in code. |

## After saving

The script reloads the saved scene and prints its node tree; check it matches what the user
asked for. Then run `godot-project-lint` on the project if it is available.

Not covered (do these in code or the editor, and tell the user): editing an existing scene,
signal connections (connect in `_ready()`), arrays of nodes, and `Transform`/`Basis` values.
Building a scene runs each attached script's `_init()`.
