#!/usr/bin/env python3
"""Inspect a compiled timeline and local FFmpeg tools without rendering or modifying media."""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def inspect_tool(name: str) -> dict[str, Any]:
    executable = shutil.which(name)
    if not executable:
        return {"available": False, "path": None, "version": None}
    try:
        result = subprocess.run(
            [executable, "-version"], check=False, capture_output=True, text=True, timeout=10
        )
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False, "path": executable, "version": None}
    first_line = (result.stdout or result.stderr).splitlines()
    return {
        "available": result.returncode == 0,
        "path": executable,
        "version": first_line[0] if first_line else None,
    }


def build_preflight(timeline: dict[str, Any], project_root: Path,
                    ffmpeg_info: dict[str, Any] | None = None,
                    ffprobe_info: dict[str, Any] | None = None) -> dict[str, Any]:
    project = timeline.get("project")
    edit = timeline.get("timeline")
    if not isinstance(project, dict) or not isinstance(edit, dict):
        raise ValueError("timeline file must contain project and timeline objects.")
    shots = edit.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValueError("timeline.shots must be a non-empty array.")
    ffmpeg_info = ffmpeg_info if ffmpeg_info is not None else inspect_tool("ffmpeg")
    ffprobe_info = ffprobe_info if ffprobe_info is not None else inspect_tool("ffprobe")

    errors = []
    warnings = []
    seen = set()
    still_count = 0
    video_count = 0
    audio_count = 0
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            errors.append(f"shots[{index}] must be an object.")
            continue
        shot_id = shot.get("shot_id", f"index-{index}")
        if shot_id in seen:
            errors.append(f"duplicate shot_id: {shot_id}")
        seen.add(shot_id)
        layers = shot.get("visual_layers")
        if not isinstance(layers, list) or not layers:
            errors.append(f"shot {shot_id} has no visual layers.")
            continue
        if len(layers) > 1:
            warnings.append(f"shot {shot_id} uses {len(layers)} composited visual layers; review alpha edges and parallax manually.")
        for layer in layers:
            if not isinstance(layer, dict):
                errors.append(f"shot {shot_id} contains an invalid visual layer.")
                continue
            relative = layer.get("file")
            if not isinstance(relative, str) or not relative.strip() or Path(relative).is_absolute():
                errors.append(f"shot {shot_id} has an invalid project-relative media path.")
                continue
            resolved = (project_root.resolve() / relative).resolve()
            try:
                resolved.relative_to(project_root.resolve())
            except ValueError:
                errors.append(f"shot {shot_id} media path escapes the project directory.")
                continue
            if not resolved.is_file():
                errors.append(f"shot {shot_id} media file is missing: {relative}")
                continue
            z_index = layer.get("z_index", 0)
            if isinstance(z_index, bool) or not isinstance(z_index, int):
                errors.append(f"shot {shot_id} has a visual layer with invalid z_index.")
            for field, low, high in (("depth", 0, 1), ("scale", 0.05, 4), ("opacity", 0, 1)):
                value = layer.get(field, {"depth": 0, "scale": 1, "opacity": 1}[field])
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
                    errors.append(f"shot {shot_id} has invalid visual layer {field}.")
            position = layer.get("position", {"x": 0.5, "y": 0.5})
            if not isinstance(position, dict) or any(isinstance(position.get(axis, 0.5), bool) or not isinstance(position.get(axis, 0.5), (int, float)) or not 0 <= position.get(axis, 0.5) <= 1 for axis in ("x", "y")):
                errors.append(f"shot {shot_id} has invalid normalized layer position.")
            if layer.get("kind") in {"image", "svg"}:
                still_count += 1
            elif layer.get("kind") == "video":
                video_count += 1
            else:
                errors.append(f"shot {shot_id} has unsupported visual kind: {layer.get('kind')!r}.")
        audio_layers = shot.get("audio_layers", [])
        if not isinstance(audio_layers, list):
            errors.append(f"shot {shot_id} audio_layers must be an array.")
            continue
        for layer in audio_layers:
            if not isinstance(layer, dict) or layer.get("kind") != "audio":
                errors.append(f"shot {shot_id} contains an invalid audio layer.")
                continue
            relative = layer.get("file")
            if not isinstance(relative, str) or not relative.strip() or Path(relative).is_absolute():
                errors.append(f"shot {shot_id} has an invalid project-relative audio path.")
                continue
            resolved = (project_root.resolve() / relative).resolve()
            try:
                resolved.relative_to(project_root.resolve())
            except ValueError:
                errors.append(f"shot {shot_id} audio path escapes the project directory.")
                continue
            if not resolved.is_file():
                errors.append(f"shot {shot_id} audio file is missing: {relative}")
                continue
            audio_count += 1

    if not ffmpeg_info.get("available"):
        errors.append("FFmpeg is not available on PATH.")
    if not ffprobe_info.get("available"):
        errors.append("FFprobe is not available on PATH.")
    if still_count:
        warnings.append(
            f"{still_count} still-image layer(s) will be animated by render_timeline.py; "
            "the legacy clip concatenator cannot animate still images."
        )
    if not edit.get("ready_for_render", False):
        warnings.append("Timeline is not explicitly marked ready_for_render.")
    ready = not errors
    status = "ready_for_local_render" if ready else "blocked"

    return {
        "schema_version": "1.0",
        "status": status,
        "ready": ready,
        "project": project,
        "checks": {
            "ffmpeg": ffmpeg_info,
            "ffprobe": ffprobe_info,
            "video_layers": video_count,
            "still_image_layers": still_count,
            "audio_layers": audio_count,
            "shots_checked": len(shots),
        },
        "errors": errors,
        "warnings": warnings,
        "execution": {
            "render_executed": False,
            "files_modified": False,
            "network_calls": False,
            "provider_calls": False,
            "credits_spent": False,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline", type=Path)
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="Optional JSON report destination.")
    args = parser.parse_args()
    try:
        data = json.loads(args.timeline.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("timeline root must be a JSON object.")
        report = build_preflight(data, args.project_root)
        rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
            print(f"Preflight report written to {args.output}")
        else:
            print(rendered, end="")
        return 0 if report["ready"] else 1
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
