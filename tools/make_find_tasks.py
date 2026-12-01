#!/usr/bin/env python3
"""Generate the "find the problem" eval tasks: big projects with one or two bugs hidden in them.

The pilot's tasks named the broken file in the prompt, so agents fixed them with or without the
skills. These projects are big enough that reading every file costs real effort, so the skills'
checkers have something to find. This script writes each task's project/ and solution/ folders;
task.json is written by hand.

  python tools/make_find_tasks.py            # rewrite every task
  python tools/make_find_tasks.py godot      # only tasks whose id contains "godot"

Everything is deterministic, so rerunning it gives a clean git diff. Standard library only.
"""
from __future__ import annotations

import csv
import hashlib
import io
import random
import shutil
import struct
import sys
import textwrap
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS = ROOT / "evals" / "tasks"


# ---------------------------------------------------------------- helpers

class Tree:
    """Files of one project, written out at the end."""

    def __init__(self):
        self.files: dict[str, bytes] = {}

    def add(self, rel: str, content: str | bytes, indent_tabs: bool = False) -> None:
        if isinstance(content, str):
            content = textwrap.dedent(content).lstrip("\n")
            if indent_tabs:
                content = tabs(content)
            content = content.encode("utf-8")
        self.files[rel] = content

    def write(self, dest: Path) -> None:
        if dest.exists():
            shutil.rmtree(dest)
        for rel, data in sorted(self.files.items()):
            p = dest / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)


def tabs(text: str) -> str:
    """Turn 4-space indents into tabs (GDScript and Luau use tabs)."""
    out = []
    for line in text.split("\n"):
        stripped = line.lstrip(" ")
        n = (len(line) - len(stripped)) // 4
        out.append("\t" * n + " " * ((len(line) - len(stripped)) % 4) + stripped)
    return "\n".join(out)


