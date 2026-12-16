import copy, json, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from style_engineering import apply_style_to_prompt_packages, apply_style_to_scene_graph, compile_style, load_profile, validate_profile

class StyleEngineeringTests(unittest.TestCase):
 def setUp(self): self.profile=load_profile("classic-cel-3d")
 def test_builtin_profile_valid(self): self.assertEqual(validate_profile(self.profile),[])
 def test_compiler_keeps_existing_animation_engine(self):
  result=compile_style(self.profile)
  self.assertEqual(result["animation_engine"],"existing_animated_video_studio")
  self.assertFalse(result["animation_data_modified"])
 def test_rejects_invalid_palette(self):
  p=copy.deepcopy(self.profile); p["palette"]["base"]=["not-a-colour"]
  self.assertTrue(validate_profile(p))
 def test_prompt_enrichment_preserves_motion_and_input(self):
  doc={"storyboard":{"shots":[{"shot_id":"S1","animation":{"direction":"walk"},"visual":{"prompt_package":{"image_prompt":"subject","motion_prompt":"walk","negative_prompt":"blur"}}}]}}
  original=copy.deepcopy(doc); out=apply_style_to_prompt_packages(doc,self.profile)
  self.assertEqual(doc,original); shot=out["storyboard"]["shots"][0]
  self.assertEqual(shot["animation"],{"direction":"walk"})
  self.assertIn("STYLE ENGINEERING DIRECTIVES",shot["visual"]["prompt_package"]["image_prompt"])
  self.assertIn("walk",shot["visual"]["prompt_package"]["motion_prompt"])
 def test_scene_graph_adapter_never_changes_transforms_or_keyframes(self):
  graph={"project":{"title":"test"},"scenes":[{"nodes":[{"id":"actor","type":"image","transform":{"x":.2},"keyframes":[{"time":0},{"time":1}]},{"id":"voice","type":"audio"}]}]}
  original=copy.deepcopy(graph); out=apply_style_to_scene_graph(graph,self.profile); actor=out["scenes"][0]["nodes"][0]
  self.assertEqual(actor["transform"],original["scenes"][0]["nodes"][0]["transform"])
  self.assertEqual(actor["keyframes"],original["scenes"][0]["nodes"][0]["keyframes"])
  self.assertNotIn("style",out["scenes"][0]["nodes"][1]); self.assertEqual(graph,original)
  self.assertFalse(out["style_engineering"]["animation_data_modified"])
 def test_json_serializable(self): json.dumps(apply_style_to_scene_graph({"project":{},"scenes":[]},self.profile))

if __name__=="__main__": unittest.main()
