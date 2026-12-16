#!/usr/bin/env python3
"""Validate a declarative scene graph and compile it to the existing AVS render timeline."""
from __future__ import annotations
import argparse, json, math, sys
from pathlib import Path
from typing import Any

from asset_manager import validate_asset_record
from style_engineering import apply_style_to_scene_graph, load_profile

VISUAL_TYPES = {"image", "video", "svg"}
NODE_TYPES = VISUAL_TYPES | {"audio", "text", "group", "camera"}
AUDIO_ROLES = {"narration", "music", "sound_effect", "ambience"}
EASINGS = {"linear", "ease_in", "ease_out", "ease_in_out"}
RIGHTS_ALLOWED = {"verified", "public_domain", "user_owned"}
ASSET_KIND = {"image": "image", "video": "video", "svg": "vector", "audio": "audio"}

def _number(value: Any, label: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a number.")
    if not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{label} must be finite and between {low} and {high}.")
    return float(value)

def _text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string.")
    return value.strip()

def _transform(node: dict[str, Any], label: str) -> dict[str, float]:
    raw = node.get("transform", {})
    if not isinstance(raw, dict):
        raise ValueError(f"{label}.transform must be an object.")
    return {
        "x": _number(raw.get("x", 0.5), f"{label}.transform.x", 0, 1),
        "y": _number(raw.get("y", 0.5), f"{label}.transform.y", 0, 1),
        "scale": _number(raw.get("scale", 1), f"{label}.transform.scale", 0.05, 4),
        "opacity": _number(raw.get("opacity", 1), f"{label}.transform.opacity", 0, 1),
        "rotation": _number(raw.get("rotation", 0), f"{label}.transform.rotation", -360, 360),
    }

def _safe_media(root: Path, relative: Any, label: str) -> Path:
    if not isinstance(relative, str) or not relative.strip() or Path(relative).is_absolute():
        raise ValueError(f"{label}.file must be a project-relative path.")
    path = (root / relative).resolve()
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"{label}.file escapes the project root.") from exc
    if not path.is_file():
        raise ValueError(f"{label}.file does not exist: {relative}")
    return path

def _validate_keyframes(node: dict[str, Any], duration: float, label: str) -> list[dict[str, Any]]:
    frames = node.get("keyframes", [])
    if not isinstance(frames, list):
        raise ValueError(f"{label}.keyframes must be an array.")
    if not frames:
        return []
    if not 2 <= len(frames) <= 20:
        raise ValueError(f"{label}.keyframes must contain 2 to 20 entries.")
    result, previous = [], -1.0
    for index, frame in enumerate(frames):
        if not isinstance(frame, dict):
            raise ValueError(f"{label}.keyframes[{index}] must be an object.")
        time = _number(frame.get("time"), f"{label}.keyframes[{index}].time", 0, duration)
        if time <= previous:
            raise ValueError(f"{label}.keyframes must be strictly time-ordered.")
        previous = time
        easing = frame.get("easing", "linear")
        if easing not in EASINGS:
            raise ValueError(f"{label}.keyframes[{index}].easing must be one of {sorted(EASINGS)}.")
        result.append({
            "time": time,
            "x": _number(frame.get("x", 0.5), f"{label}.keyframes[{index}].x", 0, 1),
            "y": _number(frame.get("y", 0.5), f"{label}.keyframes[{index}].y", 0, 1),
            "rotation": _number(frame.get("rotation", 0), f"{label}.keyframes[{index}].rotation", -360, 360),
            "easing": easing,
        })
    return result

def _ease(value: float, kind: str) -> float:
    if kind == "ease_in": return value * value
    if kind == "ease_out": return 1 - (1 - value) ** 2
    if kind == "ease_in_out":
        return 2 * value * value if value < 0.5 else 1 - ((-2 * value + 2) ** 2) / 2
    return value

def _sample_keyframes(frames: list[dict[str, Any]]) -> list[dict[str, float]]:
    """Bake eased keyframes into <=100 linear samples for the existing FFmpeg renderer."""
    if not frames: return []
    samples = []
    for index, left in enumerate(frames[:-1]):
        right = frames[index + 1]
        for step in range(8):
            fraction = step / 8
            eased = _ease(fraction, str(left["easing"]))
            sample = {"time": float(left["time"] + (right["time"] - left["time"]) * fraction)}
            for key in ("x", "y", "rotation"):
                sample[key] = float(left[key] + (right[key] - left[key]) * eased)
            samples.append(sample)
    last = frames[-1]
    samples.append({"time": float(last["time"]), "x": float(last["x"]),
                    "y": float(last["y"]), "rotation": float(last["rotation"])})
    if len(samples) > 100:
        raise ValueError("baked animation exceeds the renderer limit of 100 keyframes.")
    return samples

