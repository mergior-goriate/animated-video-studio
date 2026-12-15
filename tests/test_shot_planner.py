import unittest

from scripts.shot_planner import build_storyboard


class ShotPlannerTests(unittest.TestCase):
    def setUp(self):
        self.source = {
            "project": {"title": "Demo", "language": "pt", "fps": 30},
            "scenes": [
                {
                    "id": "SC01",
                    "title": "Abertura",
                    "narration": "Uma frase curta para narrar.",
                    "visual_description": "Um objecto sobre fundo simples.",
                    "technique": "whiteboard",
                },
                {
                    "id": "SC02",
                    "title": "Explicação",
                    "narration": "Outra frase.",
                    "technique": "2d",
                    "duration_seconds": 5,
                },
            ],
        }

    def test_builds_shots_and_cumulative_timing(self):
        result = build_storyboard(self.source)["storyboard"]
        self.assertEqual(result["shots_count"], 2)
        self.assertEqual(result["shots"][0]["timing"]["start_seconds"], 0)
        self.assertEqual(
            result["shots"][1]["timing"]["start_seconds"],
            result["shots"][0]["timing"]["end_seconds"],
        )
        self.assertEqual(result["shots"][1]["timing"]["duration_basis"], "user_supplied")

    def test_estimates_duration_from_narration(self):
        shot = build_storyboard(self.source)["storyboard"]["shots"][0]
        self.assertEqual(shot["timing"]["duration_basis"], "estimated_from_narration")
        self.assertGreaterEqual(shot["timing"]["duration_seconds"], 2)

    def test_prompts_are_not_fabricated(self):
        storyboard = build_storyboard(self.source)["storyboard"]
        self.assertFalse(storyboard["ai_prompt_generation"])
        self.assertIsNone(storyboard["shots"][0]["visual"]["prompt"])
        self.assertEqual(storyboard["shots"][0]["approval"], "pending")

    def test_rejects_duplicate_scene_ids(self):
        self.source["scenes"][1]["id"] = "SC01"
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            build_storyboard(self.source)

    def test_rejects_unknown_technique(self):
        self.source["scenes"][0]["technique"] = "hologram"
        with self.assertRaisesRegex(ValueError, "technique"):
            build_storyboard(self.source)

    def test_rejects_invalid_duration(self):
        self.source["scenes"][0]["duration_seconds"] = float("inf")
        with self.assertRaisesRegex(ValueError, "finite"):
            build_storyboard(self.source)

    def test_requires_nonempty_scenes(self):
        self.source["scenes"] = []
        with self.assertRaisesRegex(ValueError, "non-empty"):
            build_storyboard(self.source)


if __name__ == "__main__":
    unittest.main()
