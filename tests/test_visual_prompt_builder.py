import unittest
from copy import deepcopy

from scripts.visual_prompt_builder import build_prompt_package


class VisualPromptBuilderTests(unittest.TestCase):
    def setUp(self):
        self.storyboard = {
            "project": {"title": "Demo"},
            "storyboard": {
                "shots": [
                    {
                        "shot_id": "SC01-SH001",
                        "visual": {
                            "description": "A presenter points to a simple neuron illustration.",
                            "technique": "2d",
                            "on_screen_text": "Neurónio",
                        },
                        "camera": {"movement": "slow_push_in", "framing": "medium"},
                        "animation": {"direction": "Presenter raises one hand.", "transition_out": "cut"},
                    },
                    {
                        "shot_id": "SC02-SH002",
                        "visual": {"description": "", "technique": "3d"},
                        "camera": {},
                        "animation": {},
                    },
                ]
            },
        }
        self.bible = {
            "style_anchor": "Consistent educational illustration.",
            "aspect_ratio": "16:9",
            "palette": ["navy", "teal"],
            "character_anchors": [{"name": "Presenter", "description": "Navy jacket and short dark hair."}],
        }

    def test_builds_style_specific_prompt_and_continuity(self):
        result = build_prompt_package(self.storyboard, self.bible)
        shot = result["storyboard"]["shots"][0]
        package = shot["visual"]["prompt_package"]
        self.assertIn("2D illustrated", package["image_prompt"])
        self.assertIn("Presenter:", " ".join(package["continuity_constraints"]))
        self.assertIn("slow_push_in", package["motion_prompt"])
        self.assertIn("do not render text into the generated image", package["image_prompt"])
        self.assertEqual(package["exact_overlay_text"], "Neurónio")
        self.assertTrue(package["human_approval_required"])

    def test_blocks_missing_description_without_inventing_one(self):
        result = build_prompt_package(self.storyboard, self.bible)
        shot = result["storyboard"]["shots"][1]
        self.assertEqual(shot["visual"]["prompt_status"], "blocked_missing_visual_description")
        self.assertIsNone(shot["visual"]["prompt_package"])
        self.assertEqual(result["storyboard"]["prompt_packages_blocked"], 1)

    def test_does_not_claim_media_generation(self):
        result = build_prompt_package(self.storyboard, self.bible)
        self.assertFalse(result["storyboard"]["media_generated"])
        self.assertEqual(
            result["storyboard"]["shots"][0]["visual"]["prompt_package"]["generation_mode"],
            "deterministic_template",
        )

    def test_does_not_mutate_input(self):
        original = deepcopy(self.storyboard)
        build_prompt_package(self.storyboard, self.bible)
        self.assertEqual(self.storyboard, original)

    def test_rejects_duplicate_shot_ids(self):
        duplicate = deepcopy(self.storyboard)
        duplicate["storyboard"]["shots"][1]["shot_id"] = "SC01-SH001"
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            build_prompt_package(duplicate, self.bible)

    def test_rejects_unknown_technique(self):
        bad = deepcopy(self.storyboard)
        bad["storyboard"]["shots"][0]["visual"]["technique"] = "hologram"
        with self.assertRaisesRegex(ValueError, "unsupported technique"):
            build_prompt_package(bad, self.bible)

    def test_rejects_invalid_visual_bible(self):
        with self.assertRaisesRegex(ValueError, "palette"):
            build_prompt_package(self.storyboard, {"palette": "blue"})


if __name__ == "__main__":
    unittest.main()
