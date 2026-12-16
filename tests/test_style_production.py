"""Functional tests use only generated, temporary media and local executables."""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))

from asset_manager import register_asset
from narrative_analyzer import analyze, brief
from package_skill import install_skill, STYLE
from production_engine import approve, build, inspect, produce, read, save, verify
from reference_analyzer import run, youtube
from render_timeline import dimensions
from scene_library import SETS, draw
from shot_planner import build_storyboard
from style_engineering import compile_style, load_profile
from voice_engine import prepare

MEDIA = shutil.which("ffmpeg") and shutil.which("ffprobe")
VISION = importlib.util.find_spec("cv2")
PILLOW = importlib.util.find_spec("PIL")


class Workspace(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def schema(self, name, value):
        if importlib.util.find_spec("jsonschema"):
            from jsonschema import validate
            validate(value, read(ROOT/"schemas"/(name+".schema.json")))

    def test_urls_are_metadata(self):
        self.assertEqual(youtube("https://youtube.com/@exemplo/videos"), "channel")
        self.assertEqual(youtube("https://youtu.be/123456789ab"), "video")
        for url in ["https://youtube.com.attacker.test/@test", "file:///test", "https://youtu.be/no"]:
            with self.assertRaises(ValueError):
                youtube(url)

    def test_structural_summary_excludes_source_text(self):
        srt = ("1\n00:00:01,000 --> 00:00:03,000\nUm enigma sobre o segredo?\n\n"
               "2\n00:00:04,000 --> 00:00:12,000\nPor isso, subscreve!")
        story = analyze(srt)
        self.assertIn("cta", story["pattern"])
        self.assertEqual(story["units"][1]["pace_change"], "slower")
        self.assertEqual(story["question_count"], 1)
        self.assertNotIn("segredo", json.dumps(story)+brief({"narrative": story}, "marés"))
        self.assertEqual(analyze("")["status"], "unavailable")

    def test_opening_question_is_not_itself_a_reveal(self):
        story = analyze("Porque será? A pista está no chão.")
        self.assertNotIn("revelation", story["units"][0]["estimated_roles"])
        self.assertIn("revelation", story["units"][1]["estimated_roles"])
        self.assertNotIn("?.", brief({"narrative": story}, "Como cresce uma sombra?"))

    def test_rights_and_root(self):
        m = self.root/"m.json"
        save(m, {"references": [{"file": "../test", "licence_status": "unknown"}]})
        with self.assertRaisesRegex(ValueError, "licence"):
            run(m, self.root/"pending")
        other = self.root/"other.json"
        save(other, {"references": [{"file": "../test", "licence_status": "verified", "licence_name": "CC0"}]})
        with self.assertRaisesRegex(ValueError, "escapes"):
            run(other, self.root/"escaped")

    def test_presets(self):
        self.assertEqual(dimensions("youtube-shorts"), (1080, 1920))
        self.assertEqual(dimensions("youtube-4k"), (3840, 2160))
        for bad in ("0x0", "123x44", "5000x5000"):
            with self.assertRaises(ValueError):
                dimensions(bad)

    def test_installs(self):
        for agent in ("codex", "claude", "gemini", "antigravity"):
            dst = install_skill(agent, "project", self.root/agent, style=True)
            self.assertEqual(dst.name, STYLE)
            self.assertTrue((dst/"SKILL.md").is_file())
            self.assertTrue((dst/"STYLE_PRODUCTION.md").is_file())
            self.assertTrue((dst/"profiles/styles/classic-cel-3d.json").exists())
            subprocess.run([sys.executable, str(dst/"scripts/production_engine.py"), "--help"],
                           check=True, capture_output=True, cwd=self.root)
            with self.assertRaises(FileExistsError):
                install_skill(agent, "project", self.root/agent, style=True)

    @unittest.skipUnless(PILLOW, "Pillow")
    def test_sets(self):
        for name in SETS:
            draw(name, self.root/(name+".png"), "classic-cel-3d")
        self.assertEqual(len({p.read_bytes() for p in self.root.glob("*.png")}), len(SETS))

    @unittest.skipUnless(VISION, "OpenCV")
    def test_image_motion(self):
        import cv2
        import numpy as np
        from visual_analysis import movement
        original = np.random.default_rng(3).integers(0, 256, (180, 320), np.uint8)
        shifted = np.roll(original, -4, axis=1)
        self.assertEqual(movement(original, shifted)["camera"], "pan_right")
        transform = cv2.getRotationMatrix2D((160, 90), 0, 1.04)
        zoom = cv2.warpAffine(original, transform, (320, 180))
        self.assertEqual(movement(original, zoom)["camera"], "zoom_in")


@unittest.skipUnless(MEDIA, "FFmpeg and FFprobe required")
class Media(unittest.TestCase):
    setUp = Workspace.setUp
    schema = Workspace.schema

    def generate(self, filters, name, *args):
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", filters,
                        *args, str(self.root/name)], check=True)

    def project(self):
        self.generate("color=blue:s=160x90", "sky.png", "-frames:v", "1", "-threads", "1")
        self.generate("sine=frequency=320:duration=1", "voice.wav")
        for kind, file in [("image", "sky.png"), ("audio", "voice.wav")]:
            register_asset(self.root, self.root/"asset-manifest.json", {
                "asset_id": kind, "kind": kind, "file": file, "shot_id": "a-SH001",
                "audio_role": "narration" if kind == "audio" else None,
                "source_type": "created_in_project", "licence_status": "user_owned",
                "review_status": "approved", "reviewer": "unit-test",
                "created_at": "2026-01-01", "reviewed_at": "2026-01-01"})
        return {"title": "Fixture", "fps": 12, "export": "160x90"}

    def test_storyboard_and_short_preview(self):
        project = self.project()
        board = build_storyboard({"project": project, "scenes": [
            {"id": "a", "duration_seconds": 1, "narration": "Tone"}]})
        board["project"].update(project)
        self.schema("storyboard", board)
        board["storyboard"]["shots"][0]["approval"] = "approved"
        save(self.root/"storyboard.json", board)
        result = produce(self.root, self.root/"preview")
        self.assertAlmostEqual(result["duration_seconds"], 1, delta=.1)
        self.assertEqual(result["video"]["audio_streams"], 1)

    def test_approval_cache_and_render(self):
        project = self.project()
        scenes = []
        for i, duration in enumerate([6, 10, 1]):
            nodes = [{"id": "sky", "type": "image", "asset_id": "image"}]
            if i == 0:
                nodes.append({"id": "voice", "type": "audio", "asset_id": "audio"})
            scenes.append({"scene_id": str(i), "nodes": nodes, "duration_seconds": duration,
                           "transition_out": "fade" if not i else "cut", "approval": "approved"})
        if PILLOW:
            scenes[1]["animation"] = {"actor": {"character": "maker", "duration": 10, "fps": 4,
                                      "clips": [{"action": "curioso", "start": 0, "duration": 10}]}}
        graph = self.root/"scene-graph.json"
        save(graph, {"schema_version": "1.0", "project": project, "scenes": scenes})
        review, final = self.root/"review", self.root/"export"
        report = produce(self.root, review)
        self.assertAlmostEqual(report["duration_seconds"], 15, delta=.1)
        self.assertEqual([x["seconds"] for x in report["scenes"]], [6, 9])
        self.assertTrue(any("silence_start" in e for e in report["signal_events"]))
        self.assertTrue(all(x["cache_hit"] for x in produce(self.root, self.root/"repeat")["scenes"]))
        with self.assertRaises(FileNotFoundError):
            produce(self.root, final, review)
        self.assertFalse(final.exists())
        with patch("builtins.input", return_value=""):
            with self.assertRaisesRegex(ValueError, "declined"):
                approve(self.root, review, "test")
        # Only simulate the human interaction on this temporary test fixture.
        key = verify(review, build(self.root)[3])
        with patch("builtins.input", return_value="APPROVE "+key[:12]):
            approve(self.root, review, "test")
        result = produce(self.root, final, review)
        self.assertAlmostEqual(result["duration_seconds"], 17, delta=.1)
        self.assertEqual(result["video"]["width"], 160)
        with (review/"opening.mp4").open("ab") as stream:
            stream.write(b"modified")
        with self.assertRaisesRegex(ValueError, "report changed"):
            produce(self.root, self.root/"tampered", review)
        graph.write_text(graph.read_text().replace("Fixture", "Different"))
        with self.assertRaisesRegex(ValueError, "Inputs changed"):
            produce(self.root, self.root/"stale", review)
        (self.root/"sky.png").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "sha256"):
            build(self.root)

    @unittest.skipUnless(VISION, "OpenCV")
    def test_cut_and_reusable_profile(self):
        self.generate("color=red:s=160x90:r=12:d=1[a];color=blue:s=160x90:r=12:d=1[b];"
                      "[a][b]concat=n=2:v=1:a=0", "study.mp4", "-c:v", "libx264")
        save(self.root/"refs.json", {"channel": "https://youtube.com/@example",
              "references": [{"file": "study.mp4", "licence_status": "user_owned", "licence_name": "fixture"}]})
        self.schema("references", read(self.root/"refs.json"))
        run(self.root/"refs.json", self.root/"results", rate=4, limit=6, topic="Ocean")
        folder = self.root/"results/ref-01"
        report = read(folder/"report.json")
        self.schema("report", report)
        self.assertEqual(len(list((folder/"frames").glob("*.jpg"))), 6)
        self.assertEqual(len(report["summary"]["estimated_shots"]), 2)
        self.assertTrue(report["truncated"])
        profile = load_profile(folder/"profile.json")
        self.schema("study", profile)
        self.assertEqual(compile_style(profile)["profile_id"], profile["id"])

    def test_voice_and_qc(self):
        self.generate("sine=frequency=380:duration=0.8", "tone.wav")
        config = {"text": "First. Second?", "recordings": ["tone.wav"]*2, "speed": 1.3, "pause": .4}
        save(self.root/"blocked.json", config)
        with self.assertRaisesRegex(ValueError, "authorized"):
            prepare(self.root/"blocked.json", self.root/"blocked")
        save(self.root/"local.json", dict(config, voice_authorized=True))
        result = prepare(self.root/"local.json", self.root/"voice")
        self.assertAlmostEqual(result["cues"][1]["start"]-result["cues"][0]["end"], .4)
        with wave.open(str(self.root/"voice/voice.wav")) as fp:
            self.assertEqual(fp.getframerate(), 24000)
            self.assertLess(fp.getnframes()/24000, 1.85)
        self.generate("color=black:s=160x90:r=12:d=1", "black.mp4", "-c:v", "libx264")
        qc = inspect(self.root/"black.mp4", "320x180", 12, 2, True)
        self.assertGreaterEqual(len(qc["errors"]), 3)
        self.assertTrue(any("black_start" in s for s in qc["signal_events"]))


if __name__ == "__main__":
    unittest.main()
