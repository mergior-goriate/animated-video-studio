import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from sculta_scene import SCENES, build_pipe


class ScultaSceneTests(unittest.TestCase):
    def test_all_presets_generate_named_multi_part_sources(self):
        for scene in SCENES:
            with self.subTest(scene=scene):
                source = build_pipe(scene)
                self.assertIn('units("m")', source)
                self.assertGreater(source.count(" = "), 2)
                self.assertIn("mat(", source)

    def test_unknown_scene_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown scene"):
            build_pipe("underwater_city")

    def test_environment_catalog_covers_required_types(self):
        self.assertTrue({
            "house", "town", "village", "forest", "beach", "mountain",
            "school", "laboratory", "office",
        }.issubset(set(SCENES)))


if __name__ == "__main__":
    unittest.main()
