import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import add_character


class PortugueseCharacterAliasTests(unittest.TestCase):
    def test_all_portuguese_aliases_resolve_to_existing_assets(self):
        expected = {
            "astronauta": "astronaut",
            "cientista": "researcher",
            "explorador": "ecologist",
            "guia": "presenter",
            "leitor": "archivist",
            "tecnico": "maker",
        }
        self.assertEqual(add_character.CHARACTER_ALIASES, expected)
        for alias, canonical in expected.items():
            with self.subTest(alias=alias):
                self.assertIn(alias, add_character.CHARACTERS)
                self.assertTrue((add_character.CHARACTER_DIR / f"{canonical}.webp").is_file())

    def test_canonical_names_remain_supported(self):
        for name in ("presenter", "researcher", "ecologist", "astronaut", "maker", "archivist"):
            with self.subTest(name=name):
                self.assertIn(name, add_character.CHARACTERS)
                self.assertEqual(add_character.CHARACTER_ALIASES.get(name, name), name)


if __name__ == "__main__":
    unittest.main()
