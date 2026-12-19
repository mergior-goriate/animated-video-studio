import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from scripts.motion_graphics import render_frames, validate


class MotionGraphicsTests(unittest.TestCase):
    def test_renders_transparent_frames_and_manifest(self):
        spec = {
            "canvas": {"width": 320, "height": 180, "fps": 2},
            "duration_seconds": 1,
            "elements": [{"type": "title", "text": "AVS", "start": 0, "end": 1,
                          "x": .5, "y": .5, "font_size": 32}]
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = render_frames(spec, root)
            self.assertEqual(manifest["frame_count"], 2)
            frame = Image.open(root / "frame-000000.png")
            self.assertEqual(frame.mode, "RGBA")
            self.assertEqual(frame.size, (320, 180))
            self.assertTrue((root / "motion-graphics-manifest.json").is_file())

    def test_rejects_invalid_easing(self):
        spec = {"elements": [{"type": "title", "easing": "bounce"}]}
        with self.assertRaises(ValueError):
            validate(spec)

    def test_rejects_unknown_element(self):
        with self.assertRaises(ValueError):
            validate({"elements": [{"type": "particle-system"}]})


if __name__ == "__main__":
    unittest.main()
