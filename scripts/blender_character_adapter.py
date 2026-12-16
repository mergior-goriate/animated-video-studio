#!/usr/bin/env python3
"""Compile CAIE performance reports into Blender 4.2+ rig animation curves.

The compiler is pure Python. Blender is invoked only for --apply; the default
command validates mappings and prints a dry-run plan.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def _number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    return float(value)


def _target(spec: Any, label: str) -> dict:
    if not isinstance(spec, dict):
        raise ValueError(f"{label} must be an object")
    kind = spec.get("type")
    if kind == "bone":
        if not isinstance(spec.get("bone"), str) or not spec["bone"].strip():
            raise ValueError(f"{label}.bone is required")
        channel = spec.get("channel", "rotation_euler")
        if channel not in {"rotation_euler", "location", "scale"}:
            raise ValueError(f"{label}.channel is unsupported")
        index = spec.get("index", 2)
        if type(index) is not int or index not in range(3):
            raise ValueError(f"{label}.index must be 0, 1 or 2")
        return {"type": kind, "bone": spec["bone"], "channel": channel,
                "index": index, "rest": _number(spec.get("rest", 0), label+".rest"),
                "scale": _number(spec.get("scale", 1), label+".scale"),
                "unit": spec.get("unit", "degrees")}
    if kind == "shapekey":
        if not isinstance(spec.get("object"), str) or not spec["object"].strip():
            raise ValueError(f"{label}.object is required")
        if not isinstance(spec.get("key"), str) or not spec["key"].strip():
            raise ValueError(f"{label}.key is required")
        return {"type": kind, "object": spec["object"], "key": spec["key"],
                "rest": _number(spec.get("rest", 0), label+".rest"),
                "scale": _number(spec.get("scale", 1), label+".scale")}
    raise ValueError(f"{label}.type must be 'bone' or 'shapekey'")


def compile_blender_curves(report: dict, mapping: dict) -> dict:
    if not isinstance(report, dict) or report.get("engine") != "CAIE":
        raise ValueError("report must be a CAIE sidecar report")
    plan = report.get("motion_plan")
    if not isinstance(plan, dict):
        raise ValueError("report.motion_plan is required")
    duration = _number(plan.get("duration"), "duration")
    fps = plan.get("fps", 24)
    if not 0.1 <= duration <= 600 or type(fps) is not int or not 1 <= fps <= 120:
        raise ValueError("invalid duration or fps")
    if not isinstance(mapping, dict):
        raise ValueError("mapping must be an object")
    armature = mapping.get("armature")
    if not isinstance(armature, str) or not armature.strip():
        raise ValueError("mapping.armature must name the target Blender armature object")
    channels = mapping.get("channels", {})
    actions = mapping.get("actions", {})
    if not isinstance(channels, dict) or not isinstance(actions, dict):
        raise ValueError("channels and actions must be objects")

    curves: dict[tuple, dict[float, float]] = {}
    labels: dict[tuple, list[str]] = {}
    spans: dict[tuple, list[tuple[float, float, float]]] = {}

    def add(spec: dict, start: Any, end: Any, value: Any, label: str):
        a, b = _number(start, label+".start"), _number(end, label+".end")
        v = _number(value, label+".value")
        if not 0 <= a < b <= duration:
            raise ValueError(f"{label} interval must be within the performance duration")
        if spec["type"] == "bone":
            if spec["unit"] not in {"degrees", "radians"}:
                raise ValueError(f"{label}.unit must be degrees or radians")
            factor = math.pi / 180 if spec["unit"] == "degrees" else 1
            key = ("bone", spec["bone"], spec["channel"], spec["index"])
            v = spec["rest"] + v * spec["scale"] * factor
        else:
            if not 0 <= v <= 1:
                raise ValueError(f"{label} shapekey value must be between 0 and 1")
            key = ("shapekey", spec["object"], spec["key"])
            v = spec["rest"] + v * spec["scale"]
        curve = curves.setdefault(key, {})
        # Explicit neutral keyframes bracket each cue; overlapping controls are ambiguous.
        for previous_start, previous_end, _ in spans.setdefault(key, []):
            if max(a, previous_start) < min(b, previous_end) - 1e-9:
                raise ValueError(f"{label} overlaps another cue on target {key}")
        spans[key].append((a, b, spec["rest"]))
        curve[a] = v
        curve[b] = spec["rest"]
        labels.setdefault(key, []).append(label)

    events = report.get("rig_events", [])
    if not isinstance(events, list):
        raise ValueError("report.rig_events must be an array")
    for i, event in enumerate(events):
        if not isinstance(event, dict):
            raise ValueError(f"rig_events[{i}] must be an object")
        channel, value = event.get("channel"), event.get("value")
        channel_map = channels.get(channel, {})
        if channel == "gaze":
            if not isinstance(value, list) or len(value) != 2:
                raise ValueError("gaze value must be [x, y]")
            for axis, coordinate in zip(("x", "y"), value):
                spec = channel_map.get(axis)
                if spec is None:
                    continue
                x = _number(coordinate, "gaze."+axis)
                if not 0 <= x <= 1:
                    raise ValueError("gaze coordinates must be normalized from 0 to 1")
                minimum = _number(spec.get("min", -1), "gaze.min")
                maximum = _number(spec.get("max", 1), "gaze.max")
                target = _target(spec["target"], f"channels.gaze.{axis}.target")
                add(target, event.get("time"), event.get("end", duration),
                    minimum + x * (maximum-minimum), f"rig_events[{i}].gaze.{axis}")
            continue
        spec = channel_map.get(value) if isinstance(channel_map, dict) else None
        if spec is not None:
            parsed = _target(spec["target"], f"channels.{channel}.{value}.target")
            amount = _number(spec.get("value", 1), f"channels.{channel}.{value}.value")
            start = _number(event.get("time"), f"rig_events[{i}].time")
            end = event.get("end")
            if end is None:
                # A viseme remains active until the next event on that channel.
                later = [_number(other.get("time"), "next event time")
                         for other in events[i+1:]
                         if isinstance(other, dict) and other.get("channel") == channel]
                end = min(later) if later else min(duration, start + 0.12)
            add(parsed, start, end, amount, f"rig_events[{i}]")

    for i, clip in enumerate(plan.get("clips", [])):
        if not isinstance(clip, dict):
            raise ValueError(f"clips[{i}] must be an object")
        action = clip.get("action")
        spec = actions.get(action)
        if spec is None:
            continue
        parsed = _target(spec["target"], f"actions.{action}.target")
        start = _number(clip.get("start"), f"clips[{i}].start")
        end = start + _number(clip.get("duration"), f"clips[{i}].duration")
        intensity = _number(clip.get("intensity", 1), f"clips[{i}].intensity")
        if not 0 <= intensity <= 1:
            raise ValueError(f"clips[{i}].intensity must be between 0 and 1")
        add(parsed, start, end, _number(spec.get("value", 1), f"actions.{action}.value")*intensity,
            f"actions.{action}")

    compiled = []
    for key, values in sorted(curves.items()):
        # Hold the neutral pose until the frame preceding each cue.
        last_end = -1
        for start, end, rest in sorted(spans[key]):
            before = round(start * fps) - 1
            if before > last_end:
                values[before / fps] = rest
            last_end = round(end * fps)
        ordered = sorted(values.items())
        compiled.append({"target": list(key), "keyframes": [
            {"time": time, "frame": round(time*fps)+1, "value": value}
            for time, value in ordered], "sources": labels[key]})
    return {"engine": "CAIE", "target": "BLENDER_3D", "armature": armature,
            "fps": fps, "duration": duration, "curves": compiled,
            "metadata": {"mapped_curves": len(compiled),
                         "mapped_keyframes": sum(len(c["keyframes"]) for c in compiled),
                         "review_required": True, "source_scene_preserved": True}}


BLENDER_SCRIPT = r'''
import bpy, json, sys, math
argv = sys.argv[sys.argv.index("--") + 1:]
cfg = json.load(open(argv[0], encoding="utf-8"))
plan = cfg["plan"]
source, output = cfg["source"], cfg["output"]
bpy.ops.wm.open_mainfile(filepath=source)
arm = bpy.data.objects.get(plan["armature"])
if arm is None or arm.type != "ARMATURE":
    raise RuntimeError("Mapped armature object was not found or is not an ARMATURE")
fps = plan["fps"]
scene = bpy.context.scene
scene_fps = scene.render.fps / scene.render.fps_base
if abs(scene_fps-fps) > 1e-6:
    scene.render.fps = fps
    scene.render.fps_base = 1.0

owners = {}
for curve in plan["curves"]:
    target = curve["target"]
    if target[0] == "bone":
        _, bone_name, channel, index = target
        bone = arm.pose.bones.get(bone_name)
        if bone is None:
            raise RuntimeError("Missing pose bone: " + bone_name)
        owner = arm
        path = bone.path_from_id(channel)
        if channel == "rotation_euler":
            bone.rotation_mode = "XYZ"
    else:
        _, object_name, key_name = target
        obj = bpy.data.objects.get(object_name)
        if obj is None or obj.type != "MESH" or obj.data.shape_keys is None:
            raise RuntimeError("Missing mesh or shape-key datablock: " + object_name)
        key = obj.data.shape_keys.key_blocks.get(key_name)
        if key is None:
            raise RuntimeError("Missing shape key: " + object_name + "/" + key_name)
        owner = obj.data.shape_keys
        path = key.path_from_id("value")
        index = 0
    owners.setdefault(owner.as_pointer(), (owner, []))[1].append((path, index, curve))

for owner, entries in owners.values():
    anim = owner.animation_data_create()
    previous = anim.action
    if previous is not None:
        track = anim.nla_tracks.new()
        track.name = "AVS Preserved - " + previous.name
        strip = track.strips.new(previous.name, scene.frame_start, previous)
        strip.name = "Preserved original action"
        strip.blend_type = "REPLACE"
    action = bpy.data.actions.new("AVS CAIE Performance")
    if hasattr(action, "slots"):
        slot = action.slots.new(owner.id_type, owner.name)
        strip = action.layers.new("Performance").strips.new(type="KEYFRAME")
        channels = strip.channelbags.new(slot)
        anim.action = action
        anim.action_slot = slot
    else:
        anim.action = action
        channels = action
    for path, index, curve in entries:
        fc = channels.fcurves.new(data_path=path, index=index)
        for point in curve["keyframes"]:
            fc.keyframe_points.insert(
                point["frame"], point["value"], options={"FAST"})
        fc.update()
        for key in fc.keyframe_points:
            key.interpolation = "BEZIER"
            key.handle_left_type = "AUTO_CLAMPED"
            key.handle_right_type = "AUTO_CLAMPED"

scene.frame_end = max(scene.frame_end, round(plan["duration"]*fps)+1)
scene.frame_set(scene.frame_start)
scene["avs_caie_adapter"] = "1.0"
scene["avs_caie_review_required"] = True
bpy.ops.wm.save_as_mainfile(filepath=output)
print(json.dumps({"status":"applied","output":output,"curves":plan["metadata"]["mapped_curves"],
                  "source_preserved":True,"original_actions_preserved_in_nla":True}))
'''


def build_config(report: dict, mapping: dict, source: Path, output: Path) -> dict:
    plan = compile_blender_curves(report, mapping)
    source, output = source.expanduser().resolve(), output.expanduser().resolve()
    if source.suffix.lower() != ".blend" or not source.is_file():
        raise ValueError("source must be an existing .blend file")
    if output.suffix.lower() != ".blend" or source == output:
        raise ValueError("output must be a different .blend file")
    if output.exists() or output.is_symlink():
        raise FileExistsError("output already exists; choose a new path")
    return {"source": str(source), "output": str(output), "plan": plan}


def apply_blend(config: dict, blender: str | None = None) -> dict:
    executable = blender or shutil.which("blender")
    if not executable:
        raise RuntimeError("Blender is not installed or not available on PATH")
    output = Path(config["output"])
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="avs-caie-blender-") as tmp:
        cfg = Path(tmp) / "config.json"
        script = Path(tmp) / "apply.py"
        cfg.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        script.write_text(BLENDER_SCRIPT, encoding="utf-8")
        result = subprocess.run([executable, "-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "1",
                                 "--python", str(script), "--", str(cfg)],
                                capture_output=True, text=True, check=False)
        if result.returncode:
            raise RuntimeError("Blender application failed: " +
                               (result.stderr.strip()[-3000:] or result.stdout.strip()[-3000:]))
    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError("Blender did not produce a non-empty .blend output")
    return {"status": "applied", "output": str(output), "source_preserved": True}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--mapping", type=Path, required=True)
    parser.add_argument("--scene", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--blender")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        mapping = json.loads(args.mapping.read_text(encoding="utf-8"))
        config = build_config(report, mapping, args.scene, args.output)
        if not args.apply:
            print(json.dumps({"status": "dry_run", **config}, ensure_ascii=False, indent=2))
            return 0
        print(json.dumps(apply_blend(config, args.blender), ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
