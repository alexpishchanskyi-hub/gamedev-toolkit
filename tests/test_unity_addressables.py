"""Tests for unity-addressables-audit's addressables_audit.py. Run: python -m unittest discover tests"""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = Path(__file__).resolve().parent / "fixtures"

_spec = importlib.util.spec_from_file_location(
    "addressables_audit", ROOT / "plugins/unity/skills/unity-addressables-audit/scripts/addressables_audit.py")
audit = importlib.util.module_from_spec(_spec)
sys.modules["addressables_audit"] = audit
_spec.loader.exec_module(audit)

PROJECT = FIX / "unity_addressables_project"
GROUPS = "Assets/AddressableAssetsData/AssetGroups/"


class AddressablesFixtureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rep = audit.audit(PROJECT)
        cls.found = {(f["code"], f["file"], f["line"]) for f in cls.rep["findings"]}

    def has(self, code, file, line=None):
        return any(c == code and f == file and (line is None or n == line) for c, f, n in self.found)

    def message(self, code, file):
        return next(f["message"] for f in self.rep["findings"] if f["code"] == code and f["file"] == file)

    def test_project_info(self):
        self.assertEqual(self.rep["unity_version"], "2022.3.50f1")
        self.assertEqual(self.rep["settings"], "Assets/AddressableAssetsData/AddressableAssetSettings.asset")
        groups = {g["name"]: g for g in self.rep["groups"]}
        self.assertEqual(list(groups), ["Default Local Group", "Enemies", "Characters", "Remote DLC", "Cosmetics"])
        self.assertEqual(groups["Default Local Group"]["folder_entries"], 2)  # Weapons/Sword, Weapons/Axe
        self.assertEqual(groups["Cosmetics"]["load"], "remote")
        self.assertEqual(groups["Enemies"]["load"], "local")
        self.assertEqual(self.rep["build_scenes"], ["Assets/Scenes/Boot.unity", "Assets/Scenes/Level1.unity"])

    def test_broken_entries_and_groups(self):
        self.assertTrue(self.has("missing-asset", GROUPS + "Characters.asset", 23))
        self.assertIn("Characters/Deleted", self.message("missing-asset", GROUPS + "Characters.asset"))
        self.assertTrue(self.has("missing-group", "Assets/AddressableAssetsData/AddressableAssetSettings.asset"))
        self.assertTrue(self.has("duplicate-address", GROUPS + "Default Local Group.asset"))

    def test_duplicated_dependencies(self):
        self.assertTrue(self.has("duplicate-dependency", "Assets/Materials/Shared.mat"))
        self.assertTrue(self.has("duplicate-dependency", "Assets/Textures/Shared.png"))
        msg = self.message("duplicate-dependency", "Assets/Materials/Shared.mat")
        self.assertIn("Characters via Assets/Prefabs/Orc.prefab", msg)
        self.assertIn("Enemies via Assets/Prefabs/Goblin.prefab", msg)

    def test_built_into_player_and_bundle(self):
        self.assertTrue(self.has("in-resources", "Assets/Resources/Icons/Coin.png"))
        self.assertTrue(self.has("player-and-bundle", "Assets/Prefabs/Player.prefab"))   # Boot.unity uses it
        self.assertTrue(self.has("player-and-bundle", "Assets/Scenes/Level1.unity"))     # addressable and in build
        self.assertTrue(self.has("player-and-bundle", "Assets/Audio/Hit.wav"))           # Resources/SoundBank uses it
        self.assertIn("Resources/SoundBank.asset", self.message("player-and-bundle", "Assets/Audio/Hit.wav"))

    def test_path_mismatch_in_every_profile(self):
        self.assertTrue(self.has("path-mismatch", GROUPS + "Remote DLC.asset"))
        self.assertIn("'Default', 'Production'", self.message("path-mismatch", GROUPS + "Remote DLC.asset"))
        self.assertFalse(self.has("path-mismatch", GROUPS + "Cosmetics.asset"))

    def test_keys_in_code(self):
        self.assertTrue(self.has("unknown-key", "Assets/Scripts/EnemySpawner.cs", 16))
        self.assertIn("Did you mean 'Enemies/Troll'?", self.message("unknown-key", "Assets/Scripts/EnemySpawner.cs"))
        self.assertTrue(self.has("unknown-key", "Assets/Scripts/WeaponRack.cs", 11))
        self.assertIn("'Player'? Keys are case-sensitive", self.message("unknown-key", "Assets/Scripts/WeaponRack.cs"))
        self.assertTrue(self.has("key-not-in-catalog", "Assets/Scripts/ShopUI.cs", 12))
        unknown = [f for f in self.rep["findings"] if f["code"] == "unknown-key"]
        self.assertEqual(len(unknown), 2, "comments and strings inside strings must not count")

    def test_load_without_release(self):
        self.assertTrue(self.has("load-without-release", "Assets/Scripts/WeaponRack.cs", 8))
        for script in ("EnemySpawner.cs", "ShopUI.cs", "Loader.cs"):
            self.assertFalse(self.has("load-without-release", "Assets/Scripts/" + script), script)

    def test_clean_files_have_no_findings(self):
        clean = ("Assets/Scripts/Loader.cs", "Assets/Weapons", "Assets/Prefabs/Goblin.prefab", "Assets/Prefabs/Orc.prefab",
                 "Assets/Prefabs/Troll.prefab", "Assets/Materials/Goblin.mat", "Assets/Materials/Wood.mat",
                 "Assets/DLC", "Assets/Scenes/Boot.unity", "Assets/Scenes/Sandbox.unity", "Assets/UI/Coin.png",
                 GROUPS + "Enemies.asset", GROUPS + "Cosmetics.asset")
        bad = [f for f in self.found if f[1].startswith(clean)]
        self.assertEqual(bad, [])

    def test_exact_finding_count(self):
        self.assertEqual(self.rep["summary"], {"error": 5, "warning": 8, "info": 1})

    def test_cli_formats_and_exit_codes(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(audit.main([str(PROJECT), "--json"]), 1)
        self.assertEqual(json.loads(out.getvalue())["summary"], self.rep["summary"])
        out = io.StringIO()
        with redirect_stdout(out):
            audit.main([str(PROJECT), "--format", "github"])
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), len(self.rep["findings"]))
        self.assertTrue(any(x.startswith("::notice file=") and "WeaponRack.cs,line=8,title=load-without-release::" in x
                            for x in lines))
        with redirect_stdout(io.StringIO()):
            self.assertEqual(audit.main([str(FIX / "godot4_project")]), 2)
            self.assertEqual(audit.main([str(FIX / "unity_project")]), 0)  # no Addressables: nothing to check


