import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from blender_character_adapter import compile_blender_curves


class BlenderCharacterAdapterTests(unittest.TestCase):
    def report(self):
        return {
            "engine": "CAIE",
            "motion_plan": {"duration": 2, "fps": 24, "clips": [
                {"action": "feliz", "start": 0.2, "duration": 0.4, "intensity": 0.5}]},
            "rig_events": [
                {"time": 0.0, "end": 0.15, "channel": "mouth", "value": "A"},
                {"time": 0.3, "end": 0.45, "channel": "eye_action", "value": "blink"},
                {"time": 0.5, "end": 0.8, "channel": "gesture", "value": "wave"},
                {"time": 0.9, "end": 1.1, "channel": "gaze", "value": [0.75, 0.25]}
            ]
        }

    def mapping(self):
        return {
            "armature": "CharacterRig",
            "channels": {
                "mouth": {"A": {"target": {"type": "shapekey", "object": "Face", "key": "Mouth_A"}, "value": 1}},
                "eye_action": {"blink": {"target": {"type": "shapekey", "object": "Face", "key": "Blink"}, "value": 1}},
                "gesture": {"wave": {"target": {"type": "bone", "bone": "hand.R", "channel": "rotation_euler", "index": 2}, "value": 35}},
                "gaze": {
                    "x": {"min": -12, "max": 12, "target": {"type": "bone", "bone": "eye_target", "channel": "rotation_euler", "index": 2, "unit": "degrees"}},
                    "y": {"min": -8, "max": 8, "target": {"type": "bone", "bone": "eye_target", "channel": "rotation_euler", "index": 1, "unit": "degrees"}}
                }
            },
            "actions": {"feliz": {"target": {"type": "shapekey", "object": "Face", "key": "Smile"}, "value": 1}}
        }

    def test_compiles_bone_and_shape_key_curves(self):
        result = compile_blender_curves(self.report(), self.mapping())
        self.assertEqual(result["target"], "BLENDER_3D")
        self.assertEqual(result["metadata"]["mapped_curves"], 6)
        self.assertTrue(any(c["target"][0] == "bone" for c in result["curves"]))
        self.assertTrue(any(c["target"][0] == "shapekey" for c in result["curves"]))

    def test_rejects_unknown_target_type(self):
        data = self.mapping()
        data["channels"]["mouth"]["A"]["target"]["type"] = "guess"
        with self.assertRaises(ValueError):
            compile_blender_curves(self.report(), data)

    def test_rejects_invalid_gaze(self):
        report = self.report()
        report["rig_events"][-1]["value"] = [1.5, 0.25]
        with self.assertRaises(ValueError):
            compile_blender_curves(report, self.mapping())

    def test_requires_explicit_armature(self):
        data = self.mapping()
        data.pop("armature")
        with self.assertRaises(ValueError):
            compile_blender_curves(self.report(), data)


if __name__ == "__main__":
    unittest.main()