def _world_transform(node_id: str, nodes: dict[str, dict[str, Any]],
                     cache: dict[str, dict[str, float]]) -> dict[str, float]:
    if node_id in cache: return cache[node_id]
    node = nodes[node_id]
    local = _transform(node, f"node {node_id}")
    parent_id = node.get("parent")
    if parent_id:
        parent = _world_transform(parent_id, nodes, cache)
        dx = (local["x"] - 0.5) * parent["scale"]
        dy = (local["y"] - 0.5) * parent["scale"]
        angle = math.radians(parent["rotation"])
        world = {
            "x": parent["x"] + dx * math.cos(angle) - dy * math.sin(angle),
            "y": parent["y"] + dx * math.sin(angle) + dy * math.cos(angle),
            "scale": local["scale"] * parent["scale"],
            "opacity": local["opacity"] * parent["opacity"],
            "rotation": local["rotation"] + parent["rotation"],
        }
    else: world = local
    if not 0 <= world["x"] <= 1 or not 0 <= world["y"] <= 1:
        raise ValueError(f"node {node_id} resolves outside the normalized scene canvas.")
    if not 0.05 <= world["scale"] <= 4 or not 0 <= world["opacity"] <= 1:
        raise ValueError(f"node {node_id} resolves to an unsupported scale or opacity.")
    cache[node_id] = world
    return world

