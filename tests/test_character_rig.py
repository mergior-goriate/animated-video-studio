import sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from render_timeline import _keyframe_expression

class CharacterRigTests(unittest.TestCase):
    def test_keyframe_expression_interpolates_and_holds(self):
        frames=[{"time":0,"x":0.2},{"time":1,"x":0.8},{"time":2,"x":0.5}]
        expr=_keyframe_expression(frames,"x",0.5)
        self.assertIn("if(lt(t,1.000000)",expr)
        self.assertIn("0.200000",expr)
        self.assertIn("0.800000",expr)
    def test_bad_keyframes_are_rejected(self):
        with self.assertRaises(ValueError):
            _keyframe_expression([{"time":1,"x":0.5},{"time":0,"x":0.2}],"x",0.5)

if __name__=="__main__": unittest.main()