def tiny_png() -> bytes:
    """A valid 1x1 PNG."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    # zlib.compress(b"\x00\xff\xff\xff\xff") from stock zlib, hard-coded because builds that use
    # zlib-ng (Python 3.14 on Windows) compress it differently and the output must not change.
    idat = bytes.fromhex("789c63f80f040009fb03fd")
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


def tiny_wav() -> bytes:
    """A valid, silent 16-bit mono WAV with no samples."""
    return (b"RIFF" + struct.pack("<I", 36) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 22050, 44100, 2, 16)
            + b"data" + struct.pack("<I", 0))


def guid(seed: str) -> str:
    return hashlib.md5(seed.encode()).hexdigest()


# ================================================================ Godot: one wrong-case res:// path

class Scene:
    """A Godot 4 .tscn file."""

    def __init__(self):
        self.ext: list[tuple[str, str, str]] = []
        self.sub: list[tuple[str, str, list[str]]] = []
        self.nodes: list[str] = []
        self.connections: list[str] = []

    def res(self, kind: str, path: str) -> str:
        rid = f"{len(self.ext) + 1}_{path.rsplit('/', 1)[-1].split('.')[0][:12]}"
        self.ext.append((kind, path, rid))
        return f'ExtResource("{rid}")'

    def subres(self, kind: str, *props: str) -> str:
        rid = f"{kind}_{len(self.sub) + 1}"
        self.sub.append((kind, rid, list(props)))
        return f'SubResource("{rid}")'

    def node(self, header: str, *props: str) -> None:
        self.nodes.append("[node " + header + "]" + "".join("\n" + p for p in props))

    def connect(self, signal: str, source: str, target: str, method: str) -> None:
        self.connections.append(f'[connection signal="{signal}" from="{source}" to="{target}" method="{method}"]')

    def text(self) -> str:
        steps = len(self.ext) + len(self.sub) + 1
        parts = [f"[gd_scene load_steps={steps} format=3]" if steps > 1 else "[gd_scene format=3]"]
        if self.ext:
            parts.append("\n".join(f'[ext_resource type="{k}" path="{p}" id="{i}"]' for k, p, i in self.ext))
        for kind, rid, props in self.sub:
            parts.append(f'[sub_resource type="{kind}" id="{rid}"]' + "".join("\n" + p for p in props))
        parts += self.nodes
        if self.connections:
            parts.append("\n".join(self.connections))
        return "\n\n".join(parts) + "\n"


GODOT_LEVELS = [
    # (name, tileset, music, dark, enemies, pickups, props)
    ("Mossy Path", "forest", "forest", False, ["slime", "slime"], ["coin"] * 6 + ["heart"], ["sign"]),
    ("Hollow Oaks", "forest", "forest", False, ["slime", "bat", "slime"], ["coin"] * 8, ["sign"]),
    ("Old Mill", "forest", "forest", False, ["bat", "bat", "slime"], ["coin"] * 7 + ["key"], ["door"]),
    ("Root Cellar", "cave", "cave", True, ["bat", "slime"], ["coin"] * 5 + ["lantern_oil"], ["sign"]),
    ("Dripping Tunnels", "cave", "cave", True, ["spider", "bat", "slime"], ["coin"] * 6 + ["lantern_oil", "heart"], []),
    ("Spider Nest", "cave", "cave", True, ["spider", "spider", "bat"], ["coin"] * 9 + ["lantern_oil", "key"], ["door"]),
    ("Bone Gallery", "cave", "cave", True, ["skeleton", "spider", "bat"], ["coin"] * 8 + ["heart", "lantern_oil"], ["sign"]),
    ("Lantern Gate", "cave", "cave", True, ["skeleton", "skeleton", "bat"], ["coin"] * 10 + ["key"], ["door", "sign"]),
]
SIGN_TEXT = {
    1: "Jump with Space. Stomp on slimes to clear the way.",
    2: "Bats fly in waves. Time your jumps.",
    4: "It's dark down here. Keep your lantern filled.",
    7: "Skeletons throw bones. Keep moving.",
    8: "The gate opens for those who carry the key.",
}
# The bug: one level references the spider scene with a capital S. Works in the Windows editor,
# fails in exported builds (and on Linux, macOS with case-sensitive volumes, Steam Deck).
GODOT_BAD_LEVEL = 6


def godot_level(n: int, wrong_case: bool = False) -> str:
    name, tiles, music, dark, enemies, pickups, props = GODOT_LEVELS[n - 1]
    rng = random.Random(n)
    s = Scene()
    script = s.res("Script", "res://scenes/levels/level.gd")
    tileset = s.res("TileSet", f"res://resources/tiles/{tiles}_tileset.tres")
    player = s.res("PackedScene", "res://scenes/player/player.tscn")
    hud = s.res("PackedScene", "res://scenes/ui/hud.tscn")
    pause = s.res("PackedScene", "res://scenes/menus/pause_menu.tscn")
    dialog = s.res("PackedScene", "res://scenes/ui/dialog_box.tscn") if "sign" in props else None
    scenes = {}
    for kind in dict.fromkeys(enemies):
        path = f"res://scenes/enemies/{kind}.tscn"
        if wrong_case and kind == "spider":
            path = "res://scenes/enemies/Spider.tscn"
        scenes[kind] = s.res("PackedScene", path)
    for kind in dict.fromkeys(pickups):
        scenes[kind] = s.res("PackedScene", f"res://scenes/pickups/{kind}.tscn")
    for kind in dict.fromkeys(props):
        scenes[kind] = s.res("PackedScene", f"res://scenes/props/{kind}.tscn")
    exit_shape = s.subres("RectangleShape2D", "size = Vector2(16, 32)")

    next_level = f'"res://scenes/levels/level_{n + 1:02d}.tscn"' if n < len(GODOT_LEVELS) else '""'
    s.node(f'name="Level{n:02d}" type="Node2D"', f"script = {script}", f"level_id = {n}",
           f'level_name = "{name}"', f"next_level = {next_level}", f'music = "{music}"',
           *(["dark = true"] if dark else []))
    s.node('name="Tiles" type="TileMapLayer" parent="."', f"tile_set = {tileset}")
    s.node(f'name="Player" parent="." instance={player}', "position = Vector2(32, 296)")
    s.node('name="Enemies" type="Node2D" parent="."')
    counts: dict[str, int] = {}
    for kind in enemies:
        counts[kind] = counts.get(kind, 0) + 1
        label = kind.capitalize() + (str(counts[kind]) if counts[kind] > 1 else "")
        s.node(f'name="{label}" parent="Enemies" instance={scenes[kind]}',
               f"position = Vector2({rng.randrange(160, 1200, 8)}, {rng.randrange(120, 296, 8)})")
    s.node('name="Pickups" type="Node2D" parent="."')
    counts = {}
    for kind in pickups:
        counts[kind] = counts.get(kind, 0) + 1
        label = "".join(w.capitalize() for w in kind.split("_")) + (str(counts[kind]) if counts[kind] > 1 else "")
        s.node(f'name="{label}" parent="Pickups" instance={scenes[kind]}',
               f"position = Vector2({rng.randrange(64, 1240, 8)}, {rng.randrange(96, 288, 8)})")
    for kind in props:
        extra = [f'text = "{SIGN_TEXT[n]}"'] if kind == "sign" else []
        s.node(f'name="{kind.capitalize()}" parent="." instance={scenes[kind]}',
               f"position = Vector2({rng.randrange(96, 1100, 8)}, 288)", *extra)
    s.node('name="Exit" type="Area2D" parent="."', "collision_layer = 0", "collision_mask = 2",
           "position = Vector2(1272, 280)")
    s.node('name="CollisionShape2D" type="CollisionShape2D" parent="Exit"', f"shape = {exit_shape}")
    s.node(f'name="Hud" parent="." instance={hud}')
    s.node(f'name="PauseMenu" parent="." instance={pause}')
    if dialog:
        s.node(f'name="DialogBox" parent="." instance={dialog}')
    return s.text()


def godot_enemy(kind: str, extra_nodes) -> str:
    s = Scene()
    script = s.res("Script", f"res://scenes/enemies/{kind}.gd")
    tex = s.res("Texture2D", f"res://art/enemies/{kind}.png")
    stats = s.res("Resource", f"res://resources/enemies/{kind}_stats.tres")
    body = s.subres("CircleShape2D", "radius = 6.0")
    hit = s.subres("CircleShape2D", "radius = 8.0")
    s.node(f'name="{kind.capitalize()}" type="CharacterBody2D"', "collision_layer = 4", "collision_mask = 1",
           f"script = {script}", f"stats = {stats}")
    s.node('name="Sprite2D" type="Sprite2D" parent="."', f"texture = {tex}", "hframes = 4")
    s.node('name="CollisionShape2D" type="CollisionShape2D" parent="."', f"shape = {body}")
    s.node('name="Hitbox" type="Area2D" parent="."', "collision_layer = 0", "collision_mask = 2")
    s.node('name="CollisionShape2D" type="CollisionShape2D" parent="Hitbox"', f"shape = {hit}")
    extra_nodes(s)
    return s.text()


def godot_pickup(kind: str, value: int) -> str:
    s = Scene()
    script = s.res("Script", "res://scenes/pickups/pickup.gd")
    tex = s.res("Texture2D", f"res://art/pickups/{kind}.png")
    shape = s.subres("CircleShape2D", "radius = 6.0")
    enum = {"coin": 0, "heart": 1, "lantern_oil": 2, "key": 3}[kind]
    s.node(f'name="{"".join(w.capitalize() for w in kind.split("_"))}" type="Area2D"', "collision_layer = 0",
           "collision_mask = 2", f"script = {script}", f"kind = {enum}", f"value = {value}")
    s.node('name="Sprite2D" type="Sprite2D" parent="."', f"texture = {tex}")
    s.node('name="CollisionShape2D" type="CollisionShape2D" parent="."', f"shape = {shape}")
    return s.text()


def godot_project(wrong_case: bool) -> Tree:
    t = Tree()
    png, wav = tiny_png(), tiny_wav()
    t.add("project.godot", """
        ; Engine configuration file.
        ; It's best edited using the editor UI and not directly,
        ; since the parameters that go here are not all obvious.

        config_version=5

        [application]

        config/name="Lantern Hollow"
        run/main_scene="res://scenes/menus/main_menu.tscn"
        config/features=PackedStringArray("4.3", "GL Compatibility")
        config/icon="res://icon.svg"

        [autoload]

        GameState="*res://autoload/game_state.gd"
        Audio="*res://autoload/audio.gd"
        SaveSystem="*res://autoload/save_system.gd"

        [display]

        window/size/viewport_width=640
        window/size/viewport_height=360
        window/size/window_width_override=1280
        window/size/window_height_override=720
        window/stretch/mode="viewport"

        [layer_names]

        2d_physics/layer_1="world"
        2d_physics/layer_2="player"
        2d_physics/layer_3="enemies"

        [rendering]

        textures/canvas_textures/default_texture_filter=0
        renderer/rendering_method="gl_compatibility"
        """)
    t.add("icon.svg", '<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128"><rect width="128" height="128" '
                      'rx="16" fill="#2b2a33"/><circle cx="64" cy="70" r="26" fill="#f5c542"/></svg>\n')
    t.add("export_presets.cfg", """
        [preset.0]

        name="Linux"
        platform="Linux"
        runnable=true
        export_filter="all_resources"
        include_filter=""
        exclude_filter=""
        export_path="../builds/linux/LanternHollow.x86_64"

        [preset.0.options]

        binary_format/embed_pck=false
        binary_format/architecture="x86_64"

        [preset.1]

        name="Windows Desktop"
        platform="Windows Desktop"
        runnable=true
        export_filter="all_resources"
        include_filter=""
        exclude_filter=""
        export_path="../builds/windows/LanternHollow.exe"

        [preset.1.options]

        binary_format/embed_pck=false
        binary_format/architecture="x86_64"
        """)
    t.add("default_bus_layout.tres", """
        [gd_resource type="AudioBusLayout" format=3]

        [resource]
        bus/1/name = &"Music"
        bus/1/solo = false
        bus/1/mute = false
        bus/1/bypass_fx = false
        bus/1/volume_db = -6.0
        bus/1/send = &"Master"
        bus/2/name = &"SFX"
        bus/2/solo = false
        bus/2/mute = false
        bus/2/bypass_fx = false
        bus/2/volume_db = 0.0
        bus/2/send = &"Master"
        """)

    # --- autoloads
    t.add("autoload/game_state.gd", """
        extends Node

        signal coins_changed(total: int)
        signal health_changed(current: int, maximum: int)
        signal level_completed(level_id: int)

        const MAX_HEALTH := 5
        const MAX_OIL := 100.0
        const LEVEL_COUNT := 8

        var coins := 0
        var health := MAX_HEALTH
        var lantern_oil := MAX_OIL
        var current_level := 1
        var unlocked_levels := 1
        var has_key := false


        func add_coins(amount: int) -> void:
            coins += amount
            coins_changed.emit(coins)


        func damage(amount: int) -> void:
            health = max(health - amount, 0)
            health_changed.emit(health, MAX_HEALTH)


        func heal(amount: int) -> void:
            health = min(health + amount, MAX_HEALTH)
            health_changed.emit(health, MAX_HEALTH)


        func refill_lantern(amount: float) -> void:
            lantern_oil = minf(lantern_oil + amount, MAX_OIL)


        func burn_oil(amount: float) -> void:
            lantern_oil = maxf(lantern_oil - amount, 0.0)


        func complete_level() -> void:
            unlocked_levels = mini(max(unlocked_levels, current_level + 1), LEVEL_COUNT)
            level_completed.emit(current_level)
            SaveSystem.save_game()


        func reset_run() -> void:
            health = MAX_HEALTH
            lantern_oil = MAX_OIL
            has_key = false
            health_changed.emit(health, MAX_HEALTH)
        """, True)
    t.add("autoload/audio.gd", """
        extends Node

        const SFX := {
            "coin": preload("res://audio/sfx/coin.wav"),
            "jump": preload("res://audio/sfx/jump.wav"),
            "hurt": preload("res://audio/sfx/hurt.wav"),
            "key": preload("res://audio/sfx/key.wav"),
            "door": preload("res://audio/sfx/door.wav"),
            "enemy_die": preload("res://audio/sfx/enemy_die.wav"),
        }
        const MUSIC := {
            "forest": preload("res://audio/music/forest.wav"),
            "cave": preload("res://audio/music/cave.wav"),
        }

        var _music_player: AudioStreamPlayer
        var _sfx_players: Array[AudioStreamPlayer] = []


        func _ready() -> void:
            process_mode = Node.PROCESS_MODE_ALWAYS
            _music_player = AudioStreamPlayer.new()
            _music_player.bus = "Music"
            add_child(_music_player)
            for i in 6:
                var player := AudioStreamPlayer.new()
                player.bus = "SFX"
                add_child(player)
                _sfx_players.append(player)


        func play_sfx(sound: String) -> void:
            for player in _sfx_players:
                if not player.playing:
                    player.stream = SFX[sound]
                    player.play()
                    return


        func play_music(track: String) -> void:
            if _music_player.stream == MUSIC.get(track) and _music_player.playing:
                return
            _music_player.stream = MUSIC[track]
            _music_player.play()
        """, True)
    t.add("autoload/save_system.gd", """
        extends Node

        const SAVE_PATH := "user://save.json"


        func has_save() -> bool:
            return FileAccess.file_exists(SAVE_PATH)


        func save_game() -> void:
            var file := FileAccess.open(SAVE_PATH, FileAccess.WRITE)
            if file == null:
                push_warning("Could not save: %s" % error_string(FileAccess.get_open_error()))
                return
            file.store_string(JSON.stringify({
                "unlocked_levels": GameState.unlocked_levels,
                "coins": GameState.coins,
            }))


        func load_game() -> void:
            if not has_save():
                return
            var data = JSON.parse_string(FileAccess.get_file_as_string(SAVE_PATH))
            if data is Dictionary:
                GameState.unlocked_levels = int(data.get("unlocked_levels", 1))
                GameState.coins = int(data.get("coins", 0))
        """, True)

    # --- player
    t.add("scenes/player/player.gd", """
        class_name Player
        extends CharacterBody2D

        const SPEED := 90.0
        const JUMP_VELOCITY := -220.0
        const COYOTE_TIME := 0.1

        var gravity: float = ProjectSettings.get_setting("physics/2d/default_gravity")
        var _coyote := 0.0
        var _invulnerable := false

        @onready var sprite: Sprite2D = $Sprite2D
        @onready var hurt_timer: Timer = $HurtTimer
        @onready var lantern: PointLight2D = $Lantern


        func _physics_process(delta: float) -> void:
            if is_on_floor():
                _coyote = COYOTE_TIME
            else:
                velocity.y += gravity * delta
                _coyote -= delta
            if Input.is_action_just_pressed("ui_accept") and _coyote > 0.0:
                velocity.y = JUMP_VELOCITY
                _coyote = 0.0
                Audio.play_sfx("jump")
            var direction := Input.get_axis("ui_left", "ui_right")
            if direction:
                velocity.x = direction * SPEED
                sprite.flip_h = direction < 0.0
            else:
                velocity.x = move_toward(velocity.x, 0.0, SPEED)
            move_and_slide()
            lantern.energy = lerpf(0.2, 1.0, GameState.lantern_oil / GameState.MAX_OIL)


        func hurt(amount: int) -> void:
            if _invulnerable:
                return
            _invulnerable = true
            GameState.damage(amount)
            Audio.play_sfx("hurt")
            sprite.modulate = Color(1, 0.4, 0.4)
            hurt_timer.start()
            await hurt_timer.timeout
            sprite.modulate = Color.WHITE
            _invulnerable = false
            if GameState.health == 0:
                GameState.reset_run()
                get_tree().call_deferred("reload_current_scene")
        """, True)
    t.add("scenes/player/player_camera.gd", """
        extends Camera2D

        @export var look_ahead := 24.0
        @export var smoothing := 6.0

        @onready var player: CharacterBody2D = get_parent()


        func _process(delta: float) -> void:
            var target_x := signf(player.velocity.x) * look_ahead
            offset.x = lerpf(offset.x, target_x, smoothing * delta)
        """, True)
    s = Scene()
    script, cam = s.res("Script", "res://scenes/player/player.gd"), s.res("Script", "res://scenes/player/player_camera.gd")
    sheet, glow = s.res("Texture2D", "res://art/player/player_sheet.png"), s.res("Texture2D", "res://art/player/lantern_glow.png")
    shape = s.subres("CapsuleShape2D", "radius = 5.0", "height = 14.0")
    s.node('name="Player" type="CharacterBody2D"', "collision_layer = 2", "collision_mask = 1", f"script = {script}")
    s.node('name="Sprite2D" type="Sprite2D" parent="."', f"texture = {sheet}", "hframes = 6", "vframes = 3")
    s.node('name="CollisionShape2D" type="CollisionShape2D" parent="."', f"shape = {shape}")
    s.node('name="Lantern" type="PointLight2D" parent="."', f"texture = {glow}", "texture_scale = 2.0")
    s.node('name="HurtTimer" type="Timer" parent="."', "wait_time = 0.8", "one_shot = true")
    s.node('name="Camera2D" type="Camera2D" parent="."', "position_smoothing_enabled = true", f"script = {cam}")
    t.add("scenes/player/player.tscn", s.text())

    # --- enemies
    t.add("scenes/enemies/enemy_base.gd", """
        class_name EnemyBase
        extends CharacterBody2D

        @export var stats: EnemyStats

        var health := 1
        var gravity: float = ProjectSettings.get_setting("physics/2d/default_gravity")

        @onready var sprite: Sprite2D = $Sprite2D


        func _ready() -> void:
            health = stats.max_health
            $Hitbox.body_entered.connect(_on_hitbox_body_entered)


        func take_hit(amount: int) -> void:
            health -= amount
            if health <= 0:
                die()


        func die() -> void:
            Audio.play_sfx("enemy_die")
            GameState.add_coins(stats.score)
            queue_free()


        func _on_hitbox_body_entered(body: Node2D) -> void:
            if not body is Player:
                return
            if body.velocity.y > 0.0 and body.global_position.y < global_position.y - 4.0:
                take_hit(1)
                body.velocity.y = -160.0
            else:
                body.hurt(stats.damage)
        """, True)
    t.add("scenes/enemies/bat.gd", """
        extends EnemyBase

        @export var amplitude := 12.0
        @export var frequency := 2.0

        var _time := 0.0
        var _direction := -1.0


        func _physics_process(delta: float) -> void:
            _time += delta
            velocity.x = _direction * stats.speed
            velocity.y = cos(_time * frequency) * amplitude * frequency
            move_and_slide()
            if is_on_wall():
                _direction = -_direction
                sprite.flip_h = _direction > 0.0
        """, True)
    t.add("scenes/enemies/slime.gd", """
        extends EnemyBase

        var _direction := -1.0

        @onready var edge_check: RayCast2D = $EdgeCheck


        func _physics_process(delta: float) -> void:
            if not is_on_floor():
                velocity.y += gravity * delta
            velocity.x = _direction * stats.speed
            move_and_slide()
            if is_on_wall() or (is_on_floor() and not edge_check.is_colliding()):
                _direction = -_direction
                edge_check.position.x = -edge_check.position.x
                sprite.flip_h = _direction > 0.0
        """, True)
    t.add("scenes/enemies/spider.gd", """
        extends EnemyBase

        @export var drop_distance := 64.0

        var _home_y := 0.0
        var _dropping := false

        @onready var thread: Line2D = $Thread
        @onready var sensor: Area2D = $Sensor


        func _ready() -> void:
            super()
            _home_y = position.y
            sensor.body_entered.connect(_on_sensor_body_entered)


        func _physics_process(delta: float) -> void:
            var target := _home_y + (drop_distance if _dropping else 0.0)
            position.y = move_toward(position.y, target, stats.speed * delta)
            if _dropping and is_equal_approx(position.y, target):
                _dropping = false
            thread.points = PackedVector2Array([Vector2(0, _home_y - position.y), Vector2.ZERO])


        func _on_sensor_body_entered(body: Node2D) -> void:
            if body is Player:
                _dropping = true
        """, True)
    t.add("scenes/enemies/skeleton.gd", """
        extends EnemyBase

        const BONE := preload("res://scenes/enemies/bone.tscn")

        @export var throw_interval := 2.5

        var _direction := -1.0

        @onready var throw_timer: Timer = $ThrowTimer


        func _ready() -> void:
            super()
            throw_timer.wait_time = throw_interval
            throw_timer.timeout.connect(_throw_bone)
            throw_timer.start()


        func _physics_process(delta: float) -> void:
            if not is_on_floor():
                velocity.y += gravity * delta
            velocity.x = _direction * stats.speed
            move_and_slide()
            if is_on_wall():
                _direction = -_direction
                sprite.flip_h = _direction > 0.0


        func _throw_bone() -> void:
            var bone := BONE.instantiate()
            bone.position = position + Vector2(_direction * 8.0, -8.0)
            bone.velocity = Vector2(_direction * 80.0, -120.0)
            get_parent().add_child(bone)
        """, True)
    t.add("scenes/enemies/bone.gd", """
        extends CharacterBody2D

        const GRAVITY := 300.0

        @onready var hitbox: Area2D = $Hitbox


        func _ready() -> void:
            hitbox.body_entered.connect(_on_hitbox_body_entered)
            get_tree().create_timer(3.0).timeout.connect(queue_free)


        func _physics_process(delta: float) -> void:
            velocity.y += GRAVITY * delta
            rotation += 10.0 * delta
            if move_and_collide(velocity * delta):
                queue_free()


        func _on_hitbox_body_entered(body: Node2D) -> void:
            if body is Player:
                body.hurt(1)
                queue_free()
        """, True)

    def slime_nodes(s: Scene) -> None:
        s.node('name="EdgeCheck" type="RayCast2D" parent="."', "position = Vector2(-6, 0)", "target_position = Vector2(0, 10)")

    def spider_nodes(s: Scene) -> None:
        sensor = s.subres("RectangleShape2D", "size = Vector2(24, 96)")
        s.node('name="Thread" type="Line2D" parent="."', "width = 1.0", "default_color = Color(0.85, 0.85, 0.9, 0.8)")
        s.node('name="Sensor" type="Area2D" parent="."', "collision_layer = 0", "collision_mask = 2")
        s.node('name="CollisionShape2D" type="CollisionShape2D" parent="Sensor"', "position = Vector2(0, 48)", f"shape = {sensor}")

    def skeleton_nodes(s: Scene) -> None:
        s.node('name="ThrowTimer" type="Timer" parent="."')

    for kind, extra in (("bat", lambda s: None), ("slime", slime_nodes), ("spider", spider_nodes), ("skeleton", skeleton_nodes)):
        t.add(f"scenes/enemies/{kind}.tscn", godot_enemy(kind, extra))
    s = Scene()
    script, tex = s.res("Script", "res://scenes/enemies/bone.gd"), s.res("Texture2D", "res://art/enemies/bone.png")
    shape = s.subres("CircleShape2D", "radius = 3.0")
    s.node('name="Bone" type="CharacterBody2D"', "collision_layer = 0", "collision_mask = 1", f"script = {script}")
    s.node('name="Sprite2D" type="Sprite2D" parent="."', f"texture = {tex}")
    s.node('name="CollisionShape2D" type="CollisionShape2D" parent="."', f"shape = {shape}")
    s.node('name="Hitbox" type="Area2D" parent="."', "collision_layer = 0", "collision_mask = 2")
    s.node('name="CollisionShape2D" type="CollisionShape2D" parent="Hitbox"', f"shape = {shape}")
    t.add("scenes/enemies/bone.tscn", s.text())

    t.add("resources/enemies/enemy_stats.gd", """
        class_name EnemyStats
        extends Resource

        @export var max_health := 1
        @export var speed := 30.0
        @export var damage := 1
        @export var score := 1
        """, True)
    for kind, (hp, speed, dmg, score) in {"bat": (1, 45.0, 1, 2), "slime": (2, 25.0, 1, 1),
                                           "spider": (2, 90.0, 2, 3), "skeleton": (3, 20.0, 1, 5)}.items():
        t.add(f"resources/enemies/{kind}_stats.tres", f"""
            [gd_resource type="Resource" script_class="EnemyStats" load_steps=2 format=3]

            [ext_resource type="Script" path="res://resources/enemies/enemy_stats.gd" id="1_stats"]

            [resource]
            script = ExtResource("1_stats")
            max_health = {hp}
            speed = {speed}
            damage = {dmg}
            score = {score}
            """)
    for tiles in ("forest", "cave"):
        t.add(f"resources/tiles/{tiles}_tileset.tres", f"""
            [gd_resource type="TileSet" load_steps=3 format=3]

            [ext_resource type="Texture2D" path="res://art/tiles/{tiles}_tiles.png" id="1_tex"]

            [sub_resource type="TileSetAtlasSource" id="TileSetAtlasSource_1"]
            texture = ExtResource("1_tex")
            texture_region_size = Vector2i(16, 16)

            [resource]
            physics_layer_0/collision_layer = 1
            sources/0 = SubResource("TileSetAtlasSource_1")
            """)
    t.add("resources/themes/main_theme.tres", """
        [gd_resource type="Theme" load_steps=2 format=3]

        [ext_resource type="Texture2D" path="res://art/ui/hud_frame.png" id="1_frame"]

        [sub_resource type="StyleBoxTexture" id="StyleBoxTexture_1"]
        texture = ExtResource("1_frame")
        texture_margin_left = 4.0
        texture_margin_top = 4.0
        texture_margin_right = 4.0
        texture_margin_bottom = 4.0

        [resource]
        default_font_size = 12
        Label/colors/font_color = Color(0.95, 0.9, 0.75, 1)
        PanelContainer/styles/panel = SubResource("StyleBoxTexture_1")
        """)

    # --- pickups and props
    t.add("scenes/pickups/pickup.gd", """
        extends Area2D

        enum Kind { COIN, HEART, OIL, KEY }

        @export var kind := Kind.COIN
        @export var value := 1


        func _ready() -> void:
            body_entered.connect(_on_body_entered)


        func _on_body_entered(body: Node2D) -> void:
            if not body is Player:
                return
            match kind:
                Kind.COIN:
                    GameState.add_coins(value)
                    Audio.play_sfx("coin")
                Kind.HEART:
                    GameState.heal(value)
                Kind.OIL:
                    GameState.refill_lantern(value)
                Kind.KEY:
                    GameState.has_key = true
                    Audio.play_sfx("key")
            queue_free()
        """, True)
    for kind, value in (("coin", 1), ("heart", 1), ("lantern_oil", 40), ("key", 1)):
        t.add(f"scenes/pickups/{kind}.tscn", godot_pickup(kind, value))
    t.add("scenes/props/door.gd", """
        extends StaticBody2D

        @onready var sprite: Sprite2D = $Sprite2D
        @onready var trigger: Area2D = $Trigger


        func _ready() -> void:
            trigger.body_entered.connect(_on_trigger_body_entered)


        func _on_trigger_body_entered(body: Node2D) -> void:
            if body is Player and GameState.has_key:
                GameState.has_key = false
                Audio.play_sfx("door")
                $CollisionShape2D.set_deferred("disabled", true)
                sprite.frame = 1
        """, True)
    t.add("scenes/props/sign.gd", """
        extends Area2D

        @export_multiline var text := ""

        var _player_near := false


        func _ready() -> void:
            body_entered.connect(_on_body_entered)
            body_exited.connect(_on_body_exited)


        func _on_body_entered(body: Node2D) -> void:
            if body is Player:
                _player_near = true


        func _on_body_exited(body: Node2D) -> void:
            if body is Player:
                _player_near = false


        func _unhandled_input(event: InputEvent) -> void:
            if _player_near and event.is_action_pressed("ui_up"):
                get_tree().call_group("dialog", "show_text", text)
        """, True)
    s = Scene()
    script, tex = s.res("Script", "res://scenes/props/door.gd"), s.res("Texture2D", "res://art/props/door.png")
    solid, trigger = s.subres("RectangleShape2D", "size = Vector2(16, 32)"), s.subres("RectangleShape2D", "size = Vector2(28, 32)")
    s.node('name="Door" type="StaticBody2D"', f"script = {script}")
    s.node('name="Sprite2D" type="Sprite2D" parent="."', f"texture = {tex}", "hframes = 2")
    s.node('name="CollisionShape2D" type="CollisionShape2D" parent="."', f"shape = {solid}")
    s.node('name="Trigger" type="Area2D" parent="."', "collision_layer = 0", "collision_mask = 2")
    s.node('name="CollisionShape2D" type="CollisionShape2D" parent="Trigger"', f"shape = {trigger}")
    t.add("scenes/props/door.tscn", s.text())
    s = Scene()
    script, tex = s.res("Script", "res://scenes/props/sign.gd"), s.res("Texture2D", "res://art/props/sign.png")
    shape = s.subres("RectangleShape2D", "size = Vector2(24, 24)")
    s.node('name="Sign" type="Area2D"', "collision_layer = 0", "collision_mask = 2", f"script = {script}")
    s.node('name="Sprite2D" type="Sprite2D" parent="."', f"texture = {tex}")
    s.node('name="CollisionShape2D" type="CollisionShape2D" parent="."', f"shape = {shape}")
    t.add("scenes/props/sign.tscn", s.text())

    # --- UI and menus
    t.add("scenes/ui/hud.gd", """
        extends CanvasLayer

        const HEART_FULL := preload("res://art/ui/heart_full.png")
        const HEART_EMPTY := preload("res://art/ui/heart_empty.png")

        @onready var hearts: HBoxContainer = $Frame/Hearts
        @onready var coins_label: Label = $Frame/Coins
        @onready var key_icon: TextureRect = $Frame/KeyIcon
        @onready var oil_bar: ProgressBar = $Frame/OilBar


        func _ready() -> void:
            GameState.coins_changed.connect(_on_coins_changed)
            GameState.health_changed.connect(_on_health_changed)
            _on_coins_changed(GameState.coins)
            _on_health_changed(GameState.health, GameState.MAX_HEALTH)


        func _process(_delta: float) -> void:
            key_icon.visible = GameState.has_key
            oil_bar.value = GameState.lantern_oil


        func _on_coins_changed(total: int) -> void:
            coins_label.text = "x %d" % total


        func _on_health_changed(current: int, maximum: int) -> void:
            for i in hearts.get_child_count():
                var heart: TextureRect = hearts.get_child(i)
                heart.texture = HEART_FULL if i < current else HEART_EMPTY
                heart.visible = i < maximum
        """, True)
    s = Scene()
    script, theme = s.res("Script", "res://scenes/ui/hud.gd"), s.res("Theme", "res://resources/themes/main_theme.tres")
    heart, key = s.res("Texture2D", "res://art/ui/heart_full.png"), s.res("Texture2D", "res://art/pickups/key.png")
    s.node('name="Hud" type="CanvasLayer"', f"script = {script}")
    s.node('name="Frame" type="PanelContainer" parent="."', "offset_left = 4.0", "offset_top = 4.0", f"theme = {theme}")
    s.node('name="Hearts" type="HBoxContainer" parent="Frame"')
    for i in range(1, 6):
        s.node(f'name="Heart{i}" type="TextureRect" parent="Frame/Hearts"', f"texture = {heart}")
    s.node('name="Coins" type="Label" parent="Frame"', 'text = "x 0"')
    s.node('name="KeyIcon" type="TextureRect" parent="Frame"', "visible = false", f"texture = {key}")
    s.node('name="OilBar" type="ProgressBar" parent="Frame"', "custom_minimum_size = Vector2(48, 6)", "show_percentage = false")
    t.add("scenes/ui/hud.tscn", s.text())
    t.add("scenes/ui/dialog_box.gd", """
        extends CanvasLayer

        const CHARS_PER_SECOND := 40.0

        @onready var panel: PanelContainer = $Panel
        @onready var label: Label = $Panel/Label


        func _ready() -> void:
            add_to_group("dialog")
            panel.hide()


        func show_text(text: String) -> void:
            label.text = text
            label.visible_ratio = 0.0
            panel.show()
            var tween := create_tween()
            tween.tween_property(label, "visible_ratio", 1.0, text.length() / CHARS_PER_SECOND)


        func _unhandled_input(event: InputEvent) -> void:
            if panel.visible and event.is_action_pressed("ui_accept"):
                panel.hide()
                get_viewport().set_input_as_handled()
        """, True)
    s = Scene()
    script, theme = s.res("Script", "res://scenes/ui/dialog_box.gd"), s.res("Theme", "res://resources/themes/main_theme.tres")
    s.node('name="DialogBox" type="CanvasLayer"', "layer = 5", f"script = {script}")
    s.node('name="Panel" type="PanelContainer" parent="."', "anchors_preset = 12", "offset_top = -64.0", f"theme = {theme}")
    s.node('name="Label" type="Label" parent="Panel"', "autowrap_mode = 3")
    t.add("scenes/ui/dialog_box.tscn", s.text())

    t.add("scenes/menus/main_menu.gd", """
        extends Control

        const SETTINGS := preload("res://scenes/menus/settings_menu.tscn")

        @onready var continue_button: Button = $Buttons/Continue


        func _ready() -> void:
            continue_button.disabled = not SaveSystem.has_save()
            $Buttons/NewGame.pressed.connect(_on_new_game_pressed)
            continue_button.pressed.connect(_on_continue_pressed)
            $Buttons/Settings.pressed.connect(_on_settings_pressed)
            $Buttons/Quit.pressed.connect(get_tree().quit)
            Audio.play_music("forest")


        func _on_new_game_pressed() -> void:
            GameState.current_level = 1
            GameState.reset_run()
            get_tree().change_scene_to_file("res://scenes/levels/level_01.tscn")


        func _on_continue_pressed() -> void:
            SaveSystem.load_game()
            get_tree().change_scene_to_file("res://scenes/levels/level_%02d.tscn" % GameState.unlocked_levels)


        func _on_settings_pressed() -> void:
            add_child(SETTINGS.instantiate())
        """, True)
    s = Scene()
    script, theme = s.res("Script", "res://scenes/menus/main_menu.gd"), s.res("Theme", "res://resources/themes/main_theme.tres")
    logo = s.res("Texture2D", "res://art/ui/logo.png")
    s.node('name="MainMenu" type="Control"', "layout_mode = 3", "anchors_preset = 15", f"theme = {theme}", f"script = {script}")
    s.node('name="Logo" type="TextureRect" parent="."', "offset_left = 192.0", "offset_top = 40.0", f"texture = {logo}")
    s.node('name="Buttons" type="VBoxContainer" parent="."', "offset_left = 256.0", "offset_top = 180.0")
    for b, label in (("NewGame", "New Game"), ("Continue", "Continue"), ("Settings", "Settings"), ("Quit", "Quit")):
        s.node(f'name="{b}" type="Button" parent="Buttons"', f'text = "{label}"')
    t.add("scenes/menus/main_menu.tscn", s.text())
    t.add("scenes/menus/settings_menu.gd", """
        extends PanelContainer

        @onready var music_slider: HSlider = $Box/Music
        @onready var sfx_slider: HSlider = $Box/Sfx
        @onready var fullscreen: CheckBox = $Box/Fullscreen


        func _ready() -> void:
            music_slider.value = db_to_linear(AudioServer.get_bus_volume_db(AudioServer.get_bus_index("Music")))
            sfx_slider.value = db_to_linear(AudioServer.get_bus_volume_db(AudioServer.get_bus_index("SFX")))
            fullscreen.button_pressed = DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN
            music_slider.value_changed.connect(_set_bus_volume.bind("Music"))
            sfx_slider.value_changed.connect(_set_bus_volume.bind("SFX"))
            fullscreen.toggled.connect(_on_fullscreen_toggled)
            $Box/Back.pressed.connect(queue_free)


        func _set_bus_volume(value: float, bus: String) -> void:
            AudioServer.set_bus_volume_db(AudioServer.get_bus_index(bus), linear_to_db(value))


        func _on_fullscreen_toggled(on: bool) -> void:
            var mode := DisplayServer.WINDOW_MODE_FULLSCREEN if on else DisplayServer.WINDOW_MODE_WINDOWED
            DisplayServer.window_set_mode(mode)
        """, True)
    s = Scene()
    script, theme = s.res("Script", "res://scenes/menus/settings_menu.gd"), s.res("Theme", "res://resources/themes/main_theme.tres")
    s.node('name="SettingsMenu" type="PanelContainer"', "offset_left = 192.0", "offset_top = 96.0", f"theme = {theme}",
           f"script = {script}")
    s.node('name="Box" type="VBoxContainer" parent="."')
    for n_, kind, extra in (("MusicLabel", "Label", 'text = "Music"'), ("Music", "HSlider", "max_value = 1.0\nstep = 0.05"),
                            ("SfxLabel", "Label", 'text = "Sound effects"'), ("Sfx", "HSlider", "max_value = 1.0\nstep = 0.05"),
                            ("Fullscreen", "CheckBox", 'text = "Fullscreen"'), ("Back", "Button", 'text = "Back"')):
        s.node(f'name="{n_}" type="{kind}" parent="Box"', extra)
    t.add("scenes/menus/settings_menu.tscn", s.text())
    t.add("scenes/menus/pause_menu.gd", """
        extends CanvasLayer

        const MAIN_MENU := "res://scenes/menus/main_menu.tscn"


        func _ready() -> void:
            process_mode = Node.PROCESS_MODE_ALWAYS
            hide()
            $Panel/Box/Resume.pressed.connect(_toggle)
            $Panel/Box/Quit.pressed.connect(_on_quit_pressed)


        func _unhandled_input(event: InputEvent) -> void:
            if event.is_action_pressed("ui_cancel"):
                _toggle()


        func _toggle() -> void:
            visible = not visible
            get_tree().paused = visible


        func _on_quit_pressed() -> void:
            get_tree().paused = false
            get_tree().change_scene_to_file(MAIN_MENU)
        """, True)
    s = Scene()
    script, theme = s.res("Script", "res://scenes/menus/pause_menu.gd"), s.res("Theme", "res://resources/themes/main_theme.tres")
    s.node('name="PauseMenu" type="CanvasLayer"', "layer = 10", f"script = {script}")
    s.node('name="Panel" type="PanelContainer" parent="."', "offset_left = 256.0", "offset_top = 128.0", f"theme = {theme}")
    s.node('name="Box" type="VBoxContainer" parent="Panel"')
    s.node('name="Title" type="Label" parent="Panel/Box"', 'text = "Paused"')
    s.node('name="Resume" type="Button" parent="Panel/Box"', 'text = "Resume"')
    s.node('name="Quit" type="Button" parent="Panel/Box"', 'text = "Main menu"')
    t.add("scenes/menus/pause_menu.tscn", s.text())
    t.add("scenes/menus/credits.gd", """
        extends Control

        const SCROLL_SPEED := 18.0

        @onready var lines: VBoxContainer = $Lines


        func _ready() -> void:
            Audio.play_music("forest")


        func _process(delta: float) -> void:
            lines.position.y -= SCROLL_SPEED * delta
            if lines.position.y + lines.size.y < 0.0:
                _back_to_menu()


        func _unhandled_input(event: InputEvent) -> void:
            if event.is_action_pressed("ui_cancel") or event.is_action_pressed("ui_accept"):
                _back_to_menu()


        func _back_to_menu() -> void:
            get_tree().change_scene_to_file("res://scenes/menus/main_menu.tscn")
        """, True)
    s = Scene()
    script, theme = s.res("Script", "res://scenes/menus/credits.gd"), s.res("Theme", "res://resources/themes/main_theme.tres")
    s.node('name="Credits" type="Control"', "layout_mode = 3", "anchors_preset = 15", f"theme = {theme}", f"script = {script}")
    s.node('name="Lines" type="VBoxContainer" parent="."', "offset_left = 220.0", "offset_top = 360.0")
    for i, line in enumerate(["Lantern Hollow", "", "Design and code", "The Hollow Team", "", "Thanks for playing!"]):
        s.node(f'name="Line{i + 1}" type="Label" parent="Lines"', f'text = "{line}"', "horizontal_alignment = 1")
    t.add("scenes/menus/credits.tscn", s.text())

    # --- levels
    t.add("scenes/levels/level.gd", """
        extends Node2D

        @export var level_id := 1
        @export var level_name := ""
        @export_file("*.tscn") var next_level := ""
        @export var music := "forest"
        @export var dark := false
        @export var oil_per_second := 2.5

        @onready var exit_area: Area2D = $Exit


        func _ready() -> void:
            GameState.current_level = level_id
            Audio.play_music(music)
            exit_area.body_entered.connect(_on_exit_body_entered)


        func _process(delta: float) -> void:
            if dark:
                GameState.burn_oil(oil_per_second * delta)


        func _on_exit_body_entered(body: Node2D) -> void:
            if not body is Player:
                return
            GameState.complete_level()
            if next_level.is_empty():
                get_tree().change_scene_to_file("res://scenes/menus/credits.tscn")
            else:
                get_tree().change_scene_to_file(next_level)
        """, True)
    for n in range(1, len(GODOT_LEVELS) + 1):
        t.add(f"scenes/levels/level_{n:02d}.tscn", godot_level(n, wrong_case and n == GODOT_BAD_LEVEL))

    # --- art and audio
    for p in ["player/player_sheet", "player/lantern_glow", "enemies/bat", "enemies/slime", "enemies/spider",
              "enemies/skeleton", "enemies/bone", "pickups/coin", "pickups/heart", "pickups/lantern_oil", "pickups/key",
              "props/door", "props/sign", "tiles/forest_tiles", "tiles/cave_tiles", "ui/hud_frame", "ui/heart_full",
              "ui/heart_empty", "ui/logo"]:
        t.add(f"art/{p}.png", png)
    for p in ["sfx/coin", "sfx/jump", "sfx/hurt", "sfx/key", "sfx/door", "sfx/enemy_die", "music/forest", "music/cave"]:
        t.add(f"audio/{p}.wav", wav)
    t.add(".gitignore", ".godot/\n/builds/\n*.translation\n")
    return t


def make_godot() -> None:
    task = TASKS / "godot-export-check"
    godot_project(wrong_case=True).write(task / "project")
    sol = Tree()
    sol.add(f"scenes/levels/level_{GODOT_BAD_LEVEL:02d}.tscn", godot_level(GODOT_BAD_LEVEL))
    sol.write(task / "solution")


# ================================================================ Unity: one duplicate GUID

UNITY_SCRIPTS = {
    "Core/GameManager.cs": """
        using UnityEngine;
        using UnityEngine.SceneManagement;

        namespace Ironvale.Core
        {
            public class GameManager : MonoBehaviour
            {
                public static GameManager Instance { get; private set; }

                [SerializeField] private string firstLevel = "Level01";
                [SerializeField] private float respawnDelay = 2f;

                public int Gold { get; private set; }

                private void Awake()
                {
                    if (Instance != null) { Destroy(gameObject); return; }
                    Instance = this;
                    DontDestroyOnLoad(gameObject);
                }

                public void AddGold(int amount) => Gold += amount;

                public void StartNewGame()
                {
                    Gold = 0;
                    SceneManager.LoadScene(firstLevel);
                }

                public void PlayerDied() => Invoke(nameof(ReloadLevel), respawnDelay);

                private void ReloadLevel() => SceneManager.LoadScene(SceneManager.GetActiveScene().buildIndex);
            }
        }
        """,
    "Core/SaveService.cs": """
        using System.IO;
        using UnityEngine;

        namespace Ironvale.Core
        {
            [System.Serializable]
            public class SaveData
            {
                public int gold;
                public string lastLevel;
                public string[] inventory;
            }

            public static class SaveService
            {
                private static string SavePath => Path.Combine(Application.persistentDataPath, "save.json");

                public static void Save(SaveData data) => File.WriteAllText(SavePath, JsonUtility.ToJson(data));

                public static bool TryLoad(out SaveData data)
                {
                    data = null;
                    if (!File.Exists(SavePath)) return false;
                    data = JsonUtility.FromJson<SaveData>(File.ReadAllText(SavePath));
                    return data != null;
                }
            }
        }
        """,
    "Core/AudioManager.cs": """
        using UnityEngine;

        namespace Ironvale.Core
        {
            public class AudioManager : MonoBehaviour
            {
                public static AudioManager Instance { get; private set; }

                [SerializeField] private AudioSource musicSource;
                [SerializeField] private AudioSource sfxSource;

                private void Awake() => Instance = this;

                public void PlaySfx(AudioClip clip, float volume = 1f)
                {
                    if (clip != null) sfxSource.PlayOneShot(clip, volume);
                }

                public void PlayMusic(AudioClip clip)
                {
                    if (musicSource.clip == clip) return;
                    musicSource.clip = clip;
                    musicSource.Play();
                }
            }
        }
        """,
    "Player/PlayerController.cs": """
        using UnityEngine;

        namespace Ironvale.Player
        {
            [RequireComponent(typeof(CharacterController))]
            public class PlayerController : MonoBehaviour
            {
                [SerializeField] private float moveSpeed = 5f;
                [SerializeField] private float turnSpeed = 720f;
                [SerializeField] private Combat.Weapon weapon;

                private CharacterController controller;

                private void Awake() => controller = GetComponent<CharacterController>();

                private void Update()
                {
                    var input = new Vector3(Input.GetAxisRaw("Horizontal"), 0f, Input.GetAxisRaw("Vertical"));
                    if (input.sqrMagnitude > 1f) input.Normalize();
                    controller.SimpleMove(input * moveSpeed);
                    if (input != Vector3.zero)
                    {
                        var target = Quaternion.LookRotation(input);
                        transform.rotation = Quaternion.RotateTowards(transform.rotation, target, turnSpeed * Time.deltaTime);
                    }
                    if (Input.GetButtonDown("Fire1") && weapon != null) weapon.TryAttack();
                }
            }
        }
        """,
    "Player/PlayerInventory.cs": """
        using System.Collections.Generic;
        using UnityEngine;
        using Ironvale.Items;

        namespace Ironvale.Player
        {
            public class PlayerInventory : MonoBehaviour
            {
                [SerializeField] private int capacity = 12;
                [SerializeField] private List<ItemDefinition> items = new List<ItemDefinition>();

                public event System.Action Changed;
                public IReadOnlyList<ItemDefinition> Items => items;

                public bool TryAdd(ItemDefinition item)
                {
                    if (items.Count >= capacity) return false;
                    items.Add(item);
                    Changed?.Invoke();
                    return true;
                }

                public bool Remove(ItemDefinition item)
                {
                    bool removed = items.Remove(item);
                    if (removed) Changed?.Invoke();
                    return removed;
                }
            }
        }
        """,
    "Combat/Health.cs": """
        using UnityEngine;
        using UnityEngine.Events;

        namespace Ironvale.Combat
        {
            public class Health : MonoBehaviour
            {
                [SerializeField] private int maxHealth = 10;
                [SerializeField] private UnityEvent onDeath = new UnityEvent();

                public int Current { get; private set; }
                public int Max => maxHealth;
                public event System.Action<int, int> Changed;

                private void Awake() => Current = maxHealth;

                public void TakeDamage(int amount)
                {
                    if (Current <= 0) return;
                    Current = Mathf.Max(Current - amount, 0);
                    Changed?.Invoke(Current, maxHealth);
                    if (Current == 0) onDeath.Invoke();
                }

                public void Heal(int amount)
                {
                    Current = Mathf.Min(Current + amount, maxHealth);
                    Changed?.Invoke(Current, maxHealth);
                }
            }
        }
        """,
    "Combat/Weapon.cs": """
        using UnityEngine;

        namespace Ironvale.Combat
        {
            public class Weapon : MonoBehaviour
            {
                [SerializeField] private int damage = 2;
                [SerializeField] private float cooldown = 0.6f;
                [SerializeField] private float range = 1.5f;
                [SerializeField] private Projectile projectilePrefab;
                [SerializeField] private Transform muzzle;
                [SerializeField] private LayerMask targets;

                private float nextAttack;

                public float Range => projectilePrefab != null ? 12f : range;

                public bool TryAttack()
                {
                    if (Time.time < nextAttack) return false;
                    nextAttack = Time.time + cooldown;
                    if (projectilePrefab != null)
                    {
                        var p = Instantiate(projectilePrefab, muzzle.position, muzzle.rotation);
                        p.Launch(damage, targets);
                        return true;
                    }
                    foreach (var hit in Physics.OverlapSphere(transform.position + transform.forward * range * 0.5f, range * 0.5f, targets))
                    {
                        if (hit.TryGetComponent(out Health health)) health.TakeDamage(damage);
                    }
                    return true;
                }
            }
        }
        """,
    "Combat/Projectile.cs": """
        using UnityEngine;

        namespace Ironvale.Combat
        {
            [RequireComponent(typeof(Rigidbody))]
            public class Projectile : MonoBehaviour
            {
                [SerializeField] private float speed = 14f;
                [SerializeField] private float lifetime = 3f;

                private int damage;
                private LayerMask targets;

                public void Launch(int amount, LayerMask mask)
                {
                    damage = amount;
                    targets = mask;
                    GetComponent<Rigidbody>().linearVelocity = transform.forward * speed;
                    Destroy(gameObject, lifetime);
                }

                private void OnTriggerEnter(Collider other)
                {
                    if ((targets.value & (1 << other.gameObject.layer)) == 0) return;
                    if (other.TryGetComponent(out Health health)) health.TakeDamage(damage);
                    Destroy(gameObject);
                }
            }
        }
        """,
    "Combat/DamageZone.cs": """
        using UnityEngine;

        namespace Ironvale.Combat
        {
            public class DamageZone : MonoBehaviour
            {
                [SerializeField] private int damagePerTick = 1;
                [SerializeField] private float tickInterval = 0.5f;

                private float nextTick;

                private void OnTriggerStay(Collider other)
                {
                    if (Time.time < nextTick) return;
                    if (!other.TryGetComponent(out Health health)) return;
                    nextTick = Time.time + tickInterval;
                    health.TakeDamage(damagePerTick);
                }
            }
        }
        """,
    "AI/EnemyBrain.cs": """
        using UnityEngine;
        using UnityEngine.AI;

        namespace Ironvale.AI
        {
            [RequireComponent(typeof(NavMeshAgent))]
            public class EnemyBrain : MonoBehaviour
            {
                [SerializeField] private float sightRange = 8f;
                [SerializeField] private LayerMask sightBlockers;

                public NavMeshAgent Agent { get; private set; }
                public Transform Target { get; private set; }

                private EnemyBehaviour[] behaviours;

                private void Awake()
                {
                    Agent = GetComponent<NavMeshAgent>();
                    behaviours = GetComponents<EnemyBehaviour>();
                }

                private void Start()
                {
                    var player = GameObject.FindWithTag("Player");
                    if (player != null) Target = player.transform;
                }

                private void Update()
                {
                    bool seesTarget = CanSee(Target);
                    foreach (var b in behaviours) b.Tick(this, seesTarget);
                }

                public bool CanSee(Transform t)
                {
                    if (t == null) return false;
                    var to = t.position - transform.position;
                    return to.magnitude <= sightRange && !Physics.Raycast(transform.position + Vector3.up, to.normalized, to.magnitude, sightBlockers);
                }
            }
        }
        """,
    "AI/EnemyBehaviour.cs": """
        using UnityEngine;

        namespace Ironvale.AI
        {
            public abstract class EnemyBehaviour : MonoBehaviour
            {
                public abstract void Tick(EnemyBrain brain, bool seesTarget);
            }
        }
        """,
    "AI/PatrolBehaviour.cs": """
        using UnityEngine;

        namespace Ironvale.AI
        {
            public class PatrolBehaviour : EnemyBehaviour
            {
                [SerializeField] private Transform[] patrolPoints;
                [SerializeField] private float waitTime = 1.5f;
                [SerializeField] private float walkSpeed = 2f;

                private int index;
                private float waitUntil;

                public override void Tick(EnemyBrain brain, bool seesTarget)
                {
                    if (seesTarget || patrolPoints == null || patrolPoints.Length == 0) return;
                    brain.Agent.speed = walkSpeed;
                    if (brain.Agent.pathPending || brain.Agent.remainingDistance > 0.2f) return;
                    if (waitUntil == 0f) waitUntil = Time.time + waitTime;
                    if (Time.time < waitUntil) return;
                    waitUntil = 0f;
                    index = (index + 1) % patrolPoints.Length;
                    brain.Agent.SetDestination(patrolPoints[index].position);
                }
            }
        }
        """,
    # A teammate copied PatrolBehaviour.cs in the file explorer, .meta and all, then edited it.
    "AI/GuardBehaviour.cs": """
        using UnityEngine;

        namespace Ironvale.AI
        {
            public class GuardBehaviour : EnemyBehaviour
            {
                [SerializeField] private Transform guardPost;
                [SerializeField] private float alertRadius = 6f;
                [SerializeField] private float returnSpeed = 2.5f;

                public override void Tick(EnemyBrain brain, bool seesTarget)
                {
                    if (seesTarget || guardPost == null) return;
                    if (Vector3.Distance(transform.position, guardPost.position) < 0.3f)
                    {
                        transform.rotation = Quaternion.Slerp(transform.rotation, guardPost.rotation, Time.deltaTime * 4f);
                        return;
                    }
                    brain.Agent.speed = returnSpeed;
                    brain.Agent.SetDestination(guardPost.position);
                }

                private void OnDrawGizmosSelected()
                {
                    Gizmos.color = Color.yellow;
                    Gizmos.DrawWireSphere(guardPost != null ? guardPost.position : transform.position, alertRadius);
                }
            }
        }
        """,
    "AI/ChaseBehaviour.cs": """
        using UnityEngine;
        using Ironvale.Combat;

        namespace Ironvale.AI
        {
            public class ChaseBehaviour : EnemyBehaviour
            {
                [SerializeField] private float runSpeed = 4f;
                [SerializeField] private float giveUpAfter = 3f;
                [SerializeField] private Weapon weapon;

                private float lostSightAt = -1f;

                public override void Tick(EnemyBrain brain, bool seesTarget)
                {
                    if (brain.Target == null) return;
                    if (seesTarget) lostSightAt = -1f;
                    else if (lostSightAt < 0f) lostSightAt = Time.time;
                    if (!seesTarget && Time.time - lostSightAt > giveUpAfter) return;

                    brain.Agent.speed = runSpeed;
                    brain.Agent.SetDestination(brain.Target.position);
                    if (weapon != null && Vector3.Distance(transform.position, brain.Target.position) <= weapon.Range)
                        weapon.TryAttack();
                }
            }
        }
        """,
    "Items/ItemDefinition.cs": """
        using UnityEngine;

        namespace Ironvale.Items
        {
            [CreateAssetMenu(menuName = "Ironvale/Item")]
            public class ItemDefinition : ScriptableObject
            {
                public string displayName;
                [TextArea] public string description;
                public Sprite icon;
                public int value = 1;
                public int healAmount;
            }
        }
        """,
    "Items/Pickup.cs": """
        using UnityEngine;
        using Ironvale.Core;
        using Ironvale.Player;

        namespace Ironvale.Items
        {
            public class Pickup : MonoBehaviour
            {
                [SerializeField] private ItemDefinition item;
                [SerializeField] private int gold;
                [SerializeField] private AudioClip pickupSound;

                private void OnTriggerEnter(Collider other)
                {
                    if (!other.CompareTag("Player")) return;
                    if (item != null && !other.GetComponent<PlayerInventory>().TryAdd(item)) return;
                    if (gold > 0) GameManager.Instance.AddGold(gold);
                    AudioManager.Instance.PlaySfx(pickupSound);
                    Destroy(gameObject);
                }
            }
        }
        """,
    "UI/HealthBar.cs": """
        using UnityEngine;
        using UnityEngine.UI;
        using Ironvale.Combat;

        namespace Ironvale.UI
        {
            public class HealthBar : MonoBehaviour
            {
                [SerializeField] private Health health;
                [SerializeField] private Image fill;

                private void OnEnable() => health.Changed += OnChanged;
                private void OnDisable() => health.Changed -= OnChanged;

                private void OnChanged(int current, int max) => fill.fillAmount = (float)current / max;
            }
        }
        """,
    "UI/InventoryPanel.cs": """
        using UnityEngine;
        using UnityEngine.UI;
        using Ironvale.Player;

        namespace Ironvale.UI
        {
            public class InventoryPanel : MonoBehaviour
            {
                [SerializeField] private PlayerInventory inventory;
                [SerializeField] private Image[] slots;

                private void OnEnable()
                {
                    inventory.Changed += Refresh;
                    Refresh();
                }

                private void OnDisable() => inventory.Changed -= Refresh;

                private void Refresh()
                {
                    for (int i = 0; i < slots.Length; i++)
                    {
                        bool used = i < inventory.Items.Count;
                        slots[i].enabled = used;
                        if (used) slots[i].sprite = inventory.Items[i].icon;
                    }
                }
            }
        }
        """,
    "UI/PauseMenu.cs": """
        using UnityEngine;
        using UnityEngine.SceneManagement;

        namespace Ironvale.UI
        {
            public class PauseMenu : MonoBehaviour
            {
                [SerializeField] private GameObject panel;

                private void Update()
                {
                    if (Input.GetKeyDown(KeyCode.Escape)) Toggle();
                }

                public void Toggle()
                {
                    bool open = !panel.activeSelf;
                    panel.SetActive(open);
                    Time.timeScale = open ? 0f : 1f;
                }

                public void QuitToMenu()
                {
                    Time.timeScale = 1f;
                    SceneManager.LoadScene("MainMenu");
                }
            }
        }
        """,
}
UNITY_ORIGINAL = "Assets/Scripts/AI/PatrolBehaviour.cs"
UNITY_COPY = "Assets/Scripts/AI/GuardBehaviour.cs"

MONO_META = """fileFormatVersion: 2
guid: {guid}
MonoImporter:
  externalObjects: {{}}
  serializedVersion: 2
  defaultReferences: []
  executionOrder: 0
  icon: {{instanceID: 0}}
  userData:
  assetBundleName:
  assetBundleVariant:
