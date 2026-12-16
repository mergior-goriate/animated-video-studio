#!/usr/bin/env python3
"""Deterministic 2D skeletal mesh deformation and two-bone inverse kinematics."""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path


def point(value):
    if (not isinstance(value, list) or len(value) != 2 or
            any(type(x) not in (int, float) or not math.isfinite(x) for x in value)):
        raise ValueError("Every point must contain two finite numbers.")
    return tuple(value)


def rotate(p, angle):
    x, y = p
    c, s = math.cos(angle), math.sin(angle)
    return (c*x - s*y, s*x + c*y)


def add(a, b):
    return (a[0]+b[0], a[1]+b[1])


def sub(a, b):
    return (a[0]-b[0], a[1]-b[1])


def solve_ik(root, target, length_a, length_b, bend=1):
    """Solve a planar two-link chain. Clamp unreachable targets to reach."""
    if min(length_a, length_b) <= 0 or bend not in (-1, 1):
        raise ValueError("Invalid IK chain lengths or bend.")
    dx, dy = sub(target, root)
    distance = math.hypot(dx, dy)
    cosine = max(-1., min(1., (distance**2-length_a**2-length_b**2)/(2*length_a*length_b)))
    elbow = bend * math.acos(cosine)
    shoulder = math.atan2(dy, dx) - math.atan2(length_b*math.sin(elbow),
                                               length_a+length_b*math.cos(elbow))
    return shoulder, elbow


def deform(spec, pose=None, ik=None):
    """Use parent-first rest bones, local rotation offsets and normalized skin weights."""
    if not isinstance(spec, dict):
        raise ValueError("Rig must be an object.")
    bones = spec.get("bones")
    vertices = spec.get("vertices")
    faces = spec.get("faces")
    if not isinstance(bones, list) or not 1 <= len(bones) <= 128:
        raise ValueError("Provide 1-128 parent-first bones.")
    if not isinstance(vertices, list) or not 3 <= len(vertices) <= 20000:
        raise ValueError("Provide 3-20000 mesh vertices.")
    if not isinstance(faces, list) or not 1 <= len(faces) <= 40000:
        raise ValueError("Provide 1-40000 mesh faces.")
    pose = {} if pose is None else dict(pose)
    rest = {}
    for bone in bones:
        name, parent = bone["id"], bone.get("parent")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name) or name in rest:
            raise ValueError("Invalid or duplicate bone ID.")
        if parent is not None and parent not in rest:
            raise ValueError("Parent must precede child.")
        head, tail = point(bone["head"]), point(bone["tail"])
        direction = sub(tail, head)
        length = math.hypot(*direction)
        if length <= 1e-6:
            raise ValueError("Bone must have positive length.")
        rest[name] = (head, math.atan2(direction[1], direction[0]), length, parent, tail)
    if set(pose) - set(rest):
        raise ValueError("Unknown pose bone.")
    for angle in pose.values():
        if type(angle) not in (int, float) or not math.isfinite(angle):
            raise ValueError("Pose angles must be finite degrees.")
    if ik is not None:
        upper, lower = ik["upper"], ik["lower"]
        if upper not in rest or lower not in rest:
            raise ValueError("Unknown IK bones.")
        a, b = rest[upper], rest[lower]
        if a[3] is not None or b[3] != upper or math.dist(a[4], b[0]) > 1e-6:
            raise ValueError("IK requires a root bone and directly connected child.")
        shoulder, elbow = solve_ik(a[0], point(ik["target"]), a[2], b[2], ik.get("bend", 1))
        pose[upper] = math.degrees(shoulder-a[1])
        pose[lower] = math.degrees(elbow-(b[1]-a[1]))
    transforms = {}
    for name, (head, angle, length, parent, tail) in rest.items():
        rotation = math.radians(pose.get(name, 0))
        if parent is not None:
            parent_head, parent_delta = transforms[parent]
            head = add(parent_head, rotate(sub(head, rest[parent][0]), parent_delta))
            rotation += parent_delta
        transforms[name] = (head, rotation)
    deformed = []
    for vertex in vertices:
        p = point(vertex["point"])
        weights = vertex["weights"]
        if not isinstance(weights, dict) or not weights or set(weights)-set(rest):
            raise ValueError("Vertex refers to missing skin weights or bones.")
        if any(type(w) not in (int, float) or not math.isfinite(w) or w < 0 for w in weights.values()):
            raise ValueError("Skin weights must be finite non-negative numbers.")
        if not math.isclose(sum(weights.values()), 1., abs_tol=1e-6):
            raise ValueError("Skin weights must sum to one.")
        x = y = 0.
        for bone, weight in weights.items():
            head, delta = transforms[bone]
            transformed = add(head, rotate(sub(p, rest[bone][0]), delta))
            x += weight*transformed[0]
            y += weight*transformed[1]
        deformed.append((x, y))
    for face in faces:
        if (not isinstance(face, list) or len(face) != 3 or len(set(face)) != 3
                or any(type(i) is not int or not 0 <= i < len(vertices) for i in face)):
            raise ValueError("Faces must be triangles with valid distinct indices.")
    return deformed


