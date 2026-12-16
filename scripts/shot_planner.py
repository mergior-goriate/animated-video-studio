#!/usr/bin/env python3
"""Build a deterministic, local storyboard plan from a structured script JSON."""
import argparse
import json
import math
import re
from pathlib import Path

TECHNIQUES = {"whiteboard", "2d", "2.5d", "3d", "motion_graphics", "mixed"}
DEFAULT_WPM = 135


def _positive_number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number.")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{label} must be finite and greater than zero.")
    return float(value)


def _required_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string.")
    return value.strip()


def _word_count(text):
    return len(re.findall(r"\b[\w’'-]+\b", text, flags=re.UNICODE))


def build_storyboard(source):
    if not isinstance(source, dict):
        raise ValueError("Input root must be a JSON object.")
    project = source.get("project")
    scenes = source.get("scenes")
    if not isinstance(project, dict):
        raise ValueError("'project' must be an object.")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("'scenes' must be a non-empty array.")

    title = _required_text(project.get("title"), "project.title")
    fps = _positive_number(project.get("fps", 30), "project.fps")
    wpm = _positive_number(project.get("narration_wpm", DEFAULT_WPM),
                           "project.narration_wpm")
    language = _required_text(project.get("language", "pt"), "project.language")

    seen = set()
    shots = []
    cursor = 0.0
    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            raise ValueError(f"scenes[{index - 1}] must be an object.")
        scene_id = _required_text(scene.get("id"), f"scenes[{index - 1}].id")
        if scene_id in seen:
            raise ValueError(f"Duplicate scene id: {scene_id}")
        seen.add(scene_id)

        narration = scene.get("narration", "")
        if not isinstance(narration, str):
            raise ValueError(f"Scene {scene_id}: narration must be a string.")
        narration = narration.strip()
        technique = scene.get("technique", "mixed")
        if technique not in TECHNIQUES:
            raise ValueError(
                f"Scene {scene_id}: technique must be one of {sorted(TECHNIQUES)}."
            )
        whiteboard_hand = scene.get("whiteboard_hand", False)
        if not isinstance(whiteboard_hand, bool):
            raise ValueError(f"Scene {scene_id}: whiteboard_hand must be a boolean.")

        if "duration_seconds" in scene:
            duration = _positive_number(
                scene["duration_seconds"], f"scene {scene_id}.duration_seconds"
            )
            duration_basis = "user_supplied"
        else:
            spoken = (_word_count(narration) / wpm) * 60 if narration else 0
            duration = max(2.0, spoken + (1.0 if narration else 2.0))
            duration = round(duration, 2)
            duration_basis = "estimated_from_narration"

        audio = scene.get("audio", {})
        if not isinstance(audio, dict):
            raise ValueError(f"Scene {scene_id}: audio must be an object.")
        source_ids = scene.get("source_ids", [])
        if not isinstance(source_ids, list) or any(
            not isinstance(item, str) or not item.strip() for item in source_ids
        ):
            raise ValueError(f"Scene {scene_id}: source_ids must be an array of non-empty strings.")

        shot = {
            "shot_id": f"{scene_id}-SH{index:03d}",
            "scene_id": scene_id,
            "title": _required_text(scene.get("title", f"Scene {index}"),
                                    f"scene {scene_id}.title"),
            "narration": narration,
            "visual": {
                "description": scene.get("visual_description", ""),
                "technique": technique,
                "on_screen_text": scene.get("on_screen_text", ""),
                "prompt_status": "not_generated",
                "prompt": None,
            },
            "camera": {
                "movement": scene.get("camera_movement", "static"),
                "framing": scene.get("framing", "to_be_decided"),
            },
            "animation": {
                "direction": scene.get("animation_direction", ""),
                "transition_out": scene.get("transition_out", "cut"),
            },
            "audio": {
                "music": audio.get("music", ""),
                "sound_effects": audio.get("sound_effects", []),
                "ambience": audio.get("ambience", ""),
            },
            "source_ids": source_ids,
            "timing": {
                "start_seconds": round(cursor, 2),
                "duration_seconds": duration,
                "end_seconds": round(cursor + duration, 2),
                "duration_basis": duration_basis,
            },
            "approval": "pending",
        }
        for field in ("description", "on_screen_text", "movement", "framing",
                      "direction", "transition_out", "music", "ambience"):
            value = (shot["visual"].get(field) if field in shot["visual"] else
                     shot["camera"].get(field) if field in shot["camera"] else
                     shot["animation"].get(field) if field in shot["animation"] else
                     shot["audio"].get(field))
            if not isinstance(value, str):
                raise ValueError(f"Scene {scene_id}: {field} must be a string.")
        if not isinstance(shot["audio"]["sound_effects"], list) or any(
            not isinstance(item, str) for item in shot["audio"]["sound_effects"]
        ):
            raise ValueError(f"Scene {scene_id}: audio.sound_effects must be an array of strings.")

        if whiteboard_hand:
            shot["animation"].update(mode="whiteboard_draw", whiteboard_hand=True)
        shots.append(shot)
        cursor += duration

    return {
        "schema_version": "1.0",
        "project": {
            "title": title,
            "language": language,
            "fps": fps,
            "narration_wpm_assumption": wpm,
        },
        "storyboard": {
            "status": "draft_pending_human_review",
            "generation_mode": "deterministic_local",
            "ai_prompt_generation": False,
            "media_generated": False,
            "shots_count": len(shots),
            "estimated_duration_seconds": round(cursor, 2),
            "shots": shots,
        },
        "review_notes": [
            "Review shot boundaries, timing and visual continuity before production.",
            "Prompts are intentionally blank; no AI model or media provider was called.",
            "Confirm source_ids against the project's source ledger.",
            "Approve each shot before paid generation, external upload or publication.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Structured script JSON file.")
    parser.add_argument("--output", help="Output storyboard JSON path.")
    args = parser.parse_args()
    try:
        source = json.loads(Path(args.input).read_text(encoding="utf-8"))
        result = build_storyboard(source)
        rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(rendered, encoding="utf-8")
            print(f"Storyboard written to {output}")
        else:
            print(rendered, end="")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")


if __name__ == "__main__":
    main()
