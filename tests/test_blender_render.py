import sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from blender_render import build_config

class BlenderRenderTests(unittest.TestCase):
    def test_render_config_is_validated(self):
        cfg=build_config(Path("/tmp/test.mp4"),30,1,90,1920,1080)
        self.assertEqual(cfg["fps"],30); self.assertEqual(cfg["end_frame"],90)
    def test_invalid_frame_range_is_rejected(self):
        with self.assertRaises(ValueError): build_config(Path("/tmp/test.mp4"),30,90,1,1920,1080)
    def test_non_mp4_output_is_rejected(self):
        with self.assertRaises(ValueError): build_config(Path("/tmp/test.mov"),30,1,90,1920,1080)

if __name__=="__main__": unittest.main()
