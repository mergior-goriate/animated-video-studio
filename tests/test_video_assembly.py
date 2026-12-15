import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from video_assembly import concat_entry


class ConcatEntryTests(unittest.TestCase):
    def test_normal_path(self):
        self.assertEqual(
            concat_entry(Path("/project/media/shot one.mp4")),
            "file '/project/media/shot one.mp4'\n"
        )

    def test_single_quote_is_escaped(self):
        self.assertEqual(
            concat_entry(Path("/project/media/artist's shot.mp4")),
            "file '/project/media/artist'\\''s shot.mp4'\n"
        )

    def test_newline_is_rejected(self):
        with self.assertRaises(ValueError):
            concat_entry(Path("/project/media/bad\nname.mp4"))


if __name__ == "__main__":
    unittest.main()
