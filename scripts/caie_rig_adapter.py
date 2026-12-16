#!/usr/bin/env python3
"""Adapt CAIE semantic performance events to the existing 2D mesh_rig keyframe format."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any


def _finite(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    return float(value)


def _binding(binding: Any, label: str) -> dict:
    if not isinstance(binding, dict):
        raise ValueError(f"{label} must be an object")
    bone = binding.get("bone")
    if not isinstance(bone, str) or not bone.strip():
        raise ValueError(f"{label}.bone must be a non-empty bone ID")
    angle = _finite(binding.get("angle"), f"{label}.angle")
    return {"bone": bone, "angle": angle}


def compile_2d_motion(report: dict, mapping: dict) -> dict:
    """Compile CAIE sidecar events to mesh_rig.render_frames() motion JSON.

    Rig mapping is explicit and asset-specific; this adapter never guesses bone names.
    """
    if not isinstance(report, dict) or report.get("engine") != "CAIE":
        raise ValueError("report must be a CAIE sidecar report")
    plan = report.get("motion_plan")
    if not isinstance(plan, dict):
        raise ValueError("report.motion_plan is required")
    duration = _finite(plan.get("duration"), "duration")
    fps = plan.get("fps", 24)
    if not 0.1 <= duration <= 600 or type(fps) is not int or not 1 <= fps <= 60:
        raise ValueError("invalid duration or fps")
    if not isinstance(mapping, dict):
        raise ValueError("mapping must be an object")
    channels = mapping.get("channels", {})
    actions = mapping.get("actions", {})
    if not isinstance(channels, dict) or not isinstance(actions, dict):
        raise ValueError("channels and actions must be objects")

    intervals: list[dict] = []

    def add_interval(binding: dict, start: Any, end: Any, label: str, intensity: Any = 1.0):
        a = _finite(start, label + ".start")
        b = _finite(end, label + ".end")
        strength = _finite(intensity, label + ".intensity")
        if not 0 <= a < b <= duration or not 0 <= strength <= 1:
            raise ValueError(f"{label} has invalid interval or intensity")
        intervals.append({"bone": binding["bone"], "angle": binding["angle"] * strength,
                          "start": a, "end": b, "label": label})

    for index, event in enumerate(report.get("rig_events", [])):
        if not isinstance(event, dict):
            raise ValueError(f"rig_events[{index}] must be an object")
        channel = event.get("channel")
        value = event.get("value")
        channel_map = channels.get(channel, {})
        if channel == "gaze":
            if not isinstance(value, list) or len(value) != 2:
                raise ValueError("gaze event must contain [x, y]")
            gaze_map = channel_map
            for axis, coordinate in zip(("x", "y"), value):
                axis_map = gaze_map.get(axis)
                if axis_map is None:
                    continue
                if not isinstance(axis_map, dict):
                    raise ValueError(f"channels.gaze.{axis} must be an object")
                x = _finite(coordinate, "gaze coordinate")
                if not 0 <= x <= 1:
                    raise ValueError("gaze coordinates must be normalized from 0 to 1")
                bone = axis_map.get("bone")
                lo = _finite(axis_map.get("min_angle", -20), "gaze min_angle")
                hi = _finite(axis_map.get("max_angle", 20), "gaze max_angle")
                if not isinstance(bone, str) or not bone or lo > hi:
                    raise ValueError("invalid gaze bone mapping")
                intervals.append({"bone": bone, "angle": lo + x*(hi-lo),
                                  "start": _finite(event["time"], "gaze.time"),
                                  "end": _finite(event.get("end", duration), "gaze.end"),
                                  "label": f"gaze.{axis}"})
            continue
        binding = channel_map.get(value) if isinstance(channel_map, dict) else None
        if binding is None:
            continue
        parsed = _binding(binding, f"channels.{channel}.{value}")
        start = event.get("time")
        end = event.get("end")
        if end is None:
            # A viseme remains active until the next mouth event or the performance end.
            later = [e.get("time") for e in report.get("rig_events", [])
                     if isinstance(e, dict) and e.get("channel") == channel
                     and isinstance(e.get("time"), (int, float)) and e["time"] > start]
            end = min(later) if later else min(duration, float(start) + 0.12)
        if float(end) <= float(start):
            end = min(duration, float(start) + 1 / fps)
        add_interval(parsed, start, end, f"rig_events[{index}]")

    for index, clip in enumerate(plan.get("clips", [])):
        if not isinstance(clip, dict):
            raise ValueError(f"clips[{index}] must be an object")
        action = clip.get("action")
        binding = actions.get(action)
        if binding is None:
            continue
        parsed = _binding(binding, f"actions.{action}")
        start = _finite(clip.get("start"), f"clips[{index}].start")
        end = start + _finite(clip.get("duration"), f"clips[{index}].duration")
        add_interval(parsed, start, end, f"actions.{action}", clip.get("intensity", 1))

    bones = mapping.get("bones")
    if not isinstance(bones, list) or not bones or any(not isinstance(b, str) or not b for b in bones):
        raise ValueError("mapping.bones must list the valid bone IDs from the target rig")
    if len(set(bones)) != len(bones):
        raise ValueError("mapping.bones contains duplicate IDs")
    unknown = sorted({item["bone"] for item in intervals} - set(bones))
    if unknown:
        raise ValueError("mapping references bones absent from mapping.bones: " + ", ".join(unknown))

    # Overlapping non-neutral events on the same bone are ambiguous; require explicit mapping fixes.
    by_bone: dict[str, list[dict]] = {}
    for item in intervals:
        by_bone.setdefault(item["bone"], []).append(item)
    for bone, entries in by_bone.items():
        entries.sort(key=lambda item: item["start"])
        for previous, current in zip(entries, entries[1:]):
            if current["start"] < previous["end"] - 1e-9:
                raise ValueError(f"overlapping controls for bone {bone}: {previous['label']} and {current['label']}")

    times = {0.0, duration}
    for item in intervals:
        times.add(item["start"])
        times.add(item["end"])
    keyframes = []
    for time in sorted(times):
        pose = {}
        for item in intervals:
            if item["start"] <= time < item["end"]:
                pose[item["bone"]] = item["angle"]
        keyframes.append({"time": time, "pose": pose})
    if len(keyframes) < 2:
        raise ValueError("could not construct rig keyframes")
    return {"fps": fps, "keyframes": keyframes,
            "metadata": {"source": "CAIE", "target": "mesh_rig",
                         "review_status": "pending", "duration": duration,
                         "mapped_events": len(intervals),
                         "unmapped_channels_are_ignored": True}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--mapping", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        mapping = json.loads(args.mapping.read_text(encoding="utf-8"))
        result = compile_2d_motion(report, mapping)
        if args.output.exists() or args.output.is_symlink():
            raise FileExistsError("output already exists; choose a new path")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
        print(json.dumps({"status": "compiled", "output": str(args.output),
                          "keyframes": len(result["keyframes"]),
                          "mapped_events": result["metadata"]["mapped_events"]}, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        parser.exit(1, f"ERROR: {exc}\\n")


if __name__ == "__main__":
    raise SystemExit(main())
