import hashlib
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
        def asset(asset_id, kind, filename, mime_type, audio_role=None):
            path = self.root / filename
            record = {
                "asset_id": asset_id, "kind": kind, "source_type": "imported",
                "licence_status": "user_owned", "review_status": "approved",
                "created_at": "2026-12-16T00:00:00Z", "reviewer": "test",
                "reviewed_at": "2026-12-16T00:00:00Z", "file": filename,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "file_size_bytes": path.stat().st_size, "mime_type": mime_type
            }
            if audio_role:
                record["audio_role"] = audio_role
            return record
        self.manifest = {"schema_version": "1.0", "assets": [
            asset("background-asset", "image", "background.png", "image/png"),
            asset("voice-asset", "audio", "voice.wav", "audio/x-wav", "narration")
        ]}
        self.graph = {
            "schema_version": "1.0",
            "project": {"title": "Scene Graph Test", "fps": 30},
            "scenes": [{
                "scene_id": "intro", "duration_seconds": 4, "approval": "approved",
                "nodes": [
                    {"id": "bg", "type": "image", "asset_id": "background-asset", "z_index": 0},
                    {"id": "presenter-group", "type": "group",
                     "transform": {"x": 0.6, "y": 0.5, "scale": 0.8}},
                    {"id": "presenter", "type": "image", "asset_id": "background-asset",
                     "parent": "presenter-group", "z_index": 2,
                     "keyframes": [
                         {"time": 0, "x": 0.2, "y": 0.5, "rotation": 0, "easing": "ease_out"},
                         {"time": 3, "x": 0.8, "y": 0.5, "rotation": 8}
                     ]},
                    {"id": "voice", "type": "audio", "asset_id": "voice-asset",
                     "audio_role": "narration"},
                    {"id": "caption", "type": "text", "text": "Bem-vindo."},
                    {"id": "camera", "type": "camera", "movement": "pan_right"}
                ]
            }]
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_compiles_hierarchy_layers_text_audio_and_camera(self):
        result = compile_scene_graph(self.graph, self.root, self.manifest)
        shot = result["timeline"]["shots"][0]
        self.assertEqual(shot["camera"]["movement"], "pan_right")
        self.assertEqual(shot["animation"]["mode"], "pan_right")
        self.assertEqual(shot["on_screen_text"], "Bem-vindo.")
        self.assertEqual(len(shot["visual_layers"]), 2)
        self.assertEqual(shot["visual_layers"][1]["position"]["x"], 0.6)
        self.assertEqual(len(shot["visual_layers"][1]["keyframes"]), 9)
        self.assertEqual(shot["audio_layers"][0]["audio_role"], "narration")
        self.assertTrue(result["render_readiness"]["ready_for_render"])
        self.assertFalse(result["render_readiness"]["rendered"])

    def test_rejects_unapproved_scene(self):
        self.graph["scenes"][0]["approval"] = "pending"
        with self.assertRaisesRegex(ValueError, "not approved"):
            compile_scene_graph(self.graph, self.root, self.manifest)

    def test_rejects_unapproved_asset(self):
        self.manifest["assets"][0]["review_status"] = "pending"
        with self.assertRaisesRegex(ValueError, "not approved"):
            compile_scene_graph(self.graph, self.root, self.manifest)

    def test_rejects_duplicate_ids(self):
        self.graph["scenes"][0]["nodes"].append({"id": "bg", "type": "group"})
        with self.assertRaisesRegex(ValueError, "duplicate node id"):
            validate_scene_graph(self.graph, self.root, self.manifest)

    def test_rejects_parent_cycles(self):
        self.graph["scenes"][0]["nodes"] = [
            {"id": "a", "type": "group", "parent": "b"},
            {"id": "b", "type": "group", "parent": "a"},
            {"id": "bg", "type": "image", "asset_id": "background-asset"}
        ]
        with self.assertRaisesRegex(ValueError, "parent cycle"):
            validate_scene_graph(self.graph, self.root, self.manifest)

    def test_rejects_path_traversal(self):
        self.manifest["assets"][0]["file"] = "../outside.png"
        with self.assertRaisesRegex(ValueError, "escapes"):
            validate_scene_graph(self.graph, self.root, self.manifest)

    def test_rejects_invalid_keyframe_order(self):
        self.graph["scenes"][0]["nodes"][2]["keyframes"].reverse()
        with self.assertRaisesRegex(ValueError, "strictly time-ordered"):
            validate_scene_graph(self.graph, self.root, self.manifest)

    def test_rejects_missing_visual_layer(self):
        self.graph["scenes"][0]["nodes"] = [
            {"id": "voice", "type": "audio", "asset_id": "voice-asset", "audio_role": "narration"}
        ]
        with self.assertRaisesRegex(ValueError, "no image, video or SVG"):
            compile_scene_graph(self.graph, self.root, self.manifest)

    def test_compiled_graph_is_accepted_by_existing_renderer(self):
        timeline = compile_scene_graph(self.graph, self.root, self.manifest)
        command, _ = build_render_command(
            timeline, self.root, self.root / "render.mp4", "ffmpeg",
            profile="youtube-720p", work_dir=self.root
        )
        filter_graph = command[command.index("-filter_complex") + 1]
        self.assertIn("[vout]", filter_graph)
        self.assertIn("[aout]", filter_graph)
        self.assertIn("-map", command)
        self.assertIn("[vout]", command)
        self.assertIn("[aout]", command)
        self.assertIn("drawtext=", filter_graph)
        self.assertIn("amix=", filter_graph)

    def test_result_is_json_serializable(self):
        json.dumps(compile_scene_graph(self.graph, self.root, self.manifest))


if __name__ == "__main__":
    unittest.main()
