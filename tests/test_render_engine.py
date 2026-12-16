import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from render_timeline import build_render_command, PROFILES
from quality_report import inspect_video


class RenderCommandTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "media").mkdir()
        (self.root / "media" / "still.png").write_bytes(b"not decoded by command builder")
        (self.root / "media" / "voice.wav").write_bytes(b"audio placeholder")
        self.timeline = {
            "project": {"title": "Render test", "fps": 30},
            "timeline": {"shots": [{
                "shot_id": "S01", "start_seconds": 0, "duration_seconds": 3,
                "visual_layers": [{"kind": "image", "file": "media/still.png"}],
                "audio_layers": [],
                "animation": {"mode": "zoom_in"},
                "transition_out": "fade",
                "on_screen_text": "A test title",
            }]},
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_builds_image_animation_and_youtube_h264_command(self):
        work = self.root / "tmp"
        work.mkdir()
        command, temp_files = build_render_command(
            self.timeline, self.root, self.root / "out.mp4", "/usr/bin/ffmpeg",
            "youtube-720p", work
        )
        joined = " ".join(command)
        self.assertIn("zoompan", joined)
        self.assertIn("drawtext", joined)
        self.assertIn("libx264", joined)
        self.assertIn("1280x720", joined)
        self.assertIn("fade=t=out", joined)
        self.assertTrue(temp_files)
        self.assertTrue(temp_files[0].is_file())

    def test_mixes_role_based_audio_at_shot_time(self):
        self.timeline["timeline"]["shots"][0]["audio_layers"] = [{
            "kind": "audio", "file": "media/voice.wav", "audio_role": "narration",
            "start_seconds": 1.25, "duration_seconds": 2.5, "volume_db": 0,
        }]
        work = self.root / "tmp"
        work.mkdir()
        command, _ = build_render_command(
            self.timeline, self.root, self.root / "out.mp4", "/usr/bin/ffmpeg",
            "youtube-1080p", work
        )
        joined = " ".join(command)
        self.assertIn("adelay=1250|1250", joined)
        self.assertIn("amix=inputs=1", joined)
        self.assertIn("aac", joined)

    def test_rejects_project_path_escape(self):
        self.timeline["timeline"]["shots"][0]["visual_layers"][0]["file"] = "../secret.png"
        with self.assertRaisesRegex(ValueError, "escapes"):
            build_render_command(self.timeline, self.root, self.root / "out.mp4",
                                 "/usr/bin/ffmpeg", work_dir=self.root)

    def test_rejects_unsupported_transition(self):
        self.timeline["timeline"]["shots"][0]["transition_out"] = "cube"
        with self.assertRaisesRegex(ValueError, "unsupported transition"):
            build_render_command(self.timeline, self.root, self.root / "out.mp4",
                                 "/usr/bin/ffmpeg", work_dir=self.root)

    def test_profiles_are_youtube_landscape_and_vertical(self):
        self.assertEqual(PROFILES["youtube-1080p"], (1920, 1080, 30))
        self.assertEqual(PROFILES["youtube-shorts"], (1080, 1920, 30))


if __name__ == "__main__":
    unittest.main()
