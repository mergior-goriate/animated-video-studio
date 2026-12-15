#!/usr/bin/env python3
"""Validate a render manifest and the existence of referenced clips."""
import argparse, json, sys
from pathlib import Path

def main():
    p = argparse.ArgumentParser()
    p.add_argument("manifest")
    args = p.parse_args()
    manifest = Path(args.manifest).resolve()
    if not manifest.is_file():
        print(f"ERROR: manifest not found: {manifest}")
        return 2
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR: invalid JSON: {exc}")
        return 2
    errors = []
    shots = data.get("shots")
    if not isinstance(shots, list) or not shots:
        errors.append("shots must be a non-empty array")
    else:
        for shot in shots:
            sid, filename = shot.get("shot_id", "<missing-id>"), shot.get("file")
            if not filename:
                errors.append(f"{sid}: missing file")
            elif not (manifest.parent / filename).is_file():
                errors.append(f"{sid}: missing media file {filename}")
            if not isinstance(shot.get("duration_seconds"), (int, float)) or shot["duration_seconds"] <= 0:
                errors.append(f"{sid}: duration_seconds must be positive")
    video = data.get("video", {})
    for key in ("width", "height", "fps"):
        if not isinstance(video.get(key), (int, float)) or video[key] <= 0:
            errors.append(f"video.{key} must be positive")
    if errors:
        print("\n".join("ERROR: " + e for e in errors))
        return 1
    print("OK: manifest structure and media paths are valid.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
