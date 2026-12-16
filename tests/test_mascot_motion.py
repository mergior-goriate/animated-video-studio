import importlib.util
import shutil
import sys
import tempfile
import unittest
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from motion_library import ACTIONS, CHARACTERS, sample, validate, voice_levels


class MotionTests(unittest.TestCase):
    def test_hold_and_release(self):
        plan = {"character": "maker", "duration": 5, "clips": [
            {"action": "sentar", "start": 0, "duration": 1},
            {"action": "levantar", "start": 3, "duration": 1},
        ]}
        validate(plan)
        self.assertEqual(sample(plan, 2)[1]["sentar"], 1)
        self.assertNotIn("sentar", sample(plan, 4)[0])
        self.assertEqual(sample(plan, 4)[1]["levantar"], 1)

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg required")
    def test_audio_pause(self):
        with tempfile.TemporaryDirectory() as folder:
            voice = Path(folder) / "voice.wav"
            with wave.open(str(voice), "wb") as wav:
                wav.setparams((1, 2, 8000, 0, "NONE", ""))
                wav.writeframes(b"\0\0"*4000 + b"\0\x12"*4000)
            levels = voice_levels(voice, 20, 24)
            self.assertEqual(levels[:10], [0]*10)
            self.assertGreater(min(levels[10:20]), 0.9)
            self.assertEqual(levels[20:], [0]*4)

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "Pillow required")
    def test_all_roles_and_actions(self):
        from mascot_pose import draw_frame
        for role in CHARACTERS:
            for action in ACTIONS:
                clip = {"action": action, "duration": 2, "start": 0}
                if action == "seguir":
                    clip["targets"] = [[0, 0.2, 0.4], [1, 0.8, 0.6]]
                plan = {"character": role, "duration": 2, "clips": [clip]}
                validate(plan)
                frame = draw_frame(plan, 0.7, sample(plan, 0.7), 0.5)
                self.assertEqual(frame.mode, "RGBA")
