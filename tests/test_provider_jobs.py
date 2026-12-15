import unittest

from scripts.provider_jobs import build_job_plan


class ProviderJobPlanTests(unittest.TestCase):
    def setUp(self):
        self.request = {
            "job_id": "job-01",
            "shot_id": "SC01-SH001",
            "provider": "video-demo",
            "capability": "text_to_video",
            "prompt": "Animate the approved scene.",
            "estimated_cost": 0.25,
            "approved_budget": 1.0,
            "human_approved": True,
        }
        self.registry = {
            "providers": [{
                "name": "video-demo",
                "enabled": True,
                "capabilities": ["text_to_video"],
                "credential_env": "VIDEO_DEMO_KEY",
            }]
        }

    def test_valid_request_creates_plan_only_not_execution(self):
        plan = build_job_plan(self.request, self.registry)
        self.assertEqual(plan["status"], "ready_for_adapter_review")
        self.assertEqual(plan["execution_mode"], "plan_only")
        self.assertFalse(plan["provider_called"])
        self.assertFalse(plan["network_calls"])
        self.assertFalse(plan["media_generated"])
        self.assertFalse(plan["credits_spent"])
        self.assertEqual(plan["credential_env_name"], "VIDEO_DEMO_KEY")

    def test_missing_approval_blocks_job(self):
        request = dict(self.request, human_approved=False)
        plan = build_job_plan(request, self.registry)
        self.assertEqual(plan["status"], "blocked")
        self.assertIn("human_approval_missing", plan["blocking_reasons"])

    def test_unknown_cost_blocks_job(self):
        request = dict(self.request, estimated_cost=None)
        plan = build_job_plan(request, self.registry)
        self.assertIn("cost_estimate_unknown", plan["blocking_reasons"])

    def test_budget_exceeded_blocks_job(self):
        request = dict(self.request, estimated_cost=1.01)
        plan = build_job_plan(request, self.registry)
        self.assertIn("approved_budget_exceeded", plan["blocking_reasons"])

    def test_disabled_provider_blocks_job(self):
        registry = {"providers": [dict(self.registry["providers"][0], enabled=False)]}
        plan = build_job_plan(self.request, registry)
        self.assertIn("provider_disabled", plan["blocking_reasons"])

    def test_undeclared_capability_is_rejected(self):
        request = dict(self.request, capability="text_to_image")
        with self.assertRaisesRegex(ValueError, "does not declare"):
            build_job_plan(request, self.registry)

    def test_duplicate_provider_names_are_rejected(self):
        registry = {"providers": self.registry["providers"] * 2}
        with self.assertRaisesRegex(ValueError, "exactly once"):
            build_job_plan(self.request, registry)

    def test_invalid_job_identifier_is_rejected(self):
        request = dict(self.request, job_id="../unsafe")
        with self.assertRaisesRegex(ValueError, "only letters"):
            build_job_plan(request, self.registry)

    def test_invalid_cost_is_rejected(self):
        request = dict(self.request, estimated_cost=float("nan"))
        with self.assertRaisesRegex(ValueError, "finite"):
            build_job_plan(request, self.registry)


if __name__ == "__main__":
    unittest.main()
