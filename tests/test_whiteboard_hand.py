import importlib.util
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from shot_planner import build_storyboard
from vector_whiteboard import prepare_svg


class WhiteboardHandTest(unittest.TestCase):
    def test_scene_enables_hand_only_when_requested(self):
        storyboard = build_storyboard({
            "project": {"title": "Test"},
            "scenes": [{"id": "a", "whiteboard_hand": True}, {"id": "b"}],
        })
        first, second = storyboard["storyboard"]["shots"]
        self.assertEqual(first["animation"]["mode"], "whiteboard_draw")
        self.assertIs(first["animation"]["whiteboard_hand"], True)
        self.assertNotIn("whiteboard_hand", second["animation"])

    @unittest.skipUnless(importlib.util.find_spec("svgpathtools"), "requires svgpathtools")
    def test_pen_follows_strokes_and_lifts_between_them(self):
        with tempfile.TemporaryDirectory() as folder:
            svg = Path(folder) / "drawing.svg"
            svg.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 90">'
                '<g transform="translate(10 5)">'
                '<path fill="none" stroke="black" d="M 10 20 H 60"/>'
                '<path fill="none" stroke="black" d="M 85 25 V 45"/></g></svg>',
                encoding="utf-8",
            )

            def pen_tip(progress):
                root = ET.fromstring(prepare_svg(svg, progress, hand=True))
                hand = next(element for element in root.iter() if element.get("data-whiteboard-hand"))
                x, y = re.search(r"translate\(([^)]+)\)", hand.get("transform"))[1].split()
                return float(x), float(y)

            self.assertEqual(pen_tip(0), (20, 25))
            self.assertEqual(pen_tip(0.195), (45, 25))
            self.assertLess(pen_tip(0.445)[1], 25)
            self.assertEqual(pen_tip(0.5), (95, 30))
            self.assertEqual(pen_tip(1), (95, 50))
            self.assertNotIn(b"data-whiteboard-hand", prepare_svg(svg, 0.5))
