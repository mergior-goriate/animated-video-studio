"""Offline integration fixtures. All approvals are confined to synthetic test projects."""
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave
from array import array
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))

from asset_manager import register_asset
from production_engine import approve, build, produce, read, save, verify
from reference_analyzer import run

MEDIA = shutil.which("ffmpeg") and shutil.which("ffprobe")


def calibration(root, index):
    """Draw the source at full resolution. Fine lines make unintended scaling visible."""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", (3840, 2160), "#09182e" if not index else "#102733")
    draw = ImageDraw.Draw(image)
    for x in range(0, 3840, 90):
        draw.line((x, 0, x, 2160), "#19364e", 2)
    for y in range(0, 2160, 90):
        draw.line((0, y, 3840, y), "#19364e", 2)
    for i in range(3):
        cx = 620+1300*i
        for j in range(64):
            r = 512-7*j
            dx = (j/63)**2*(190 if index else -190)
            dy = math.sin(j/14+index*math.pi)*65
            col = ("#ffb868", "#5bdfd5", "#f9f6de")[(i+index) % 3]
            draw.ellipse((cx-r+dx, 1080-r+dy, cx+r+dx, 1080+r+dy), outline=col, width=2+j%4)
        draw.ellipse((cx-34, 1046, cx+34, 1114), fill=col)
    for i in range(4):
        for j in range(72):
            x = 1360+i*300+j*(i+1)
            draw.line((x, 1860, x, 1940), "#f9f6de")
    image.save(root/f"plate{index}.png")


def render_uhd_fixture(root, seconds=1):
    """Exercise the actual production workflow on generated test data only."""
    root.mkdir()
    scenes = []
    for i in range(2):
        calibration(root, i)
        with wave.open(str(root/f"tone{i}.wav"), "wb") as tone:
            tone.setparams((1, 2, 48000, 0, "NONE", ""))
            samples = array("h", (round(2100*math.sin(2*math.pi*(330+i*110)*t/48000)
                                        *math.sin(math.pi*t/(48000*seconds))**2)
                                  for t in range(48000*seconds)))
            tone.writeframes(samples.tobytes())
        for kind, name in (("image", f"plate{i}.png"), ("audio", f"tone{i}.wav")):
            register_asset(root, root/"asset-manifest.json", {
                "file": name, "kind": kind, "asset_id": kind+str(i),
                "audio_role": "sound_effect" if kind == "audio" else None,
                "source_type": "created_in_project", "licence_status": "user_owned",
                "created_at": "2026-01-01", "reviewed_at": "2026-01-01",
                "review_status": "approved", "reviewer": "synthetic-test-only"})
        scenes.append({"scene_id": f"chart-{i}", "duration_seconds": seconds,
                       "approval": "approved", "nodes": [
                           {"id": "bg", "type": "image", "asset_id": f"image{i}"},
                           {"id": "fx", "type": "audio", "asset_id": f"audio{i}"},
                           {"id": "cam", "type": "camera", "movement": ("zoom_in", "zoom_out")[i]}]})
    save(root/"scene-graph.json", {"schema_version": "1.0", "project": {
        "title": "UHD calibration", "fps": 24, "export": "youtube-4k"}, "scenes": scenes})
    review = root/"review"
    preview = produce(root, review)
    if preview["video"]["width"] != 640:
        raise AssertionError("Preview must remain low resolution")
    key = verify(review, build(root)[3])
    with patch("builtins.input", return_value="APPROVE "+key[:12]):
        approve(root, review, "synthetic-test-only")
    return produce(root, root/"export", review)


