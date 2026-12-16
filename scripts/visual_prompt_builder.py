#!/usr/bin/env python3
"""Build reviewable, provider-neutral visual prompt packages from a storyboard."""
from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any

from style_engineering import apply_style_to_prompt_packages, load_profile
from character_consistency import apply_character_consistency

TECHNIQUE_GUIDANCE = {
    "whiteboard": {
        "image": "Clean white or warm-white drawing surface, clear hand-drawn black line art, restrained accent colours, simple readable composition, visual elements suitable for progressive drawing.",
        "motion": "Reveal the illustration progressively as if drawn by an invisible hand. Keep linework stable; draw in a logical explanatory order. Avoid sudden object morphs.",
        "avoid": "photorealistic rendering, heavy gradients, cluttered backgrounds, dense tiny labels, illegible pseudo-text, inconsistent line weight",
    },
    "2d": {
        "image": "Cohesive 2D illustrated animation design, deliberate line quality, controlled shape language, readable silhouettes, consistent character model and colour design.",
        "motion": "Animate with clear poses, anticipation, readable action and controlled easing. Preserve character proportions, facial features, costume and screen direction.",
        "avoid": "3D photorealism, model drift, changing costume or proportions, extra limbs, flickering outlines, random camera movement",
    },
    "2.5d": {
        "image": "Layered illustrated scene with distinct foreground, middle ground and background, coherent perspective, deliberate depth separation and compositing-friendly elements.",
        "motion": "Use restrained parallax between depth layers. Keep each layer coherent during camera movement; do not distort character or object geometry.",
        "avoid": "flat unlayered composition, excessive parallax, perspective warping, layer intersections, unintended depth changes",
    },
    "3d": {
        "image": "Coherent 3D scene with consistent geometry, physically plausible materials and lighting, intentional composition and clear subject separation.",
        "motion": "Use physically coherent movement, stable geometry, smooth camera paths and consistent lighting. Respect object scale, weight and spatial relationships.",
        "avoid": "geometry deformation, unstable materials, flickering illumination, impossible camera motion, inconsistent object scale",
    },
    "motion_graphics": {
        "image": "Precise motion-graphics layout with strong visual hierarchy, clean typography areas, aligned shapes and restrained transitions. Preserve supplied labels and numerical values exactly.",
        "motion": "Animate elements with clear timing and hierarchy. Keep charts, labels and values legible and faithful to supplied data.",
        "avoid": "invented data, altered values, decorative clutter, illegible typography, inconsistent alignment",
    },
    "mixed": {
        "image": "A deliberate hybrid visual treatment combining only the techniques needed for this shot, with a coherent palette, scale, lighting logic and composition.",
        "motion": "Coordinate the techniques through consistent timing, spatial logic and transitions. Keep visual changes motivated by the narration.",
        "avoid": "unmotivated style changes, conflicting rendering styles, inconsistent scale, visual clutter, flicker",
    },
}

def _text(value: Any, label: str, required: bool = False) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a string.")
    value = value.strip()
    if required and not value:
        raise ValueError(f"{label} must not be empty.")
    return value


def validate_visual_bible(bible: Any) -> list[str]:
    if bible is None:
        return []
    if not isinstance(bible, dict):
        return ["visual_bible must be a JSON object."]
    errors = []
    for key in ("style_anchor", "aspect_ratio", "global_negative_prompt"):
        if key in bible and not isinstance(bible[key], str):
            errors.append(f"visual_bible.{key} must be a string.")
    for key in ("palette", "visual_rules", "character_anchors", "recurring_assets"):
        if key in bible and not isinstance(bible[key], list):
            errors.append(f"visual_bible.{key} must be an array.")
    for key in ("palette", "visual_rules"):
        values = bible.get(key, [])
        if isinstance(values, list) and any(not isinstance(x, str) for x in values):
            errors.append(f"visual_bible.{key} must contain only strings.")
    for key in ("character_anchors", "recurring_assets"):
        values = bible.get(key, [])
        if isinstance(values, list):
            for i, item in enumerate(values):
                if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not isinstance(item.get("description"), str):
                    errors.append(f"visual_bible.{key}[{i}] needs string name and description fields.")
    return errors


