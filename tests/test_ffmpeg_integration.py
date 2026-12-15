import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


@unittest.skipUnless(FFMPEG and FFPROBE, "FFmpeg and FFprobe are required")
class FFmpegAssemblyIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.media = self.root / "media"
        self.media.mkdir()
        self.output = self.root / "exports" / "joined.mp4"
        self.manifest = self.root / "render-manifest.json"

        self.clips = [self.media / "part-one.mp4", self.media / "part-two.mp4"]
        for index, clip in enumerate(self.clips):
            colour = "red" if index == 0 else "blue"
            subprocess.run([
                FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i",
                f"color=c={colour}:s=160x90:r=24:d=0.6",
                "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                str(clip)
            ], check=True, capture_output=True)

        data = {
            "project": "ffmpeg-integration-test",
            "output": "exports/joined.mp4",
            "video": {"width": 160, "height": 90, "fps": 24},
            "shots": [
                {"shot_id": "S01_SH01", "file": "media/part-one.mp4", "duration_seconds": 0.6},
                {"shot_id": "S01_SH02", "file": "media/part-two.mp4", "duration_seconds": 0.6}
            ]
        }
        self.manifest.write_text(json.dumps(data), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def run_assembly(self, *extra):
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "video_assembly.py"),
             str(self.manifest), *extra],
            check=False, capture_output=True, text=True
        )

    def test_reencoded_assembly_produces_playable_file(self):
        result = self.run_assembly("--reencode")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue(self.output.is_file())
        probe = subprocess.run([
            FFPROBE, "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(self.output)
        ], check=True, capture_output=True, text=True)
        self.assertGreater(float(probe.stdout.strip()), 0.9)

    def test_existing_output_is_not_overwritten_by_default(self):
        self.output.parent.mkdir(parents=True, exist_ok=True)
        self.output.write_bytes(b"keep-this-file")
        result = self.run_assembly()
        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.output.read_bytes(), b"keep-this-file")


if __name__ == "__main__":
    unittest.main()