class AddressablesUnitTest(unittest.TestCase):
    def test_yaml_subset(self):
        docs = audit.parse_yaml("%YAML 1.1\n--- !u!114 &1\nMonoBehaviour:\n  m_Name: 'It''s'\n  m_List:\n  - a\n"
                                "  - {fileID: 1, guid: abc, type: 2}\n  m_Map:\n    m_Id: x\n  m_Empty: []\n"
                                "  m_Entries:\n  - m_GUID: g\n    m_Labels:\n    - one\n  - m_GUID: h\n"
                                "    m_Labels: []\n  m_Long: 'first\n    second'\n")
        mb = docs[0]["MonoBehaviour"]
        self.assertEqual(mb["m_Name"], "It's")
        self.assertEqual(mb["m_List"], ["a", {"fileID": "1", "guid": "abc", "type": "2"}])
        self.assertEqual(mb["m_Map"], {"m_Id": "x"})
        self.assertEqual(mb["m_Empty"], [])
        self.assertEqual(mb["m_Entries"], [{"m_GUID": "g", "m_Labels": ["one"]}, {"m_GUID": "h", "m_Labels": []}])
        self.assertEqual(mb["m_Long"], "first second")

    def test_path_kind(self):
        kind = audit.path_kind
        self.assertEqual(kind("[UnityEngine.AddressableAssets.Addressables.BuildPath]/[BuildTarget]"), "local")
        self.assertEqual(kind("{UnityEngine.AddressableAssets.Addressables.RuntimePath}/[BuildTarget]"), "local")
        self.assertEqual(kind("ServerData/[BuildTarget]"), "remote")
        self.assertEqual(kind("https://cdn.example.com/[BuildTarget]"), "remote")
        self.assertIsNone(kind("Builds/Custom"))

    def test_strip_comments_keeps_strings_and_lines(self):
        src = 'a("//x"); // c\n/* b\nc */ d(@"q""//")\n'
        out = audit.strip_comments(src)
        self.assertEqual(out.count("\n"), src.count("\n"))
        self.assertIn('"//x"', out)
        self.assertIn('@"q""//"', out)
        self.assertNotIn("c */", out)

    def test_folder_entries_skip_scripts_and_editor_folders(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            shutil.copytree(PROJECT, tmp / "p")
            weapons = tmp / "p/Assets/Weapons"
            (weapons / "Editor").mkdir()
            for rel in ("Editor/Tool.prefab", "Spin.cs"):
                (weapons / rel).write_text("x", encoding="utf-8")
                guid = hashlib.md5(rel.encode()).hexdigest()
                (weapons / (rel + ".meta")).write_text(f"fileFormatVersion: 2\nguid: {guid}\n", encoding="utf-8")
            rep = audit.audit(tmp / "p")
            groups = {g["name"]: g for g in rep["groups"]}
            self.assertEqual(groups["Default Local Group"]["folder_entries"], 2)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