def validate_scene_graph(graph: dict[str, Any], project_root: Path, asset_manifest: dict[str, Any]) -> list[str]:
    if not isinstance(graph, dict): raise ValueError("scene graph root must be an object.")
    if graph.get("schema_version") != "1.0": raise ValueError("scene graph schema_version must be '1.0'.")
    project, scenes = graph.get("project"), graph.get("scenes")
    if not isinstance(project, dict) or not isinstance(scenes, list) or not scenes:
        raise ValueError("scene graph requires project and a non-empty scenes array.")
    _text(project.get("title"), "project.title")
    _number(project.get("fps", 30), "project.fps", 1, 120)
    root = project_root.resolve()
    if not isinstance(asset_manifest, dict) or asset_manifest.get("schema_version") != "1.0" or not isinstance(asset_manifest.get("assets"), list):
        raise ValueError("asset manifest must have schema_version '1.0' and an assets array.")
    assets = {}
    for index, record in enumerate(asset_manifest["assets"]):
        if not isinstance(record, dict) or not isinstance(record.get("asset_id"), str):
            raise ValueError(f"asset manifest entry {index} is missing asset_id.")
        asset_id = record["asset_id"]
        if asset_id in assets:
            raise ValueError(f"duplicate asset_id in manifest: {asset_id}")
        assets[asset_id] = record
    seen_scenes = set()
    for scene_index, scene in enumerate(scenes):
        if not isinstance(scene, dict): raise ValueError(f"scenes[{scene_index}] must be an object.")
        scene_id = _text(scene.get("scene_id"), f"scenes[{scene_index}].scene_id")
        if scene_id in seen_scenes: raise ValueError(f"duplicate scene_id: {scene_id}")
        seen_scenes.add(scene_id)
        if scene.get("approval") != "approved":
            raise ValueError(f"scene {scene_id} is not approved for compilation.")
        duration = _number(scene.get("duration_seconds"), f"scene {scene_id}.duration_seconds", 0.001, 86400)
        animation = scene.get("animation", {})
        if not isinstance(animation, dict):
            raise ValueError(f"scene {scene_id}.animation must be an object.")
        if animation.get("mode", "pan_zoom") not in {
            "pan_zoom", "zoom_in", "zoom_out", "pan_left", "pan_right", "pan_up",
            "pan_down", "static", "whiteboard_reveal", "whiteboard_draw"
        }:
            raise ValueError(f"scene {scene_id} has an unsupported animation mode.")
        if scene.get("transition_out", "cut") not in {"cut", "fade"}:
            raise ValueError(f"scene {scene_id} transition_out must be cut or fade.")
        if not isinstance(scene.get("on_screen_text", ""), str):
            raise ValueError(f"scene {scene_id}.on_screen_text must be a string.")
        nodes_raw = scene.get("nodes")
        if not isinstance(nodes_raw, list) or not nodes_raw:
            raise ValueError(f"scene {scene_id} must contain a non-empty nodes array.")
        nodes = {}
        for index, node in enumerate(nodes_raw):
            if not isinstance(node, dict): raise ValueError(f"scene {scene_id}.nodes[{index}] must be an object.")
            node_id = _text(node.get("id"), f"scene {scene_id} node id")
            if node_id in nodes: raise ValueError(f"duplicate node id in scene {scene_id}: {node_id}")
            kind = node.get("type")
            if kind not in NODE_TYPES: raise ValueError(f"node {node_id} has unsupported type {kind!r}.")
            nodes[node_id] = node
            _transform(node, f"node {node_id}")
            if kind in VISUAL_TYPES | {"audio"}:
                asset_id = _text(node.get("asset_id"), f"node {node_id}.asset_id")
                record = assets.get(asset_id)
                if record is None:
                    raise ValueError(f"node {node_id} references unknown asset_id {asset_id!r}.")
                if record.get("kind") != ASSET_KIND[kind]:
                    raise ValueError(f"node {node_id} asset kind does not match node type {kind!r}.")
                if record.get("review_status") != "approved":
                    raise ValueError(f"asset {asset_id} is not approved.")
                if record.get("licence_status") not in RIGHTS_ALLOWED:
                    raise ValueError(f"asset {asset_id} has no cleared usage-rights status.")
                errors = validate_asset_record(root, record)
                if errors:
                    raise ValueError(f"asset {asset_id} failed integrity/provenance validation: {' '.join(errors)}.")
            if kind == "audio":
                role = node.get("audio_role", assets[node["asset_id"]].get("audio_role"))
                if role not in AUDIO_ROLES or role != assets[node["asset_id"]].get("audio_role"):
                    raise ValueError(f"audio node {node_id} audio_role must match its approved asset record.")
            if kind == "text": _text(node.get("text"), f"node {node_id}.text")
            if kind == "camera" and node.get("movement", "static") not in {
                "static", "pan_left", "pan_right", "pan_up", "pan_down", "zoom_in", "zoom_out", "pan_zoom"
            }: raise ValueError(f"camera node {node_id} has an unsupported movement.")
            if kind in VISUAL_TYPES:
                z_index = node.get("z_index", 0)
                if isinstance(z_index, bool) or not isinstance(z_index, int):
                    raise ValueError(f"visual node {node_id}.z_index must be an integer.")
            if kind == "audio":
                start = _number(node.get("start_seconds", 0), f"node {node_id}.start_seconds", 0, duration)
                audio_duration = _number(node.get("duration_seconds", duration), f"node {node_id}.duration_seconds", 0.001, 86400)
                if start + audio_duration > duration + 0.001:
                    raise ValueError(f"audio node {node_id} extends beyond its scene duration.")
            if kind == "group" and node.get("keyframes"):
                raise ValueError(f"group node {node_id} cannot contain keyframes; animate its children.")
            _validate_keyframes(node, duration, f"node {node_id}")
        for node_id, node in nodes.items():
            parent = node.get("parent")
            if parent is not None and (parent not in nodes or nodes[parent].get("type") != "group"):
                raise ValueError(f"node {node_id} parent must reference a group in the same scene.")
        visiting, visited = set(), set()
        def visit(node_id):
            if node_id in visiting: raise ValueError(f"scene {scene_id} contains a parent cycle at node {node_id}.")
            if node_id in visited: return
            visiting.add(node_id)
            parent = nodes[node_id].get("parent")
            if parent: visit(parent)
            visiting.remove(node_id); visited.add(node_id)
        for node_id in nodes: visit(node_id)
        if sum(1 for n in nodes.values() if n["type"] == "camera") > 1:
            raise ValueError(f"scene {scene_id} may contain only one camera node.")
    return []

