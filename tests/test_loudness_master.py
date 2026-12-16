import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"scripts"))
from loudness_master import parse_measurements,build_loudnorm_filter
class LoudnessTests(unittest.TestCase):
 def test_parse_ffmpeg_measurements(self):
  stderr='''[Parsed_loudnorm]\n{\n "input_i" : "-23.0",\n "input_tp" : "-2.0",\n "input_lra" : "5.0",\n "input_thresh" : "-33.0",\n "target_offset" : "0.1"\n}'''
  values=parse_measurements(stderr);self.assertEqual(values["input_i"],-23.0)
 def test_build_two_pass_filter(self):
  values={"input_i":-23,"input_tp":-2,"input_lra":5,"input_thresh":-33,"target_offset":.1}
  filt=build_loudnorm_filter(values)
  self.assertIn("I=-14",filt);self.assertIn("measured_TP=-2",filt);self.assertIn("linear=true",filt)
 def test_invalid_target_rejected(self):
  with self.assertRaises(ValueError):build_loudnorm_filter({"input_i":-23,"input_tp":-2,"input_lra":5,"input_thresh":-33,"target_offset":.1},target_i=2)
if __name__=="__main__":unittest.main()
