import sys,tempfile,unittest,xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"scripts"))
from vector_whiteboard import prepare_svg,render_svg_sequence
class VectorWhiteboardTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.source=self.root/"drawing.svg"
  self.source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100"><path d="M0 0 L100 100" stroke="black" fill="none"/><path d="M0 100 L100 0" stroke="blue" fill="none"/></svg>',encoding="utf-8")
 def tearDown(self):self.temp.cleanup()
 def test_strokes_reveal_in_document_order(self):
  early=ET.fromstring(prepare_svg(self.source,.25));late=ET.fromstring(prepare_svg(self.source,.75))
  ep=[n for n in early.iter() if n.tag.endswith("path")];lp=[n for n in late.iter() if n.tag.endswith("path")]
  self.assertGreater(float(ep[0].get("stroke-dashoffset")),0);self.assertGreater(float(ep[1].get("stroke-dashoffset")),100)
  self.assertEqual(float(lp[0].get("stroke-dashoffset")),0);self.assertGreater(float(lp[1].get("stroke-dashoffset")),0)
 def test_white_background(self):self.assertIn('fill="white"',prepare_svg(self.source,1,True).decode())
 def test_external_references_rejected(self):
  self.source.write_text('<svg xmlns="http://www.w3.org/2000/svg"><image href="https://example.invalid/a.png"/></svg>')
  with self.assertRaisesRegex(ValueError,"external"):prepare_svg(self.source,.5)
 def test_doctype_rejected(self):
  self.source.write_text('<!DOCTYPE svg [<!ENTITY x "boom">]><svg xmlns="http://www.w3.org/2000/svg"/>')
  with self.assertRaisesRegex(ValueError,"entity"):prepare_svg(self.source,.5)
 def test_png_sequence_is_created(self):
  frames=render_svg_sequence(self.source,self.root/"frames",.2,10,320,180,True)
  self.assertEqual(len(frames),2);self.assertTrue(all(frame.read_bytes()[:4] == bytes((137,80,78,71)) for frame in frames))
if __name__=="__main__":unittest.main()
