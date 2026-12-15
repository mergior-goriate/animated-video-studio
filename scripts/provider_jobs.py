#!/usr/bin/env python3
"""Validate and plan media-generation jobs without contacting providers."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

SUPPORTED_CAPABILITIES = {
    "text_to_image", "image_edit", "text_to_video", "image_to_video",
    "text_to_speech", "2d_animation", "compositing", "3d_render",
}
SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")


def _nonempty(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string.")
    return value.strip()


def _finite_nonnegative(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a finite non-negative number.")
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{field} must be a finite non-negative number.")
    return number


def build_job_plan(request: dict[str, Any], provider_registry: dict[str, Any]) -> dict[str, Any]:
    """Return a local execution plan; this function never executes a provider."""
    if not isinstance(request, dict):
        raise ValueError("request must be a JSON object.")
    if not isinstance(provider_registry, dict) or not isinstance(provider_registry.get("providers"), list):
        raise ValueError("provider_registry.providers must be an array.")

    job_id = _nonempty(request.get("job_id"), "job_id")
    shot_id = _nonempty(request.get("shot_id"), "shot_id")
    if not SAFE_ID.fullmatch(job_id) or not SAFE_ID.fullmatch(shot_id):
        raise ValueError("job_id and shot_id may contain only letters, numbers, dots, underscores and hyphens.")
    capability = _nonempty(request.get("capability"), "capability")
    if capability not in SUPPORTED_CAPABILITIES:
        raise ValueError(f"Unsupported capability: {capability}")
    prompt = _nonempty(request.get("prompt"), "prompt")
    provider_name = _nonempty(request.get("provider"), "provider")
    budget = _finite_nonnegative(request.get("approved_budget", 0), "approved_budget")
    estimate = request.get("estimated_cost")
    if estimate is not None:
        estimate = _finite_nonnegative(estimate, "estimated_cost")
    approved = request.get("human_approved", False)
    if not isinstance(approved, bool):
        raise ValueError("human_approved must be a boolean.")

    matches = [p for p in provider_registry["providers"] if isinstance(p, dict) and p.get("name") == provider_name]
    if len(matches) != 1:
        raise ValueError(f"Provider '{provider_name}' must appear exactly once in the registry.")
    provider = matches[0]
    capabilities = provider.get("capabilities", [])
    if not isinstance(capabilities, list) or capability not in capabilities:
        raise ValueError(f"Provider '{provider_name}' does not declare capability '{capability}'.")
    enabled = provider.get("enabled", False)
    if not isinstance(enabled, bool):
        raise ValueError(f"Provider '{provider_name}'.enabled must be a boolean.")
    credential_env = provider.get("credential_env")
    if credential_env is not None and (not isinstance(credential_env, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{1,127}", credential_env)):
        raise ValueError("credential_env must be an uppercase environment-variable name.")

    reasons = []
    if not enabled:
        reasons.append("provider_disabled")
    if not approved:
        reasons.append("human_approval_missing")
    if estimate is None:
        reasons.append("cost_estimate_unknown")
    elif estimate > budget:
        reasons.append("approved_budget_exceeded")
    if not credential_env:
        reasons.append("credential_variable_not_configured")

    return {
        "job_id": job_id,
        "shot_id": shot_id,
        "provider": provider_name,
        "capability": capability,
        "prompt": prompt,
        "status": "blocked" if reasons else "ready_for_adapter_review",
        "blocking_reasons": reasons,
        "estimated_cost": estimate,
        "approved_budget": budget,
        "human_approved": approved,
        "credential_env_name": credential_env,
        "execution_mode": "plan_only",
        "provider_called": False,
        "network_calls": False,
        "media_generated": False,
        "credits_spent": False,
        "next_step": "Implement and review a provider-specific adapter before any live execution.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path, help="Generation request JSON.")
    parser.add_argument("--registry", type=Path, required=True, help="Provider registry JSON.")
    parser.add_argument("--output", type=Path, help="Write plan JSON to this path.")
    args = parser.parse_args()
    try:
        request = json.loads(args.request.read_text(encoding="utf-8"))
        registry = json.loads(args.registry.read_text(encoding="utf-8"))
        plan = build_job_plan(request, registry)
        rendered = json.dumps(plan, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
            print(f"Job plan written to {args.output}")
        else:
            print(rendered, end="")
        return 0 if plan["status"] != "blocked" else 3
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