"""
FOLDER_META = """fileFormatVersion: 2
guid: {guid}
folderAsset: yes
DefaultImporter:
  externalObjects: {{}}
  userData:
  assetBundleName:
  assetBundleVariant:
"""
NATIVE_META = """fileFormatVersion: 2
guid: {guid}
NativeFormatImporter:
  externalObjects: {{}}
  mainObjectFileID: {main}
  userData:
  assetBundleName:
  assetBundleVariant:
"""
PREFAB_META = """fileFormatVersion: 2
guid: {guid}
PrefabImporter:
  externalObjects: {{}}
  userData:
  assetBundleName:
  assetBundleVariant:
"""
SCENE_META = """fileFormatVersion: 2
guid: {guid}
DefaultImporter:
  externalObjects: {{}}
  userData:
  assetBundleName:
  assetBundleVariant:
"""
YAML_HEAD = "%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n"


def unity_ref(path: str, file_id: int = 11500000, kind: int = 3) -> str:
    return f"{{fileID: {file_id}, guid: {guid('unity:' + path)}, type: {kind}}}"


def unity_prefab(name: str, components: list[tuple[str, list[str]]], material: str | None = None, layer: int = 0,
                 tag: str = "Untagged") -> str:
    """components: (script path, or '!u!<class id> <Type>' for a built-in component; serialized field lines)."""
    extra = 2 if material else 0
    go, tr = 1000, 1001
    comp_ids = [1002 + i for i in range(len(components) + extra)]
    out = [YAML_HEAD + f"--- !u!1 &{go}\nGameObject:\n  m_ObjectHideFlags: 0\n  serializedVersion: 6\n  m_Component:\n"
           + "".join(f"  - component: {{fileID: {c}}}\n" for c in [tr] + comp_ids)
           + f"  m_Layer: {layer}\n  m_Name: {name}\n  m_TagString: {tag}\n  m_IsActive: 1\n"]
    out.append(f"--- !u!4 &{tr}\nTransform:\n  m_GameObject: {{fileID: {go}}}\n  m_LocalRotation: {{x: 0, y: 0, z: 0, w: 1}}\n"
               "  m_LocalPosition: {x: 0, y: 0, z: 0}\n  m_LocalScale: {x: 1, y: 1, z: 1}\n  m_Children: []\n"
               "  m_Father: {fileID: 0}\n")
    if material:
        out.append(f"--- !u!33 &{comp_ids[0]}\nMeshFilter:\n  m_GameObject: {{fileID: {go}}}\n"
                   "  m_Mesh: {fileID: 10208, guid: 0000000000000000e000000000000000, type: 0}\n")
        out.append(f"--- !u!23 &{comp_ids[1]}\nMeshRenderer:\n  m_GameObject: {{fileID: {go}}}\n  m_Enabled: 1\n"
                   f"  m_Materials:\n  - {unity_ref(material, 2100000, 2)}\n")
    for cid, (script, fields) in zip(comp_ids[extra:], components):
        if script.startswith("!u!"):
            cls, kind = script[3:].split(" ", 1)
            out.append(f"--- !u!{cls} &{cid}\n{kind}:\n  m_GameObject: {{fileID: {go}}}\n" + "".join(f"  {f}\n" for f in fields))
        else:
            out.append(f"--- !u!114 &{cid}\nMonoBehaviour:\n  m_ObjectHideFlags: 0\n  m_GameObject: {{fileID: {go}}}\n"
                       f"  m_Enabled: 1\n  m_Script: {unity_ref(script)}\n  m_Name: \n"
                       + "".join(f"  {f}\n" for f in fields))
    return "".join(out)


def unity_scene(instances: list[tuple[str, tuple[int, int, int]]], managers: bool) -> str:
    out = [YAML_HEAD + "--- !u!29 &1\nOcclusionCullingSettings:\n  m_ObjectHideFlags: 0\n  serializedVersion: 2\n"
           "--- !u!104 &2\nRenderSettings:\n  m_ObjectHideFlags: 0\n  serializedVersion: 10\n  m_Fog: 0\n"
           "  m_AmbientSkyColor: {r: 0.21, g: 0.23, b: 0.27, a: 1}\n"]
    fid = 100
    if managers:
        out.append(f"--- !u!1 &{fid}\nGameObject:\n  m_Component:\n  - component: {{fileID: {fid + 1}}}\n"
                   f"  - component: {{fileID: {fid + 2}}}\n  - component: {{fileID: {fid + 3}}}\n"
                   f"  - component: {{fileID: {fid + 4}}}\n  - component: {{fileID: {fid + 5}}}\n  m_Name: Managers\n")
        out.append(f"--- !u!4 &{fid + 1}\nTransform:\n  m_GameObject: {{fileID: {fid}}}\n  m_LocalPosition: {{x: 0, y: 0, z: 0}}\n")
        out.append(f"--- !u!114 &{fid + 2}\nMonoBehaviour:\n  m_GameObject: {{fileID: {fid}}}\n  m_Enabled: 1\n"
                   f"  m_Script: {unity_ref('Assets/Scripts/Core/GameManager.cs')}\n  firstLevel: Level01\n  respawnDelay: 2\n")
        out.append(f"--- !u!114 &{fid + 3}\nMonoBehaviour:\n  m_GameObject: {{fileID: {fid}}}\n  m_Enabled: 1\n"
                   f"  m_Script: {unity_ref('Assets/Scripts/Core/AudioManager.cs')}\n  musicSource: {{fileID: {fid + 4}}}\n"
                   f"  sfxSource: {{fileID: {fid + 5}}}\n")
        # AudioManager dereferences both sources, so they must be assigned: only the planted bugs may throw.
        for src, loop in ((fid + 4, 1), (fid + 5, 0)):
            out.append(f"--- !u!82 &{src}\nAudioSource:\n  m_GameObject: {{fileID: {fid}}}\n  m_Enabled: 1\n"
                       f"  m_PlayOnAwake: 0\n  Loop: {loop}\n")
        fid += 10
    for prefab, (x, _, z) in instances:
        target = f"{{fileID: 1001, guid: {guid('unity:' + prefab)}, type: 3}}"
        out.append(f"--- !u!1001 &{fid}\nPrefabInstance:\n  m_ObjectHideFlags: 0\n  serializedVersion: 2\n  m_Modification:\n"
                   f"    m_Modifications:\n    - target: {target}\n      propertyPath: m_LocalPosition.x\n      value: {x}\n"
                   f"      objectReference: {{fileID: 0}}\n    - target: {target}\n      propertyPath: m_LocalPosition.z\n"
                   f"      value: {z}\n      objectReference: {{fileID: 0}}\n  m_SourcePrefab: {unity_ref(prefab, 100100000)}\n")
        fid += 1
    return "".join(out)


def unity_project(duplicate: bool) -> Tree:
    t = Tree()
    assets: dict[str, tuple[str, str]] = {}  # path -> (content, meta template)

    for rel, code in UNITY_SCRIPTS.items():
        assets[f"Assets/Scripts/{rel}"] = (code, MONO_META)
    for name, (r, g, b) in (("Ground", (0.35, 0.4, 0.3)), ("Player", (0.2, 0.45, 0.8)), ("Enemy", (0.75, 0.2, 0.2)),
                            ("Arrow", (0.55, 0.4, 0.25))):
        assets[f"Assets/Materials/{name}.mat"] = (
            YAML_HEAD + f"--- !u!21 &2100000\nMaterial:\n  serializedVersion: 8\n  m_Name: {name}\n"
            "  m_Shader: {fileID: 46, guid: 0000000000000000f000000000000000, type: 0}\n"
            "  m_SavedProperties:\n    serializedVersion: 3\n    m_Colors:\n"
            f"    - _Color: {{r: {r}, g: {g}, b: {b}, a: 1}}\n", NATIVE_META.replace("{main}", "2100000"))
    item = "Assets/Scripts/Items/ItemDefinition.cs"
    for name, desc, value, heal in (("HealthPotion", "Restores 5 health.", 10, 5), ("IronKey", "Opens the iron gate.", 0, 0),
                                    ("Gem", "Worth a lot to the right buyer.", 50, 0)):
        assets[f"Assets/Data/Items/{name}.asset"] = (
            YAML_HEAD + f"--- !u!114 &11400000\nMonoBehaviour:\n  m_ObjectHideFlags: 0\n  m_Enabled: 1\n"
            f"  m_Script: {unity_ref(item)}\n  m_Name: {name}\n  displayName: {name}\n  description: {desc}\n"
            f"  icon: {{fileID: 0}}\n  value: {value}\n  healAmount: {heal}\n", NATIVE_META.replace("{main}", "11400000"))

    health = "Assets/Scripts/Combat/Health.cs"
    brain = "Assets/Scripts/AI/EnemyBrain.cs"
    weapon = "Assets/Scripts/Combat/Weapon.cs"
    chase = "Assets/Scripts/AI/ChaseBehaviour.cs"
    agent = ("!u!195 NavMeshAgent", ["m_Enabled: 1", "m_Radius: 0.4", "m_Speed: 3.5", "m_StoppingDistance: 0.2"])
    on_death = ["onDeath:", "  m_PersistentCalls:", "    m_Calls: []"]

    def weapon_fields(dmg, cooldown, rng_, projectile="{fileID: 0}", mask=128):
        # Weapon reads muzzle.position whenever it has a projectile, so a ranged weapon fires from its own
        # Transform (1001). An unassigned muzzle would be a second, unplanted exception.
        muzzle = "{fileID: 0}" if projectile == "{fileID: 0}" else "{fileID: 1001}"
        return [f"damage: {dmg}", f"cooldown: {cooldown}", f"range: {rng_}", f"projectilePrefab: {projectile}",
                f"muzzle: {muzzle}", "targets:", "  serializedVersion: 2", f"  m_Bits: {mask}"]

    prefabs = {
        "Player": unity_prefab("Player", [
            ("!u!143 CharacterController", ["m_Height: 2", "m_Radius: 0.4"]),
            ("Assets/Scripts/Player/PlayerController.cs", ["moveSpeed: 5", "turnSpeed: 720", "weapon: {fileID: 1008}"]),
            ("Assets/Scripts/Player/PlayerInventory.cs", ["capacity: 12", "items: []"]),
            (health, ["maxHealth: 20", *on_death]),
            (weapon, weapon_fields(3, 0.4, 1.6, mask=256)),
        ], "Assets/Materials/Player.mat", layer=7, tag="Player"),
        "Enemies/Grunt": unity_prefab("Grunt", [
            agent, (brain, ["sightRange: 8", "sightBlockers:", "  serializedVersion: 2", "  m_Bits: 1"]),
            (health, ["maxHealth: 6", *on_death]),
            (UNITY_ORIGINAL, ["patrolPoints: []", "waitTime: 1.5", "walkSpeed: 2"]),
            (chase, ["runSpeed: 4", "giveUpAfter: 3", "weapon: {fileID: 1009}"]),
            (weapon, weapon_fields(2, 0.8, 1.5)),
        ], "Assets/Materials/Enemy.mat", layer=8),
        "Enemies/Archer": unity_prefab("Archer", [
            agent, (brain, ["sightRange: 12", "sightBlockers:", "  serializedVersion: 2", "  m_Bits: 1"]),
            (health, ["maxHealth: 4", *on_death]),
            (UNITY_ORIGINAL, ["patrolPoints: []", "waitTime: 3", "walkSpeed: 1.5"]),
            (chase, ["runSpeed: 3.5", "giveUpAfter: 2", "weapon: {fileID: 1009}"]),
            (weapon, weapon_fields(2, 1.5, 1.5, unity_ref("Assets/Prefabs/Projectiles/Arrow.prefab", 1006))),
        ], "Assets/Materials/Enemy.mat", layer=8),
        "Enemies/Brute": unity_prefab("Brute", [
            agent, (brain, ["sightRange: 6", "sightBlockers:", "  serializedVersion: 2", "  m_Bits: 1"]),
            (health, ["maxHealth: 18", *on_death]),
            (chase, ["runSpeed: 3", "giveUpAfter: 6", "weapon: {fileID: 1008}"]),
            (weapon, weapon_fields(5, 1.6, 2)),
        ], "Assets/Materials/Enemy.mat", layer=8),
        "Projectiles/Arrow": unity_prefab("Arrow", [
            ("!u!54 Rigidbody", ["m_UseGravity: 0", "m_IsKinematic: 0"]),
            ("!u!136 CapsuleCollider", ["m_IsTrigger: 1", "m_Radius: 0.05", "m_Height: 0.6"]),
            ("Assets/Scripts/Combat/Projectile.cs", ["speed: 14", "lifetime: 3"]),
        ], "Assets/Materials/Arrow.mat"),
        "Pickups/HealthPotion": unity_prefab("HealthPotion", [
            ("!u!135 SphereCollider", ["m_IsTrigger: 1", "m_Radius: 0.5"]),
            ("Assets/Scripts/Items/Pickup.cs", [f"item: {unity_ref('Assets/Data/Items/HealthPotion.asset', 11400000, 2)}",
                                                "gold: 0", "pickupSound: {fileID: 0}"]),
        ]),
        "Pickups/GoldPile": unity_prefab("GoldPile", [
            ("!u!135 SphereCollider", ["m_IsTrigger: 1", "m_Radius: 0.5"]),
            ("Assets/Scripts/Items/Pickup.cs", ["item: {fileID: 0}", "gold: 25", "pickupSound: {fileID: 0}"]),
        ]),
        "Hazards/SpikeTrap": unity_prefab("SpikeTrap", [
            ("!u!65 BoxCollider", ["m_IsTrigger: 1", "m_Size: {x: 2, y: 0.5, z: 2}"]),
            ("Assets/Scripts/Combat/DamageZone.cs", ["damagePerTick: 2", "tickInterval: 0.5"]),
        ], "Assets/Materials/Ground.mat"),
        "UI/HUD": unity_prefab("HUD", [
            ("!u!223 Canvas", ["m_RenderMode: 0"]),
            ("Assets/Scripts/UI/HealthBar.cs", ["health: {fileID: 0}", "fill: {fileID: 0}"]),
            ("Assets/Scripts/UI/InventoryPanel.cs", ["inventory: {fileID: 0}", "slots: []"]),
            ("Assets/Scripts/UI/PauseMenu.cs", ["panel: {fileID: 0}"]),
        ], layer=5),
    }
    for name, text in prefabs.items():
        assets[f"Assets/Prefabs/{name}.prefab"] = (text, PREFAB_META)
    rng = random.Random(7)

    def spots(prefab: str, n: int) -> list[tuple[str, tuple[int, int, int]]]:
        return [(f"Assets/Prefabs/{prefab}.prefab", (rng.randrange(-20, 20), 0, rng.randrange(-20, 20))) for _ in range(n)]

    scenes = {
        "MainMenu": unity_scene([], managers=True),
        "Level01": unity_scene(spots("Player", 1) + spots("UI/HUD", 1) + spots("Enemies/Grunt", 3) + spots("Pickups/GoldPile", 4)
                               + spots("Pickups/HealthPotion", 1) + spots("Hazards/SpikeTrap", 2), managers=False),
        "Level02": unity_scene(spots("Player", 1) + spots("UI/HUD", 1) + spots("Enemies/Grunt", 2) + spots("Enemies/Archer", 3)
                               + spots("Enemies/Brute", 1) + spots("Pickups/GoldPile", 5) + spots("Pickups/HealthPotion", 2),
                               managers=False),
    }
    for name, text in scenes.items():
        assets[f"Assets/Scenes/{name}.unity"] = (text, SCENE_META)

    folders = set()
    for path, (content, meta) in assets.items():
        t.add(path, content)
        # the bug: the copy kept the original's .meta, so both scripts share one GUID
        seed = UNITY_ORIGINAL if duplicate and path == UNITY_COPY else path
        t.add(path + ".meta", meta.format(guid=guid("unity:" + seed)))
        parts = path.split("/")
        folders.update("/".join(parts[:i]) for i in range(2, len(parts)))
    for folder in sorted(folders):
        t.add(folder + ".meta", FOLDER_META.format(guid=guid("unity:" + folder)))
    t.add("ProjectSettings/ProjectVersion.txt", "m_EditorVersion: 6000.2.10f1\nm_EditorVersionWithRevision: 6000.2.10f1 (0000000000)\n")
    t.add("ProjectSettings/EditorSettings.asset", YAML_HEAD + "--- !u!159 &1\nEditorSettings:\n  m_ObjectHideFlags: 0\n"
          "  serializedVersion: 12\n  m_SerializationMode: 2\n  m_ExternalVersionControlSupport: Visible Meta Files\n")
    t.add("ProjectSettings/TagManager.asset", YAML_HEAD + "--- !u!78 &1\nTagManager:\n  serializedVersion: 2\n  tags: []\n"
          "  layers:\n  - Default\n  - TransparentFX\n  - Ignore Raycast\n  - \n  - Water\n  - UI\n  - \n  - Player\n  - Enemy\n")
    t.add("ProjectSettings/EditorBuildSettings.asset", YAML_HEAD + "--- !u!1045 &1\nEditorBuildSettings:\n  m_Scenes:\n"
          + "".join(f"  - enabled: 1\n    path: Assets/Scenes/{s}.unity\n    guid: {guid('unity:Assets/Scenes/' + s + '.unity')}\n"
                    for s in ("MainMenu", "Level01", "Level02")))
    t.add("Packages/manifest.json", """
        {
          "dependencies": {
            "com.unity.ai.navigation": "2.0.9",
            "com.unity.ugui": "2.0.0",
            "com.unity.modules.physics": "1.0.0",
            "com.unity.modules.audio": "1.0.0"
          }
        }
        """)
    t.add(".gitignore", "/[Ll]ibrary/\n/[Tt]emp/\n/[Oo]bj/\n/[Bb]uild/\n/[Bb]uilds/\n/[Ll]ogs/\n/[Uu]ser[Ss]ettings/\n*.csproj\n*.sln\n")
    return t


def make_unity() -> None:
    task = TASKS / "unity-references-broke"
    unity_project(duplicate=True).write(task / "project")
    sol = Tree()
    sol.add(UNITY_COPY + ".meta", MONO_META.format(guid=guid("unity:" + UNITY_COPY)))
    sol.write(task / "solution")


# ================================================================ Unity C#: legacy Input and ?. in an Input-System-only project

UCS_PAUSE = "Assets/Scripts/UI/PauseMenu.cs"
UCS_BAR = "Assets/Scripts/UI/WorldHealthBar.cs"

UCS_PLAYER = """
using UnityEngine;
using UnityEngine.InputSystem;

namespace Ironvale.Player
{
    [RequireComponent(typeof(CharacterController))]
    public class PlayerController : MonoBehaviour
    {
        [SerializeField] private float moveSpeed = 5f;
        [SerializeField] private float turnSpeed = 720f;
        [SerializeField] private Combat.Weapon weapon;
        [SerializeField] private InputActionReference move;
        [SerializeField] private InputActionReference attack;

        private CharacterController controller;

        private void Awake() => controller = GetComponent<CharacterController>();

        private void OnEnable()
        {
            move.action.Enable();
            attack.action.Enable();
        }

        private void OnDisable()
        {
            move.action.Disable();
            attack.action.Disable();
        }

        private void Update()
        {
            Vector2 stick = move.action.ReadValue<Vector2>();
            var input = new Vector3(stick.x, 0f, stick.y);
            if (input.sqrMagnitude > 1f) input.Normalize();
            controller.SimpleMove(input * moveSpeed);
            if (input != Vector3.zero)
            {
                var target = Quaternion.LookRotation(input);
                transform.rotation = Quaternion.RotateTowards(transform.rotation, target, turnSpeed * Time.deltaTime);
            }
            if (attack.action.WasPressedThisFrame() && weapon != null) weapon.TryAttack();
        }
    }
}
"""

UCS_PAUSE_BAD = """
using UnityEngine;
using UnityEngine.SceneManagement;

namespace Ironvale.UI
{
    public class PauseMenu : MonoBehaviour
    {
        [SerializeField] private GameObject panel;

        private void Update()
        {
            if (Input.GetKeyDown(KeyCode.Escape)) Toggle();
        }

        public void Toggle()
        {
            bool open = !panel.activeSelf;
            panel.SetActive(open);
            Time.timeScale = open ? 0f : 1f;
        }

        public void QuitToMenu()
        {
            Time.timeScale = 1f;
            SceneManager.LoadScene("MainMenu");
        }
    }
}
"""

UCS_PAUSE_FIXED = """
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;

namespace Ironvale.UI
{
    public class PauseMenu : MonoBehaviour
    {
        [SerializeField] private GameObject panel;

        private void Update()
        {
            bool escape = Keyboard.current != null && Keyboard.current.escapeKey.wasPressedThisFrame;
            bool start = Gamepad.current != null && Gamepad.current.startButton.wasPressedThisFrame;
            if (escape || start) Toggle();
        }

        public void Toggle()
        {
            bool open = !panel.activeSelf;
            panel.SetActive(open);
            Time.timeScale = open ? 0f : 1f;
        }

        public void QuitToMenu()
        {
            Time.timeScale = 1f;
            SceneManager.LoadScene("MainMenu");
        }
    }
}
"""

UCS_BAR_CODE = """
using UnityEngine;
using UnityEngine.UI;
using Ironvale.Combat;

namespace Ironvale.UI
{
    // Floating health bar over an enemy. The enemy prefab spawns one and calls Follow().
    public class WorldHealthBar : MonoBehaviour
    {
        [SerializeField] private Image fill;
        [SerializeField] private Vector3 offset = new Vector3(0f, 2.2f, 0f);

        private Health health;
        private Transform target;
        private Camera view;

        public void Follow(Health enemy)
        {
            health = enemy;
            target = enemy.transform;
            health.Changed += OnChanged;
        }

        private void Awake() => view = Camera.main;

        private void LateUpdate()
        {
{body}
        }

        private void OnChanged(int current, int max)
        {
            fill.fillAmount = (float)current / max;
            if (current > 0) return;
            health.Changed -= OnChanged;
            Destroy(gameObject, 0.5f);
        }
    }
}
"""
UCS_BAR_BAD = """\
            // the enemy object is destroyed when it dies; the bar fades out half a second later
            transform.position = (target?.position ?? transform.position) + offset;
            transform.forward = view.transform.forward;"""
UCS_BAR_FIXED = """\
            // the enemy object is destroyed when it dies; the bar fades out half a second later
            if (target != null) transform.position = target.position + offset;
            transform.forward = view.transform.forward;"""

UCS_PROJECT_SETTINGS = """\
%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!129 &1
PlayerSettings:
  m_ObjectHideFlags: 0
  serializedVersion: 28
  productGUID: 4e1c6b0b7f2a4d5c9a3e8f1d2c3b4a59
  AndroidProfiler: 0
  defaultScreenOrientation: 4
  companyName: Ironvale Games
  productName: Ironvale
  defaultCursor: {fileID: 0}
  cursorHotspot: {x: 0, y: 0}
  m_SplashScreenBackgroundColor: {r: 0.13, g: 0.17, b: 0.21, a: 1}
  m_ShowUnitySplashScreen: 1
  defaultScreenWidth: 1920
  defaultScreenHeight: 1080
  runInBackground: 1
  fullscreenMode: 1
  bundleVersion: 0.9.0
  scriptingBackend:
    Standalone: 1
  apiCompatibilityLevelPerPlatform: {}
  activeInputHandler: {handler}
  gpuSkinning: 1
  vsyncCount: 1
