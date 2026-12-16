import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from asset_manager import register_asset
from timeline_builder import build_timeline


class AudioAssetTimelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "media").mkdir()
        for name in ("one.mp4", "two.mp4", "music.wav"):
            (self.root / "media" / name).write_bytes(b"placeholder")
        self.manifest = self.root / "assets.json"
        self.base = {
            "source_type": "imported",
            "created_at": "2026-12-16T08:00:00Z",
            "licence_status": "public_domain",
            "review_status": "approved",
            "reviewer": "editor",
            "reviewed_at": "2026-12-16T08:01:00Z",
        }
        for asset_id, shot_id, filename, kind, mime in [
            ("V1", "S1", "one.mp4", "video", "video/mp4"),
            ("V2", "S2", "two.mp4", "video", "video/mp4"),
        ]:
            register_asset(self.root, self.manifest, dict(
                self.base, asset_id=asset_id, shot_id=shot_id,
                file="media/" + filename, kind=kind, mime_type=mime
            ))
        register_asset(self.root, self.manifest, dict(
            self.base, asset_id="MUSIC", shot_id=None, file="media/music.wav",
            kind="audio", mime_type="audio/x-wav", audio_role="music"
        ))
        self.assets = __import__("json").loads(self.manifest.read_text(encoding="utf-8"))
        self.storyboard = {
            "project": {"title": "Audio test", "fps": 30},
            "storyboard": {"shots": [
                {"shot_id": "S1", "approval": "approved",
                 "timing": {"start_seconds": 0, "duration_seconds": 2},
                 "visual": {}, "camera": {}, "animation": {}, "audio": {}},
                {"shot_id": "S2", "approval": "approved",
                 "timing": {"start_seconds": 2, "duration_seconds": 2},
                 "visual": {}, "camera": {}, "animation": {}, "audio": {}},
            ]},
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_global_audio_is_added_once_for_full_timeline(self):
        result = build_timeline(self.storyboard, self.assets, self.root)
        shots = result["timeline"]["shots"]
        self.assertEqual(len(shots[0]["audio_layers"]), 1)
        self.assertEqual(shots[0]["audio_layers"][0]["start_seconds"], 0)
        self.assertEqual(shots[0]["audio_layers"][0]["duration_seconds"], 4)
        self.assertEqual(shots[1]["audio_layers"], [])

    def test_audio_asset_requires_role(self):
        with self.assertRaisesRegex(ValueError, "audio_role"):
            register_asset(self.root, self.root / "bad.json", {
                "asset_id": "BAD", "kind": "audio", "file": "media/music.wav",
                "source_type": "imported", "created_at": "2026-12-16T08:00:00Z",
                "licence_status": "public_domain", "review_status": "pending"
            })


if __name__ == "__main__":
    unittest.main()
