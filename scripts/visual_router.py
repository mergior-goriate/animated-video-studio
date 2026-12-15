#!/usr/bin/env python3
"""Recommend visual providers for storyboard shots without calling external APIs.

This first version is deliberately dry-run only: it performs local capability
matching and never generates media, makes network requests, or spends credits.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


VALID_CAPABILITIES = {
    "text_to_image",
    "image_edit",
    "text_to_video",
    "image_to_video",
    "2d_animation",
    "compositing",
    "3d_render",
}


def _finite_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate_config(config: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(config, dict):
        return ["Top-level input must be a JSON object."]
    providers = config.get("providers")
    shots = config.get("shots")
    if not isinstance(providers, list):
        errors.append("'providers' must be a list.")
    if not isinstance(shots, list):
        errors.append("'shots' must be a list.")
    if isinstance(providers, list):
        seen: set[str] = set()
        for index, provider in enumerate(providers):
            prefix = f"providers[{index}]"
            if not isinstance(provider, dict):
                errors.append(f"{prefix} must be an object.")
                continue
            name = provider.get("name")
            if not isinstance(name, str) or not name.strip():
                errors.append(f"{prefix}.name must be a non-empty string.")
            elif name in seen:
                errors.append(f"Duplicate provider name: {name}.")
            else:
                seen.add(name)
            caps = provider.get("capabilities", [])
            if not isinstance(caps, list) or any(c not in VALID_CAPABILITIES for c in caps):
                errors.append(f"{prefix}.capabilities contains an invalid capability.")
            for flag in ("enabled", "credentials_configured"):
                if flag in provider and not isinstance(provider[flag], bool):
                    errors.append(f"{prefix}.{flag} must be a boolean.")
            if "estimated_cost" in provider:
                cost = provider["estimated_cost"]
                if cost is not None and (not _finite_number(cost) or cost < 0):
                    errors.append(f"{prefix}.estimated_cost must be a non-negative number or null.")
    if isinstance(shots, list):
        seen_shots: set[str] = set()
        for index, shot in enumerate(shots):
            prefix = f"shots[{index}]"
            if not isinstance(shot, dict):
                errors.append(f"{prefix} must be an object.")
                continue
            shot_id = shot.get("id")
            if not isinstance(shot_id, str) or not shot_id.strip():
                errors.append(f"{prefix}.id must be a non-empty string.")
            elif shot_id in seen_shots:
                errors.append(f"Duplicate shot id: {shot_id}.")
            else:
                seen_shots.add(shot_id)
            if shot.get("capability") not in VALID_CAPABILITIES:
                errors.append(f"{prefix}.capability must be one of: {', '.join(sorted(VALID_CAPABILITIES))}.")
            allowed = shot.get("allowed_providers")
            if allowed is not None and (
                not isinstance(allowed, list)
                or any(not isinstance(name, str) or not name.strip() for name in allowed)
            ):
                errors.append(f"{prefix}.allowed_providers must be a list of provider names.")
            if "max_cost" in shot:
                budget = shot["max_cost"]
                if budget is not None and (not _finite_number(budget) or budget < 0):
                    errors.append(f"{prefix}.max_cost must be a non-negative number or null.")
    return errors


def recommend(config: dict[str, Any]) -> dict[str, Any]:
    """Return a local recommendation report. No provider adapter is invoked."""
    errors = validate_config(config)
    if errors:
        raise ValueError("\n".join(errors))

    providers = config["providers"]
    recommendations = []
    for shot in config["shots"]:
        reasons: list[str] = []
        candidates = []
        allowed = shot.get("allowed_providers")
        preferred = shot.get("preferred_provider")
        capability = shot["capability"]
        budget = shot.get("max_cost")

        for provider in providers:
            name = provider["name"]
            if allowed is not None and name not in allowed:
                continue
            if not provider.get("enabled", False):
                reasons.append(f"{name}: provider is not enabled.")
                continue
            if not provider.get("credentials_configured", False):
                reasons.append(f"{name}: credentials are not marked as configured.")
                continue
            if capability not in provider.get("capabilities", []):
                reasons.append(f"{name}: does not declare {capability}.")
                continue
            cost = provider.get("estimated_cost")
            if budget is not None and (cost is None or cost > budget):
                reasons.append(f"{name}: estimated cost is unknown or exceeds the shot budget.")
                continue
            candidates.append(provider)

        # Preference is a tie-breaker only; it cannot bypass eligibility checks.
        candidates.sort(key=lambda item: (item["name"] != preferred, item["name"].casefold()))
        selected = candidates[0] if candidates else None
        recommendations.append({
            "shot_id": shot["id"],
            "capability": capability,
            "status": "recommendation_available" if selected else "needs_configuration",
            "recommended_provider": selected["name"] if selected else None,
            "estimated_cost": selected.get("estimated_cost") if selected else None,
            "alternatives": [item["name"] for item in candidates[1:]],
            "notes": reasons,
            "execution_performed": False,
        })

    return {
        "mode": "dry_run",
        "network_calls": False,
        "media_generated": False,
        "credits_spent": False,
        "recommendations": recommendations,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Path to router configuration JSON.")
    parser.add_argument("--output", type=Path, help="Optional path for the JSON report.")
    args = parser.parse_args()

    try:
        config = json.loads(args.input.read_text(encoding="utf-8"))
        report = recommend(config)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