@unittest.skipUnless(MEDIA, "FFmpeg and FFprobe required")
class MediaValidation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    @unittest.skipUnless(os.getenv("AVS_TEST_UHD") == "1", "Set AVS_TEST_UHD=1 for native 4K")
    def test_full_uhd_export(self):
        report = render_uhd_fixture(self.root/"charts")
        self.assertFalse(report["errors"])
        video = report["video"]
        self.assertEqual((video["width"], video["height"]), (3840, 2160))
        self.assertEqual((video["codec"], video["pixel_format"]), ("h264", "yuv420p"))
        self.assertEqual((video["fps"], video["decoded_frames"], video["audio_streams"]), (24, 48, 1))
        self.assertAlmostEqual(report["duration_seconds"], 2, delta=.045)

    @unittest.skipUnless(os.getenv("AVS_SAMPLES") and os.getenv("AVS_SSD") and os.getenv("AVS_YOLOX"),
                         "Supply the local CC0 photo fixtures and both detector folders")
    def test_live_detectors(self):
        photos = Path(os.environ["AVS_SAMPLES"])
        manifest = self.root/"manifest.json"
        refs = []
        for name in ("chelsea", "coffee"):
            subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-loop", "1", "-i", str(photos/(name+".png")),
                            "-vf", "scale=480:320", "-t", "1", "-r", "12", "-c:v", "libx264",
                            "-pix_fmt", "yuv420p", str(self.root/(name+".mp4"))], check=True)
            refs.append({"file": name+".mp4", "licence_name": "CC0", "licence_status": "public_domain"})
        save(manifest, {"references": refs})
        for env in ("AVS_SSD", "AVS_YOLOX"):
            result = run(manifest, self.root/env, detector_dir=Path(os.environ[env]))
            cat, cup = [r["summary"]["ai_inferred_objects"] for r in result]
            self.assertEqual(cat["detections_by_label"]["cat"], 2)
            self.assertTrue(any(t["label"] == "cat" and t["samples"] == 2 for t in cat["candidate_tracks"]))
            if env == "AVS_YOLOX":
                self.assertEqual(cup["detections_by_label"]["cup"], 2)

    @unittest.skipUnless(shutil.which("blender"), "Blender required")
    def test_blender_scene_to_mp4(self):
        from blender_render import render_scene
        from procedural_scene import create
        scene = self.root/"objects.blend"
        spec = read(ROOT/"examples/procedural-scene.json")
        spec["objects"][0]["motion"][0]["frame"] = 4
        create(spec, scene)
        output = self.root/"approved path.mp4"
        original = scene.read_bytes()
        result = render_scene(scene, output, fps=24, start_frame=2, end_frame=5,
                              width=320, height=180, cpu_samples=2)
        self.assertEqual(result["stream"]["nb_read_frames"], "4")
        self.assertEqual(scene.read_bytes(), original)
        self.assertEqual(list(self.root.glob("*.mp4")), [output])
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(output),
                                       "-pix_fmt", "gray", "-f", "rawvideo", "-"])
        n = 320*180
        self.assertEqual(len(raw), n*4)
        self.assertGreater(sum(abs(a-b) > 20 for a, b in zip(raw[:n], raw[-n:])), 150)
        with self.assertRaises(FileExistsError):
            render_scene(scene, output)

    def test_cast_match_requires_approved_artwork(self):
        from object_recognition import CastMatcher
        import numpy as np
        from PIL import Image, ImageDraw
        image = Image.new("RGBA", (64, 64))
        pen = ImageDraw.Draw(image)
        pen.ellipse((1, 1, 62, 62), fill="white")
        pen.rectangle((20, 12, 40, 51), fill="black")
        pen.rectangle((11, 23, 49, 37), fill="black")
        image.save(self.root/"symbol.png")
        manifest = self.root/"media.json"
        register_asset(self.root, manifest, dict(asset_id="symbol", kind="image", file="symbol.png",
                       created_at="2026-01-01", source_type="created_in_project", licence_status="user_owned",
                       review_status="approved", reviewer="test", reviewed_at="2026-01-01"))
        match = CastMatcher(manifest, ["symbol"])
        frame = Image.new("RGB", (240, 124))
        self.assertEqual(match(np.asarray(frame)), [])
        frame.paste(image, (60, 20), image)
        found = match(np.asarray(frame))
        self.assertEqual(found[0]["label"], "symbol")
        self.assertGreater(found[0]["score"], .95)
        (self.root/"symbol.png").write_bytes(b"modified")
        with self.assertRaisesRegex(ValueError, "provenance"):
            CastMatcher(manifest, ["symbol"])

    def test_track_boundary_and_association(self):
        from object_recognition import associate
        obj = {"label": "cat", "score": .95, "box_px": [1, 3, 40, 60]}
        samples = [{"ai_inferred_objects": [dict(obj) for _ in range(count)], "sample_seconds": i,
                    "transition": "cut" if i == 2 else None} for i, count in enumerate([1, 2, 1])]
        result = associate(samples)
        self.assertEqual(sorted(t["samples"] for t in result["candidate_tracks"]), [1, 1, 2])

    def test_invalid_onnx_is_rejected_before_inference(self):
        from object_recognition import Detector
        (self.root/"model.onnx").write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            Detector(self.root)


if __name__ == "__main__":
    unittest.main()
