import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from asset_manager import register_asset
from timeline_builder import build_timeline
from render_preflight import build_preflight


class TimelineBuilderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "media").mkdir()
        (self.root / "media" / "clip.mp4").write_bytes(b"video bytes")
        (self.root / "media" / "still.png").write_bytes(b"image bytes")
        self.manifest_path = self.root / "assets.json"
        base = {
            "asset_id": "VID001", "shot_id": "SC01-SH001", "kind": "video",
            "file": "media/clip.mp4", "mime_type": "video/mp4",
            "source_type": "imported", "created_at": "2026-12-15T12:00:00Z",
            "licence_status": "verified", "licence_name": "Test licence",
            "review_status": "approved", "reviewer": "editor",
            "reviewed_at": "2026-12-15T12:01:00Z",
        }
        register_asset(self.root, self.manifest_path, base)
        self.assets = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        self.storyboard = {
            "project": {"title": "Demo", "language": "pt-MZ", "fps": 30},
            "storyboard": {"shots": [{
                "shot_id": "SC01-SH001", "scene_id": "SC01", "title": "Opening",
                "approval": "approved",
                "timing": {"start_seconds": 0, "duration_seconds": 5, "end_seconds": 5},
                "visual": {"technique": "2d", "description": "A moving shape", "on_screen_text": ""},
                "camera": {"movement": "static", "framing": "wide"},
                "animation": {"direction": "move left", "transition_out": "cut"},
                "audio": {"music": "soft", "sound_effects": [], "ambience": ""},
                "narration": "Hello", "source_ids": [],
            }]},
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_compiles_approved_video_asset(self):
        result = build_timeline(self.storyboard, self.assets, self.root)
        self.assertEqual(result["timeline"]["shots"][0]["visual_layers"][0]["asset_id"], "VID001")
        self.assertTrue(result["timeline"]["ready_for_basic_video_assembly"])
        self.assertFalse(result["production_safety"]["render_executed"])

    def test_unapproved_shot_is_blocked(self):
        self.storyboard["storyboard"]["shots"][0]["approval"] = "pending"
        with self.assertRaisesRegex(ValueError, "not approved"):
            build_timeline(self.storyboard, self.assets, self.root)

    def test_asset_without_approved_review_is_blocked(self):
        self.assets["assets"][0]["review_status"] = "pending"
        with self.assertRaisesRegex(ValueError, "not approved"):
            build_timeline(self.storyboard, self.assets, self.root)

    def test_asset_without_cleared_rights_is_blocked(self):
        self.assets["assets"][0]["licence_status"] = "pending_verification"
        with self.assertRaisesRegex(ValueError, "rights status"):
            build_timeline(self.storyboard, self.assets, self.root)

    def test_missing_visual_asset_is_blocked(self):
        self.assets["assets"] = []
        with self.assertRaisesRegex(ValueError, "no registered"):
            build_timeline(self.storyboard, self.assets, self.root)

    def test_still_image_is_flagged_for_motion_render_stage(self):
        spec = {
            "asset_id": "IMG001", "shot_id": "SC01-SH001", "kind": "image",
            "file": "media/still.png", "mime_type": "image/png",
            "source_type": "imported", "created_at": "2026-12-15T12:00:00Z",
            "licence_status": "public_domain", "review_status": "approved",
            "reviewer": "editor", "reviewed_at": "2026-12-15T12:01:00Z",
        }
        self.assets["assets"] = [register_asset(self.root, self.root / "other.json", spec)]
        result = build_timeline(self.storyboard, self.assets, self.root)
        self.assertFalse(result["timeline"]["ready_for_basic_video_assembly"])
        self.assertIn("still_image_animation_or_compositing",
                      result["timeline"]["render_capabilities_required"])

    def test_rejects_non_contiguous_shots(self):
        second = dict(self.storyboard["storyboard"]["shots"][0], shot_id="SC02-SH002")
        second["timing"] = {"start_seconds": 7, "duration_seconds": 2, "end_seconds": 9}
        second["approval"] = "approved"
        self.storyboard["storyboard"]["shots"].append(second)
        with self.assertRaisesRegex(ValueError, "contiguous"):
            build_timeline(self.storyboard, self.assets, self.root)


class RenderPreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "media").mkdir()
        (self.root / "media" / "clip.mp4").write_bytes(b"video bytes")
        self.timeline = {
            "project": {"title": "Demo", "fps": 30},
            "timeline": {
                "ready_for_basic_video_assembly": True,
                "shots": [{
                    "shot_id": "SC01-SH001",
                    "visual_layers": [{"kind": "video", "file": "media/clip.mp4"}],
                }],
            },
        }
        self.tools = {"available": True, "path": "/usr/bin/fake", "version": "fake 1.0"}

    def tearDown(self):
        self.temp.cleanup()

    def test_ready_when_tools_and_video_clips_exist(self):
        report = build_preflight(self.timeline, self.root, self.tools, self.tools)
        self.assertTrue(report["ready"])
        self.assertEqual(report["status"], "ready_for_existing_video_clip_assembly")

    def test_missing_ffmpeg_blocks(self):
        missing = {"available": False, "path": None, "version": None}
        report = build_preflight(self.timeline, self.root, missing, self.tools)
        self.assertFalse(report["ready"])
        self.assertTrue(any("FFmpeg" in item for item in report["errors"]))

    def test_still_images_are_ready_for_local_renderer(self):
        self.timeline["timeline"]["shots"][0]["visual_layers"][0]["kind"] = "image"
        self.timeline["timeline"]["ready_for_render"] = True
        report = build_preflight(self.timeline, self.root, self.tools, self.tools)
        self.assertEqual(report["status"], "ready_for_local_render")
        self.assertTrue(report["ready"])
        self.assertEqual(report["checks"]["still_image_layers"], 1)
        self.assertTrue(any("will be animated" in item for item in report["warnings"]))

    def test_path_traversal_is_blocked(self):
        self.timeline["timeline"]["shots"][0]["visual_layers"][0]["file"] = "../outside.mp4"
        report = build_preflight(self.timeline, self.root, self.tools, self.tools)
        self.assertFalse(report["ready"])
        self.assertTrue(any("escapes" in item for item in report["errors"]))


if __name__ == "__main__":
    unittest.main()