"""

UCS_CONTROLS = """\
{
    "name": "Controls",
    "maps": [
        {
            "name": "Gameplay",
            "id": "8f3c1a52-5b0e-4c55-9a4c-2f7d6c1e0a11",
            "actions": [
                {"name": "Move", "type": "Value", "id": "1b2f8e6a-3d4c-4a5b-8c9d-0e1f2a3b4c5d", "expectedControlType": "Vector2"},
                {"name": "Attack", "type": "Button", "id": "2c3a9f7b-4e5d-4b6c-9d0e-1f2a3b4c5d6e", "expectedControlType": "Button"}
            ],
            "bindings": [
                {"name": "WASD", "path": "2DVector", "action": "Move", "isComposite": true},
                {"name": "up", "path": "<Keyboard>/w", "action": "Move", "isPartOfComposite": true},
                {"name": "down", "path": "<Keyboard>/s", "action": "Move", "isPartOfComposite": true},
                {"name": "left", "path": "<Keyboard>/a", "action": "Move", "isPartOfComposite": true},
                {"name": "right", "path": "<Keyboard>/d", "action": "Move", "isPartOfComposite": true},
                {"path": "<Gamepad>/leftStick", "action": "Move"},
                {"path": "<Mouse>/leftButton", "action": "Attack"},
                {"path": "<Gamepad>/buttonWest", "action": "Attack"}
            ]
        }
    ]
}
"""


def unity_csharp_project(broken: bool) -> Tree:
    """The Unity project from unity-references-broke (without its duplicate GUID), moved to the Input System."""
    t = unity_project(duplicate=False)
    t.add("Assets/Scripts/Player/PlayerController.cs", UCS_PLAYER)
    t.add(UCS_PAUSE, UCS_PAUSE_BAD if broken else UCS_PAUSE_FIXED)
    t.add(UCS_BAR, UCS_BAR_CODE.replace("{body}", UCS_BAR_BAD if broken else UCS_BAR_FIXED))
    t.add(UCS_BAR + ".meta", MONO_META.format(guid=guid("unity:" + UCS_BAR)))
    t.add("Assets/Prefabs/UI/EnemyHealthBar.prefab", unity_prefab("EnemyHealthBar", [
        ("!u!223 Canvas", ["m_RenderMode: 2"]),
        (UCS_BAR, ["fill: {fileID: 0}", "offset: {x: 0, y: 2.2, z: 0}"]),
    ], layer=5))
    t.add("Assets/Prefabs/UI/EnemyHealthBar.prefab.meta", PREFAB_META.format(guid=guid("unity:Assets/Prefabs/UI/EnemyHealthBar.prefab")))
    t.add("Assets/Input/Controls.inputactions", UCS_CONTROLS)
    t.add("Assets/Input/Controls.inputactions.meta", NATIVE_META.replace("{main}", "11400000")
          .format(guid=guid("unity:Assets/Input/Controls.inputactions")))
    t.add("Assets/Input.meta", FOLDER_META.format(guid=guid("unity:Assets/Input")))
    t.add("ProjectSettings/ProjectSettings.asset", UCS_PROJECT_SETTINGS.replace("{handler}", "1"))
    t.add("Packages/manifest.json", """
        {
          "dependencies": {
            "com.unity.ai.navigation": "2.0.9",
            "com.unity.inputsystem": "1.14.2",
            "com.unity.ugui": "2.0.0",
            "com.unity.modules.physics": "1.0.0",
            "com.unity.modules.audio": "1.0.0"
          }
        }
        """)
    return t


def make_unity_csharp() -> None:
    task = TASKS / "unity-release-exceptions"
    unity_csharp_project(broken=True).write(task / "project")
    fixed = unity_csharp_project(broken=False)
    sol = Tree()
    for rel in (UCS_PAUSE, UCS_BAR):
        sol.files[rel] = fixed.files[rel]
    sol.write(task / "solution")


# ================================================================ Unity assemblies: a new asmdef that uses Assembly-CSharp code

ASM_AI = "Assets/Scripts/AI/Ironvale.AI.asmdef"
ASM_COMBAT = "Assets/Scripts/Combat/Ironvale.Combat.asmdef"
ASM_CORE = "Assets/Scripts/Core/Ironvale.Core.asmdef"
ASMDEF_META = """fileFormatVersion: 2
guid: {guid}
AssemblyDefinitionImporter:
  externalObjects: {{}}
  userData:
  assetBundleName:
  assetBundleVariant:
"""
# Health plays a hurt sound through AudioManager, so Combat needs Core: an asmdef for Combat alone
# still doesn't compile, and no checker can tell (asmdef_graph doesn't read types).
ASM_HEALTH_HURT = (
    ("using UnityEngine.Events;\n", "using UnityEngine.Events;\nusing Ironvale.Core;\n"),
    ("[SerializeField] private UnityEvent onDeath = new UnityEvent();\n",
     "[SerializeField] private UnityEvent onDeath = new UnityEvent();\n"
     "        [SerializeField] private AudioClip hurtSound;\n"),
    ("Changed?.Invoke(Current, maxHealth);\n            if (Current == 0)",
     "Changed?.Invoke(Current, maxHealth);\n"
     "            if (AudioManager.Instance != null) AudioManager.Instance.PlaySfx(hurtSound);\n"
     "            if (Current == 0)"),
)


def asmdef(name: str, references: list[str]) -> str:
    refs = ",\n".join(f'        "{r}"' for r in references)
    return ("{\n"
            f'    "name": "{name}",\n'
            f'    "rootNamespace": "{name}",\n'
            '    "references": [' + (f"\n{refs}\n    " if references else "") + "],\n"
            '    "includePlatforms": [],\n    "excludePlatforms": [],\n    "allowUnsafeCode": false,\n'
            '    "overrideReferences": false,\n    "precompiledReferences": [],\n    "autoReferenced": true,\n'
            '    "defineConstraints": [],\n    "versionDefines": [],\n    "noEngineReferences": false\n}\n')


def unity_assembly_project(fixed: bool) -> Tree:
    """The unity-references-broke project (without its duplicate GUID) where someone added a first asmdef, for the
    AI folder. ChaseBehaviour uses Combat's Weapon, which is still in Assembly-CSharp, and asmdef code can't see that."""
    t = unity_project(duplicate=False)
    health = "Assets/Scripts/Combat/Health.cs"
    code = t.files[health].decode("utf-8")
    for old, new in ASM_HEALTH_HURT:
        assert code.count(old) == 1, old
        code = code.replace(old, new)
    t.files[health] = code.encode("utf-8")
    t.add(ASM_AI, asmdef("Ironvale.AI", ["Ironvale.Combat"] if fixed else []))
    t.add(ASM_AI + ".meta", ASMDEF_META.format(guid=guid("unity:" + ASM_AI)))
    if fixed:
        t.add(ASM_COMBAT, asmdef("Ironvale.Combat", ["Ironvale.Core"]))
        t.add(ASM_CORE, asmdef("Ironvale.Core", []))
        for p in (ASM_COMBAT, ASM_CORE):
            t.add(p + ".meta", ASMDEF_META.format(guid=guid("unity:" + p)))
    return t


def make_unity_assemblies() -> None:
    task = TASKS / "unity-assembly-split"
    unity_assembly_project(fixed=False).write(task / "project")
    fixed = unity_assembly_project(fixed=True)
    sol = Tree()
    for rel in (ASM_AI, ASM_COMBAT, ASM_COMBAT + ".meta", ASM_CORE, ASM_CORE + ".meta"):
        sol.files[rel] = fixed.files[rel]
    sol.write(task / "solution")


# ================================================================ Unreal: one UObject the garbage collector frees

UE_MOD = "Emberfall"
UE_BAD_HEADER = f"Source/{UE_MOD}/Public/Combat/WeaponBase.h"

# (folder, class, header body, cpp body). Headers get the include guard, includes and UCLASS wrapper from
# ue_class(); bodies use 4-space indents that become tabs.
UE_CLASSES = {
    "EmberGameMode": ("Game", "AGameModeBase", "GameFramework/GameModeBase.h", """
    public:
        AEmberGameMode();

        void OnPlayerDied(AController* PlayerController);

    protected:
        UPROPERTY(EditDefaultsOnly, Category = "Rules")
        float RespawnDelay = 3.f;

        UPROPERTY(EditDefaultsOnly, Category = "Rules")
        int32 StartingLives = 3;

    private:
        FTimerHandle RespawnTimer;
    """, """
    #include "Game/EmberGameMode.h"
    #include "Characters/EmberCharacter.h"
    #include "Game/EmberPlayerController.h"
    #include "TimerManager.h"

    AEmberGameMode::AEmberGameMode()
    {
        DefaultPawnClass = AEmberCharacter::StaticClass();
        PlayerControllerClass = AEmberPlayerController::StaticClass();
    }

    void AEmberGameMode::OnPlayerDied(AController* PlayerController)
    {
        if (!PlayerController)
        {
            return;
        }
        FTimerDelegate Respawn = FTimerDelegate::CreateWeakLambda(this, [this, PlayerController]()
        {
            RestartPlayer(PlayerController);
        });
        GetWorldTimerManager().SetTimer(RespawnTimer, Respawn, RespawnDelay, false);
    }
    """),
    "EmberGameInstance": ("Game", "UGameInstance", "Engine/GameInstance.h", """
    public:
        virtual void Init() override;

        UFUNCTION(BlueprintCallable, Category = "Save")
        void SaveProgress();

        UFUNCTION(BlueprintCallable, Category = "Save")
        void LoadProgress();

        UEmberSaveGame* GetSave() const { return CurrentSave; }

    private:
        UPROPERTY()
        TObjectPtr<UEmberSaveGame> CurrentSave;

        static const FString SlotName;
    """, """
    #include "Game/EmberGameInstance.h"
    #include "Game/EmberSaveGame.h"
    #include "Kismet/GameplayStatics.h"

    const FString UEmberGameInstance::SlotName = TEXT("Slot0");

    void UEmberGameInstance::Init()
    {
        Super::Init();
        LoadProgress();
    }

    void UEmberGameInstance::SaveProgress()
    {
        if (CurrentSave)
        {
            UGameplayStatics::SaveGameToSlot(CurrentSave, SlotName, 0);
        }
    }

    void UEmberGameInstance::LoadProgress()
    {
        CurrentSave = Cast<UEmberSaveGame>(UGameplayStatics::LoadGameFromSlot(SlotName, 0));
        if (!CurrentSave)
        {
            CurrentSave = Cast<UEmberSaveGame>(UGameplayStatics::CreateSaveGameObject(UEmberSaveGame::StaticClass()));
        }
    }
    """),
    "EmberSaveGame": ("Game", "USaveGame", "GameFramework/SaveGame.h", """
    public:
        UPROPERTY(SaveGame)
        int32 Gold = 0;

        UPROPERTY(SaveGame)
        FName LastCheckpoint;

        UPROPERTY(SaveGame)
        TArray<FName> UnlockedWeapons;

        UPROPERTY(SaveGame)
        TMap<FName, int32> ItemCounts;
    """, """
    #include "Game/EmberSaveGame.h"
    """),
    "EmberPlayerController": ("Game", "APlayerController", "GameFramework/PlayerController.h", """
    protected:
        virtual void BeginPlay() override;
        virtual void SetupInputComponent() override;

        UPROPERTY(EditDefaultsOnly, Category = "Input")
        TObjectPtr<UInputMappingContext> DefaultMapping;

        UPROPERTY(EditDefaultsOnly, Category = "Input")
        TObjectPtr<UInputAction> PauseAction;

        UPROPERTY(EditDefaultsOnly, Category = "UI")
        TSubclassOf<UEmberHUDWidget> HUDClass;

    private:
        void TogglePause();

        UPROPERTY()
        TObjectPtr<UEmberHUDWidget> HUD;
    """, """
    #include "Game/EmberPlayerController.h"
    #include "EnhancedInputComponent.h"
    #include "EnhancedInputSubsystems.h"
    #include "UI/EmberHUDWidget.h"

    void AEmberPlayerController::BeginPlay()
    {
        Super::BeginPlay();
        if (UEnhancedInputLocalPlayerSubsystem* Input = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer()))
        {
            Input->AddMappingContext(DefaultMapping, 0);
        }
        if (IsLocalController() && HUDClass)
        {
            HUD = CreateWidget<UEmberHUDWidget>(this, HUDClass);
            HUD->AddToViewport();
        }
    }

    void AEmberPlayerController::SetupInputComponent()
    {
        Super::SetupInputComponent();
        if (UEnhancedInputComponent* Enhanced = Cast<UEnhancedInputComponent>(InputComponent))
        {
            Enhanced->BindAction(PauseAction, ETriggerEvent::Started, this, &AEmberPlayerController::TogglePause);
        }
    }

    void AEmberPlayerController::TogglePause()
    {
        SetPause(!IsPaused());
    }
    """),
    "EmberCharacter": ("Characters", "ACharacter", "GameFramework/Character.h", """
    public:
        AEmberCharacter();

        UHealthComponent* GetHealth() const { return Health; }
        UInventoryComponent* GetInventory() const { return Inventory; }

    protected:
        virtual void BeginPlay() override;
        virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;

        void Move(const FInputActionValue& Value);
        void Look(const FInputActionValue& Value);
        void Attack();

        UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
        TObjectPtr<USpringArmComponent> CameraBoom;

        UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
        TObjectPtr<UCameraComponent> FollowCamera;

        UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Stats")
        TObjectPtr<UHealthComponent> Health;

        UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Items")
        TObjectPtr<UInventoryComponent> Inventory;

        UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Effects")
        TObjectPtr<UStatusEffectComponent> StatusEffects;

        UPROPERTY(EditDefaultsOnly, Category = "Combat")
        TSubclassOf<AWeaponBase> StartingWeapon;

        UPROPERTY(Transient)
        TObjectPtr<AWeaponBase> EquippedWeapon;

        UPROPERTY(EditDefaultsOnly, Category = "Input")
        TObjectPtr<UInputAction> MoveAction;

        UPROPERTY(EditDefaultsOnly, Category = "Input")
        TObjectPtr<UInputAction> LookAction;

        UPROPERTY(EditDefaultsOnly, Category = "Input")
        TObjectPtr<UInputAction> AttackAction;
    """, """
    #include "Characters/EmberCharacter.h"
    #include "Camera/CameraComponent.h"
    #include "Combat/WeaponBase.h"
    #include "Components/HealthComponent.h"
    #include "Components/InventoryComponent.h"
    #include "Components/StatusEffectComponent.h"
    #include "EnhancedInputComponent.h"
    #include "GameFramework/SpringArmComponent.h"
    #include "InputActionValue.h"

    AEmberCharacter::AEmberCharacter()
    {
        CameraBoom = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraBoom"));
        CameraBoom->SetupAttachment(RootComponent);
        CameraBoom->TargetArmLength = 450.f;
        CameraBoom->bUsePawnControlRotation = true;
        FollowCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
        FollowCamera->SetupAttachment(CameraBoom);
        Health = CreateDefaultSubobject<UHealthComponent>(TEXT("Health"));
        Inventory = CreateDefaultSubobject<UInventoryComponent>(TEXT("Inventory"));
        StatusEffects = CreateDefaultSubobject<UStatusEffectComponent>(TEXT("StatusEffects"));
    }

    void AEmberCharacter::BeginPlay()
    {
        Super::BeginPlay();
        if (StartingWeapon)
        {
            FActorSpawnParameters Params;
            Params.Owner = this;
            Params.Instigator = this;
            EquippedWeapon = GetWorld()->SpawnActor<AWeaponBase>(StartingWeapon, GetActorTransform(), Params);
            EquippedWeapon->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("hand_r"));
        }
    }

    void AEmberCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
    {
        Super::SetupPlayerInputComponent(PlayerInputComponent);
        UEnhancedInputComponent* Enhanced = CastChecked<UEnhancedInputComponent>(PlayerInputComponent);
        Enhanced->BindAction(MoveAction, ETriggerEvent::Triggered, this, &AEmberCharacter::Move);
        Enhanced->BindAction(LookAction, ETriggerEvent::Triggered, this, &AEmberCharacter::Look);
        Enhanced->BindAction(AttackAction, ETriggerEvent::Started, this, &AEmberCharacter::Attack);
    }

    void AEmberCharacter::Move(const FInputActionValue& Value)
    {
        const FVector2D Axis = Value.Get<FVector2D>();
        const FRotator Yaw(0.f, GetControlRotation().Yaw, 0.f);
        AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::X), Axis.Y);
        AddMovementInput(FRotationMatrix(Yaw).GetUnitAxis(EAxis::Y), Axis.X);
    }

    void AEmberCharacter::Look(const FInputActionValue& Value)
    {
        const FVector2D Axis = Value.Get<FVector2D>();
        AddControllerYawInput(Axis.X);
        AddControllerPitchInput(Axis.Y);
    }

    void AEmberCharacter::Attack()
    {
        if (EquippedWeapon && !Health->IsDead())
        {
            EquippedWeapon->Fire();
        }
    }
    """),
    "EnemyBase": ("Characters", "ACharacter", "GameFramework/Character.h", """
    public:
        AEnemyBase();

        UBehaviorTree* GetBehaviorTree() const { return BehaviorTree; }
        AActor* GetCurrentTarget() const { return CurrentTarget.Get(); }
        void SetCurrentTarget(AActor* NewTarget) { CurrentTarget = NewTarget; }

    protected:
        virtual void BeginPlay() override;

        UFUNCTION()
        void HandleDeath(AActor* Killer);

        UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Stats")
        TObjectPtr<UHealthComponent> Health;

        UPROPERTY(EditDefaultsOnly, Category = "AI")
        TObjectPtr<UBehaviorTree> BehaviorTree;

        UPROPERTY(EditDefaultsOnly, Category = "Combat")
        TSubclassOf<AWeaponBase> WeaponClass;

        UPROPERTY(Transient)
        TObjectPtr<AWeaponBase> Weapon;

        UPROPERTY(EditDefaultsOnly, Category = "Loot")
        TArray<TObjectPtr<UItemData>> LootTable;

        UPROPERTY(Transient)
        UMaterialInstanceDynamic* HitFlashMaterial = nullptr;

    private:
        // the player can die or leave; a weak pointer reads as null then
        TWeakObjectPtr<AActor> CurrentTarget;
    """, """
    #include "Characters/EnemyBase.h"
    #include "AI/EnemyAIController.h"
    #include "Combat/WeaponBase.h"
    #include "Components/HealthComponent.h"
    #include "Items/PickupBase.h"
    #include "Items/ItemData.h"

    AEnemyBase::AEnemyBase()
    {
        Health = CreateDefaultSubobject<UHealthComponent>(TEXT("Health"));
        AIControllerClass = AEnemyAIController::StaticClass();
        AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
    }

    void AEnemyBase::BeginPlay()
    {
        Super::BeginPlay();
        Health->OnDied.AddDynamic(this, &AEnemyBase::HandleDeath);
        HitFlashMaterial = GetMesh()->CreateDynamicMaterialInstance(0);
        if (WeaponClass)
        {
            FActorSpawnParameters Params;
            Params.Owner = this;
            Params.Instigator = this;
            Weapon = GetWorld()->SpawnActor<AWeaponBase>(WeaponClass, GetActorTransform(), Params);
            Weapon->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("hand_r"));
        }
    }

    void AEnemyBase::HandleDeath(AActor* Killer)
    {
        if (LootTable.Num() > 0)
        {
            UItemData* Drop = LootTable[FMath::RandRange(0, LootTable.Num() - 1)];
            APickupBase::SpawnFor(GetWorld(), Drop, GetActorLocation());
        }
        if (Weapon)
        {
            Weapon->Destroy();
        }
        SetLifeSpan(2.f);
    }
    """),
    "EnemyAIController": ("AI", "AAIController", "AIController.h", """
    public:
        AEnemyAIController();

    protected:
        virtual void OnPossess(APawn* InPawn) override;

        UFUNCTION()
        void OnTargetPerceived(AActor* Actor, FAIStimulus Stimulus);

        UPROPERTY(VisibleAnywhere, Category = "AI")
        TObjectPtr<UAIPerceptionComponent> Perception;

        UPROPERTY(EditDefaultsOnly, Category = "AI")
        FName TargetKey = TEXT("Target");
    """, """
    #include "AI/EnemyAIController.h"
    #include "BehaviorTree/BlackboardComponent.h"
    #include "Characters/EnemyBase.h"
    #include "Perception/AIPerceptionComponent.h"

    AEnemyAIController::AEnemyAIController()
    {
        Perception = CreateDefaultSubobject<UAIPerceptionComponent>(TEXT("Perception"));
    }

    void AEnemyAIController::OnPossess(APawn* InPawn)
    {
        Super::OnPossess(InPawn);
        Perception->OnTargetPerceptionUpdated.AddDynamic(this, &AEnemyAIController::OnTargetPerceived);
        if (AEnemyBase* Enemy = Cast<AEnemyBase>(InPawn))
        {
            RunBehaviorTree(Enemy->GetBehaviorTree());
        }
    }

    void AEnemyAIController::OnTargetPerceived(AActor* Actor, FAIStimulus Stimulus)
    {
        AEnemyBase* Enemy = Cast<AEnemyBase>(GetPawn());
        if (!Enemy || !Actor || !Actor->ActorHasTag(TEXT("Player")))
        {
            return;
        }
        AActor* NewTarget = Stimulus.WasSuccessfullySensed() ? Actor : nullptr;
        Enemy->SetCurrentTarget(NewTarget);
        GetBlackboardComponent()->SetValueAsObject(TargetKey, NewTarget);
    }
    """),
    "BTTask_Attack": ("AI", "UBTTaskNode", "BehaviorTree/BTTaskNode.h", """
    public:
        UBTTask_Attack();

        virtual EBTNodeResult::Type ExecuteTask(UBehaviorTreeComponent& OwnerComp, uint8* NodeMemory) override;

    protected:
        UPROPERTY(EditAnywhere, Category = "Attack")
        float MaxRange = 180.f;
    """, """
    #include "AI/BTTask_Attack.h"
    #include "AIController.h"
    #include "Characters/EnemyBase.h"
    #include "Combat/WeaponBase.h"

    UBTTask_Attack::UBTTask_Attack()
    {
        NodeName = TEXT("Attack Target");
    }

    EBTNodeResult::Type UBTTask_Attack::ExecuteTask(UBehaviorTreeComponent& OwnerComp, uint8* NodeMemory)
    {
        AEnemyBase* Enemy = Cast<AEnemyBase>(OwnerComp.GetAIOwner()->GetPawn());
        AActor* Target = Enemy ? Enemy->GetCurrentTarget() : nullptr;
        if (!Target || Enemy->GetDistanceTo(Target) > MaxRange)
        {
            return EBTNodeResult::Failed;
        }
        TArray<AActor*> Attached;
        Enemy->GetAttachedActors(Attached);
        for (AActor* Child : Attached)
        {
            if (AWeaponBase* Weapon = Cast<AWeaponBase>(Child))
            {
                Weapon->Fire();
                return EBTNodeResult::Succeeded;
            }
        }
        return EBTNodeResult::Failed;
    }
    """),
    "HealthComponent": ("Components", "UActorComponent", "Components/ActorComponent.h", """
    public:
        UHealthComponent();

        void ApplyDamage(float Amount, AActor* Instigator);
        void Heal(float Amount);
        bool IsDead() const { return Current <= 0.f; }
        float GetFraction() const { return Max > 0.f ? Current / Max : 0.f; }

        UPROPERTY(BlueprintAssignable, Category = "Health")
        FOnHealthChanged OnHealthChanged;

        UPROPERTY(BlueprintAssignable, Category = "Health")
        FOnDied OnDied;

    protected:
        virtual void BeginPlay() override;

        UPROPERTY(EditDefaultsOnly, Category = "Health")
        float Max = 100.f;

        UPROPERTY(VisibleInstanceOnly, Category = "Health")
        float Current = 0.f;
    """, """
    #include "Components/HealthComponent.h"

    UHealthComponent::UHealthComponent()
    {
        PrimaryComponentTick.bCanEverTick = false;
    }

    void UHealthComponent::BeginPlay()
    {
        Super::BeginPlay();
        Current = Max;
    }

    void UHealthComponent::ApplyDamage(float Amount, AActor* Instigator)
    {
        if (IsDead() || Amount <= 0.f)
        {
            return;
        }
        Current = FMath::Max(Current - Amount, 0.f);
        OnHealthChanged.Broadcast(Current, Max);
        if (IsDead())
        {
            OnDied.Broadcast(Instigator);
        }
    }

    void UHealthComponent::Heal(float Amount)
    {
        if (!IsDead())
        {
            Current = FMath::Min(Current + Amount, Max);
            OnHealthChanged.Broadcast(Current, Max);
        }
    }
    """),
    "InventoryComponent": ("Components", "UActorComponent", "Components/ActorComponent.h", """
    public:
        bool AddItem(UItemData* Item, int32 Count = 1);
        bool RemoveItem(UItemData* Item, int32 Count = 1);
        int32 CountOf(const UItemData* Item) const;

        UPROPERTY(BlueprintAssignable, Category = "Inventory")
        FOnInventoryChanged OnInventoryChanged;

    protected:
        UPROPERTY(EditDefaultsOnly, Category = "Inventory")
        int32 Capacity = 24;

        UPROPERTY(VisibleInstanceOnly, Category = "Inventory")
        TMap<TObjectPtr<UItemData>, int32> Items;
    """, """
    #include "Components/InventoryComponent.h"
    #include "Items/ItemData.h"

    bool UInventoryComponent::AddItem(UItemData* Item, int32 Count)
    {
        if (!Item || Count <= 0 || (!Items.Contains(Item) && Items.Num() >= Capacity))
        {
            return false;
        }
        Items.FindOrAdd(Item) += Count;
        OnInventoryChanged.Broadcast();
        return true;
    }

    bool UInventoryComponent::RemoveItem(UItemData* Item, int32 Count)
    {
        int32* Have = Items.Find(Item);
        if (!Have || *Have < Count)
        {
            return false;
        }
        *Have -= Count;
        if (*Have == 0)
        {
            Items.Remove(Item);
        }
        OnInventoryChanged.Broadcast();
        return true;
    }

    int32 UInventoryComponent::CountOf(const UItemData* Item) const
    {
        const int32* Have = Items.Find(Item);
        return Have ? *Have : 0;
    }
    """),
    "StatusEffectComponent": ("Components", "UActorComponent", "Components/ActorComponent.h", """
    public:
        UStatusEffectComponent();

        void Apply(const FStatusEffectSpec& Spec);
        bool Has(FName EffectName) const;

        virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

    protected:
        UPROPERTY(VisibleInstanceOnly, Category = "Effects")
        TArray<FStatusEffectSpec> Active;
    """, """
    #include "Components/StatusEffectComponent.h"
    #include "Components/HealthComponent.h"

    UStatusEffectComponent::UStatusEffectComponent()
    {
        PrimaryComponentTick.bCanEverTick = true;
    }

    void UStatusEffectComponent::Apply(const FStatusEffectSpec& Spec)
    {
        for (FStatusEffectSpec& Existing : Active)
        {
            if (Existing.Name == Spec.Name)
            {
                Existing.TimeLeft = FMath::Max(Existing.TimeLeft, Spec.Duration);
                return;
            }
        }
        FStatusEffectSpec& Added = Active.Add_GetRef(Spec);
        Added.TimeLeft = Spec.Duration;
    }

    bool UStatusEffectComponent::Has(FName EffectName) const
    {
        return Active.ContainsByPredicate([EffectName](const FStatusEffectSpec& S) { return S.Name == EffectName; });
    }

    void UStatusEffectComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
    {
        Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
        UHealthComponent* Health = GetOwner()->FindComponentByClass<UHealthComponent>();
        for (int32 i = Active.Num() - 1; i >= 0; --i)
        {
            FStatusEffectSpec& Effect = Active[i];
            if (Health && Effect.DamagePerSecond > 0.f)
            {
                Health->ApplyDamage(Effect.DamagePerSecond * DeltaTime, nullptr);
            }
            Effect.TimeLeft -= DeltaTime;
            if (Effect.TimeLeft <= 0.f)
            {
                Active.RemoveAt(i);
            }
        }
    }
    """),
    "DamageModel": ("Combat", "UObject", "UObject/Object.h", """
    public:
        // Final damage after crits, armor and the target's status effects.
        virtual float Compute(float BaseDamage, const AActor* Target, bool& bOutCritical) const;

    protected:
        UPROPERTY(EditDefaultsOnly, Category = "Damage")
        float CritChance = 0.1f;

        UPROPERTY(EditDefaultsOnly, Category = "Damage")
        float CritMultiplier = 2.f;

        UPROPERTY(EditDefaultsOnly, Category = "Damage")
        float BurningBonus = 0.25f;
    """, """
    #include "Combat/DamageModel.h"
    #include "Components/StatusEffectComponent.h"

    float UDamageModel::Compute(float BaseDamage, const AActor* Target, bool& bOutCritical) const
    {
        bOutCritical = FMath::FRand() < CritChance;
        float Damage = bOutCritical ? BaseDamage * CritMultiplier : BaseDamage;
        if (const UStatusEffectComponent* Effects = Target ? Target->FindComponentByClass<UStatusEffectComponent>() : nullptr)
        {
            if (Effects->Has(TEXT("Burning")))
            {
                Damage *= 1.f + BurningBonus;
            }
        }
        return Damage;
    }
    """),
    "WeaponBase": ("Combat", "AActor", "GameFramework/Actor.h", """
    public:
        AWeaponBase();

        void Fire();
        bool CanFire() const;

    protected:
        virtual void BeginPlay() override;

        void DealDamage(AActor* Victim, const FVector& HitLocation);

        UPROPERTY(VisibleAnywhere, Category = "Weapon")
        TObjectPtr<USkeletalMeshComponent> Mesh;

        UPROPERTY(EditDefaultsOnly, Category = "Weapon")
        float BaseDamage = 20.f;

        UPROPERTY(EditDefaultsOnly, Category = "Weapon")
        float Cooldown = 0.6f;

        UPROPERTY(EditDefaultsOnly, Category = "Weapon")
        float Reach = 220.f;

        UPROPERTY(EditDefaultsOnly, Category = "Weapon")
        TSubclassOf<UDamageModel> DamageModelClass;

        UPROPERTY(EditDefaultsOnly, Category = "Weapon")
        TSubclassOf<AProjectileBase> ProjectileClass;

        UPROPERTY(EditDefaultsOnly, Category = "Weapon")
        FStatusEffectSpec OnHitEffect;

        UPROPERTY(EditDefaultsOnly, Category = "Effects")
        TObjectPtr<UNiagaraSystem> HitEffect;

        UPROPERTY(EditDefaultsOnly, Category = "Effects")
        TObjectPtr<USoundBase> SwingSound;

        {damage_model}

    private:
        float LastFireTime = -1000.f;
    """, """
    #include "Combat/WeaponBase.h"
    #include "Combat/DamageModel.h"
    #include "Combat/ProjectileBase.h"
    #include "Components/HealthComponent.h"
    #include "Components/StatusEffectComponent.h"
    #include "Engine/OverlapResult.h"
    #include "Kismet/GameplayStatics.h"
    #include "NiagaraFunctionLibrary.h"

    AWeaponBase::AWeaponBase()
    {
        Mesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Mesh"));
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        RootComponent = Mesh;
        DamageModelClass = UDamageModel::StaticClass();
    }

    void AWeaponBase::BeginPlay()
    {
        Super::BeginPlay();
        // one damage model per weapon, so designers can give a weapon its own crit rules
        DamageModel = NewObject<UDamageModel>(this, DamageModelClass);
    }

    bool AWeaponBase::CanFire() const
    {
        return GetWorld()->GetTimeSeconds() - LastFireTime >= Cooldown;
    }

    void AWeaponBase::Fire()
    {
        if (!CanFire())
        {
            return;
        }
        LastFireTime = GetWorld()->GetTimeSeconds();
        UGameplayStatics::PlaySoundAtLocation(this, SwingSound, GetActorLocation());
        if (ProjectileClass)
        {
            FActorSpawnParameters Params;
            Params.Owner = this;
            Params.Instigator = GetInstigator();
            GetWorld()->SpawnActor<AProjectileBase>(ProjectileClass, Mesh->GetSocketTransform(TEXT("Muzzle")), Params);
            return;
        }
        TArray<FOverlapResult> Hits;
        const FVector Center = GetActorLocation() + GetActorForwardVector() * Reach * 0.5f;
        GetWorld()->OverlapMultiByChannel(Hits, Center, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(Reach * 0.5f));
        for (const FOverlapResult& Hit : Hits)
        {
            AActor* Victim = Hit.GetActor();
            if (Victim && Victim != GetOwner())
            {
                DealDamage(Victim, Victim->GetActorLocation());
            }
        }
    }

    void AWeaponBase::DealDamage(AActor* Victim, const FVector& HitLocation)
    {
        UHealthComponent* Health = Victim->FindComponentByClass<UHealthComponent>();
        if (!Health)
        {
            return;
        }
        bool bCritical = false;
        const float Damage = DamageModel->Compute(BaseDamage, Victim, bCritical);
        Health->ApplyDamage(Damage, GetOwner());
        if (UStatusEffectComponent* Effects = Victim->FindComponentByClass<UStatusEffectComponent>())
        {
            if (!OnHitEffect.Name.IsNone())
            {
                Effects->Apply(OnHitEffect);
            }
        }
        UNiagaraFunctionLibrary::SpawnSystemAtLocation(this, HitEffect, HitLocation);
    }
    """),
    "ProjectileBase": ("Combat", "AActor", "GameFramework/Actor.h", """
    public:
        AProjectileBase();

    protected:
        virtual void BeginPlay() override;

        UFUNCTION()
        void OnHit(UPrimitiveComponent* HitComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse,
                   const FHitResult& Hit);

        UPROPERTY(VisibleAnywhere, Category = "Projectile")
        TObjectPtr<USphereComponent> Collision;

        UPROPERTY(VisibleAnywhere, Category = "Projectile")
        TObjectPtr<UProjectileMovementComponent> Movement;

        UPROPERTY(EditDefaultsOnly, Category = "Projectile")
        float Damage = 15.f;

        UPROPERTY(EditDefaultsOnly, Category = "Projectile")
        float LifeSeconds = 4.f;
    """, """
    #include "Combat/ProjectileBase.h"
    #include "Components/HealthComponent.h"
    #include "Components/SphereComponent.h"
    #include "GameFramework/ProjectileMovementComponent.h"

    AProjectileBase::AProjectileBase()
    {
        Collision = CreateDefaultSubobject<USphereComponent>(TEXT("Collision"));
        Collision->InitSphereRadius(8.f);
        Collision->SetCollisionProfileName(TEXT("Projectile"));
        RootComponent = Collision;
        Movement = CreateDefaultSubobject<UProjectileMovementComponent>(TEXT("Movement"));
        Movement->InitialSpeed = 2400.f;
        Movement->MaxSpeed = 2400.f;
        Movement->ProjectileGravityScale = 0.2f;
    }

    void AProjectileBase::BeginPlay()
    {
        Super::BeginPlay();
        SetLifeSpan(LifeSeconds);
        Collision->OnComponentHit.AddDynamic(this, &AProjectileBase::OnHit);
    }

    void AProjectileBase::OnHit(UPrimitiveComponent* HitComp, AActor* OtherActor, UPrimitiveComponent* OtherComp,
                                FVector NormalImpulse, const FHitResult& Hit)
    {
        if (OtherActor && OtherActor != GetInstigator())
        {
            if (UHealthComponent* Health = OtherActor->FindComponentByClass<UHealthComponent>())
            {
                Health->ApplyDamage(Damage, GetInstigator());
            }
        }
        Destroy();
    }
    """),
    "ItemData": ("Items", "UPrimaryDataAsset", "Engine/DataAsset.h", """
    public:
        UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Item")
        FText DisplayName;

        UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Item")
        FText Description;

        UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Item")
        TSoftObjectPtr<UTexture2D> Icon;

        UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Item")
        TObjectPtr<UStaticMesh> PickupMesh;

        UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Item")
        int32 MaxStack = 99;

        UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Item")
        float HealAmount = 0.f;

        virtual FPrimaryAssetId GetPrimaryAssetId() const override;
    """, """
    #include "Items/ItemData.h"

    FPrimaryAssetId UItemData::GetPrimaryAssetId() const
    {
        return FPrimaryAssetId(TEXT("Item"), GetFName());
    }
    """),
    "PickupBase": ("Items", "AActor", "GameFramework/Actor.h", """
    public:
        APickupBase();

        static APickupBase* SpawnFor(UWorld* World, UItemData* Item, const FVector& Location);

    protected:
        UFUNCTION()
        void OnOverlap(UPrimitiveComponent* Comp, AActor* Other, UPrimitiveComponent* OtherComp, int32 BodyIndex, bool bSweep,
                       const FHitResult& Sweep);

        UPROPERTY(VisibleAnywhere, Category = "Pickup")
        TObjectPtr<USphereComponent> Trigger;

        UPROPERTY(VisibleAnywhere, Category = "Pickup")
        TObjectPtr<UStaticMeshComponent> Mesh;

        UPROPERTY(EditAnywhere, Category = "Pickup")
        TObjectPtr<UItemData> Item;
    """, """
    #include "Items/PickupBase.h"
    #include "Characters/EmberCharacter.h"
    #include "Components/InventoryComponent.h"
    #include "Components/SphereComponent.h"
    #include "Items/ItemData.h"

    APickupBase::APickupBase()
    {
        Trigger = CreateDefaultSubobject<USphereComponent>(TEXT("Trigger"));
        Trigger->InitSphereRadius(60.f);
        Trigger->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
        RootComponent = Trigger;
        Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
        Mesh->SetupAttachment(Trigger);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Trigger->OnComponentBeginOverlap.AddDynamic(this, &APickupBase::OnOverlap);
    }

    APickupBase* APickupBase::SpawnFor(UWorld* World, UItemData* Item, const FVector& Location)
    {
        APickupBase* Pickup = World->SpawnActor<APickupBase>(Location, FRotator::ZeroRotator);
        if (Pickup)
        {
            Pickup->Item = Item;
            Pickup->Mesh->SetStaticMesh(Item ? Item->PickupMesh : nullptr);
        }
        return Pickup;
    }

    void APickupBase::OnOverlap(UPrimitiveComponent* Comp, AActor* Other, UPrimitiveComponent* OtherComp, int32 BodyIndex,
                                bool bSweep, const FHitResult& Sweep)
    {
        AEmberCharacter* Player = Cast<AEmberCharacter>(Other);
        if (Player && Item && Player->GetInventory()->AddItem(Item))
        {
            Destroy();
        }
    }
    """),
    "EmberHUDWidget": ("UI", "UUserWidget", "Blueprint/UserWidget.h", """
    protected:
        virtual void NativeConstruct() override;

        UFUNCTION()
        void OnHealthChanged(float Current, float Max);

        UPROPERTY(meta = (BindWidget))
        TObjectPtr<UProgressBar> HealthBar;

        UPROPERTY(meta = (BindWidget))
        TObjectPtr<UTextBlock> GoldText;

        UPROPERTY(meta = (BindWidgetAnim), Transient)
        TObjectPtr<UWidgetAnimation> DamageFlash;
    """, """
    #include "UI/EmberHUDWidget.h"
    #include "Animation/WidgetAnimation.h"
    #include "Characters/EmberCharacter.h"
    #include "Components/HealthComponent.h"
    #include "Components/ProgressBar.h"
    #include "Components/TextBlock.h"

    void UEmberHUDWidget::NativeConstruct()
    {
        Super::NativeConstruct();
        if (AEmberCharacter* Player = Cast<AEmberCharacter>(GetOwningPlayerPawn()))
        {
            Player->GetHealth()->OnHealthChanged.AddDynamic(this, &UEmberHUDWidget::OnHealthChanged);
        }
    }

    void UEmberHUDWidget::OnHealthChanged(float Current, float Max)
    {
        HealthBar->SetPercent(Max > 0.f ? Current / Max : 0.f);
        PlayAnimation(DamageFlash);
    }
    """),
}

UE_FORWARD = {  # forward declarations each header needs
    "EmberGameInstance": ["UEmberSaveGame"], "EmberPlayerController": ["UInputMappingContext", "UInputAction", "UEmberHUDWidget"],
    "EmberCharacter": ["USpringArmComponent", "UCameraComponent", "UHealthComponent", "UInventoryComponent",
                       "UStatusEffectComponent", "AWeaponBase", "UInputAction", "struct FInputActionValue"],
    "EnemyBase": ["UHealthComponent", "UBehaviorTree", "AWeaponBase", "UItemData", "UMaterialInstanceDynamic"],
    "EnemyAIController": ["UAIPerceptionComponent"], "InventoryComponent": ["UItemData"],
    "WeaponBase": ["UDamageModel", "AProjectileBase", "UNiagaraSystem", "USoundBase"],
    "ProjectileBase": ["USphereComponent", "UProjectileMovementComponent"], "ItemData": ["UTexture2D", "UStaticMesh"],
    "PickupBase": ["USphereComponent", "UItemData"], "EmberHUDWidget": ["UProgressBar", "UTextBlock", "UWidgetAnimation"],
}
UE_EXTRA_INCLUDES = {"EnemyAIController": ['"Perception/AIPerceptionTypes.h"'],
                     "StatusEffectComponent": ['"Components/StatusEffectSpec.h"'],
                     "WeaponBase": ['"Components/StatusEffectSpec.h"']}
UE_PRELUDE = {  # delegate declarations before the class
    "HealthComponent": ["DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnHealthChanged, float, Current, float, Max);",
                        "DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnDied, AActor*, Killer);"],
    "InventoryComponent": ["DECLARE_DYNAMIC_MULTICAST_DELEGATE(FOnInventoryChanged);"],
}
UE_SPECIFIERS = {"HealthComponent": "ClassGroup = (Ember), meta = (BlueprintSpawnableComponent)",
                 "InventoryComponent": "ClassGroup = (Ember), meta = (BlueprintSpawnableComponent)",
                 "StatusEffectComponent": "ClassGroup = (Ember), meta = (BlueprintSpawnableComponent)",
                 "DamageModel": "Blueprintable", "ItemData": "BlueprintType", "EmberHUDWidget": "Abstract"}
UE_DAMAGE_MODEL_BAD = "UDamageModel* DamageModel = nullptr;"
UE_DAMAGE_MODEL_FIXED = "UPROPERTY(Transient)\n    TObjectPtr<UDamageModel> DamageModel;"


def ue_prefix(base: str) -> str:
    return base[0] if base[0] in "AU" else "U"


def ue_class(name: str, broken: bool) -> tuple[str, str, str, str]:
    folder, base, base_include, body, cpp = UE_CLASSES[name]
    cls = ue_prefix(base) + name
    api = UE_MOD.upper() + "_API"
    body = textwrap.dedent(body).strip("\n")
    body = body.replace("{damage_model}", UE_DAMAGE_MODEL_BAD if broken else UE_DAMAGE_MODEL_FIXED)
    lines = ["#pragma once", "", '#include "CoreMinimal.h"', f'#include "{base_include}"']
    lines += [f"#include {inc}" for inc in UE_EXTRA_INCLUDES.get(name, [])]
    lines += [f'#include "{name}.generated.h"', ""]
    if name in UE_FORWARD:
        lines += [(f if f.startswith("struct ") else f"class {f}") + ";" for f in UE_FORWARD[name]] + [""]
    if name in UE_PRELUDE:
        lines += UE_PRELUDE[name] + [""]
    lines += [f"UCLASS({UE_SPECIFIERS.get(name, '')})", f"class {api} {cls} : public {base}", "{",
              "    GENERATED_BODY()", ""]
    lines += body.split("\n")
    lines += ["};", ""]
    header = tabs("\n".join(lines))
    cpp = tabs(textwrap.dedent(cpp).lstrip("\n"))
    return (f"Source/{UE_MOD}/Public/{folder}/{name}.h", header, f"Source/{UE_MOD}/Private/{folder}/{name}.cpp", cpp)


def unreal_project(broken: bool) -> Tree:
    t = Tree()
    t.add(f"{UE_MOD}.uproject", """
        {
        	"FileVersion": 3,
        	"EngineAssociation": "5.6",
        	"Category": "",
        	"Description": "Emberfall: a third-person action game",
        	"Modules": [
        		{
        			"Name": "Emberfall",
        			"Type": "Runtime",
        			"LoadingPhase": "Default",
        			"AdditionalDependencies": ["Engine", "AIModule", "UMG"]
        		}
        	],
        	"Plugins": [
        		{"Name": "EnhancedInput", "Enabled": true},
        		{"Name": "Niagara", "Enabled": true},
        		{"Name": "ModelingToolsEditorMode", "Enabled": true, "TargetAllowList": ["Editor"]}
        	]
        }
        """)
    for target, kind in ((UE_MOD, "Game"), (UE_MOD + "Editor", "Editor")):
        t.add(f"Source/{target}.Target.cs", f"""
            using UnrealBuildTool;

            public class {target}Target : TargetRules
            {{
                public {target}Target(TargetInfo Target) : base(Target)
                {{
                    Type = TargetType.{kind};
                    DefaultBuildSettings = BuildSettingsVersion.Latest;
                    IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
                    ExtraModuleNames.Add("{UE_MOD}");
                }}
            }}
            """, indent_tabs=True)
    t.add(f"Source/{UE_MOD}/{UE_MOD}.Build.cs", f"""
        using UnrealBuildTool;

        public class {UE_MOD} : ModuleRules
        {{
            public {UE_MOD}(ReadOnlyTargetRules Target) : base(Target)
            {{
                PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
                PublicIncludePaths.Add(ModuleDirectory + "/Public");
                PublicDependencyModuleNames.AddRange(new string[] {{
                    "Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "AIModule", "GameplayTasks",
                    "NavigationSystem", "UMG", "Niagara"
                }});
                PrivateDependencyModuleNames.AddRange(new string[] {{ "Slate", "SlateCore" }});
            }}
        }}
        """, indent_tabs=True)
    t.add(f"Source/{UE_MOD}/Public/{UE_MOD}.h", '#pragma once\n\n#include "CoreMinimal.h"\n\nDECLARE_LOG_CATEGORY_EXTERN(LogEmber, Log, All);\n')
    t.add(f"Source/{UE_MOD}/Private/{UE_MOD}.cpp", f'#include "{UE_MOD}.h"\n#include "Modules/ModuleManager.h"\n\n'
          f'IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, {UE_MOD}, "{UE_MOD}");\n\nDEFINE_LOG_CATEGORY(LogEmber);\n')
    t.add(f"Source/{UE_MOD}/Public/Components/StatusEffectSpec.h", """
        #pragma once

        #include "CoreMinimal.h"
        #include "StatusEffectSpec.generated.h"

        USTRUCT(BlueprintType)
        struct FStatusEffectSpec
        {
            GENERATED_BODY()

            UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Effect")
            FName Name;

            UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Effect")
            float Duration = 3.f;

            UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Effect")
            float DamagePerSecond = 0.f;

            UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Effect")
            float SpeedMultiplier = 1.f;

            UPROPERTY(Transient)
            float TimeLeft = 0.f;
        };
        """, indent_tabs=True)
    for name in UE_CLASSES:
        h, header, c, cpp = ue_class(name, broken)
        t.add(h, header)
        t.add(c, cpp)
    t.add("Config/DefaultEngine.ini", """
        [/Script/EngineSettings.GameMapsSettings]
        GameDefaultMap=/Game/Maps/Ashlands.Ashlands
        EditorStartupMap=/Game/Maps/Ashlands.Ashlands
        GlobalDefaultGameMode=/Script/Emberfall.EmberGameMode
        GameInstanceClass=/Script/Emberfall.EmberGameInstance

        [/Script/Engine.RendererSettings]
        r.DefaultFeature.AutoExposure=False
        r.Lumen.HardwareRayTracing=False

        [/Script/Engine.CollisionProfile]
        +Profiles=(Name="Projectile",CollisionEnabled=QueryOnly,ObjectTypeName="Projectile",CustomResponses=((Channel="Pawn",Response=ECR_Block)))
        """)
    t.add("Config/DefaultGame.ini", """
        [/Script/EngineSettings.GeneralProjectSettings]
        ProjectName=Emberfall
        ProjectVersion=0.7.0

        [/Script/Engine.AssetManagerSettings]
        +PrimaryAssetTypesToScan=(PrimaryAssetType="Item",AssetBaseClass="/Script/Emberfall.ItemData",bHasBlueprintClasses=False,Directories=((Path="/Game/Items")))
        """)
    t.add("Config/DefaultInput.ini", """
        [/Script/Engine.InputSettings]
        DefaultPlayerInputClass=/Script/EnhancedInput.EnhancedPlayerInput
        DefaultInputComponentClass=/Script/EnhancedInput.EnhancedInputComponent
        """)
    for asset in ("Maps/Ashlands.umap", "Maps/Emberkeep.umap", "Characters/BP_EmberCharacter.uasset",
                  "Characters/BP_Ashling.uasset", "Characters/BP_CinderBrute.uasset", "AI/BT_Melee.uasset",
                  "AI/BB_Enemy.uasset", "Weapons/BP_Sword.uasset", "Weapons/BP_EmberBow.uasset",
                  "Items/DA_HealthTonic.uasset", "Items/DA_EmberShard.uasset", "UI/WBP_HUD.uasset",
                  "Input/IMC_Default.uasset", "Input/IA_Move.uasset", "Input/IA_Look.uasset", "Input/IA_Attack.uasset"):
        t.add(f"Content/{asset}", f"placeholder: {asset} (binary asset, stored in Git LFS)\n")
    t.add(".gitignore", "Binaries/\nIntermediate/\nSaved/\nDerivedDataCache/\n.vs/\n*.sln\n")
    t.add(".gitattributes", "*.uasset filter=lfs diff=lfs merge=lfs -text\n*.umap filter=lfs diff=lfs merge=lfs -text\n")
    return t


def make_unreal() -> None:
    task = TASKS / "unreal-gc-crash"
    unreal_project(broken=True).write(task / "project")
    fixed = unreal_project(broken=False)
    sol = Tree()
    sol.files[UE_BAD_HEADER] = fixed.files[UE_BAD_HEADER]
    sol.write(task / "solution")


# ================================================================ Roblox: one loop that never yields

ROBLOX_WEATHER_LOOP_BAD = """
        while true do
            if os.clock() - lastChange >= Config.WEATHER_INTERVAL then
                lastChange = os.clock()
                index = index % #WEATHER + 1
                applyWeather(WEATHER[index])
                task.defer(notifyClients, WEATHER[index].name)
            end
        end