def svg_frame(spec, pose=None, ik=None):
    points = deform(spec, pose, ik)
    width, height = spec.get("size", [800, 600])
    if any(type(n) is not int or not 1 <= n <= 4096 for n in (width, height)):
        raise ValueError("Invalid canvas size.")
    color = spec.get("color", "#365A85")
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("Use a hex RGB color.")
    polygons = []
    for face in spec["faces"]:
        coords = " ".join(f"{points[i][0]:.4f},{points[i][1]:.4f}" for i in face)
        polygons.append(f'<polygon points="{coords}" fill="{color}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">' + "".join(polygons) + "</svg>\n")


def render_frames(spec, motion, output: Path):
    """Render a bounded keyframe sequence, interpolating rotation and IK targets."""
    import cairosvg
    if output.exists() or output.is_symlink():
        raise FileExistsError("Output directory already exists.")
    fps = motion["fps"]
    keyframes = motion["keyframes"]
    if type(fps) is not int or not 1 <= fps <= 60 or not isinstance(keyframes, list) or not 2 <= len(keyframes) <= 120:
        raise ValueError("Provide valid fps and 2-120 keyframes.")
    times = [k["time"] for k in keyframes]
    if (any(type(t) not in (int, float) or not math.isfinite(t) for t in times)
            or times[0] != 0 or any(b<=a for a,b in zip(times,times[1:]))
            or math.floor(times[-1]*fps)+1 > 600):
        raise ValueError("Keyframes must start at 0, increase, and produce at most 600 frames.")
    for k in keyframes:
        svg_frame(spec, k.get("pose"), k.get("ik"))
    # IK target interpolation requires the same chain and bend throughout.
    iks = [k.get("ik") for k in keyframes]
    if any(iks):
        if not all(iks) or len({(k["upper"],k["lower"],k.get("bend",1)) for k in iks}) != 1:
            raise ValueError("All keyframes must use the same IK chain and bend.")
    output.mkdir()
    index = 0
    for frame in range(math.floor(times[-1]*fps)+1):
        time = frame/fps
        while index+1 < len(times)-1 and time > times[index+1]:
            index += 1
        a,b = keyframes[index:index+2]
        t = (time-times[index])/(times[index+1]-times[index])
        pa,pb = a.get("pose",{}), b.get("pose",{})
        pose = {k: (1-t)*pa.get(k,0)+t*pb.get(k,0) for k in pa.keys()|pb.keys()}
        ik = None
        if a.get("ik"):
            ik = dict(a["ik"])
            ik["target"] = [(1-t)*x+t*y for x,y in zip(a["ik"]["target"],b["ik"]["target"])]
        data = cairosvg.svg2png(bytestring=svg_frame(spec, pose, ik).encode())
        with (output / f"{frame+1:06d}.png").open("xb") as stream:
            stream.write(data)
    (output/"frames.json").write_text(json.dumps({"fps":fps,"frame_count":frame+1,
                                                "review_status":"pending"}), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rig",type=Path)
    parser.add_argument("motion",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args = parser.parse_args()
    try:
        render_frames(json.loads(args.rig.read_text(encoding="utf-8")),
                      json.loads(args.motion.read_text(encoding="utf-8")), args.output)
        return 0
    except (ValueError, TypeError, KeyError, OSError, ImportError) as exc:
        parser.exit(2,f"Error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
