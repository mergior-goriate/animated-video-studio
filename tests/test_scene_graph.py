import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from scene_graph import compile_scene_graph, validate_scene_graph
from render_timeline import build_render_command


class SceneGraphTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "background.png").write_bytes(b"fake-image")
        (self.root / "voice.wav").write_bytes(b"fake-audio")
        self.graph = {
            "schema_version": "1.0",
            "project": {"title": "Scene Graph Test", "fps": 30},
            "scenes": [{
                "scene_id": "intro", "duration_seconds": 4,
                "nodes": [
                    {"id": "bg", "type": "image", "file": "background.png", "z_index": 0},
                    {"id": "presenter-group", "type": "group",
                     "transform": {"x": 0.6, "y": 0.5, "scale": 0.8}},
                    {"id": "presenter", "type": "image", "file": "background.png",
                     "parent": "presenter-group", "z_index": 2,
                     "keyframes": [
                         {"time": 0, "x": 0.2, "y": 0.5, "rotation": 0, "easing": "ease_out"},
                         {"time": 3, "x": 0.8, "y": 0.5, "rotation": 8}
                     ]},
                    {"id": "voice", "type": "audio", "file": "voice.wav",
                     "audio_role": "narration"},
                    {"id": "caption", "type": "text", "text": "Bem-vindo."},
                    {"id": "camera", "type": "camera", "movement": "pan_right"}
                ]
            }]
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_compiles_hierarchy_layers_text_audio_and_camera(self):
        result = compile_scene_graph(self.graph, self.root)
        shot = result["timeline"]["shots"][0]
        self.assertEqual(shot["camera"]["movement"], "pan_right")
        self.assertEqual(shot["animation"]["mode"], "pan_right")
        self.assertEqual(shot["on_screen_text"], "Bem-vindo.")
        self.assertEqual(len(shot["visual_layers"]), 2)
        self.assertEqual(shot["visual_layers"][1]["position"]["x"], 0.6)
        self.assertEqual(len(shot["visual_layers"][1]["keyframes"]), 9)
        self.assertEqual(shot["audio_layers"][0]["audio_role"], "narration")
        self.assertFalse(result["render_readiness"]["rendered"])

    def test_rejects_duplicate_ids(self):
        self.graph["scenes"][0]["nodes"].append({"id": "bg", "type": "group"})
        with self.assertRaisesRegex(ValueError, "duplicate node id"):
            validate_scene_graph(self.graph, self.root)

    def test_rejects_parent_cycles(self):
        self.graph["scenes"][0]["nodes"] = [
            {"id": "a", "type": "group", "parent": "b"},
            {"id": "b", "type": "group", "parent": "a"},
            {"id": "bg", "type": "image", "file": "background.png"}
        ]
        with self.assertRaisesRegex(ValueError, "parent cycle"):
            validate_scene_graph(self.graph, self.root)

    def test_rejects_path_traversal(self):
        self.graph["scenes"][0]["nodes"][0]["file"] = "../outside.png"
        with self.assertRaisesRegex(ValueError, "escapes"):
            validate_scene_graph(self.graph, self.root)

    def test_rejects_invalid_keyframe_order(self):
        self.graph["scenes"][0]["nodes"][2]["keyframes"].reverse()
        with self.assertRaisesRegex(ValueError, "strictly time-ordered"):
            validate_scene_graph(self.graph, self.root)

    def test_rejects_missing_visual_layer(self):
        self.graph["scenes"][0]["nodes"] = [
            {"id": "voice", "type": "audio", "file": "voice.wav", "audio_role": "narration"}
        ]
        with self.assertRaisesRegex(ValueError, "no image, video or SVG"):
            compile_scene_graph(self.graph, self.root)

    def test_compiled_graph_is_accepted_by_existing_renderer(self):
        timeline = compile_scene_graph(self.graph, self.root)
        command, _ = build_render_command(
            timeline, self.root, self.root / "render.mp4", "ffmpeg",
            profile="youtube-720p", work_dir=self.root
        )
        self.assertIn("-filter_complex", command)
        self.assertIn("concat=n=1:v=1:a=0", command)

    def test_result_is_json_serializable(self):
        json.dumps(compile_scene_graph(self.graph, self.root))


if __name__ == "__main__":
    unittest.main()
