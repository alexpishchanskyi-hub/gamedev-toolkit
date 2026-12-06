"""Tests for godot-scene-builder.

The spec checks run everywhere. The build tests need Godot 4.3+ and run only when the GODOT
env var points at the binary:
  GODOT="/path/to/godot" python -m unittest tests.test_godot_scene_builder -v
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "plugins/godot/skills/godot-scene-builder"
BUILD = SKILL / "scripts/build_scene.gd"
EXAMPLES = SKILL / "assets/examples"
CHECK = ROOT / "tests/godot/check_scene.gd"
FIXTURE = ROOT / "tests/fixtures/godot_scene_builder_project"
GODOT = os.environ.get("GODOT")

# Built in this order: level.json instances the player scene built from player.json.
EXAMPLE_OUTPUTS = [
    ("player.json", "res://player/player.tscn"),
    ("level.json", "res://levels/level_1.tscn"),
    ("pause_menu.json", "res://ui/pause_menu.tscn"),
]


def _load_lint():
    spec = importlib.util.spec_from_file_location(
        "godot_lint_sb", ROOT / "plugins/godot/skills/godot-project-lint/scripts/godot_lint.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["godot_lint_sb"] = mod
    spec.loader.exec_module(mod)
    return mod


def res_paths(node: dict) -> list[str]:
    """Every res:// string in a node spec, its properties and its children."""
    found = re.findall(r'"(res://[^"]+)"', json.dumps(node))
    return found


class ExampleSpecTest(unittest.TestCase):
    """Runs without Godot: the examples are valid JSON and point at files that will exist."""

    def test_examples_reference_existing_or_earlier_files(self):
        made: set[str] = set()
        for name, out in EXAMPLE_OUTPUTS:
            spec = json.loads((EXAMPLES / name).read_text(encoding="utf-8"))
            self.assertEqual(set(spec), {"root"}, name)
            for path in res_paths(spec):
                on_disk = (FIXTURE / path[len("res://"):]).exists()
                self.assertTrue(on_disk or path in made, f"{name}: {path} missing from the fixture")
            made.add(out)

    def test_every_example_is_tested(self):
        self.assertEqual(sorted(p.name for p in EXAMPLES.glob("*.json")),
                         sorted(name for name, _ in EXAMPLE_OUTPUTS))


