#!/usr/bin/env python3
"""Validate a render manifest and referenced project media without modifying files."""
import argparse
import json
import math
import sys
from pathlib import Path


def _positive_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value > 0
    )


def _project_path(root, value, label, errors):
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{label}: expected a non-empty relative path")
        return None
    candidate = Path(value)
    if candidate.is_absolute():
        errors.append(f"{label}: absolute paths are not allowed")
        return None
    resolved = (root / candidate).resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError:
        errors.append(f"{label}: path escapes the project directory")
        return None
    return resolved


def validate_manifest(manifest_path):
    """Return (errors, manifest_data); paths are resolved relative to the manifest."""
    manifest = Path(manifest_path).resolve()
    if not manifest.is_file():
        return [f"manifest not found: {manifest}"], None
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"invalid or unreadable JSON: {exc}"], None
    if not isinstance(data, dict):
        return ["manifest root must be a JSON object"], None

    errors = []
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        errors.append("shots must be a non-empty array")
    else:
        seen_ids = set()
        for index, shot in enumerate(shots):
            label = f"shots[{index}]"
            if not isinstance(shot, dict):
                errors.append(f"{label}: expected an object")
                continue
            shot_id = shot.get("shot_id")
            if not isinstance(shot_id, str) or not shot_id.strip():
                errors.append(f"{label}: missing non-empty shot_id")
            elif shot_id in seen_ids:
                errors.append(f"{label}: duplicate shot_id {shot_id!r}")
            else:
                seen_ids.add(shot_id)
            media_path = _project_path(
                manifest.parent, shot.get("file"), f"{label}.file", errors
            )
            if media_path is not None and not media_path.is_file():
                errors.append(f"{label}: media file not found: {shot.get('file')}")
            if not _positive_number(shot.get("duration_seconds")):
                errors.append(f"{label}: duration_seconds must be a positive finite number")

    video = data.get("video")
    if not isinstance(video, dict):
        errors.append("video must be an object")
    else:
        for key in ("width", "height", "fps"):
            if not _positive_number(video.get(key)):
                errors.append(f"video.{key} must be a positive finite number")
        for key in ("width", "height"):
            value = video.get(key)
            if _positive_number(value) and not float(value).is_integer():
                errors.append(f"video.{key} must be an integer")

    audio = data.get("audio")
    if audio is not None:
        if not isinstance(audio, dict):
            errors.append("audio must be an object when provided")
        else:
            for key in ("sample_rate", "channels"):
                if key in audio and not _positive_number(audio[key]):
                    errors.append(f"audio.{key} must be a positive finite number")

    if "output" in data:
        _project_path(manifest.parent, data["output"], "output", errors)

    return errors, data


def main():
    parser = argparse.ArgumentParser(
        description="Validate a render manifest and its media references."
    )
    parser.add_argument("manifest", help="Path to render-manifest JSON")
    args = parser.parse_args()

    errors, _ = validate_manifest(args.manifest)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print("OK: manifest structure and referenced media files are valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
