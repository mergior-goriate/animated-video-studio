import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from character_animation import compile_performance


class CharacterAnimationTests(unittest.TestCase):
    def base(self):
        return {"character": "presenter", "duration": 4, "fps": 24,
                "speech": [{"start": 0.5, "end": 2.5, "emotion": "happy",
                            "gesture": "explain", "gaze": [0.7, 0.35],
                            "phonemes": [{"time": 0.5, "viseme": "M"},
                                         {"time": 0.8, "viseme": "A"},
                                         {"time": 1.1, "viseme": "FV"},
                                         {"time": 2.4, "viseme": "sil"}]}],
                "blinks": [0.2, 3.1]}

    def test_compiles_existing_motion_contract(self):
        result = compile_performance(self.base(), {"mouth": "jaw", "gaze": "eye_target"})
        plan = result["motion_plan"]
        self.assertEqual(plan["character"], "presenter")
        self.assertIn("falar", [c["action"] for c in plan["clips"]])
        self.assertIn("explicar", [c["action"] for c in plan["clips"]])
        self.assertEqual([v[1] for v in plan["visemes"]], ["M", "A", "E", "rest"])
        self.assertEqual(result["capabilities"]["automatic_asr"], False)
        mouth_event = next(event for event in result["rig_events"] if event["channel"] == "mouth")
        self.assertEqual(mouth_event["controller"], "jaw")

    def test_unknown_action_rejected(self):
        data = self.base()
        data["actions"] = [{"action": "teleport", "start": 0, "end": 1}]
        with self.assertRaises(ValueError):
            compile_performance(data)

    def test_invalid_gaze_rejected(self):
        data = self.base()
        data["speech"][0]["gaze"] = [1.5, 0.5]
        with self.assertRaises(ValueError):
            compile_performance(data)

    def test_duplicate_or_unordered_phonemes_rejected(self):
        data = self.base()
        data["speech"][0]["phonemes"][1]["time"] = 0.5
        with self.assertRaises(ValueError):
            compile_performance(data)

    def test_unknown_rig_mapping_rejected(self):
        with self.assertRaises(ValueError):
            compile_performance(self.base(), {"mouth": 42})


if __name__ == "__main__":
    unittest.main()