def build_prompt_package(storyboard: dict[str, Any], visual_bible: dict[str, Any] | None = None, style_profile: dict[str, Any] | None = None) -> dict[str, Any]:
    if not isinstance(storyboard, dict):
        raise ValueError("Storyboard must be a JSON object.")
    data = deepcopy(storyboard)
    board = data.get("storyboard")
    if not isinstance(board, dict) or not isinstance(board.get("shots"), list):
        raise ValueError("Input must contain storyboard.shots as an array.")
    bible = visual_bible if visual_bible is not None else data.get("visual_bible", {})
    errors = validate_visual_bible(bible)
    if errors:
        raise ValueError("\n".join(errors))
    bible = bible or {}
    style_anchor = _text(bible.get("style_anchor"), "visual_bible.style_anchor")
    aspect_ratio = _text(bible.get("aspect_ratio"), "visual_bible.aspect_ratio")
    palette = bible.get("palette", [])
    rules = bible.get("visual_rules", [])
    characters = bible.get("character_anchors", [])
    assets = bible.get("recurring_assets", [])
    global_avoid = _text(bible.get("global_negative_prompt"), "visual_bible.global_negative_prompt")

    character_text = "; ".join(f'{x["name"]}: {x["description"]}' for x in characters)
    asset_text = "; ".join(f'{x["name"]}: {x["description"]}' for x in assets)
    continuity = [x for x in [style_anchor, "Palette: " + ", ".join(palette) if palette else "",
                               "Visual rules: " + "; ".join(rules) if rules else "",
                               "Character continuity: " + character_text if character_text else "",
                               "Recurring asset continuity: " + asset_text if asset_text else ""] if x]
    shots = board["shots"]
    seen = set()
    ready = 0
    blocked = 0
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            raise ValueError(f"storyboard.shots[{index}] must be an object.")
        shot_id = _text(shot.get("shot_id"), f"shots[{index}].shot_id", True)
        if shot_id in seen:
            raise ValueError(f"Duplicate shot_id: {shot_id}")
        seen.add(shot_id)
        visual = shot.get("visual")
        if not isinstance(visual, dict):
            raise ValueError(f"Shot {shot_id}: visual must be an object.")
        technique = _text(visual.get("technique", "mixed"), f"{shot_id}.technique", True)
        if technique not in TECHNIQUE_GUIDANCE:
            raise ValueError(f"Shot {shot_id}: unsupported technique '{technique}'.")
        description = _text(visual.get("description"), f"{shot_id}.visual.description")
        if not description:
            visual["prompt_status"] = "blocked_missing_visual_description"
            visual["prompt_package"] = None
            visual["prompt_warnings"] = ["Add and review a concrete visual description before prompt production."]
            blocked += 1
            continue
        camera = shot.get("camera", {})
        animation = shot.get("animation", {})
        if not isinstance(camera, dict) or not isinstance(animation, dict):
            raise ValueError(f"Shot {shot_id}: camera and animation must be objects.")
        framing = _text(camera.get("framing"), f"{shot_id}.camera.framing")
        movement = _text(camera.get("movement"), f"{shot_id}.camera.movement")
        direction = _text(animation.get("direction"), f"{shot_id}.animation.direction")
        transition = _text(animation.get("transition_out"), f"{shot_id}.animation.transition_out")
        on_screen = _text(visual.get("on_screen_text"), f"{shot_id}.on_screen_text")
        guide = TECHNIQUE_GUIDANCE[technique]
        shared = continuity + [f"Aspect ratio: {aspect_ratio}" if aspect_ratio else ""]
        shared = [x for x in shared if x]
        image_parts = [guide["image"], "Shot visual: " + description]
        image_parts.extend(shared)
        if framing:
            image_parts.append("Framing: " + framing)
        if on_screen:
            image_parts.append("Reserve a clean overlay area for this exact on-screen text; do not render text into the generated image: " + on_screen)
        motion_parts = [guide["motion"], "Shot action: " + (direction or description)]
        if movement:
            motion_parts.append("Camera movement: " + movement)
        if transition:
            motion_parts.append("End transition: " + transition)
        motion_parts.extend(shared)
        negative = [guide["avoid"], global_avoid] if global_avoid else [guide["avoid"]]
        visual["prompt_status"] = "ready_for_human_review"
        visual["prompt_warnings"] = []
        visual["prompt_package"] = {
            "version": "1.0",
            "generation_mode": "deterministic_template",
            "image_prompt": "\n".join(image_parts),
            "motion_prompt": "\n".join(motion_parts),
            "negative_prompt": ", ".join(negative),
            "continuity_constraints": continuity,
            "exact_overlay_text": on_screen or None,
            "target_adapter": None,
            "provider": None,
            "human_approval_required": True,
            "media_generated": False,
        }
        ready += 1

    board["prompt_generation_mode"] = "deterministic_template"
    board["prompt_packages_ready"] = ready
    board["prompt_packages_blocked"] = blocked
    board["media_generated"] = False
    data["visual_bible"] = bible
    data.setdefault("review_notes", [])
    data["review_notes"].append("Review every prompt package for factual accuracy, composition and visual continuity before generation.")
    data["review_notes"].append("Prompt packages are provider-neutral templates; no model, API, network request or paid generation was used.")
    if bible.get("character_anchors"):
        data = apply_character_consistency(data, bible)
    if style_profile is not None:
        data = apply_style_to_prompt_packages(data, style_profile)
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("storyboard", type=Path, help="Storyboard JSON produced by shot_planner.py.")
    parser.add_argument("--visual-bible", type=Path, help="Optional visual bible JSON.")
    parser.add_argument("--style-profile", help="Optional Style Engineering profile ID or JSON path.")
    parser.add_argument("--output", type=Path, help="Output JSON path; input is never overwritten.")
    parser.add_argument("--strict", action="store_true", help="Return exit code 3 if any shot is blocked.")
    args = parser.parse_args()
    try:
        storyboard = json.loads(args.storyboard.read_text(encoding="utf-8"))
        bible = json.loads(args.visual_bible.read_text(encoding="utf-8")) if args.visual_bible else None
        style_profile = load_profile(args.style_profile) if args.style_profile else None
        result = build_prompt_package(storyboard, bible, style_profile)
        rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
            print(f"Prompt packages written to {args.output}")
        else:
            print(rendered, end="")
        if args.strict and result["storyboard"]["prompt_packages_blocked"]:
            return 3
        return 0
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
