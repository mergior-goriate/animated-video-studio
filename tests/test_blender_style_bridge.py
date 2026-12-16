import copy, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from style_engineering import load_profile
from blender_style_bridge import build_bridge_config

class BlenderStyleBridgeTests(unittest.TestCase):
    def setUp(self): self.profile=load_profile("classic-cel-3d")
    def test_config_declares_non_destructive_contract(self):
        with tempfile.TemporaryDirectory() as folder:
            src=Path(folder)/"source.blend"; src.write_bytes(b"blend")
            cfg=build_bridge_config(src,Path(folder)/"styled.blend",self.profile)
            self.assertEqual(cfg["renderer"],"BLENDER_EEVEE_NEXT")
            self.assertIn("keyframes",cfg["preserves"])
            self.assertIn("solidify_silhouette_outlines",cfg["changes"])
    def test_source_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            src=Path(folder)/"source.blend"; src.write_bytes(b"blend")
            with self.assertRaises(ValueError): build_bridge_config(src,src,self.profile)
    def test_existing_output_is_protected(self):
        with tempfile.TemporaryDirectory() as folder:
            src=Path(folder)/"source.blend"; out=Path(folder)/"styled.blend"
            src.write_bytes(b"source"); out.write_bytes(b"existing")
            with self.assertRaises(FileExistsError): build_bridge_config(src,out,self.profile)
            self.assertEqual(out.read_bytes(),b"existing")
    def test_invalid_outline_ratio_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            src=Path(folder)/"source.blend"; src.write_bytes(b"blend")
            profile=copy.deepcopy(self.profile); profile["render_hints"]["outline_width_ratio"]=2
            with self.assertRaises(ValueError): build_bridge_config(src,Path(folder)/"out.blend",profile)
    def test_non_blend_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            src=Path(folder)/"scene.obj"; src.write_text("mesh")
            with self.assertRaises(ValueError): build_bridge_config(src,Path(folder)/"out.blend",self.profile)

if __name__=="__main__": unittest.main()
