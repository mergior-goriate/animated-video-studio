import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from caie_rig_adapter import compile_2d_motion


class CAIERigAdapterTests(unittest.TestCase):
    def report(self):
        return {
            "engine": "CAIE",
            "motion_plan": {"duration": 2, "fps": 24,
                            "clips": [{"action": "feliz", "start": 0.2, "duration": 0.6, "intensity": 1}]},
            "rig_events": [
                {"time": 0.2, "end": 0.5, "channel": "gesture", "value": "wave"},
                {"time": 0.3, "channel": "mouth", "value": "A"},
                {"time": 0.6, "channel": "mouth", "value": "M"},
                {"time": 0.4, "end": 0.7, "channel": "gaze", "value": [0.75, 0.25]}
            ]
        }

    def mapping(self):
        return {
            "bones": ["jaw", "arm", "smile", "eye_x", "eye_y"],
            "channels": {
                "gesture": {"wave": {"bone": "arm", "angle": 35}},
                "mouth": {"A": {"bone": "jaw", "angle": 24}, "M": {"bone": "jaw", "angle": 0}},
                "gaze": {"x": {"bone": "eye_x", "min_angle": -10, "max_angle": 10},
                         "y": {"bone": "eye_y", "min_angle": -8, "max_angle": 8}}
            },
            "actions": {"feliz": {"bone": "smile", "angle": 12}}
        }

    def test_builds_mesh_rig_keyframes(self):
        result = compile_2d_motion(self.report(), self.mapping())
        self.assertEqual(result["metadata"]["target"], "mesh_rig")
        self.assertEqual(result["metadata"]["mapped_events"], 7)
        self.assertTrue(any("jaw" in frame["pose"] for frame in result["keyframes"]))

    def test_rejects_unknown_bone(self):
        mapping = self.mapping()
        mapping["channels"]["mouth"]["A"]["bone"] = "missing"
        with self.assertRaises(ValueError):
            compile_2d_motion(self.report(), mapping)

    def test_rejects_overlapping_bone_controls(self):
        data = self.report()
        data["rig_events"].append({"time": 0.25, "end": 0.6, "channel": "mouth", "value": "A"})
        with self.assertRaises(ValueError):
            compile_2d_motion(data, self.mapping())

    def test_rejects_non_caie_report(self):
        with self.assertRaises(ValueError):
            compile_2d_motion({}, self.mapping())


if __name__ == "__main__":
    unittest.main()