"""
ROBLOX_WEATHER_LOOP_FIXED = """
        while true do
            task.wait(Config.WEATHER_INTERVAL)
            index = index % #WEATHER + 1
            applyWeather(WEATHER[index])
            notifyClients(WEATHER[index].name)
        end
"""


def roblox_weather(loop: str) -> str:
    head = """
        local Lighting = game:GetService("Lighting")
        local ReplicatedStorage = game:GetService("ReplicatedStorage")
        local TweenService = game:GetService("TweenService")

        local Config = require(ReplicatedStorage.Shared.Config)
        local Remotes = require(ReplicatedStorage.Shared.Remotes)

        local WEATHER = {
            { name = "Clear", fogEnd = 1000, brightness = 2, windSpeed = 0 },
            { name = "Overcast", fogEnd = 600, brightness = 1.4, windSpeed = 4 },
            { name = "Rain", fogEnd = 350, brightness = 1, windSpeed = 10 },
            { name = "Storm", fogEnd = 180, brightness = 0.6, windSpeed = 22 },
        }

        local WeatherService = {
            current = WEATHER[1],
        }

        local function applyWeather(weather)
            WeatherService.current = weather
            local tween = TweenService:Create(Lighting, TweenInfo.new(8), {
                FogEnd = weather.fogEnd,
                Brightness = weather.brightness,
            })
            tween:Play()
            workspace.GlobalWind = Vector3.new(weather.windSpeed, 0, weather.windSpeed * 0.3)
        end

        local function notifyClients(name: string)
            Remotes.WeatherChanged:FireAllClients(name)
        end

        function WeatherService.Start()
            applyWeather(WEATHER[1])
            local index = 1
            local lastChange = os.clock()
            task.spawn(function()
        """
    tail = """
            end)
        end

        return WeatherService
        """
    body = textwrap.indent(textwrap.dedent(loop).strip("\n"), " " * 8)
    return tabs(textwrap.dedent(head).lstrip("\n") + body + "\n" + textwrap.dedent(tail).lstrip("\n"))


ROBLOX = {
    "src/shared/Config.luau": """
        local Config = {
            ROUND_LENGTH = 180,
            INTERMISSION = 20,
            MIN_PLAYERS = 1,
            COINS_PER_ROUND = 40,
            COIN_VALUE = 5,
            COIN_RESPAWN = 8,
            AUTOSAVE_INTERVAL = 120,
            LEADERBOARD_REFRESH = 60,
            LEADERBOARD_SIZE = 10,
            WEATHER_INTERVAL = 90,
            DATASTORE_NAME = "PlayerData_v3",
            STARTING_COINS = 0,
        }

        return Config
        """,
    "src/shared/Remotes.luau": """
        local ReplicatedStorage = game:GetService("ReplicatedStorage")
        local RunService = game:GetService("RunService")

        local NAMES = { "RoundState", "CoinCollected", "WeatherChanged", "BuyItem", "PurchaseResult", "LeaderboardUpdated" }

        local folder
        if RunService:IsServer() then
            folder = ReplicatedStorage:FindFirstChild("Remotes") or Instance.new("Folder")
            folder.Name = "Remotes"
            for _, name in NAMES do
                if not folder:FindFirstChild(name) then
                    local remote = Instance.new("RemoteEvent")
                    remote.Name = name
                    remote.Parent = folder
                end
            end
            folder.Parent = ReplicatedStorage
        else
            folder = ReplicatedStorage:WaitForChild("Remotes")
        end

        local Remotes = {}
        for _, name in NAMES do
            Remotes[name] = folder:WaitForChild(name)
        end

        return Remotes
        """,
    "src/shared/Signal.luau": """
        local Signal = {}
        Signal.__index = Signal

        function Signal.new()
            return setmetatable({ _handlers = {} }, Signal)
        end

        function Signal:Connect(handler)
            table.insert(self._handlers, handler)
            return {
                Disconnect = function()
                    local index = table.find(self._handlers, handler)
                    if index then
                        table.remove(self._handlers, index)
                    end
                end,
            }
        end

        function Signal:Fire(...)
            for _, handler in table.clone(self._handlers) do
                task.spawn(handler, ...)
            end
        end

        return Signal
        """,
    "src/shared/Format.luau": """
        local Format = {}

        function Format.time(seconds: number): string
            seconds = math.max(0, math.floor(seconds))
            return string.format("%d:%02d", seconds // 60, seconds % 60)
        end

        function Format.commas(n: number): string
            local digits = tostring(math.floor(n))
            local formatted = digits:reverse():gsub("(%d%d%d)", "%1,"):reverse()
            return (formatted:gsub("^,", ""))
        end

        return Format
        """,
    "src/shared/ShopCatalog.luau": """
        return {
            SpeedCoil = { price = 150, tool = "SpeedCoil", description = "Run 25% faster." },
            GravityCoil = { price = 250, tool = "GravityCoil", description = "Jump higher." },
            Magnet = { price = 400, tool = "CoinMagnet", description = "Pulls nearby coins to you." },
            Umbrella = { price = 75, tool = "Umbrella", description = "Fall slowly. Useless in a storm." },
        }
        """,
    "src/server/Main.server.luau": """
        local Services = script.Parent.Services

        local ORDER = { "DataService", "RoundService", "CoinService", "ShopService", "WeatherService", "LeaderboardService" }

        for _, name in ORDER do
            local service = require(Services[name])
            local ok, err = pcall(service.Start)
            if not ok then
                warn(("%s failed to start: %s"):format(name, tostring(err)))
            end
        end
        """,
    "src/server/Services/DataService.luau": """
        local DataStoreService = game:GetService("DataStoreService")
        local Players = game:GetService("Players")
        local ReplicatedStorage = game:GetService("ReplicatedStorage")

        local Config = require(ReplicatedStorage.Shared.Config)
        local Signal = require(ReplicatedStorage.Shared.Signal)

        local store = DataStoreService:GetDataStore(Config.DATASTORE_NAME)
        local sessions = {}
        local pendingSaves = 0

        local LOAD_ATTEMPTS = 3

        local DataService = {
            Loaded = Signal.new(),
        }

        local function keyFor(player: Player): string
            return "player_" .. player.UserId
        end

        local function loadPlayer(player: Player)
            local ok, data
            for attempt = 1, LOAD_ATTEMPTS do
                ok, data = pcall(function()
                    return store:GetAsync(keyFor(player))
                end)
                if ok then
                    break
                end
                warn("Could not load data for", player.Name, data)
                if attempt < LOAD_ATTEMPTS then
                    task.wait(2 ^ attempt)
                end
            end
            if not ok then
                -- Never start a session from defaults: saving it would overwrite the real data.
                player:Kick("Your data could not be loaded. Please rejoin in a moment.")
                return
            end
            data = data or { coins = Config.STARTING_COINS, owned = {} }
            if not player.Parent then
                return
            end
            sessions[player] = data

            local leaderstats = Instance.new("Folder")
            leaderstats.Name = "leaderstats"
            local coins = Instance.new("IntValue")
            coins.Name = "Coins"
            coins.Value = data.coins
            coins.Parent = leaderstats
            leaderstats.Parent = player
            DataService.Loaded:Fire(player, data)
        end

        local function savePlayer(player: Player)
            local data = sessions[player]
            if not data then
                return
            end
            pendingSaves += 1
            local ok, err = pcall(function()
                store:SetAsync(keyFor(player), data)
            end)
            pendingSaves -= 1
            if not ok then
                warn("Could not save data for", player.Name, err)
            end
        end

        function DataService.Get(player: Player)
            return sessions[player]
        end

        function DataService.AddCoins(player: Player, amount: number)
            local data = sessions[player]
            if not data then
                return
            end
            data.coins += amount
            player.leaderstats.Coins.Value = data.coins
        end

        function DataService.Start()
            Players.PlayerAdded:Connect(loadPlayer)
            for _, player in Players:GetPlayers() do
                task.spawn(loadPlayer, player)
            end
            Players.PlayerRemoving:Connect(function(player)
                savePlayer(player)
                sessions[player] = nil
            end)
            game:BindToClose(function()
                for _, player in Players:GetPlayers() do
                    task.spawn(savePlayer, player)
                end
                -- Also waits for saves started by PlayerRemoving. Roblox stops this after 30 seconds.
                while pendingSaves > 0 do
                    task.wait()
                end
            end)
            task.spawn(function()
                while true do
                    task.wait(Config.AUTOSAVE_INTERVAL)
                    for _, player in Players:GetPlayers() do
                        savePlayer(player)
                    end
                end
            end)
        end

        return DataService
        """,
    "src/server/Services/RoundService.luau": """
        local Players = game:GetService("Players")
        local ReplicatedStorage = game:GetService("ReplicatedStorage")

        local Config = require(ReplicatedStorage.Shared.Config)
        local Remotes = require(ReplicatedStorage.Shared.Remotes)
        local Signal = require(ReplicatedStorage.Shared.Signal)

        local RoundService = {
            RoundStarted = Signal.new(),
            RoundEnded = Signal.new(),
            state = "Intermission",
        }

        local lobby = workspace:WaitForChild("Lobby")
        local arena = workspace:WaitForChild("Arena")
        local currentEndsAt = 0

        local function broadcast(state: string, endsAt: number)
            RoundService.state = state
            currentEndsAt = endsAt
            Remotes.RoundState:FireAllClients(state, endsAt)
        end

        local function teleportAll(spawnFolder: Instance)
            local points = spawnFolder:GetChildren()
            for i, player in Players:GetPlayers() do
                local character = player.Character
                if character and character:FindFirstChild("HumanoidRootPart") then
                    local point = points[(i - 1) % #points + 1]
                    character:PivotTo(point.CFrame + Vector3.new(0, 3, 0))
                end
            end
        end

        local function runRound()
            broadcast("Intermission", os.time() + Config.INTERMISSION)
            task.wait(Config.INTERMISSION)
            if #Players:GetPlayers() < Config.MIN_PLAYERS then
                return
            end
            teleportAll(arena.Spawns)
            RoundService.RoundStarted:Fire()
            broadcast("Round", os.time() + Config.ROUND_LENGTH)
            task.wait(Config.ROUND_LENGTH)
            RoundService.state = "Ending"
            RoundService.RoundEnded:Fire()
            teleportAll(lobby.Spawns)
        end

        function RoundService.Start()
            -- Late joiners get the current state instead of waiting for the next change.
            Players.PlayerAdded:Connect(function(player)
                Remotes.RoundState:FireClient(player, RoundService.state, currentEndsAt)
            end)
            task.spawn(function()
                while true do
                    runRound()
                    task.wait(1)
                end
            end)
        end

        return RoundService
        """,
    "src/server/Services/CoinService.luau": """
        local CollectionService = game:GetService("CollectionService")
        local Players = game:GetService("Players")
        local ReplicatedStorage = game:GetService("ReplicatedStorage")
        local ServerStorage = game:GetService("ServerStorage")

        local Config = require(ReplicatedStorage.Shared.Config)
        local Remotes = require(ReplicatedStorage.Shared.Remotes)
        local DataService = require(script.Parent.DataService)
        local RoundService = require(script.Parent.RoundService)

        local coinTemplate = ServerStorage:WaitForChild("Coin")
        local spawnArea = workspace:WaitForChild("Arena"):WaitForChild("CoinArea")
        local coinsFolder = Instance.new("Folder")
        coinsFolder.Name = "Coins"
        coinsFolder.Parent = workspace

        local CoinService = {}

        local function randomPointInArea(): Vector3
            local size, cf = spawnArea.Size, spawnArea.CFrame
            local offset = Vector3.new((math.random() - 0.5) * size.X, 0, (math.random() - 0.5) * size.Z)
            return (cf * CFrame.new(offset)).Position + Vector3.new(0, 2, 0)
        end

        local function spawnCoin()
            local coin = coinTemplate:Clone()
            coin:PivotTo(CFrame.new(randomPointInArea()))
            CollectionService:AddTag(coin, "Coin")
            local taken = false
            coin.Touched:Connect(function(hit)
                local player = Players:GetPlayerFromCharacter(hit.Parent)
                if taken or not player or RoundService.state ~= "Round" then
                    return
                end
                taken = true
                DataService.AddCoins(player, Config.COIN_VALUE)
                Remotes.CoinCollected:FireClient(player, coin.Position, Config.COIN_VALUE)
                coin:Destroy()
                task.delay(Config.COIN_RESPAWN, function()
                    if RoundService.state == "Round" then
                        spawnCoin()
                    end
                end)
            end)
            coin.Parent = coinsFolder
        end

        function CoinService.Start()
            RoundService.RoundStarted:Connect(function()
                for _ = 1, Config.COINS_PER_ROUND do
                    spawnCoin()
                end
            end)
            RoundService.RoundEnded:Connect(function()
                coinsFolder:ClearAllChildren()
            end)
        end

        return CoinService
        """,
    "src/server/Services/ShopService.luau": """
        local ReplicatedStorage = game:GetService("ReplicatedStorage")
        local ServerStorage = game:GetService("ServerStorage")

        local Remotes = require(ReplicatedStorage.Shared.Remotes)
        local ShopCatalog = require(ReplicatedStorage.Shared.ShopCatalog)
        local DataService = require(script.Parent.DataService)

        local tools = ServerStorage:WaitForChild("Tools")

        local ShopService = {}

        local function giveTool(player: Player, toolName: string)
            local template = tools:FindFirstChild(toolName)
            if not template then
                warn("No tool named", toolName)
                return
            end
            template:Clone().Parent = player:WaitForChild("Backpack")
            template:Clone().Parent = player:WaitForChild("StarterGear")
        end

        local function onBuy(player: Player, itemId: unknown)
            local item = typeof(itemId) == "string" and ShopCatalog[itemId]
            local data = DataService.Get(player)
            if not item or not data then
                return
            end
            if data.owned[itemId] then
                Remotes.PurchaseResult:FireClient(player, itemId, false, "owned")
                return
            end
            if data.coins < item.price then
                Remotes.PurchaseResult:FireClient(player, itemId, false, "coins")
                return
            end
            DataService.AddCoins(player, -item.price)
            data.owned[itemId] = true
            giveTool(player, item.tool)
            Remotes.PurchaseResult:FireClient(player, itemId, true)
        end

        function ShopService.Start()
            Remotes.BuyItem.OnServerEvent:Connect(onBuy)
            DataService.Loaded:Connect(function(player, data)
                for itemId in data.owned do
                    local item = ShopCatalog[itemId]
                    if item then
                        giveTool(player, item.tool)
                    end
                end
            end)
        end

        return ShopService
        """,
    "src/server/Services/LeaderboardService.luau": """
        local DataStoreService = game:GetService("DataStoreService")
        local Players = game:GetService("Players")
        local ReplicatedStorage = game:GetService("ReplicatedStorage")

        local Config = require(ReplicatedStorage.Shared.Config)
        local Remotes = require(ReplicatedStorage.Shared.Remotes)

        local board = DataStoreService:GetOrderedDataStore("MostCoins")

        local LeaderboardService = {}

        local function publishScores()
            for _, player in Players:GetPlayers() do
                local stats = player:FindFirstChild("leaderstats")
                if stats then
                    local ok, err = pcall(function()
                        board:SetAsync(tostring(player.UserId), stats.Coins.Value)
                    end)
                    if not ok then
                        warn("Could not publish score for", player.Name, err)
                    end
                end
            end
        end

        local function fetchTop()
            local ok, pages = pcall(function()
                return board:GetSortedAsync(false, Config.LEADERBOARD_SIZE)
            end)
            if not ok then
                return nil
            end
            local top = {}
            for rank, entry in pages:GetCurrentPage() do
                local nameOk, name = pcall(Players.GetNameFromUserIdAsync, Players, tonumber(entry.key))
                table.insert(top, { rank = rank, name = nameOk and name or "?", coins = entry.value })
            end
            return top
        end

        function LeaderboardService.Start()
            task.spawn(function()
                while true do
                    publishScores()
                    local top = fetchTop()
                    if top then
                        Remotes.LeaderboardUpdated:FireAllClients(top)
                    end
                    task.wait(Config.LEADERBOARD_REFRESH)
                end
            end)
        end

        return LeaderboardService
        """,
    "src/client/Main.client.luau": """
        local controllers = script.Parent:WaitForChild("Controllers")

        for _, module in controllers:GetChildren() do
            if module:IsA("ModuleScript") then
                local controller = require(module)
                task.spawn(controller.Start)
            end
        end
        """,
    "src/client/Controllers/HudController.luau": """
        local Players = game:GetService("Players")
        local ReplicatedStorage = game:GetService("ReplicatedStorage")
        local RunService = game:GetService("RunService")

        local Format = require(ReplicatedStorage.Shared.Format)
        local Remotes = require(ReplicatedStorage.Shared.Remotes)

        local localPlayer = Players.LocalPlayer

        local HudController = {}

        local function rebuildBoard(board: Instance, top)
            for _, row in board:GetChildren() do
                if row:IsA("TextLabel") then
                    row:Destroy()
                end
            end
            for _, entry in top do
                local row = Instance.new("TextLabel")
                row.Name = "Rank" .. entry.rank
                row.LayoutOrder = entry.rank
                row.Size = UDim2.new(1, 0, 0, 24)
                row.BackgroundTransparency = 1
                row.Text = ("%d. %s  %s"):format(entry.rank, entry.name, Format.commas(entry.coins))
                row.Parent = board
            end
        end

        function HudController.Start()
            local gui = localPlayer:WaitForChild("PlayerGui"):WaitForChild("Hud")
            local stateLabel = gui:WaitForChild("State")
            local coinsLabel = gui:WaitForChild("Coins")
            local board = gui:WaitForChild("Leaderboard")

            local state, endsAt = "Intermission", 0
            Remotes.RoundState.OnClientEvent:Connect(function(newState, newEndsAt)
                state, endsAt = newState, newEndsAt
            end)
            RunService.Heartbeat:Connect(function()
                local left = endsAt - workspace:GetServerTimeNow()
                stateLabel.Text = (state == "Round" and "Round ends in " or "Next round in ") .. Format.time(left)
            end)

            local coins = localPlayer:WaitForChild("leaderstats"):WaitForChild("Coins")
            coins.Changed:Connect(function(value)
                coinsLabel.Text = Format.commas(value)
            end)
            coinsLabel.Text = Format.commas(coins.Value)

            Remotes.LeaderboardUpdated.OnClientEvent:Connect(function(top)
                rebuildBoard(board, top)
            end)
        end

        return HudController
        """,
    "src/client/Controllers/ShopController.luau": """
        local Players = game:GetService("Players")
        local ReplicatedStorage = game:GetService("ReplicatedStorage")

        local Remotes = require(ReplicatedStorage.Shared.Remotes)
        local ShopCatalog = require(ReplicatedStorage.Shared.ShopCatalog)

        local localPlayer = Players.LocalPlayer

        local MESSAGES = {
            owned = "You already own this.",
            coins = "Not enough coins.",
        }

        local ShopController = {}

        function ShopController.Start()
            local gui = localPlayer:WaitForChild("PlayerGui"):WaitForChild("Shop")
            local list = gui:WaitForChild("Items")
            local template = list:WaitForChild("Template")
            local status = gui:WaitForChild("Status")
            template.Visible = false

            for itemId, item in ShopCatalog do
                local button = template:Clone()
                button.Name = itemId
                button.Title.Text = itemId
                button.Price.Text = tostring(item.price)
                button.Description.Text = item.description
                button.Visible = true
                button.Activated:Connect(function()
                    Remotes.BuyItem:FireServer(itemId)
                end)
                button.Parent = list
            end

            Remotes.PurchaseResult.OnClientEvent:Connect(function(itemId, ok, reason)
                status.Text = if ok then "Bought " .. itemId .. "!" else MESSAGES[reason] or "Purchase failed."
                task.delay(3, function()
                    status.Text = ""
                end)
            end)
        end

        return ShopController
        """,
    "src/client/Controllers/WeatherController.luau": """
        local ReplicatedStorage = game:GetService("ReplicatedStorage")
        local RunService = game:GetService("RunService")

        local Remotes = require(ReplicatedStorage.Shared.Remotes)

        local RAIN_RATE = { Clear = 0, Overcast = 0, Rain = 120, Storm = 400 }

        local WeatherController = {}

        function WeatherController.Start()
            local camera = workspace.CurrentCamera
            local effects = ReplicatedStorage:WaitForChild("Effects")
            local rainPart = effects:WaitForChild("RainEmitter"):Clone()
            local emitter = rainPart:FindFirstChildWhichIsA("ParticleEmitter")
            emitter.Rate = 0
            rainPart.Parent = camera

            Remotes.WeatherChanged.OnClientEvent:Connect(function(name)
                emitter.Rate = RAIN_RATE[name] or 0
                local thunder = effects:FindFirstChild("Thunder")
                if name == "Storm" and thunder then
                    thunder:Play()
                end
            end)

            RunService.RenderStepped:Connect(function()
                rainPart.CFrame = camera.CFrame * CFrame.new(0, 20, -10)
            end)
        end

        return WeatherController
        """,
    "src/client/Controllers/CoinEffects.luau": """
        local ReplicatedStorage = game:GetService("ReplicatedStorage")
        local TweenService = game:GetService("TweenService")

        local Remotes = require(ReplicatedStorage.Shared.Remotes)

        local CoinEffects = {}

        local function popup(position: Vector3, amount: number)
            local anchor = Instance.new("Part")
            anchor.Anchored = true
            anchor.CanCollide = false
            anchor.Transparency = 1
            anchor.Size = Vector3.one * 0.2
            anchor.Position = position

            local billboard = Instance.new("BillboardGui")
            billboard.Size = UDim2.fromOffset(80, 30)
            billboard.AlwaysOnTop = true
            local label = Instance.new("TextLabel")
            label.Size = UDim2.fromScale(1, 1)
            label.BackgroundTransparency = 1
            label.TextColor3 = Color3.fromRGB(255, 215, 70)
            label.TextScaled = true
            label.Text = "+" .. amount
            label.Parent = billboard
            billboard.Parent = anchor
            anchor.Parent = workspace

            local rise = TweenService:Create(anchor, TweenInfo.new(0.8), { Position = position + Vector3.new(0, 4, 0) })
            TweenService:Create(label, TweenInfo.new(0.8), { TextTransparency = 1 }):Play()
            rise:Play()
            rise.Completed:Once(function()
                anchor:Destroy()
            end)
        end

        function CoinEffects.Start()
            Remotes.CoinCollected.OnClientEvent:Connect(popup)
        end

        return CoinEffects
        """,
    "src/client/Controllers/AmbientController.luau": """
        local ReplicatedStorage = game:GetService("ReplicatedStorage")

        local AmbientController = {}

        function AmbientController.Start()
            local sounds = ReplicatedStorage:WaitForChild("Effects"):WaitForChild("Ambient"):GetChildren()
            if #sounds == 0 then
                return
            end
            while true do
                task.wait(math.random(15, 40))
                local sound = sounds[math.random(#sounds)]
                if sound:IsA("Sound") then
                    sound:Play()
                end
            end
        end

        return AmbientController
        """,
}


def roblox_project(broken: bool) -> Tree:
    t = Tree()
    t.add("default.project.json", """
        {
          "name": "IsleRush",
          "tree": {
            "$className": "DataModel",
            "ReplicatedStorage": {
              "Shared": { "$path": "src/shared" }
            },
            "ServerScriptService": {
              "Server": { "$path": "src/server" }
            },
            "StarterPlayer": {
              "StarterPlayerScripts": {
                "Client": { "$path": "src/client" }
              }
            }
          }
        }
        """)
    t.add("rokit.toml", '[tools]\nrojo = "rojo-rbx/rojo@7.5.1"\n')
    t.add(".gitignore", "*.rbxl\n*.rbxlx\n*.lock\nsourcemap.json\n")
    for rel, code in ROBLOX.items():
        t.add(rel, code, indent_tabs=True)
    t.add("src/server/Services/WeatherService.luau",
          roblox_weather(ROBLOX_WEATHER_LOOP_BAD if broken else ROBLOX_WEATHER_LOOP_FIXED))
    return t


def make_roblox() -> None:
    task = TASKS / "roblox-publish-review"
    roblox_project(broken=True).write(task / "project")
    sol = Tree()
    sol.add("src/server/Services/WeatherService.luau", roblox_weather(ROBLOX_WEATHER_LOOP_FIXED))
    sol.write(task / "solution")


# ================================================================ Localization: 200 rows, three mistakes

LOC_UI = [
    ("MENU_PLAY", "Play", "Jouer", "Spielen"),
    ("MENU_CONTINUE", "Continue", "Continuer", "Fortsetzen"),
    ("MENU_SETTINGS", "Settings", "Paramètres", "Einstellungen"),
    ("MENU_CREDITS", "Credits", "Crédits", "Mitwirkende"),
    ("MENU_QUIT", "Quit", "Quitter", "Beenden"),
    ("MENU_BACK", "Back", "Retour", "Zurück"),
    ("MENU_RESUME", "Resume", "Reprendre", "Weiter"),
    ("MENU_RESTART", "Restart level", "Recommencer le niveau", "Abschnitt neu starten"),
    ("MENU_MAIN", "Main menu", "Menu principal", "Hauptmenü"),
    ("MENU_CONFIRM_QUIT", "Quit to the main menu? Unsaved progress will be lost.",
     "Retourner au menu principal ? La progression non sauvegardée sera perdue.",
     "Zum Hauptmenü zurückkehren? Nicht gespeicherter Fortschritt geht verloren."),
    ("OPT_MUSIC", "Music volume", "Volume de la musique", "Musiklautstärke"),
    ("OPT_SFX", "Sound effects", "Effets sonores", "Soundeffekte"),
    ("OPT_FULLSCREEN", "Fullscreen", "Plein écran", "Vollbild"),
    ("OPT_VSYNC", "Vertical sync", "Synchronisation verticale", "Vertikale Synchronisation"),
    ("OPT_LANGUAGE", "Language", "Langue", "Sprache"),
    ("OPT_SUBTITLES", "Subtitles", "Sous-titres", "Untertitel"),
    ("OPT_SCREEN_SHAKE", "Screen shake", "Tremblement de l'écran", "Bildschirmwackeln"),
    ("OPT_TEXT_SPEED", "Text speed", "Vitesse du texte", "Textgeschwindigkeit"),
    ("OPT_CONTROLS", "Controls", "Commandes", "Steuerung"),
    ("OPT_RESET", "Reset to defaults", "Rétablir les valeurs par défaut", "Auf Standard zurücksetzen"),
    ("HUD_COINS", "Coins: %d", "Pièces : %d", "Münzen: %d"),
    ("HUD_LEVEL", "Stage %d", "Niveau %d", "Abschnitt %d"),
    ("HUD_TIME", "Time: %s", "Temps : %s", "Zeit: %s"),
    ("HUD_LIVES", "Lives: %d", "Vies : %d", "Leben: %d"),
    ("HUD_KEY_FOUND", "You found a key!", "Vous avez trouvé une clé !", "Du hast einen Schlüssel gefunden!"),
    ("HUD_DOOR_LOCKED", "This door is locked.", "Cette porte est verrouillée.", "Diese Tür ist verschlossen."),
    ("HUD_CHECKPOINT", "Checkpoint reached", "Point de contrôle atteint", "Kontrollpunkt erreicht"),
    ("HUD_SAVED", "Game saved", "Partie sauvegardée", "Spiel gespeichert"),
    ("HUD_PAUSED", "Paused", "Pause", "Pausiert"),
    ("HUD_LOW_OIL", "Your lantern is running low!", "Votre lanterne s'épuise !", "Deine Laterne geht bald aus!"),
    ("SHOP_TITLE", "Shop", "Boutique", "Laden"),
    ("SHOP_BUY", "Buy", "Acheter", "Kaufen"),
    ("SHOP_SELL", "Sell", "Vendre", "Verkaufen"),
    ("SHOP_PRICE", "%d gold", "%d pièces d'or", "%d Gold"),
    ("SHOP_NOT_ENOUGH", "You need %d more gold.", "Il vous faut encore %d pièces d'or.", "Du brauchst noch %d Gold."),
    ("SHOP_BOUGHT", "You bought {item}.", "Vous avez acheté {item}.", "Du hast {item} gekauft."),
    ("SHOP_SOLD", "You sold {item} for {price} gold.", "Vous avez vendu {item} pour {price} pièces d'or.",
     "Du hast {item} für {price} Gold verkauft."),
    ("SHOP_BAG_FULL", "Your bag is full.", "Votre sac est plein.", "Deine Tasche ist voll."),
    ("SHOP_CONFIRM", "Buy {item} for {price} gold?", "Acheter {item} pour {price} pièces d'or ?", "{item} für {price} Gold kaufen?"),
    ("SHOP_SOLD_OUT", "Sold out", "Épuisé", "Ausverkauft"),
    ("DIALOG_CONTINUE", "Press %s to continue", "Appuyez sur %s pour continuer", "Drücke %s, um fortzufahren"),
    ("TUTORIAL_MOVE", "Use %s and %s to move.", "Utilisez %s et %s pour vous déplacer.", "Benutze %s und %s, um dich zu bewegen."),
    ("TUTORIAL_JUMP", "Press %s to jump.", "Appuyez sur %s pour sauter.", "Drücke %s zum Springen."),
    ("TUTORIAL_RUN", "Hold %s to run.", "Maintenez %s pour courir.", "Halte %s gedrückt, um zu rennen."),
    ("TUTORIAL_LANTERN", "Your lantern burns oil in dark places.", "Votre lanterne brûle de l'huile dans le noir.",
     "Deine Laterne verbraucht im Dunkeln Öl."),
    ("TUTORIAL_STOMP", "Jump on enemies to defeat them.", "Sautez sur les ennemis pour les vaincre.",
     "Spring auf Gegner, um sie zu besiegen."),
    ("TUTORIAL_DOOR", "Find the key to open the door.", "Trouvez la clé pour ouvrir la porte.",
     "Finde den Schlüssel, um die Tür zu öffnen."),
    ("TUTORIAL_SIGN", "Press %s to read signs.", "Appuyez sur %s pour lire les panneaux.", "Drücke %s, um Schilder zu lesen."),
    ("GAME_OVER", "Game over", "Partie terminée", "Spiel vorbei"),
    ("GAME_OVER_RETRY", "Try again?", "Réessayer ?", "Noch einmal versuchen?"),
    ("LEVEL_COMPLETE", "Stage complete!", "Niveau terminé !", "Abschnitt geschafft!"),
    ("LEVEL_COINS_SUMMARY", "Coins collected: {got} of {total}", "Pièces ramassées : {got} sur {total}",
     "Gesammelte Münzen: {got} von {total}"),
    ("LEVEL_TIME_SUMMARY", "Your time: {time}", "Votre temps : {time}", "Deine Zeit: {time}"),
    ("LEVEL_NEW_RECORD", "New record!", "Nouveau record !", "Neuer Rekord!"),
    ("SAVE_SLOT", "Slot %d", "Emplacement %d", "Speicherplatz %d"),
    ("SAVE_EMPTY", "Empty", "Vide", "Leer"),
    ("SAVE_OVERWRITE", "Overwrite this save?", "Écraser cette sauvegarde ?", "Diesen Spielstand überschreiben?"),
    ("SAVE_DELETE", "Delete save", "Supprimer la sauvegarde", "Spielstand löschen"),
    ("SAVE_LAST_PLAYED", "Last played: {date}", "Dernière partie : {date}", "Zuletzt gespielt: {date}"),
    ("CREDITS_DESIGN", "Game design", "Conception", "Spieldesign"),
    ("CREDITS_ART", "Art", "Graphismes", "Grafik"),
    ("CREDITS_MUSIC", "Music", "Musique", "Musik"),
    ("CREDITS_THANKS", "Thanks for playing!", "Merci d'avoir joué !", "Danke fürs Spielen!"),
    ("ERROR_SAVE_FAILED", "Could not save the game: {reason}", "Impossible de sauvegarder la partie : {reason}",
     "Spiel konnte nicht gespeichert werden: {reason}"),
    ("ERROR_LOAD_FAILED", "Could not load the save file.", "Impossible de charger la sauvegarde.",
     "Der Spielstand konnte nicht geladen werden."),
    ("PAD_DISCONNECTED", "Controller disconnected", "Manette déconnectée", "Controller getrennt"),
    ("PAD_RECONNECT", "Reconnect your controller to continue.", "Reconnectez votre manette pour continuer.",
     "Verbinde deinen Controller erneut, um fortzufahren."),
]
LOC_NPC = [
    ("NPC_MINER_HELLO", "Careful down there. The tunnels go deeper than anyone mapped.",
     "Prudence là-dessous. Les tunnels descendent plus loin que nos cartes.",
     "Vorsicht da unten. Die Tunnel reichen tiefer, als irgendwer kartiert hat."),
    ("NPC_MINER_OIL", "Bring me {count} spider silk and I'll fill your lantern.",
     "Rapporte-moi {count} fils d'araignée et je remplirai ta lanterne.",
     "Bring mir {count} Spinnenseide und ich fülle deine Laterne."),
    ("NPC_MINER_THANKS", "That'll do. Off you go.", "Ça ira. Vas-y.", "Das reicht. Los mit dir."),
    ("NPC_MERCHANT_HELLO", "Lanterns, oil, keys. Take a look.", "Lanternes, huile, clés. Jetez un œil.",
     "Laternen, Öl, Schlüssel. Schau dich um."),
    ("NPC_MERCHANT_BYE", "Come back with more gold.", "Revenez avec plus d'or.", "Komm mit mehr Gold wieder."),
    ("NPC_HERMIT_HELLO", "Nobody comes this far. What do you want?", "Personne ne vient jusqu'ici. Que veux-tu ?",
     "So weit kommt niemand. Was willst du?"),
    ("NPC_HERMIT_GATE", "The gate opens for whoever carries the old key.", "La porte s'ouvre pour qui porte la vieille clé.",
     "Das Tor öffnet sich für den, der den alten Schlüssel trägt."),
    ("NPC_CHILD_LOST", "Have you seen my cat? She ran into the cellar.", "Tu as vu mon chat ? Elle s'est enfuie dans la cave.",
     "Hast du meine Katze gesehen? Sie ist in den Keller gelaufen."),
    ("NPC_CHILD_FOUND", "You found her! Here, take this.", "Tu l'as retrouvée ! Tiens, prends ça.",
     "Du hast sie gefunden! Hier, nimm das."),
    ("NPC_GUARD_STOP", "Halt. The mill is closed after dark.", "Halte. Le moulin est fermé la nuit.",
     "Halt. Die Mühle ist nach Einbruch der Dunkelheit geschlossen."),
]
LOC_ITEMS = [
    # key, en, fr, de, category, number
    ("RUSTY_SWORD", "Rusty Sword", "Épée rouillée", "Rostiges Schwert", "weapon", 1),
    ("IRON_SWORD", "Iron Sword", "Épée en fer", "Eisenschwert", "weapon", 2),
    ("OAK_BOW", "Oak Bow", "Arc en chêne", "Eichenbogen", "weapon", 2),
    ("HUNTING_BOW", "Hunting Bow", "Arc de chasse", "Jagdbogen", "weapon", 3),
    ("THROWING_KNIVES", "Throwing Knives", "Couteaux de lancer", "Wurfmesser", "weapon", 1),
    ("WAR_HAMMER", "War Hammer", "Marteau de guerre", "Kriegshammer", "weapon", 4),
    ("LEATHER_CAP", "Leather Cap", "Bonnet de cuir", "Lederkappe", "armor", 1),
    ("IRON_HELMET", "Iron Helmet", "Casque en fer", "Eisenhelm", "armor", 2),
    ("PADDED_VEST", "Padded Vest", "Gilet rembourré", "Gepolsterte Weste", "armor", 1),
    ("CHAIN_MAIL", "Chain Mail", "Cotte de mailles", "Kettenhemd", "armor", 3),
    ("WOODEN_SHIELD", "Wooden Shield", "Bouclier en bois", "Holzschild", "armor", 1),
    ("IRON_SHIELD", "Iron Shield", "Bouclier en fer", "Eisenschild", "armor", 2),
    ("BAT_WING", "Bat Wing", "Aile de chauve-souris", "Fledermausflügel", "material", 2),
    ("SLIME_GEL", "Slime Gel", "Gelée de slime", "Schleimgel", "material", 1),
    ("SPIDER_SILK", "Spider Silk", "Fil d'araignée", "Spinnenseide", "material", 3),
    ("OLD_BONE", "Old Bone", "Vieil os", "Alter Knochen", "material", 1),
    ("IRON_ORE", "Iron Ore", "Minerai de fer", "Eisenerz", "material", 4),
    ("GLOW_MOSS", "Glow Moss", "Mousse luisante", "Leuchtmoos", "material", 5),
    ("CAVE_CRYSTAL", "Cave Crystal", "Cristal des cavernes", "Höhlenkristall", "material", 12),
    ("OWL_FEATHER", "Owl Feather", "Plume de hibou", "Eulenfeder", "material", 3),
]
LOC_ITEM_DESC = {
    "weapon": ("Deals {damage} damage.", "Inflige {damage} points de dégâts.", "Verursacht {damage} Schaden."),
    "armor": ("Blocks {armor} damage per hit.", "Bloque {armor} points de dégâts par coup.", "Blockt {armor} Schaden pro Treffer."),
    "material": ("Crafting material. Sells for %d gold.", "Matériau d'artisanat. Se vend %d pièces d'or.",
                 "Handwerksmaterial. Verkaufspreis: %d Gold."),
}
LOC_SPECIAL_ITEMS = [
    ("ITEM_HEALTH_POTION_NAME", "Health Potion", "Potion de soin", "Heiltrank"),
    ("ITEM_HEALTH_POTION_DESC", "Restores {amount} health.", "Rend {amount} points de vie.", "Stellt {amount} Lebenspunkte wieder her."),
    ("ITEM_BIG_POTION_NAME", "Large Health Potion", "Grande potion de soin", "Großer Heiltrank"),
    ("ITEM_BIG_POTION_DESC", "Restores all of your health.", "Rend tous vos points de vie.", "Stellt alle Lebenspunkte wieder her."),
    ("ITEM_LANTERN_OIL_NAME", "Lantern Oil", "Huile de lanterne", "Laternenöl"),
    ("ITEM_LANTERN_OIL_DESC", "Fills your lantern by {amount}%.", "Remplit votre lanterne de {amount} %.",
     "Füllt deine Laterne um {amount} %."),
    ("ITEM_ANTIDOTE_NAME", "Antidote", "Contrepoison", "Gegengift"),
    ("ITEM_ANTIDOTE_DESC", "Cures spider poison.", "Soigne le poison d'araignée.", "Heilt Spinnengift."),
    ("ITEM_SPEED_TONIC_NAME", "Speed Tonic", "Tonique de vitesse", "Tempotrank"),
    ("ITEM_SPEED_TONIC_DESC", "Run faster for {seconds} seconds.", "Courez plus vite pendant {seconds} secondes.",
     "Lauf {seconds} Sekunden lang schneller."),
    ("ITEM_BRONZE_KEY_NAME", "Bronze Key", "Clé de bronze", "Bronzeschlüssel"),
    ("ITEM_BRONZE_KEY_DESC", "Opens a door in the Old Mill.", "Ouvre une porte du Vieux Moulin.", "Öffnet eine Tür in der Alten Mühle."),
    ("ITEM_SILVER_KEY_NAME", "Silver Key", "Clé d'argent", "Silberschlüssel"),
    ("ITEM_SILVER_KEY_DESC", "Opens the gate to the Spider Nest.", "Ouvre la grille du Nid d'araignées.",
     "Öffnet das Tor zum Spinnennest."),
    ("ITEM_OLD_MAP_NAME", "Old Map", "Vieille carte", "Alte Karte"),
    ("ITEM_OLD_MAP_DESC", "Shows the tunnels below the mill.", "Montre les tunnels sous le moulin.",
     "Zeigt die Tunnel unter der Mühle."),
    ("ITEM_LETTER_NAME", "Miner's Letter", "Lettre du mineur", "Brief des Bergmanns"),
    ("ITEM_LETTER_DESC", "Addressed to someone in the village.", "Adressée à quelqu'un du village.",
     "An jemanden im Dorf adressiert."),
    ("ITEM_CAT_NAME", "Lost Cat", "Chat perdu", "Verlorene Katze"),
    ("ITEM_CAT_DESC", "She doesn't want to be carried.", "Elle ne veut pas qu'on la porte.", "Sie will nicht getragen werden."),
]
LOC_ACHIEVEMENTS = [
    ("FIRST_STEPS", "First Steps", "Premiers pas", "Erste Schritte", "Finish the first stage.", "Terminez le premier niveau.",
     "Schließe den ersten Abschnitt ab."),
    ("COLLECTOR", "Collector", "Collectionneur", "Sammler", "Collect {count} coins.", "Ramassez {count} pièces.",
     "Sammle {count} Münzen."),
    ("HOARDER", "Hoarder", "Thésauriseur", "Hamsterer", "Have {count} gold at once.", "Possédez {count} pièces d'or en même temps.",
     "Besitze {count} Gold auf einmal."),
    ("STOMPER", "Stomper", "Écraseur", "Stampfer", "Defeat {count} enemies by jumping on them.",
     "Vainquez {count} ennemis en leur sautant dessus.", "Besiege {count} Gegner, indem du auf sie springst."),
    ("UNTOUCHED", "Untouched", "Intouchable", "Unberührt", "Finish a stage without taking damage.",
     "Terminez un niveau sans subir de dégâts.", "Schließe einen Abschnitt ohne Schaden ab."),
    ("NIGHT_OWL", "Night Owl", "Oiseau de nuit", "Nachteule", "Finish a dark stage with your lantern above half.",
     "Terminez un niveau sombre avec la lanterne à plus de moitié.", "Schließe einen dunklen Abschnitt mit mehr als halb voller Laterne ab."),
    ("SPEEDRUNNER", "Speedrunner", "Sprinteur", "Tempomacher", "Finish any stage in under {seconds} seconds.",
     "Terminez un niveau en moins de {seconds} secondes.", "Schließe einen Abschnitt in unter {seconds} Sekunden ab."),
    ("ARACHNOPHOBE", "Spider Squasher", "Écraseur d'araignées", "Spinnenschreck", "Defeat {count} spiders.", "Vainquez {count} araignées.",
     "Besiege {count} Spinnen."),
    ("BONE_COLLECTOR", "Bone Collector", "Collectionneur d'os", "Knochensammler", "Pick up {count} old bones.",
     "Ramassez {count} vieux os.", "Sammle {count} alte Knochen."),
    ("LOCKSMITH", "Locksmith", "Serrurier", "Schlosser", "Open every locked door.", "Ouvrez toutes les portes verrouillées.",
     "Öffne jede verschlossene Tür."),
    ("CAT_PERSON", "Cat Person", "Ami des chats", "Katzenfreund", "Bring the lost cat home.", "Ramenez le chat perdu.",
     "Bring die verlorene Katze nach Hause."),
    ("SHOPAHOLIC", "Shopaholic", "Accro du shopping", "Kaufsüchtig", "Buy {count} items.", "Achetez {count} objets.",
     "Kaufe {count} Gegenstände."),
    ("HERMITS_FRIEND", "Hermit's Friend", "Ami de l'ermite", "Freund des Einsiedlers", "Talk to the hermit {count} times.",
     "Parlez {count} fois à l'ermite.", "Sprich {count}-mal mit dem Einsiedler."),
    ("NO_LIGHT", "Lights Out", "Extinction des feux", "Licht aus", "Run out of lantern oil.", "Tombez à court d'huile.",
     "Lass deine Laterne ausgehen."),
    ("SURVIVOR", "Survivor", "Survivant", "Überlebender", "Finish a stage with one heart left.",
     "Terminez un niveau avec un seul cœur.", "Schließe einen Abschnitt mit nur einem Herz ab."),
    ("EXPLORER", "Explorer", "Explorateur", "Entdecker", "Read every sign.", "Lisez tous les panneaux.", "Lies jedes Schild."),
    ("CRAFTER", "Crafter", "Artisan", "Handwerker", "Sell {count} crafting materials.",
     "Vendez {count} matériaux d'artisanat.", "Verkaufe {count} Handwerksmaterialien."),
    ("PERFECTIONIST", "Perfectionist", "Perfectionniste", "Perfektionist", "Collect every coin in a stage.",
     "Ramassez toutes les pièces d'un niveau.", "Sammle alle Münzen eines Abschnitts."),
    ("GATEKEEPER", "Gatekeeper", "Gardien", "Torwächter", "Open the Lantern Gate.", "Ouvrez la Porte de la lanterne.",
     "Öffne das Laternentor."),
    ("COMPLETIONIST", "Lantern Bearer", "Porte-lanterne", "Laternenträger", "Unlock every other achievement.",
     "Débloquez tous les autres succès.", "Schalte alle anderen Erfolge frei."),
]
LOC_LEVELS = [
    ("Mossy Path", "Sentier moussu", "Moosiger Pfad", "A quiet start. Mind the slimes.", "Un début calme. Attention aux slimes.",
     "Ein ruhiger Anfang. Pass auf die Schleime auf."),
    ("Hollow Oaks", "Chênes creux", "Hohle Eichen", "Bats nest in the old trees.", "Des chauves-souris nichent dans les vieux arbres.",
     "In den alten Bäumen nisten Fledermäuse."),
    ("Old Mill", "Vieux Moulin", "Alte Mühle", "The miller lost a key somewhere.", "Le meunier a perdu une clé quelque part.",
     "Der Müller hat irgendwo einen Schlüssel verloren."),
    ("Root Cellar", "Cave à racines", "Wurzelkeller", "Your first dark place. Watch the oil.",
     "Votre premier lieu sombre. Surveillez l'huile.", "Dein erster dunkler Ort. Achte auf das Öl."),
    ("Dripping Tunnels", "Tunnels suintants", "Tropfende Tunnel", "Something moves on the ceiling.",
     "Quelque chose bouge au plafond.", "An der Decke bewegt sich etwas."),
    ("Spider Nest", "Nid d'araignées", "Spinnennest", "Don't stand still.", "Ne restez pas immobile.", "Bleib nicht stehen."),
    ("Bone Gallery", "Galerie des os", "Knochengalerie", "The skeletons remember the miners.",
     "Les squelettes se souviennent des mineurs.", "Die Skelette erinnern sich an die Bergleute."),
    ("Lantern Gate", "Porte de la lanterne", "Laternentor", "The way out is through the gate.",
     "La sortie passe par la porte.", "Der Weg hinaus führt durch das Tor."),
    ("Sunken Chapel", "Chapelle engloutie", "Versunkene Kapelle", "The water is rising.", "L'eau monte.", "Das Wasser steigt."),
    ("Glow Caverns", "Grottes luisantes", "Leuchthöhlen", "The moss gives off its own light.",
     "La mousse émet sa propre lumière.", "Das Moos leuchtet von selbst."),
    ("Crystal Shaft", "Puits de cristal", "Kristallschacht", "A long way down.", "Une longue descente.", "Ein langer Weg nach unten."),
    ("Forgotten Forge", "Forge oubliée", "Vergessene Schmiede", "The fires never went out.", "Les feux ne se sont jamais éteints.",
     "Die Feuer sind nie erloschen."),
    ("Echo Hall", "Salle des échos", "Echohalle", "Every step is heard.", "Chaque pas s'entend.", "Jeder Schritt ist zu hören."),
    ("Deep Roots", "Racines profondes", "Tiefe Wurzeln", "The forest reaches even here.", "La forêt arrive jusqu'ici.",
     "Der Wald reicht bis hierher."),
    ("Hollow Heart", "Cœur creux", "Hohles Herz", "The end of the tunnels.", "Le bout des tunnels.", "Das Ende der Tunnel."),
]
# The three mistakes a translator (or a spreadsheet export) made:
LOC_BUG_FR = ("ACH_COLLECTOR_DESC", "Ramassez {nombre} pièces.")      # placeholder translated
LOC_BUG_DE = ("SHOP_NOT_ENOUGH", "Du brauchst mehr Gold.")              # %d dropped: tr(...) % n errors
LOC_BUG_COMMA = "TUTORIAL_RUN"                                         # German cell with a comma, unquoted


def loc_rows() -> list[tuple[str, str, str, str]]:
    rows = list(LOC_UI) + list(LOC_NPC)
    for key, en, fr, de, cat, n in LOC_ITEMS:
        rows.append((f"ITEM_{key}_NAME", en, fr, de))
        den, dfr, dde = LOC_ITEM_DESC[cat]
        rows.append((f"ITEM_{key}_DESC", den, dfr, dde))
    rows += LOC_SPECIAL_ITEMS
    for key, en, fr, de, den, dfr, dde in LOC_ACHIEVEMENTS:
        rows.append((f"ACH_{key}_TITLE", en, fr, de))
        rows.append((f"ACH_{key}_DESC", den, dfr, dde))
    for i, (en, fr, de, hen, hfr, hde) in enumerate(LOC_LEVELS, 1):
        rows.append((f"LEVEL_{i:02d}_NAME", en, fr, de))
        rows.append((f"LEVEL_{i:02d}_INTRO", hen, hfr, hde))
    return rows


def loc_csv(broken: bool) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["keys", "en", "fr", "de"])
    for key, en, fr, de in loc_rows():
        if broken and key == LOC_BUG_FR[0]:
            fr = LOC_BUG_FR[1]
        if broken and key == LOC_BUG_DE[0]:
            de = LOC_BUG_DE[1]
        line = io.StringIO()
        csv.writer(line, lineterminator="\n").writerow([key, en, fr, de])
        text = line.getvalue()
        if broken and key == LOC_BUG_COMMA:
            text = text.replace(f'"{de}"', de)
        buf.write(text)
    return buf.getvalue()


def loc_project(broken: bool) -> Tree:
    t = Tree()
    t.add("project.godot", """
        ; Engine configuration file.
        ; It's best edited using the editor UI and not directly,
        ; since the parameters that go here are not all obvious.

        config_version=5

        [application]

        config/name="Lantern Hollow"
        run/main_scene="res://ui/title.tscn"
        config/features=PackedStringArray("4.3", "GL Compatibility")

        [internationalization]

        locale/translations=PackedStringArray("res://locale/strings.en.translation", "res://locale/strings.fr.translation", "res://locale/strings.de.translation")
        locale/fallback="en"
        """)
    t.add("locale/strings.csv", loc_csv(broken))
    t.add("locale/strings.csv.import", """
        [remap]

        importer="csv_translation"
        type="Translation"

        [deps]

        files=["res://locale/strings.en.translation", "res://locale/strings.fr.translation", "res://locale/strings.de.translation"]

        source_file="res://locale/strings.csv"
        dest_files=["res://locale/strings.en.translation", "res://locale/strings.fr.translation", "res://locale/strings.de.translation"]

        [params]

        compress=true
        delimiter=0
        """)
    t.add("ui/hud.gd", """
        extends CanvasLayer

        @onready var coins_label: Label = $Coins
        @onready var stage_label: Label = $Stage
        @onready var toast: Label = $Toast


        func set_coins(total: int) -> void:
            coins_label.text = tr("HUD_COINS") % total


        func set_stage(number: int) -> void:
            stage_label.text = tr("HUD_LEVEL") % number


        func show_toast(key: String) -> void:
            toast.text = tr(key)
            toast.show()
            await get_tree().create_timer(2.0).timeout
            toast.hide()
        """, True)
    t.add("ui/shop.gd", """
        extends Control

        @onready var message: Label = $Message


        func try_buy(item_key: String, price: int, gold: int) -> bool:
            if gold < price:
                message.text = tr("SHOP_NOT_ENOUGH") % (price - gold)
                return false
            message.text = tr("SHOP_BOUGHT").format({"item": tr("ITEM_%s_NAME" % item_key)})
            return true


        func describe(item_key: String, value: int) -> String:
            return "%s\\n%s" % [tr("ITEM_%s_NAME" % item_key), tr("SHOP_PRICE") % value]
        """, True)
    t.add("ui/tutorial.gd", """
        extends CanvasLayer

        @onready var hint: Label = $Hint


        func _key_for(action: String) -> String:
            var events := InputMap.action_get_events(action)
            return events[0].as_text() if events else "?"


        func show_step(step: String) -> void:
            match step:
                "move":
                    hint.text = tr("TUTORIAL_MOVE") % [_key_for("ui_left"), _key_for("ui_right")]
                "jump":
                    hint.text = tr("TUTORIAL_JUMP") % _key_for("ui_accept")
                "run":
                    hint.text = tr("TUTORIAL_RUN") % _key_for("run")
                "sign":
                    hint.text = tr("TUTORIAL_SIGN") % _key_for("ui_up")
                _:
                    hint.text = tr("TUTORIAL_%s" % step.to_upper())
        """, True)
    t.add("ui/achievements.gd", """
        extends Control

        const GOALS := {
            "COLLECTOR": {"count": 500},
            "HOARDER": {"count": 1000},
            "STOMPER": {"count": 50},
            "SPEEDRUNNER": {"seconds": 60},
            "ARACHNOPHOBE": {"count": 25},
            "BONE_COLLECTOR": {"count": 30},
            "SHOPAHOLIC": {"count": 10},
            "HERMITS_FRIEND": {"count": 5},
            "CRAFTER": {"count": 40},
        }

        @onready var list: VBoxContainer = $List


        func refresh(unlocked: Array[String]) -> void:
            for child in list.get_children():
                child.queue_free()
            for id in GOALS.keys() + ["FIRST_STEPS", "UNTOUCHED", "NIGHT_OWL", "LOCKSMITH", "CAT_PERSON", "NO_LIGHT",
                    "SURVIVOR", "EXPLORER", "PERFECTIONIST", "GATEKEEPER", "COMPLETIONIST"]:
                var row := Label.new()
                var desc := tr("ACH_%s_DESC" % id).format(GOALS.get(id, {}))
                row.text = "%s - %s" % [tr("ACH_%s_TITLE" % id), desc]
                row.modulate.a = 1.0 if id in unlocked else 0.4
                list.add_child(row)
        """, True)
    t.add("ui/level_intro.gd", """
        extends CanvasLayer

        @onready var title: Label = $Title
        @onready var subtitle: Label = $Subtitle


        func play(level: int) -> void:
            title.text = tr("LEVEL_%02d_NAME" % level)
            subtitle.text = tr("LEVEL_%02d_INTRO" % level)
            $AnimationPlayer.play("intro")
        """, True)
    t.add("ui/pause_menu.gd", """
        extends CanvasLayer

        @onready var resume: Button = $Panel/Resume
        @onready var restart: Button = $Panel/Restart
        @onready var quit: Button = $Panel/Quit


        func _ready() -> void:
            resume.text = tr("MENU_RESUME")
            restart.text = tr("MENU_RESTART")
            quit.text = tr("MENU_MAIN")
        """, True)
    t.add("ui/title.gd", """
        extends Control


        func _ready() -> void:
            $Buttons/Play.text = tr("MENU_PLAY")
            $Buttons/Continue.text = tr("MENU_CONTINUE")
            $Buttons/Settings.text = tr("MENU_SETTINGS")
            $Buttons/Credits.text = tr("MENU_CREDITS")
            $Buttons/Quit.text = tr("MENU_QUIT")
        """, True)
    t.add("ui/title.tscn", """
        [gd_scene load_steps=2 format=3]

        [ext_resource type="Script" path="res://ui/title.gd" id="1_title"]

        [node name="Title" type="Control"]
        layout_mode = 3
        anchors_preset = 15
        script = ExtResource("1_title")

        [node name="Buttons" type="VBoxContainer" parent="."]
        offset_left = 256.0
        offset_top = 180.0

        [node name="Play" type="Button" parent="Buttons"]

        [node name="Continue" type="Button" parent="Buttons"]

        [node name="Settings" type="Button" parent="Buttons"]

        [node name="Credits" type="Button" parent="Buttons"]

        [node name="Quit" type="Button" parent="Buttons"]
        """)
    return t


def make_loc() -> None:
    task = TASKS / "loc-playtest-strings"
    loc_project(broken=True).write(task / "project")
    sol = Tree()
    sol.add("locale/strings.csv", loc_csv(broken=False))
    sol.write(task / "solution")


# ================================================================ Localization: Polish .po with the German plural rule

PO_LANGS = ("de", "fr", "pl", "ru", "ja")
PO_HEADERS = {
    "de": "nplurals=2; plural=(n != 1);", "fr": "nplurals=2; plural=(n > 1);",
    "ru": "nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);",
    "ja": "nplurals=1; plural=0;",
    "pl": "nplurals=3; plural=(n==1 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) ? 1 : 2);",
}
PO_PL_BROKEN_HEADER = "nplurals=2; plural=(n != 1);"  # copied from de.po when the file was started

# (source file, msgid, de, fr, pl, ru, ja)
PO_SINGULAR = [
    ("scenes/main_menu.gd", "New Game", "Neues Spiel", "Nouvelle partie", "Nowa gra", "Новая игра", "ニューゲーム"),
    ("scenes/main_menu.gd", "Continue", "Fortsetzen", "Continuer", "Kontynuuj", "Продолжить", "つづきから"),
    ("scenes/main_menu.gd", "Settings", "Einstellungen", "Paramètres", "Ustawienia", "Настройки", "設定"),
    ("scenes/main_menu.gd", "Quit", "Beenden", "Quitter", "Wyjdź", "Выход", "終了"),
    ("scenes/pause_menu.gd", "Resume", "Weiter", "Reprendre", "Wznów", "Вернуться в игру", "再開"),
    ("scenes/pause_menu.gd", "Are you sure?", "Bist du sicher?", "Êtes-vous sûr ?", "Czy na pewno?", "Вы уверены?",
     "よろしいですか？"),
    ("scenes/pause_menu.gd", "Game saved.", "Spiel gespeichert.", "Partie sauvegardée.", "Gra zapisana.",
     "Игра сохранена.", "セーブしました。"),
    ("scenes/settings.gd", "Master volume", "Gesamtlautstärke", "Volume général", "Głośność ogólna", "Общая громкость",
     "マスター音量"),
    ("scenes/settings.gd", "Language", "Sprache", "Langue", "Język", "Язык", "言語"),
    ("scenes/settings.gd", "Fullscreen", "Vollbild", "Plein écran", "Pełny ekran", "Полноэкранный режим", "フルスクリーン"),
    ("scenes/settings.gd", "Back", "Zurück", "Retour", "Wstecz", "Назад", "戻る"),
    ("ui/inventory.gd", "Inventory", "Inventar", "Inventaire", "Ekwipunek", "Инвентарь", "持ち物"),
    ("ui/inventory.gd", "Equip", "Ausrüsten", "Équiper", "Załóż", "Экипировать", "装備する"),
    ("ui/inventory.gd", "Drop", "Ablegen", "Jeter", "Upuść", "Выбросить", "捨てる"),
    ("ui/shop.gd", "Shop", "Laden", "Boutique", "Sklep", "Магазин", "ショップ"),
    ("ui/shop.gd", "Buy", "Kaufen", "Acheter", "Kup", "Купить", "買う"),
    ("ui/shop.gd", "Sell", "Verkaufen", "Vendre", "Sprzedaj", "Продать", "売る"),
    ("ui/shop.gd", "Not enough gold.", "Nicht genug Gold.", "Pas assez d'or.", "Za mało złota.", "Недостаточно золота.",
     "ゴールドが足りません。"),
    ("ui/hud.gd", "Health", "Gesundheit", "Santé", "Zdrowie", "Здоровье", "体力"),
    ("ui/hud.gd", "Level %d", "Stufe %d", "Niveau %d", "Poziom %d", "Уровень %d", "レベル %d"),
    ("ui/hud.gd", "Press %s to interact", "Drücke %s zum Interagieren", "Appuyez sur %s pour interagir",
     "Naciśnij %s, aby wejść w interakcję", "Нажмите %s, чтобы взаимодействовать", "%s で調べる"),
    ("ui/quest_log.gd", "Quest log", "Questbuch", "Journal de quêtes", "Dziennik zadań", "Журнал заданий", "クエストログ"),
    ("ui/quest_log.gd", "Quest complete!", "Quest abgeschlossen!", "Quête terminée !", "Zadanie ukończone!",
     "Задание выполнено!", "クエスト達成！"),
    ("world/lantern.gd", "You found the lantern!", "Du hast die Laterne gefunden!", "Vous avez trouvé la lanterne !",
     "Znalazłeś latarnię!", "Вы нашли фонарь!", "ランタンを手に入れた！"),
    ("world/bridge.gd", "The bridge is out.", "Die Brücke ist eingestürzt.", "Le pont est effondré.", "Most jest zerwany.",
     "Мост разрушен.", "橋が落ちている。"),
]
# (source file, msgid, msgid_plural, {lang: forms}); pl has its third form ("many": 5, 12, 25 ...) last
PO_PLURAL = [
    ("ui/hud.gd", "%d coin", "%d coins", {
        "de": ["%d Münze", "%d Münzen"], "fr": ["%d pièce", "%d pièces"],
        "pl": ["%d moneta", "%d monety", "%d monet"], "ru": ["%d монета", "%d монеты", "%d монет"], "ja": ["%d ゴールド"]}),
    ("ui/hud.gd", "%d life left", "%d lives left", {
        "de": ["Noch %d Leben", "Noch %d Leben"], "fr": ["%d vie restante", "%d vies restantes"],
        "pl": ["Zostało %d życie", "Zostały %d życia", "Zostało %d żyć"],
        "ru": ["Осталась %d жизнь", "Осталось %d жизни", "Осталось %d жизней"], "ja": ["残りライフ %d"]}),
    ("ui/inventory.gd", "%d arrow", "%d arrows", {
        "de": ["%d Pfeil", "%d Pfeile"], "fr": ["%d flèche", "%d flèches"],
        "pl": ["%d strzała", "%d strzały", "%d strzał"], "ru": ["%d стрела", "%d стрелы", "%d стрел"], "ja": ["矢 %d 本"]}),
    ("ui/inventory.gd", "%d potion", "%d potions", {
        "de": ["%d Trank", "%d Tränke"], "fr": ["%d potion", "%d potions"],
        "pl": ["%d mikstura", "%d mikstury", "%d mikstur"], "ru": ["%d зелье", "%d зелья", "%d зелий"],
        "ja": ["ポーション %d 個"]}),
    ("world/timed_door.gd", "%d second left", "%d seconds left", {
        "de": ["Noch %d Sekunde", "Noch %d Sekunden"], "fr": ["%d seconde restante", "%d secondes restantes"],
        "pl": ["Została %d sekunda", "Zostały %d sekundy", "Zostało %d sekund"],
        "ru": ["Осталась %d секунда", "Осталось %d секунды", "Осталось %d секунд"], "ja": ["残り %d 秒"]}),
    ("ui/quest_log.gd", "%d chest opened", "%d chests opened", {
        "de": ["%d Truhe geöffnet", "%d Truhen geöffnet"], "fr": ["%d coffre ouvert", "%d coffres ouverts"],
        "pl": ["%d skrzynia otwarta", "%d skrzynie otwarte", "%d skrzyń otwartych"],
        "ru": ["Открыт %d сундук", "Открыто %d сундука", "Открыто %d сундуков"], "ja": ["宝箱を %d 個開けた"]}),
    ("ui/quest_log.gd", "%d minute played", "%d minutes played", {
        "de": ["%d Minute gespielt", "%d Minuten gespielt"], "fr": ["%d minute jouée", "%d minutes jouées"],
        "pl": ["%d minuta gry", "%d minuty gry", "%d minut gry"],
        "ru": ["%d минута в игре", "%d минуты в игре", "%d минут в игре"], "ja": ["プレイ時間 %d 分"]}),
]
PO_LANG_NAMES = {"de": "German", "fr": "French", "pl": "Polish", "ru": "Russian", "ja": "Japanese"}


def po_quote(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def po_file(lang: str | None, broken: bool) -> str:
    """messages.pot when lang is None, else a translated .po."""
    header = ["Project-Id-Version: Lanternlight 1.0", "MIME-Version: 1.0", "Content-Type: text/plain; charset=UTF-8",
              "Content-Transfer-Encoding: 8bit"]
    if lang:
        plural = PO_PL_BROKEN_HEADER if (lang == "pl" and broken) else PO_HEADERS[lang]
        header += [f"Language: {lang}", f"Language-Team: {PO_LANG_NAMES[lang]}", f"Plural-Forms: {plural}"]
    out = ["# Lanternlight UI strings." + (f" {PO_LANG_NAMES[lang]} translation." if lang else " Template."),
           'msgid ""', 'msgstr ""'] + [f'"{h}\\n"' for h in header] + [""]
    col = {lang_: i for i, lang_ in enumerate(PO_LANGS)}
    for src, msgid, *texts in PO_SINGULAR:
        out += [f"#: {src}", f"msgid {po_quote(msgid)}", f"msgstr {po_quote(texts[col[lang]] if lang else '')}", ""]
    for src, one, many, forms in PO_PLURAL:
        out += [f"#: {src}", f"msgid {po_quote(one)}", f"msgid_plural {po_quote(many)}"]
        if lang:
            fs = forms[lang][:2] if (lang == "pl" and broken) else forms[lang]
        else:
            fs = ["", ""]
        out += [f"msgstr[{i}] {po_quote(f)}" for i, f in enumerate(fs)] + [""]
    return "\n".join(out)


PO_SCRIPTS = {
    "scenes/main_menu.gd": """
        extends Control

        @onready var new_game: Button = %NewGame
        @onready var continue_button: Button = %Continue
        @onready var settings: Button = %Settings
        @onready var quit: Button = %Quit


        func _ready() -> void:
            new_game.text = tr("New Game")
            continue_button.text = tr("Continue")
            settings.text = tr("Settings")
            quit.text = tr("Quit")
            continue_button.disabled = not SaveGame.has_save()
            new_game.pressed.connect(func(): get_tree().change_scene_to_file("res://world/village.tscn"))
            continue_button.pressed.connect(SaveGame.load_and_continue)
            settings.pressed.connect(func(): get_tree().change_scene_to_file("res://scenes/settings.tscn"))
            quit.pressed.connect(get_tree().quit)
        """,
    "scenes/pause_menu.gd": """
        extends CanvasLayer

        @onready var resume: Button = %Resume
        @onready var save: Button = %Save
        @onready var quit: Button = %Quit
        @onready var toast: Label = %Toast


        func _ready() -> void:
            visible = false
            resume.text = tr("Resume")
            resume.pressed.connect(toggle)
            save.pressed.connect(_on_save)
            quit.pressed.connect(_on_quit)


        func _unhandled_input(event: InputEvent) -> void:
            if event.is_action_pressed("pause"):
                toggle()


        func toggle() -> void:
            visible = not visible
            get_tree().paused = visible


        func _on_save() -> void:
            SaveGame.save()
            toast.text = tr("Game saved.")


        func _on_quit() -> void:
            var dialog := ConfirmationDialog.new()
            dialog.dialog_text = tr("Are you sure?")
            dialog.confirmed.connect(func(): get_tree().change_scene_to_file("res://scenes/main_menu.tscn"))
            add_child(dialog)
            dialog.popup_centered()
        """,
    "scenes/settings.gd": """
        extends Control

        const LOCALES := ["en", "de", "fr", "pl", "ru", "ja"]

        @onready var volume_label: Label = %VolumeLabel
        @onready var volume: HSlider = %Volume
        @onready var language_label: Label = %LanguageLabel
        @onready var language: OptionButton = %LanguageOption
        @onready var fullscreen: CheckButton = %Fullscreen
        @onready var back: Button = %Back


        func _ready() -> void:
            _relabel()
            for code in LOCALES:
                language.add_item(TranslationServer.get_locale_name(code))
            language.selected = maxi(LOCALES.find(TranslationServer.get_locale().left(2)), 0)
            language.item_selected.connect(_on_language)
            volume.value = db_to_linear(AudioServer.get_bus_volume_db(0))
            volume.value_changed.connect(func(v): AudioServer.set_bus_volume_db(0, linear_to_db(v)))
            fullscreen.button_pressed = DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN
            fullscreen.toggled.connect(_on_fullscreen)
            back.pressed.connect(func(): get_tree().change_scene_to_file("res://scenes/main_menu.tscn"))


        func _relabel() -> void:
            volume_label.text = tr("Master volume")
            language_label.text = tr("Language")
            fullscreen.text = tr("Fullscreen")
            back.text = tr("Back")


        func _on_language(index: int) -> void:
            TranslationServer.set_locale(LOCALES[index])
            _relabel()


        func _on_fullscreen(on: bool) -> void:
            DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN if on else DisplayServer.WINDOW_MODE_WINDOWED)
        """,
    "ui/hud.gd": """
        extends CanvasLayer

        @onready var health_label: Label = %HealthLabel
        @onready var health_bar: ProgressBar = %HealthBar
        @onready var coins: Label = %Coins
        @onready var lives: Label = %Lives
        @onready var level: Label = %Level
        @onready var prompt: Label = %Prompt


        func _ready() -> void:
            health_label.text = tr("Health")
            prompt.visible = false
            Game.coins_changed.connect(_on_coins)
            Game.lives_changed.connect(_on_lives)
            Game.level_changed.connect(_on_level)
            Game.health_changed.connect(func(current, max_health): health_bar.value = 100.0 * current / max_health)


        func _on_coins(count: int) -> void:
            coins.text = tr_n("%d coin", "%d coins", count) % count


        func _on_lives(count: int) -> void:
            lives.text = tr_n("%d life left", "%d lives left", count) % count


        func _on_level(n: int) -> void:
            level.text = tr("Level %d") % n


        func show_prompt(action: String) -> void:
            var key := InputMap.action_get_events(action)[0].as_text()
            prompt.text = tr("Press %s to interact") % key
            prompt.visible = true


        func hide_prompt() -> void:
            prompt.visible = false
        """,
    "ui/inventory.gd": """
        extends PanelContainer

        @onready var title: Label = %Title
        @onready var list: ItemList = %Items
        @onready var equip: Button = %Equip
        @onready var drop: Button = %Drop
        @onready var ammo: Label = %Ammo
        @onready var potions: Label = %Potions


        func _ready() -> void:
            title.text = tr("Inventory")
            equip.text = tr("Equip")
            drop.text = tr("Drop")
            equip.pressed.connect(_on_equip)
            drop.pressed.connect(_on_drop)
            Game.inventory_changed.connect(refresh)
            refresh()


        func refresh() -> void:
            list.clear()
            for item in Game.inventory:
                list.add_item(tr(item.display_name), item.icon)
            ammo.text = tr_n("%d arrow", "%d arrows", Game.arrows) % Game.arrows
            potions.text = tr_n("%d potion", "%d potions", Game.potions) % Game.potions


        func _on_equip() -> void:
            for i in list.get_selected_items():
                Game.equip(Game.inventory[i])


        func _on_drop() -> void:
            for i in list.get_selected_items():
                Game.drop(Game.inventory[i])
        """,
    "ui/shop.gd": """
        extends PanelContainer

        @export var stock: Array[Resource] = []

        @onready var title: Label = %Title
        @onready var buy: Button = %Buy
        @onready var sell: Button = %Sell
        @onready var message: Label = %Message
        @onready var list: ItemList = %Stock


        func _ready() -> void:
            title.text = tr("Shop")
            buy.text = tr("Buy")
            sell.text = tr("Sell")
            for item in stock:
                list.add_item("%s  %d" % [tr(item.display_name), item.price], item.icon)
            buy.pressed.connect(_on_buy)
            sell.pressed.connect(_on_sell)


        func _on_buy() -> void:
            for i in list.get_selected_items():
                var item = stock[i]
                if Game.gold < item.price:
                    message.text = tr("Not enough gold.")
                    return
                Game.gold -= item.price
                Game.add_item(item)


        func _on_sell() -> void:
            for i in list.get_selected_items():
                Game.sell(stock[i])
        """,
    "ui/quest_log.gd": """
        extends PanelContainer

        @onready var title: Label = %Title
        @onready var entries: VBoxContainer = %Entries
        @onready var stats: Label = %Stats
        @onready var banner: Label = %Banner


        func _ready() -> void:
            title.text = tr("Quest log")
            banner.visible = false
            Game.quest_completed.connect(_on_quest_completed)


        func refresh() -> void:
            for child in entries.get_children():
                child.queue_free()
            for quest in Game.active_quests:
                var label := Label.new()
                label.text = tr(quest.title)
                entries.add_child(label)
            var minutes := int(Game.play_time / 60.0)
            stats.text = "%s\\n%s" % [
                tr_n("%d chest opened", "%d chests opened", Game.chests_opened) % Game.chests_opened,
                tr_n("%d minute played", "%d minutes played", minutes) % minutes,
            ]


        func _on_quest_completed(_quest) -> void:
            banner.text = tr("Quest complete!")
            banner.visible = true
            await get_tree().create_timer(2.5).timeout
            banner.visible = false
            refresh()
        """,
    "world/lantern.gd": """
        extends Area3D

        @export var item: Resource


        func _ready() -> void:
            body_entered.connect(_on_body_entered)


        func _on_body_entered(body: Node3D) -> void:
            if body.is_in_group("player"):
                Game.add_item(item)
                Game.toast(tr("You found the lantern!"))
                queue_free()
        """,
    "world/bridge.gd": """
        extends StaticBody3D

        @export var repaired := false

        @onready var blocker: CollisionShape3D = $Blocker
        @onready var sign_area: Area3D = $SignArea


        func _ready() -> void:
            blocker.disabled = repaired
            sign_area.body_entered.connect(_on_sign)


        func _on_sign(body: Node3D) -> void:
            if body.is_in_group("player") and not repaired:
                Game.toast(tr("The bridge is out."))
        """,
    "world/timed_door.gd": """
        extends Node3D

        @export var open_seconds := 12

        @onready var countdown: Label3D = $Countdown
        @onready var door: AnimationPlayer = $AnimationPlayer
        @onready var timer: Timer = $Timer

        var left := 0


        func open() -> void:
            left = open_seconds
            door.play("open")
            timer.start(1.0)
            timer.timeout.connect(_tick)
            _show()


        func _tick() -> void:
            left -= 1
            if left <= 0:
                timer.stop()
                door.play("close")
                countdown.text = ""
                return
            _show()


        func _show() -> void:
            countdown.text = tr_n("%d second left", "%d seconds left", left) % left
        """,
    "autoload/game.gd": """
        extends Node

        signal coins_changed(count: int)
        signal lives_changed(count: int)
        signal level_changed(n: int)
        signal health_changed(current: int, max_health: int)
        signal inventory_changed
        signal quest_completed(quest)

        var gold := 0:
            set(value):
                gold = value
                coins_changed.emit(gold)
        var lives := 3:
            set(value):
                lives = value
                lives_changed.emit(lives)
        var arrows := 0
        var potions := 0
        var chests_opened := 0
        var play_time := 0.0
        var inventory: Array = []
        var active_quests: Array = []


        func _process(delta: float) -> void:
            if not get_tree().paused:
                play_time += delta


        func add_item(item) -> void:
            inventory.append(item)
            inventory_changed.emit()


        func drop(item) -> void:
            inventory.erase(item)
            inventory_changed.emit()


        func equip(item) -> void:
            pass


        func sell(item) -> void:
            if item in inventory:
                inventory.erase(item)
                gold += item.price / 2
                inventory_changed.emit()


        func toast(text: String) -> void:
            print(text)
        """,
    "autoload/save_game.gd": """
        extends Node

        const PATH := "user://save.cfg"


        func has_save() -> bool:
            return FileAccess.file_exists(PATH)


        func save() -> void:
            var cfg := ConfigFile.new()
            cfg.set_value("player", "gold", Game.gold)
            cfg.set_value("player", "lives", Game.lives)
            cfg.set_value("player", "play_time", Game.play_time)
            cfg.save(PATH)


        func load_and_continue() -> void:
            var cfg := ConfigFile.new()
            if cfg.load(PATH) != OK:
                return
            Game.gold = cfg.get_value("player", "gold", 0)
            Game.lives = cfg.get_value("player", "lives", 3)
            Game.play_time = cfg.get_value("player", "play_time", 0.0)
            get_tree().change_scene_to_file("res://world/village.tscn")
        """,
}


def loc_po_project(broken: bool) -> Tree:
    t = Tree()
    translations = ", ".join(f'"res://locale/{lang}.po"' for lang in PO_LANGS)
    t.add("project.godot", f"""
        ; Engine configuration file.

        config_version=5

        [application]

        config/name="Lanternlight"
        run/main_scene="res://scenes/main_menu.tscn"
        config/features=PackedStringArray("4.4")

        [autoload]

        Game="*res://autoload/game.gd"
        SaveGame="*res://autoload/save_game.gd"

        [input]

        pause={{"deadzone": 0.5, "events": []}}

        [internationalization]

        locale/translations=PackedStringArray({translations})
        locale/fallback="en"
        """)
    for rel, code in PO_SCRIPTS.items():
        t.add(rel, code, indent_tabs=True)
    t.add("locale/messages.pot", po_file(None, broken))
    for lang in PO_LANGS:
        t.add(f"locale/{lang}.po", po_file(lang, broken))
    t.add(".gitignore", ".godot/\n/builds/\n")
    return t


def make_loc_po() -> None:
    task = TASKS / "loc-polish-counters"
    loc_po_project(broken=True).write(task / "project")
    sol = Tree()
    sol.add("locale/pl.po", po_file("pl", broken=False))
    sol.write(task / "solution")


# ================================================================ Steam: a _DoNotShip folder and stray logs, deep down

STEAM_APP, STEAM_WIN, STEAM_LINUX = "2208310", "2208311", "2208312"


def steam_build(t: Tree, platform: str, game: str = "Ashfall", strays: bool = True, app: str = STEAM_APP) -> None:
    b = f"build/{platform}"
    data = f"{b}/{game}_Data"

    def stub(rel: str, what: str) -> None:
        t.add(rel, f"placeholder: {what}\n")

    if platform == "windows":
        t.add(f"{b}/{game}.exe", b"MZ\x90\x00placeholder: game executable\n")
        t.add(f"{b}/UnityCrashHandler64.exe", b"MZ\x90\x00placeholder: crash handler\n")
        stub(f"{b}/UnityPlayer.dll", "Unity runtime")
        stub(f"{b}/UnityPlayer.pdb", "Unity runtime symbols")
        for f in ("EmbedRuntime/mono-2.0-bdwgc.dll", "EmbedRuntime/MonoPosixHelper.dll", "etc/mono/config"):
            stub(f"{b}/MonoBleedingEdge/{f}", "Mono runtime")
        plugins = ("steam_api64.dll", "lib_burst_generated.dll")
        bundles = "StandaloneWindows64"
    else:
        t.add(f"{b}/{game}.x86_64", b"\x7fELFplaceholder: game executable\n")
        stub(f"{b}/UnityPlayer.so", "Unity runtime")
        for f in ("x86_64/libmonobdwgc-2.0.so", "x86_64/libMonoPosixHelper.so", "etc/mono/config"):
            stub(f"{data}/MonoBleedingEdge/{f}", "Mono runtime")
        plugins = ("libsteam_api.so", "lib_burst_generated.so", "lib_burst_generated.so.debug")
        bundles = "StandaloneLinux64"
    t.add(f"{b}/steam_appid.txt", f"{app}\n")
    for f in ["app.info", "boot.config", "globalgamemanagers", "globalgamemanagers.assets", "resources.assets",
              "RuntimeInitializeOnLoads.json", "ScriptingAssemblies.json"] + [f"level{i}" for i in range(6)] \
            + [f"sharedassets{i}.assets" for i in range(6)]:
        stub(f"{data}/{f}", "Unity player data")
    for f in ("Assembly-CSharp.dll", "UnityEngine.dll", "UnityEngine.CoreModule.dll", "Unity.Burst.dll",
              "Newtonsoft.Json.dll", "Unity.Addressables.dll", "Unity.Localization.dll", "Mono.Security.dll"):
        stub(f"{data}/Managed/{f}", "managed assembly")
    for f in plugins:
        stub(f"{data}/Plugins/x86_64/{f}" if platform == "windows" else f"{data}/Plugins/{f}", "native plugin")
    for f in ("unity default resources", "unity_builtin_extra"):
        stub(f"{data}/Resources/{f}", "built-in resources")
    sa = f"{data}/StreamingAssets"
    for lang in ("en", "fr", "de", "es", "ja"):
        t.add(f"{sa}/Localization/{lang}.json", '{"locale": "%s"}\n' % lang)
    t.add(f"{sa}/aa/catalog.json", '{"m_LocatorId": "AddressablesMainContentCatalog"}\n')
    t.add(f"{sa}/aa/settings.json", '{"m_buildTarget": "%s"}\n' % bundles)
    for f in ("defaultlocalgroup_assets_all.bundle", "ui_assets_all.bundle", "levels_scenes_all.bundle", "audio_assets_all.bundle"):
        stub(f"{sa}/aa/{bundles}/{f}", "asset bundle")
    t.add(f"{sa}/Mods/ExampleMod/mod.json", '{"name": "ExampleMod", "version": "1.0.0", "entry": "main.lua"}\n')
    t.add(f"{sa}/Mods/ExampleMod/main.lua", '-- Example mod: prints a line when a level loads\nfunction on_level_loaded(name)\n'
                                            '  log("Loaded " .. name)\nend\n')
    t.add(f"{sa}/Mods/README.txt", "Drop mod folders here. See ExampleMod for the layout.\n")
    # the stray files
    if not strays:
        return
    if platform == "windows":
        t.add(f"{sa}/Mods/ExampleMod/build.log", "[mod-packer] packed ExampleMod (2 files)\n")
        burst = f"{b}/{game}_BurstDebugInformation_DoNotShip/Data/Plugins/x86_64"
        stub(f"{burst}/lib_burst_generated.txt", "Burst debug information")
        stub(f"{burst}/lib_burst_generated.pdb", "Burst debug symbols")
    else:
        t.add(f"{sa}/aa/{bundles}/buildlayout.log", "Addressables build layout\nGroup: Default Local Group (4 bundles)\n")


def steam_depot(depot: str, platform: str, exclusions: list[str], root: str | None = None) -> str:
    lines = [f'\t"FileExclusion" "{e}"' for e in exclusions]
    return ("\"DepotBuildConfig\"\n{\n"
            f"\t\"DepotID\" \"{depot}\"\n"
            f"\t\"ContentRoot\" \"..\\..\\build\\{root or platform}\\\"\n"
            "\t\"FileMapping\"\n\t{\n\t\t\"LocalPath\" \"*\"\n\t\t\"DepotPath\" \".\"\n\t\t\"Recursive\" \"1\"\n\t}\n"
            + "\n".join(lines) + "\n}\n")


STEAM_EXCLUDE = {"windows": ["*.pdb", "steam_appid.txt"], "linux": ["*.debug", "steam_appid.txt"]}
STEAM_EXCLUDE_FIXED = {"windows": ["*.pdb", "steam_appid.txt", "*.log", "*_BurstDebugInformation_DoNotShip/*"],
                       "linux": ["*.debug", "steam_appid.txt", "*.log"]}


def steam_project() -> Tree:
    t = Tree()
    steam_build(t, "windows")
    steam_build(t, "linux")
    t.add(f"steam/scripts/app_build_{STEAM_APP}.vdf", (
        "\"AppBuild\"\n{\n"
        f"\t\"AppID\" \"{STEAM_APP}\"\n"
        "\t\"Desc\" \"Patch 1.2.0\"\n"
        "\t\"ContentRoot\" \"..\\..\\build\\\"\n"
        "\t\"BuildOutput\" \"..\\output\\\"\n"
        "\t\"SetLive\" \"beta\"\n"
        "\t\"Depots\"\n\t{\n"
        f"\t\t\"{STEAM_WIN}\" \"depot_build_{STEAM_WIN}.vdf\"\n"
        f"\t\t\"{STEAM_LINUX}\" \"depot_build_{STEAM_LINUX}.vdf\"\n"
        "\t}\n}\n"))
    t.add(f"steam/scripts/depot_build_{STEAM_WIN}.vdf", steam_depot(STEAM_WIN, "windows", STEAM_EXCLUDE["windows"]))
    t.add(f"steam/scripts/depot_build_{STEAM_LINUX}.vdf", steam_depot(STEAM_LINUX, "linux", STEAM_EXCLUDE["linux"]))
    t.add("steam/upload.sh", f"""
        #!/usr/bin/env bash
        # Uploads build/ to the beta branch. Make it live on default in Steamworks after QA.
        set -euo pipefail
        cd "$(dirname "$0")"
        steamcmd +login "$STEAM_BUILD_USER" +run_app_build "$PWD/scripts/app_build_{STEAM_APP}.vdf" +quit
        """)
    t.add("CHANGELOG.txt", """
        Ashfall 1.2.0
        - New: mod support (StreamingAssets/Mods)
        - New: Spanish and Japanese text
        - Fixed: crash when loading a save from 1.0
        - Fixed: controller rumble stuck on after pausing
        """)
    return t


def make_steam() -> None:
    task = TASKS / "steam-patch-upload"
    steam_project().write(task / "project")
    sol = Tree()
    sol.add(f"steam/scripts/depot_build_{STEAM_WIN}.vdf", steam_depot(STEAM_WIN, "windows", STEAM_EXCLUDE_FIXED["windows"]))
    sol.add(f"steam/scripts/depot_build_{STEAM_LINUX}.vdf", steam_depot(STEAM_LINUX, "linux", STEAM_EXCLUDE_FIXED["linux"]))
    sol.write(task / "solution")


# ================================================================ Steam: a depot script copied from the other platform

TIDE_APP, TIDE_WIN, TIDE_LINUX = "3105520", "3105521", "3105522"
TIDE_EXCLUDE = {"windows": ["*.pdb", "steam_appid.txt"], "linux": ["*.debug", "steam_appid.txt"]}


def steam_platforms_project(broken: bool) -> Tree:
    t = Tree()
    steam_build(t, "windows", game="Tidebound", strays=False, app=TIDE_APP)
    steam_build(t, "linux", game="Tidebound", strays=False, app=TIDE_APP)
    t.add(f"steam/scripts/app_build_{TIDE_APP}.vdf", (
        "\"AppBuild\"\n{\n"
        f"\t\"AppID\" \"{TIDE_APP}\"\n"
        "\t\"Desc\" \"1.0.0 release candidate\"\n"
        "\t\"ContentRoot\" \"..\\..\\build\\\"\n"
        "\t\"BuildOutput\" \"..\\output\\\"\n"
        "\t\"SetLive\" \"rc\"\n"
        "\t\"Depots\"\n\t{\n"
        f"\t\t\"{TIDE_WIN}\" \"depot_build_{TIDE_WIN}.vdf\"\n"
        f"\t\t\"{TIDE_LINUX}\" \"depot_build_{TIDE_LINUX}.vdf\"\n"
        "\t}\n}\n"))
    t.add(f"steam/scripts/depot_build_{TIDE_WIN}.vdf", steam_depot(TIDE_WIN, "windows", TIDE_EXCLUDE["windows"]))
    # the bug: the Linux depot script was copied from the Windows one, ContentRoot and exclusions included
    t.add(f"steam/scripts/depot_build_{TIDE_LINUX}.vdf",
          steam_depot(TIDE_LINUX, "windows", TIDE_EXCLUDE["windows"]) if broken
          else steam_depot(TIDE_LINUX, "linux", TIDE_EXCLUDE["linux"]))
    t.add("steam/upload.sh", f"""
        #!/usr/bin/env bash
        # Uploads build/ to the "rc" branch for the release candidate. QA checks it on Windows and the Steam Deck,
        # then we set it live on default in Steamworks.
        set -euo pipefail
        cd "$(dirname "$0")"
        steamcmd +login "$STEAM_BUILD_USER" +run_app_build "$PWD/scripts/app_build_{TIDE_APP}.vdf" +quit
        """)
    t.add("steam/README.md", f"""
        # Steam uploads

        App {TIDE_APP} (Tidebound). Depots, as set up in Steamworks > SteamPipe > Depots:

        | Depot | Contents | Operating system |
        | --- | --- | --- |
        | {TIDE_WIN} | Windows 64-bit build | Windows |
        | {TIDE_LINUX} | Linux 64-bit build | Linux + SteamOS |

        CI writes each platform's build to `build/<platform>/` and archives the folder as it is. `upload.sh`
        runs the app build script; steamcmd writes logs and manifests to `steam/output/`.
        """)
    t.add("CHANGELOG.txt", """
        Tidebound 1.0.0
        - New: Linux and Steam Deck support
        - New: Japanese text
        - Fixed: tide clock drifting after a save is loaded
        - Fixed: controller prompts showing keyboard keys on the Steam Deck
        """)
    return t


def make_steam_platforms() -> None:
    task = TASKS / "steam-linux-depot"
    steam_platforms_project(broken=True).write(task / "project")
    sol = Tree()
    sol.add(f"steam/scripts/depot_build_{TIDE_LINUX}.vdf", steam_depot(TIDE_LINUX, "linux", TIDE_EXCLUDE["linux"]))
    sol.write(task / "solution")


# ================================================================ main

MAKERS = {
    "godot-export-check": make_godot,
    "unity-references-broke": make_unity,
    "unity-release-exceptions": make_unity_csharp,
    "unity-assembly-split": make_unity_assemblies,
    "roblox-publish-review": make_roblox,
    "unreal-gc-crash": make_unreal,
    "loc-playtest-strings": make_loc,
    "loc-polish-counters": make_loc_po,
    "steam-patch-upload": make_steam,
    "steam-linux-depot": make_steam_platforms,
}


def main(argv: list[str]) -> int:
    picked = [tid for tid in MAKERS if not argv or any(a in tid for a in argv)]
    if not picked:
        print(f"no task matches {' '.join(argv)}; tasks: {', '.join(MAKERS)}", file=sys.stderr)
        return 2
    for tid in picked:
        MAKERS[tid]()
        n = sum(1 for p in (TASKS / tid / "project").rglob("*") if p.is_file())
        print(f"{tid}: {n} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
