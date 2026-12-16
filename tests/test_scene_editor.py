import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class SceneEditorTests(unittest.TestCase):
    def test_server_is_syntax_valid_and_localhost_only(self):
        source = (ROOT / "scripts" / "scene_editor_server.py").read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn('args.host not in ("127.0.0.1", "localhost")', source)
        self.assertIn('"/api/export-blend"', source)
        self.assertIn('"/health"', source)

    def test_blender_builder_is_syntax_valid_and_creates_mesh_controls(self):
        source = (ROOT / "scripts" / "blender_scene_builder.py").read_text(encoding="utf-8")
        ast.parse(source)
        self.assertIn('mesh_objects=[o for o in imported if o.type=="MESH"]', source)
        self.assertIn('"CTRL_"+obj.name', source)
        self.assertIn('keyframe_insert', source)

    def test_editor_contains_required_workflows(self):
        source = (ROOT / "templates" / "scene-editor.html").read_text(encoding="utf-8")
        for term in ("TransformControls", "GLTFExporter", "data-mode", "rough", "metal", "export-blend", "data-kit"):
            with self.subTest(term=term):
                self.assertIn(term, source)

if __name__ == "__main__":
    unittest.main()