def compile_scene_graph(graph: dict[str, Any], project_root: Path, asset_manifest: dict[str, Any], style_profile: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compile scene graph nodes to the renderer's established timeline contract."""
    if style_profile is not None:
        graph = apply_style_to_scene_graph(graph, style_profile)
    validate_scene_graph(graph, project_root, asset_manifest)
    assets = {item["asset_id"]: item for item in asset_manifest["assets"]}
    project, cursor, shots = graph["project"], 0.0, []
    for scene in graph["scenes"]:
        duration = float(scene["duration_seconds"])
        nodes = {node["id"]: node for node in scene["nodes"]}
        cache, visual_layers, audio_layers, texts = {}, [], [], []
        camera = "static"
        for node in scene["nodes"]:
            kind = node["type"]
            if kind == "group": continue
            if kind == "camera": camera = node.get("movement", "static"); continue
            if kind == "text": texts.append(node["text"]); continue
            transform = _world_transform(node["id"], nodes, cache)
            if kind in VISUAL_TYPES:
                asset = assets[node["asset_id"]]
                layer = {
                    "kind": kind, "file": asset["file"], "z_index": int(node.get("z_index", asset.get("z_index") or 0)),
                    "depth": _number(node.get("depth", asset.get("depth") or 0), f"node {node['id']}.depth", 0, 1),
                    "position": {"x": transform["x"], "y": transform["y"]},
                    "scale": transform["scale"], "opacity": transform["opacity"],
                }
                if node.get("style"):
                    layer["style"] = node["style"]
                frames = _sample_keyframes(_validate_keyframes(node, duration, f"node {node['id']}"))
                parent_id = node.get("parent")
                if frames and parent_id:
                    parent_transform = _world_transform(parent_id, nodes, cache)
                    for frame in frames:
                        dx = (frame["x"] - 0.5) * parent_transform["scale"]
                        dy = (frame["y"] - 0.5) * parent_transform["scale"]
                        angle = math.radians(parent_transform["rotation"])
                        frame["x"] = parent_transform["x"] + dx * math.cos(angle) - dy * math.sin(angle)
                        frame["y"] = parent_transform["y"] + dx * math.sin(angle) + dy * math.cos(angle)
                        frame["rotation"] += parent_transform["rotation"]
                        if not 0 <= frame["x"] <= 1 or not 0 <= frame["y"] <= 1:
                            raise ValueError(f"animated node {node['id']} resolves outside the normalized scene canvas.")
                if frames: layer["keyframes"] = frames
                visual_layers.append(layer)
            elif kind == "audio":
                asset = assets[node["asset_id"]]
                role = asset["audio_role"]
                audio_layers.append({
                    "kind": "audio", "file": asset["file"], "audio_role": role,
                    "start_seconds": round(cursor + float(node.get("start_seconds", 0)), 3),
                    "duration_seconds": _number(node.get("duration_seconds", duration),
                                                  f"node {node['id']}.duration_seconds", 0.001, 86400),
                    "volume_db": _number(node.get("volume_db", {
                        "narration": 0, "music": -18, "sound_effect": -6, "ambience": -20
                    }[role]), f"node {node['id']}.volume_db", -96, 24),
                })
        if not visual_layers: raise ValueError(f"scene {scene['scene_id']} has no image, video or SVG visual layer.")
        visual_layers.sort(key=lambda item: item["z_index"])
        animation = scene.get("animation", {})
        if not isinstance(animation, dict): raise ValueError(f"scene {scene['scene_id']}.animation must be an object.")
        mode = "whiteboard_draw" if any(layer["kind"] == "svg" for layer in visual_layers) else animation.get("mode", camera)
        shots.append({
            "shot_id": scene["scene_id"], "scene_id": scene["scene_id"],
            "title": scene.get("title", scene["scene_id"]),
            "start_seconds": round(cursor, 3), "duration_seconds": round(duration, 3),
            "end_seconds": round(cursor + duration, 3), "visual_layers": visual_layers,
            "audio_layers": audio_layers,
            "camera": {"movement": camera, "framing": scene.get("framing", "to_be_decided")},
            "animation": {**animation, "mode": mode},
            "on_screen_text": "\n".join(texts) if texts else scene.get("on_screen_text", ""),
            "narration": scene.get("narration", ""),
            "transition_out": scene.get("transition_out", "cut"),
        })
        cursor += duration
    return {
        "schema_version": "1.0",
        "project": {"title": project["title"], "language": project.get("language", "pt"),
                    "fps": float(project.get("fps", 30)),
                    **({"visual_style": project["visual_style"]} if "visual_style" in project else {})},
        **({"style_engineering": graph["style_engineering"]} if "style_engineering" in graph else {}),
        "timeline": {"status": "approved_edit_timeline", "source": "scene_graph",
                     "shots": shots, "total_duration_seconds": round(cursor, 3)},
        "render_readiness": {"compiled": True, "ready_for_render": True, "rendered": False,
                             "provider_calls": False, "network_calls": False, "publication": False},
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene_graph", type=Path)
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--assets", type=Path, required=True, help="Approved asset manifest JSON.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--style-profile", help="Optional Style Engineering profile ID or JSON path.")
    args = parser.parse_args()
    try:
        graph = json.loads(args.scene_graph.read_text(encoding="utf-8"))
        manifest = json.loads(args.assets.read_text(encoding="utf-8"))
        style_profile = load_profile(args.style_profile) if args.style_profile else None
        result = compile_scene_graph(graph, args.project_root, manifest, style_profile)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        if args.output.exists(): raise FileExistsError(f"output already exists: {args.output}")
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Compiled {len(result['timeline']['shots'])} scenes to {args.output}")
        return 0
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr); return 1

if __name__ == "__main__": raise SystemExit(main())
