#!/usr/bin/env python3
"""Compile an approved storyboard and asset manifest into a deterministic edit timeline."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

from asset_manager import validate_asset_record


RIGHTS_ALLOWED = {"verified", "public_domain", "user_owned"}
VISUAL_KINDS = {"image", "video", "vector"}


def _load_json(path: Path, label: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"{label} is unreadable or invalid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{label} root must be a JSON object.")
    return value


def _approved_asset(asset: dict[str, Any], project_root: Path) -> None:
    asset_id = asset.get("asset_id")
    if asset.get("review_status") != "approved":
        raise ValueError(f"asset {asset_id} is not approved.")
    if asset.get("licence_status") not in RIGHTS_ALLOWED:
        raise ValueError(f"asset {asset_id} has no cleared usage-rights status.")
    errors = validate_asset_record(project_root, asset)
    if errors:
        raise ValueError(f"asset {asset_id} failed integrity/provenance validation: {' '.join(errors)}")


def build_timeline(storyboard: dict[str, Any], asset_manifest: dict[str, Any],
                   project_root: Path) -> dict[str, Any]:
    """Build a timeline only from approved shots and approved, rights-cleared assets."""
    project = storyboard.get("project")
    board = storyboard.get("storyboard")
    assets = asset_manifest.get("assets")
    if not isinstance(project, dict) or not isinstance(board, dict):
        raise ValueError("storyboard must contain project and storyboard objects.")
    shots = board.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValueError("storyboard.shots must be a non-empty array.")
    if not isinstance(assets, list):
        raise ValueError("asset manifest assets must be an array.")

    fps = project.get("fps")
    if isinstance(fps, bool) or not isinstance(fps, (int, float)) or not math.isfinite(fps) or fps <= 0:
        raise ValueError("project.fps must be a positive finite number.")

    asset_by_id: dict[str, dict[str, Any]] = {}
    for index, asset in enumerate(assets):
        if not isinstance(asset, dict):
            raise ValueError(f"assets[{index}] must be an object.")
        asset_id = asset.get("asset_id")
        if not isinstance(asset_id, str) or not asset_id.strip():
            raise ValueError(f"assets[{index}] is missing asset_id.")
        if asset_id in asset_by_id:
            raise ValueError(f"duplicate asset_id: {asset_id}")
        asset_by_id[asset_id] = asset

    timeline_shots = []
    seen_shots: set[str] = set()
    cursor = 0.0
    total_story_duration = sum(
        float(item["timing"]["duration_seconds"]) for item in shots
        if isinstance(item, dict) and isinstance(item.get("timing"), dict)
        and isinstance(item["timing"].get("duration_seconds"), (int, float))
        and not isinstance(item["timing"].get("duration_seconds"), bool)
        and math.isfinite(item["timing"]["duration_seconds"])
        and item["timing"]["duration_seconds"] > 0
    )
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            raise ValueError(f"storyboard.shots[{index}] must be an object.")
        shot_id = shot.get("shot_id")
        if not isinstance(shot_id, str) or not shot_id.strip():
            raise ValueError(f"storyboard.shots[{index}] is missing shot_id.")
        if shot_id in seen_shots:
            raise ValueError(f"duplicate shot_id: {shot_id}")
        seen_shots.add(shot_id)
        if shot.get("approval") != "approved":
            raise ValueError(f"shot {shot_id} is not approved; current status: {shot.get('approval')!r}.")
        timing = shot.get("timing")
        if not isinstance(timing, dict):
            raise ValueError(f"shot {shot_id} is missing timing.")
        start = timing.get("start_seconds")
        duration = timing.get("duration_seconds")
        if (isinstance(start, bool) or not isinstance(start, (int, float)) or not math.isfinite(start)
                or isinstance(duration, bool) or not isinstance(duration, (int, float))
                or not math.isfinite(duration) or duration <= 0):
            raise ValueError(f"shot {shot_id} has invalid timing.")
        if not math.isclose(float(start), cursor, abs_tol=0.02):
            raise ValueError(f"shot {shot_id} starts at {start}, expected contiguous start {cursor:.2f}.")
        end = round(float(start) + float(duration), 3)

        linked = [asset for asset in assets if isinstance(asset, dict) and asset.get("shot_id") == shot_id
                  and asset.get("kind") in VISUAL_KINDS]
        if not linked:
            raise ValueError(f"shot {shot_id} has no registered image or video asset.")
        visual_layers = []
        for asset in linked:
            asset_id = asset["asset_id"]
            if asset.get("review_status") != "approved":
                raise ValueError(f"asset {asset_id} for shot {shot_id} is not approved.")
            if asset.get("licence_status") not in RIGHTS_ALLOWED:
                raise ValueError(f"asset {asset_id} has no cleared usage-rights status.")
            errors = validate_asset_record(project_root, asset)
            if errors:
                raise ValueError(f"asset {asset_id} failed integrity/provenance validation: {' '.join(errors)}")
            visual_layers.append({
                "asset_id": asset_id,
                "kind": "svg" if asset["kind"] == "vector" else asset["kind"],
                "file": asset["file"],
                "mime_type": asset["mime_type"],
                "sha256": asset["sha256"],
                "render_mode": "video_clip" if asset["kind"] == "video" else "still_image",
                "z_index": asset["z_index"] if asset.get("z_index") is not None else 0,
                "depth": asset["depth"] if asset.get("depth") is not None else 0,
                "position": asset["position"] if asset.get("position") is not None else {"x": 0.5, "y": 0.5},
                "scale": asset["scale"] if asset.get("scale") is not None else 1,
                "opacity": asset["opacity"] if asset.get("opacity") is not None else 1,
                "keyframes": asset.get("keyframes"),
            })
        visual_layers.sort(key=lambda layer: layer["z_index"])

        audio_layers = []
        for asset in assets:
            if asset.get("kind") != "audio":
                continue
            asset_shot_id = asset.get("shot_id")
            if asset_shot_id is None and index != 0:
                continue
            if asset_shot_id is not None and asset_shot_id != shot_id:
                continue
            _approved_asset(asset, project_root)
            audio_start = 0.0 if asset_shot_id is None else float(start)
            audio_duration = total_story_duration if asset_shot_id is None else float(duration)
            audio_layers.append({
                "asset_id": asset["asset_id"], "kind": "audio",
                "audio_role": asset["audio_role"], "file": asset["file"],
                "mime_type": asset["mime_type"], "sha256": asset["sha256"],
                "start_seconds": round(audio_start, 3),
                "duration_seconds": round(audio_duration, 3),
                "volume_db": {"narration": 0, "music": -18, "sound_effect": -6, "ambience": -20}[asset["audio_role"]],
            })

        visual = shot.get("visual", {})
        camera = shot.get("camera", {})
        animation = shot.get("animation", {})
        audio = shot.get("audio", {})
        if not all(isinstance(item, dict) for item in (visual, camera, animation, audio)):
            raise ValueError(f"shot {shot_id} has malformed visual, camera, animation or audio data.")
        timeline_shots.append({
            "shot_id": shot_id,
            "scene_id": shot.get("scene_id"),
            "title": shot.get("title", shot_id),
            "start_seconds": round(float(start), 3),
            "duration_seconds": round(float(duration), 3),
            "end_seconds": end,
            "visual_layers": visual_layers,
            "audio_layers": audio_layers,
            "visual_technique": visual.get("technique"),
            "visual_description": visual.get("description"),
            "on_screen_text": visual.get("on_screen_text"),
            "camera": camera,
            "animation": animation,
            "narration": shot.get("narration", ""),
            "audio_cues": audio,
            "source_ids": shot.get("source_ids", []),
            "transition_out": animation.get("transition_out", "cut"),
        })
        cursor = end

    has_stills = any(layer["kind"] in {"image", "svg"} for item in timeline_shots for layer in item["visual_layers"])
    return {
        "schema_version": "1.0",
        "project": {
            "title": project.get("title", "Untitled"),
            "language": project.get("language", "pt"),
            "fps": fps,
            "width": project.get("width", 1920),
            "height": project.get("height", 1080),
            "estimated_duration_seconds": round(cursor, 3),
        },
        "timeline": {
            "status": "approved_edit_timeline",
            "shots": timeline_shots,
            "tracks": [
                {"track_id": "V1", "type": "visual", "description": "Approved image/video layers by shot."},
                {"track_id": "A1", "type": "narration", "description": "Narration cues; audio files may be linked in a later stage."},
                {"track_id": "A2", "type": "music", "description": "Music cues from the storyboard."},
                {"track_id": "A3", "type": "sound_effects", "description": "Sound-effect cues from the storyboard."},
                {"track_id": "A4", "type": "ambience", "description": "Ambience cues from the storyboard."},
            ],
            "render_capabilities_required": ["ffmpeg", "ffprobe"] + (["still_image_animation_or_compositing"] if has_stills else []),
            "ready_for_basic_video_assembly": not has_stills,
            "ready_for_render": True,
        },
        "production_safety": {
            "provider_calls": False,
            "network_calls": False,
            "media_generated": False,
            "render_executed": False,
            "uploads_performed": False,
            "human_approval_required": False,
            "rights_policy": "Only approved assets with verified, public_domain or user_owned rights status are admitted.",
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("storyboard", type=Path)
    parser.add_argument("--assets", type=Path, required=True, help="Asset manifest JSON.")
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        storyboard = _load_json(args.storyboard, "storyboard")
        manifest = _load_json(args.assets, "asset manifest")
        result = build_timeline(storyboard, manifest, args.project_root)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Timeline written to {args.output}; no rendering was executed.")
        return 0
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
