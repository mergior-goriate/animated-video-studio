import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from visual_router import recommend, validate_config


class VisualRouterTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "providers": [
                {
                    "name": "OpenAI Images",
                    "capabilities": ["text_to_image", "image_edit"],
                    "enabled": True,
                    "credentials_configured": True,
                    "estimated_cost": 0.04,
                },
                {
                    "name": "Local ComfyUI",
                    "capabilities": ["text_to_image"],
                    "enabled": True,
                    "credentials_configured": True,
                    "estimated_cost": 0,
                },
                {
                    "name": "Video Provider",
                    "capabilities": ["text_to_video", "image_to_video"],
                    "enabled": False,
                    "credentials_configured": False,
                    "estimated_cost": None,
                },
            ],
            "shots": [
                {
                    "id": "SH-001",
                    "capability": "text_to_image",
                    "preferred_provider": "OpenAI Images",
                    "max_cost": 0.05,
                },
                {
                    "id": "SH-002",
                    "capability": "text_to_video",
                    "max_cost": 1.0,
                },
            ],
        }

    def test_preferred_eligible_provider_is_recommended(self):
        report = recommend(self.config)
        first = report["recommendations"][0]
        self.assertEqual(first["recommended_provider"], "OpenAI Images")
        self.assertEqual(first["alternatives"], ["Local ComfyUI"])

    def test_disabled_provider_is_not_selected(self):
        report = recommend(self.config)
        second = report["recommendations"][1]
        self.assertIsNone(second["recommended_provider"])
        self.assertEqual(second["status"], "needs_configuration")

    def test_budget_excludes_unknown_or_expensive_cost(self):
        self.config["shots"][0]["max_cost"] = 0.01
        report = recommend(self.config)
        self.assertEqual(report["recommendations"][0]["recommended_provider"], "Local ComfyUI")

    def test_preference_does_not_bypass_provider_requirements(self):
        self.config["shots"][0]["preferred_provider"] = "Video Provider"
        # Without an eligible preference, candidates are sorted by name.
        for providers in (self.config["providers"], list(reversed(self.config["providers"]))):
            with self.subTest(providers=[provider["name"] for provider in providers]):
                config = {**self.config, "providers": providers}
                first = recommend(config)["recommendations"][0]
                self.assertEqual(first["recommended_provider"], "Local ComfyUI")
                self.assertEqual(first["alternatives"], ["OpenAI Images"])

    def test_preferred_provider_must_pass_each_eligibility_check(self):
        cases = (
            ("disabled", {"enabled": False}, {}),
            ("missing credentials", {"credentials_configured": False}, {}),
            ("unsupported capability", {"capabilities": ["image_edit"]}, {}),
            ("over budget", {"estimated_cost": 0.06}, {}),
            ("unknown cost", {"estimated_cost": None}, {}),
            ("not allowed", {}, {"allowed_providers": ["Local ComfyUI"]}),
        )
        for label, provider_changes, shot_changes in cases:
            with self.subTest(requirement=label):
                config = copy.deepcopy(self.config)
                config["providers"][0].update(provider_changes)
                config["shots"][0].update(shot_changes)
                first = recommend(config)["recommendations"][0]
                self.assertEqual(first["recommended_provider"], "Local ComfyUI")
                self.assertEqual(first["alternatives"], [])
                self.assertFalse(first["execution_performed"])

    def test_no_unapproved_fallback_when_preferred_provider_is_ineligible(self):
        self.config["providers"][0]["credentials_configured"] = False
        self.config["shots"][0]["allowed_providers"] = ["OpenAI Images"]
        first = recommend(self.config)["recommendations"][0]
        self.assertIsNone(first["recommended_provider"])
        self.assertEqual(first["alternatives"], [])
        self.assertEqual(first["status"], "needs_configuration")

    def test_report_is_dry_run_only(self):
        report = recommend(self.config)
        self.assertEqual(report["mode"], "dry_run")
        self.assertFalse(report["network_calls"])
        self.assertFalse(report["media_generated"])
        self.assertFalse(report["credits_spent"])
        self.assertFalse(report["recommendations"][0]["execution_performed"])

    def test_invalid_duplicate_shot_ids_are_rejected(self):
        self.config["shots"].append(dict(self.config["shots"][0]))
        errors = validate_config(self.config)
        self.assertTrue(any("Duplicate shot id" in error for error in errors))

    def test_invalid_capability_is_rejected(self):
        self.config["shots"][0]["capability"] = "magic"
        self.assertTrue(validate_config(self.config))


if __name__ == "__main__":
    unittest.main()
