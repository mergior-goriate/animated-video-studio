import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"scripts"))
from captions import build_captions
class CaptionTests(unittest.TestCase):
 def setUp(self):
  self.timeline={"timeline":{"shots":[{"shot_id":"S1","start_seconds":0,"end_seconds":2.5,"narration":"A primeira frase da narração."},{"shot_id":"S2","start_seconds":2.5,"end_seconds":5,"narration":"Segunda frase."},{"shot_id":"S3","start_seconds":5,"end_seconds":6,"narration":""}]}}
 def test_srt_has_sequence_and_comma_milliseconds(self):
  text=build_captions(self.timeline,"srt")
  self.assertIn("1\n00:00:00,000 --> 00:00:02,500",text);self.assertIn("2\n00:00:02,500 --> 00:00:05,000",text)
 def test_vtt_header_and_decimal_separator(self):
  text=build_captions(self.timeline,"vtt")
  self.assertTrue(text.startswith("WEBVTT\n\n"));self.assertIn("00:00:00.000 --> 00:00:02.500",text)
 def test_bad_timing_is_rejected(self):
  self.timeline["timeline"]["shots"][0]["end_seconds"]=0
  with self.assertRaises(ValueError):build_captions(self.timeline)
if __name__=="__main__":unittest.main()
