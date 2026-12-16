#!/usr/bin/env python3
"""Register a bundled character as an animated foreground layer."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from math import isfinite, pi, sin
from pathlib import Path

from asset_manager import SAFE_ID, register_asset


CHARACTER_ALIASES = {
    "guia": "presenter",
    "cientista": "researcher",
    "explorador": "ecologist",
    "astronauta": "astronaut",
    "tecnico": "maker",
    "leitor": "archivist",
}
CHARACTERS = ("presenter", "researcher", "ecologist", "astronaut", "maker", "archivist", *CHARACTER_ALIASES)
MOTIONS = ("idle", "emphasis", "entrance")
CHARACTER_DIR = Path(__file__).resolve().parents[1] / "assets" / "characters"


def character_keyframes(duration: float, motion: str, x: float, y: float) -> list[dict]:
    if not isfinite(duration) or duration < 0.01:
        raise ValueError("character duration must be at least 0.01 seconds.")
    if motion not in MOTIONS or not (0 <= x <= 1 and 0 <= y <= 1):
        raise ValueError("choose a supported motion and positions between 0 and 1.")
    # Sample smooth curves for the renderer's linear keyframe interpolation.
    intervals = min(96, max(8, int(duration * 12)))
    frames = []
    for index in range(intervals + 1):
        progress = index / intervals
        elapsed = duration * progress
        sway = sin(2 * pi * elapsed / 3.7)
        lift = (1 - sin(2 * pi * elapsed / 2.9 + pi / 2)) / 2
        if motion == "emphasis":
            beat = sin(pi * min(1, max(0, (progress - 0.15) / 0.55))) ** 2
            sway += beat * 1.8
            lift += beat * 1.6
        if motion == "entrance":
            settle = (1 - min(1, progress / 0.35)) ** 3
        else:
            settle = 0
        entrance_offset = (-0.15 if x < 0.5 else 0.15) * settle
        frames.append({
            "time": elapsed,
            "x": min(1, max(0, x + 0.006 * sway + entrance_offset)),
            "y": min(1, max(0, y - 0.004 * lift + 0.02 * settle)),
            "rotation": 0.75 * sway + 3 * settle,
        })
    return frames


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--character", choices=CHARACTERS, required=True)
    parser.add_argument("--motion", choices=MOTIONS, default="idle")
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--asset-id", required=True)
    parser.add_argument("--shot-id", required=True)
    parser.add_argument("--duration", type=float, required=True, help="Exact storyboard shot duration, in seconds.")
    parser.add_argument("--x", type=float, default=0.24)
    parser.add_argument("--y", type=float, default=0.9)
    parser.add_argument("--scale", type=float, default=0.68)
    parser.add_argument("--z-index", type=int, default=10)
    args = parser.parse_args()
    created = False
    try:
        character = CHARACTER_ALIASES.get(args.character, args.character)
        if not SAFE_ID.fullmatch(args.asset_id):
            raise ValueError("asset ID must be a safe identifier.")
        frames = character_keyframes(args.duration, args.motion, args.x, args.y)
        root = args.project_root.resolve(strict=True)
        relative = Path("assets") / "characters" / f"{character}.webp"
        destination = (root / relative).resolve()
        if not destination.is_relative_to(root):
            raise ValueError("character asset destination must stay within the project.")
        content = (CHARACTER_DIR / relative.name).read_bytes()
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            result = destination.open("xb")
        except FileExistsError:
            if destination.read_bytes() != content:
                raise ValueError("a different character asset already exists at the destination.")
        else:
            created = True
            with result:
                result.write(content)
        register_asset(root, args.manifest, {
            "asset_id": args.asset_id,
            "shot_id": args.shot_id,
            "kind": "image",
            "file": relative.as_posix(),
            "source_type": "generated",
            "provider": "OpenAI",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "position": {"x": args.x, "y": args.y},
            "scale": args.scale,
            "depth": 0.5,
            "opacity": 1,
            "z_index": args.z_index,
            "keyframes": frames,
            "notes": "Generated from the user-provided Sussurros do Saber mascot reference.",
        })
    except (OSError, ValueError) as exc:
        if created:
            destination.unlink(missing_ok=True)
        parser.exit(1, f"ERROR: {exc}\n")
    print(f"Registered {args.character} ({character}) for {args.shot_id}; asset review is pending.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