def run_godot(project: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([GODOT, "--headless", "--path", str(project), *args],
                          capture_output=True, text=True, timeout=300)


def between(text: str, begin: str, end: str) -> dict:
    return json.loads(text.split(begin, 1)[1].split(end, 1)[0])


@unittest.skipUnless(GODOT, "set GODOT=/path/to/godot to run")
class SceneBuilderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.project = cls.tmp / "project"
        shutil.copytree(FIXTURE, cls.project)
        imp = run_godot(cls.project, "--import")
        assert (cls.project / ".godot").is_dir(), "import failed:\n" + imp.stdout + imp.stderr
        cls.builds = {}
        for name, out in EXAMPLE_OUTPUTS:
            cls.builds[name] = cls.build(EXAMPLES / name, out)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def build(cls, spec: Path, out: str, *extra: str) -> tuple[int, dict | None, str]:
        r = run_godot(cls.project, "--script", str(BUILD), "--", str(spec), out, "--json", *extra)
        text = r.stdout + r.stderr
        rep = between(text, "SCENE_JSON_BEGIN", "SCENE_JSON_END") if "SCENE_JSON_BEGIN" in text else None
        return r.returncode, rep, text

    def check(self, res_path: str) -> dict:
        r = run_godot(self.project, "--script", str(CHECK), "--", res_path)
        return between(r.stdout + r.stderr, "CHECK_JSON_BEGIN", "CHECK_JSON_END")

    def write_spec(self, name: str, spec: dict) -> Path:
        path = self.tmp / name
        path.write_text(json.dumps(spec), encoding="utf-8")
        return path

    # ---------------------------------------------------------------- examples

    def test_examples_build(self):
        for name, out in EXAMPLE_OUTPUTS:
            with self.subTest(example=name):
                code, rep, text = self.builds[name]
                self.assertEqual(code, 0, text)
                self.assertTrue(rep["ok"] and rep["saved"], text)
                self.assertTrue((self.project / out[len("res://"):]).is_file())

    def test_player_scene(self):
        rep = self.check("res://player/player.tscn")
        self.assertTrue(rep["ok"])
        nodes = rep["nodes"]
        self.assertEqual(nodes["."], {"type": "CharacterBody2D", "script": "res://player/player.gd"})
        self.assertEqual({k: v["type"] for k, v in nodes.items() if k != "."},
                         {"Sprite": "Sprite2D", "Collision": "CollisionShape2D", "Camera": "Camera2D"})
        self.assertEqual(rep["groups"]["."], ["player"])
        text = (self.project / "player/player.tscn").read_text(encoding="utf-8")
        self.assertIn('type="CapsuleShape2D"', text)
        self.assertIn("speed = 220.0", text)
        self.assertIn("facing = 0", text)
        self.assertIn("process_callback = 0", text)  # "Physics"

    def test_level_scene(self):
        rep = self.check("res://levels/level_1.tscn")
        self.assertTrue(rep["ok"])
        nodes = rep["nodes"]
        # Instanced scenes bring their own children.
        self.assertEqual(nodes["Player"]["script"], "res://player/player.gd")
        self.assertIn("Player/Sprite", nodes)
        self.assertEqual(nodes["HUD/Score"]["type"], "Label")
        self.assertEqual(nodes["Coins/Coin1"], {"type": "Area2D", "script": "res://coin/coin.gd"})
        self.assertEqual(nodes["Ground/Visual"]["type"], "Polygon2D")
        text = (self.project / "levels/level_1.tscn").read_text(encoding="utf-8")
        self.assertRegex(text, r'\[node name="Player" parent="\."[^\]]* instance=ExtResource\(')
        self.assertIn('spawn_point = NodePath("../SpawnPoint")', text)
        self.assertIn("value = 5", text)
        self.assertIn("rotation = 0.785398", text)  # rotation_degrees 45
        _, rep, _ = self.builds["level.json"]
        by_path = {n["path"]: n for n in rep["nodes"]}
        self.assertEqual(by_path["Player"]["instance"], "res://player/player.tscn")

    def test_pause_menu_scene(self):
        rep = self.check("res://ui/pause_menu.tscn")
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["nodes"]["Panel/Buttons/Resume"]["type"], "Button")
        text = (self.project / "ui/pause_menu.tscn").read_text(encoding="utf-8")
        self.assertIn("process_mode = 3", text)  # "Always"
        self.assertIn("theme_override_constants/separation = 12", text)
        self.assertIn("unique_name_in_owner = true", text)
        self.assertIn("horizontal_alignment = 1", text)  # "Center"

    def test_godot_lint_is_clean_on_generated_scenes(self):
        lint = _load_lint()
        rep = lint.lint_project(self.project)
        generated = {out[len("res://"):] for _, out in EXAMPLE_OUTPUTS}
        on_generated = [f for f in rep["findings"] if f["file"] in generated]
        self.assertEqual(on_generated, [])
        self.assertEqual(rep["summary"]["error"], 0, rep["findings"])

    # ---------------------------------------------------------------- refusals

    def test_reports_every_problem_and_saves_nothing(self):
        spec = {"root": {"name": "Broken", "type": "Node2D", "children": [
            {"name": "Sprit", "type": "Sprte2D"},
            {"name": "Body", "type": "CharacterBody2D", "script": "res://coin/coin.gd"},
            {"name": "Mover", "type": "Node2D", "properties": {
                "positon": [1, 2], "global_position": [0, 0], "scale": "a lot"}},
            {"name": "Pic", "type": "Sprite2D", "properties": {"texture": "res://missing.png"}},
            {"name": "Shape", "type": "CollisionShape2D", "properties": {"shape": {"type": "Gradient"}}},
            {"name": "P", "scene": "res://ui/hud.tscn"},
            {"name": "P", "type": "Node"},
            {"name": "Hero", "type": "CharacterBody2D", "script": "res://player/player.gd",
             "properties": {"coins": 3, "facing": "UP"}},
            {"name": "Box", "type": "RectangleShape2D"},
            {"name": "Base", "type": "CollisionObject2D"},
            {"name": "Cam", "type": "Camera2D", "position": [1, 2]},
        ]}}
        code, rep, text = self.build(self.write_spec("broken.json", spec), "res://broken.tscn")
        self.assertEqual(code, 1, text)
        self.assertFalse(rep["saved"])
        self.assertFalse((self.project / "broken.tscn").exists())
        found = {(e["where"], e["code"]) for e in rep["errors"]}
        expected = {
            ("Broken/Sprit", "unknown-type"),
            ("Broken/Body", "script-mismatch"),
            ("Broken/Mover.positon", "unknown-property"),
            ("Broken/Mover.global_position", "not-stored"),
            ("Broken/Mover.scale", "bad-value"),
            ("Broken/Pic.texture", "missing-resource"),
            ("Broken/Shape.shape", "wrong-type"),
            ("Broken/P", "duplicate-name"),
            ("Broken/Hero.coins", "not-stored"),
            ("Broken/Hero.facing", "bad-value"),
            ("Broken/Box", "not-a-node"),
            ("Broken/Base", "abstract-type"),
            ("Broken/Cam", "unknown-key"),
        }
        self.assertEqual(found, expected, text)
        messages = {e["where"]: e["message"] for e in rep["errors"]}
        self.assertIn("did you mean Sprite2D?", messages["Broken/Sprit"])
        self.assertIn("did you mean position?", messages["Broken/Mover.positon"])
        self.assertIn("@export", messages["Broken/Hero.coins"])
        self.assertIn("set position instead", messages["Broken/Mover.global_position"])

    def test_refuses_to_overwrite_without_force(self):
        target = self.project / "ui/pause_menu.tscn"
        before = target.read_bytes()
        code, _, text = self.build(EXAMPLES / "pause_menu.json", "res://ui/pause_menu.tscn")
        self.assertEqual(code, 2, text)
        self.assertIn("--force", text)
        self.assertEqual(target.read_bytes(), before)

    def test_check_saves_nothing(self):
        code, rep, text = self.build(EXAMPLES / "pause_menu.json", "res://ui/checked.tscn", "--check")
        self.assertEqual(code, 0, text)
        self.assertFalse(rep["saved"])
        self.assertIn("Panel/Buttons/Quit", {n["path"] for n in rep["nodes"]})
        self.assertFalse((self.project / "ui/checked.tscn").exists())

    def test_bad_json_is_wrong_input(self):
        path = self.tmp / "bad.json"
        path.write_text('{"root": {"name": "X",}', encoding="utf-8")
        code, _, text = self.build(path, "res://x.tscn")
        self.assertEqual(code, 2, text)
        self.assertIn("line", text)


if __name__ == "__main__":
    unittest.main()
