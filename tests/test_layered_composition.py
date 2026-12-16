import shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from render_timeline import build_render_command, render

class LayeredCompositionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name); (self.root/"media").mkdir()
        (self.root/"media"/"bg.png").write_bytes(b"placeholder"); (self.root/"media"/"fg.png").write_bytes(b"placeholder")
        self.timeline={"project":{"fps":30},"timeline":{"shots":[{"shot_id":"S1","start_seconds":0,"duration_seconds":2,
            "visual_layers":[{"kind":"image","file":"media/fg.png","z_index":5,"depth":1,"position":{"x":0.7,"y":0.5},"scale":0.5,"opacity":0.8},
                             {"kind":"image","file":"media/bg.png","z_index":0,"depth":0}],
            "animation":{"mode":"pan_right"},"audio_layers":[]}]}}
    def tearDown(self): self.temp.cleanup()
    def test_layers_are_sorted_and_composited_with_depth_motion(self):
        work=self.root/"tmp"; work.mkdir()
        cmd,_=build_render_command(self.timeline,self.root,self.root/"out.mp4","/usr/bin/ffmpeg","youtube-720p",work)
        graph=cmd[cmd.index("-filter_complex")+1]
        self.assertLess(graph.index("s0base"),graph.index("s0layer1"))
        self.assertIn("overlay=x=",graph); self.assertIn("colorchannelmixer=aa=0.8000",graph)
        self.assertIn("51.200",graph)
    def test_invalid_layer_metadata_is_rejected(self):
        self.timeline["timeline"]["shots"][0]["visual_layers"][1]["depth"]=1.5
        with self.assertRaisesRegex(ValueError,"depth"): build_render_command(self.timeline,self.root,self.root/"out.mp4","ffmpeg")
    def test_single_layer_legacy_timeline_remains_supported(self):
        self.timeline["timeline"]["shots"][0]["visual_layers"]=[{"kind":"image","file":"media/bg.png"}]
        work=self.root/"tmp"; work.mkdir()
        cmd,_=build_render_command(self.timeline,self.root,self.root/"out.mp4","ffmpeg","youtube-720p",work)
        self.assertIn("concat=n=1:v=1:a=0","".join(cmd))
    @unittest.skipUnless(shutil.which("ffmpeg"),"FFmpeg required")
    def test_real_two_layer_alpha_composite_renders(self):
        media=self.root/"media"; bg=media/"real-bg.png"; fg=media/"real-fg.png"
        subprocess.run([shutil.which("ffmpeg"),"-y","-f","lavfi","-i","color=c=blue:s=640x360","-frames:v","1",str(bg)],check=True,capture_output=True)
        subprocess.run([shutil.which("ffmpeg"),"-y","-f","lavfi","-i","color=c=red@0.5:s=200x120,format=rgba","-frames:v","1",str(fg)],check=True,capture_output=True)
        self.timeline["timeline"]["shots"][0]["duration_seconds"]=1
        self.timeline["timeline"]["shots"][0]["visual_layers"]=[{"kind":"image","file":"media/real-bg.png","z_index":0,"depth":0},{"kind":"image","file":"media/real-fg.png","z_index":1,"depth":1,"scale":0.5,"opacity":0.8}]
        out=self.root/"layers.mp4"; result=render(self.timeline,self.root,out,"youtube-720p")
        self.assertEqual(result["status"],"rendered"); self.assertGreater(out.stat().st_size,0)

if __name__=="__main__": unittest.main()
