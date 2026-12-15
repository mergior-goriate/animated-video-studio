import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_project import validate_manifest


class ValidateManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "media").mkdir()
        (self.root / "media" / "shot.mp4").write_bytes(b"placeholder")
        self.manifest = self.root / "manifest.json"
        self.data = {
            "project": "test",
            "output": "exports/final.mp4",
            "video": {"width": 1920, "height": 1080, "fps": 30},
            "audio": {"sample_rate": 48000, "channels": 2},
            "shots": [{
                "shot_id": "S01_SH01",
                "file": "media/shot.mp4",
                "duration_seconds": 3.5
            }]
        }

    def tearDown(self):
        self.temp.cleanup()

    def write_manifest(self):
        self.manifest.write_text(json.dumps(self.data), encoding="utf-8")

    def test_valid_manifest(self):
        self.write_manifest()
        errors, data = validate_manifest(self.manifest)
        self.assertEqual(errors, [])
        self.assertEqual(data["project"], "test")

    def test_missing_media_is_reported(self):
        self.data["shots"][0]["file"] = "media/missing.mp4"
        self.write_manifest()
        errors, _ = validate_manifest(self.manifest)
        self.assertTrue(any("media file not found" in item for item in errors))

    def test_path_traversal_is_rejected(self):
        self.data["shots"][0]["file"] = "../outside.mp4"
        self.write_manifest()
        errors, _ = validate_manifest(self.manifest)
        self.assertTrue(any("escapes the project directory" in item for item in errors))

    def test_duplicate_shot_ids_are_rejected(self):
        self.data["shots"].append(dict(self.data["shots"][0]))
        self.write_manifest()
        errors, _ = validate_manifest(self.manifest)
        self.assertTrue(any("duplicate shot_id" in item for item in errors))

    def test_invalid_video_dimensions_are_rejected(self):
        self.data["video"]["width"] = 0
        self.data["video"]["fps"] = float("nan")
        self.write_manifest()
        errors, _ = validate_manifest(self.manifest)
        self.assertTrue(any("video.width" in item for item in errors))
        self.assertTrue(any("video.fps" in item for item in errors))

    def test_non_object_manifest_is_rejected(self):
        self.manifest.write_text("[]", encoding="utf-8")
        errors, _ = validate_manifest(self.manifest)
        self.assertTrue(any("root must be a JSON object" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
