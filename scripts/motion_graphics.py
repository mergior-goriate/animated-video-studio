#!/usr/bin/env python3
"""Render editable, transparent motion-graphics overlays from declarative JSON.

Requires Pillow and FFmpeg only when encoding a MOV. No network calls or media
providers are used. Coordinates are normalized to the output canvas.
"""
from __future__ import annotations
import argparse
import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError as exc:  # pragma: no cover - exercised by CLI environments
    raise SystemExit("Pillow is required: python -m pip install Pillow") from exc

EASINGS = {"linear", "ease_in", "ease_out", "ease_in_out"}
KINDS = {"title", "lower_third", "callout", "bar", "circle", "counter", "line"}
MAX_ELEMENTS = 100
MAX_DURATION = 120


def _num(value: Any, name: str, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"{name} must be a finite number between {low} and {high}")
    return float(value)


def validate(spec: dict[str, Any]) -> tuple[int, int, int, float, list[dict[str, Any]]]:
    if not isinstance(spec, dict):
        raise ValueError("root must be a JSON object")
    canvas = spec.get("canvas", {})
    if not isinstance(canvas, dict):
        raise ValueError("canvas must be an object")
    width = int(_num(canvas.get("width", 1920), "canvas.width", 64, 4096))
    height = int(_num(canvas.get("height", 1080), "canvas.height", 64, 4096))
    fps = int(_num(canvas.get("fps", 30), "canvas.fps", 1, 60))
    duration = _num(spec.get("duration_seconds", 5), "duration_seconds", .1, MAX_DURATION)
    elements = spec.get("elements")
    if not isinstance(elements, list) or not 1 <= len(elements) <= MAX_ELEMENTS:
        raise ValueError(f"elements must contain 1 to {MAX_ELEMENTS} entries")
    clean = []
    for i, item in enumerate(elements):
        if not isinstance(item, dict) or item.get("type") not in KINDS:
            raise ValueError(f"elements[{i}].type must be one of {sorted(KINDS)}")
        e = dict(item)
        e["id"] = str(e.get("id", f"element-{i+1}"))
        e["start"] = _num(e.get("start", 0), f"{e['id']}.start", 0, duration)
        e["end"] = _num(e.get("end", duration), f"{e['id']}.end", e["start"] + .001, duration)
        e["x"] = _num(e.get("x", .5), f"{e['id']}.x", 0, 1)
        e["y"] = _num(e.get("y", .5), f"{e['id']}.y", 0, 1)
        e["scale"] = _num(e.get("scale", 1), f"{e['id']}.scale", .05, 4)
        e["easing"] = e.get("easing", "ease_out")
        if e["easing"] not in EASINGS:
            raise ValueError(f"{e['id']}.easing is unsupported")
        e["text"] = str(e.get("text", ""))
        e["color"] = str(e.get("color", "#FFFFFF"))
        e["accent"] = str(e.get("accent", "#38BDF8"))
        e["font_size"] = int(_num(e.get("font_size", 64), f"{e['id']}.font_size", 8, 300))
        e["value"] = _num(e.get("value", 100), f"{e['id']}.value", -1e9, 1e9)
        e["max_value"] = _num(e.get("max_value", max(1, e["value"])), f"{e['id']}.max_value", .000001, 1e9)
        clean.append(e)
    return width, height, fps, duration, clean


def _ease(t: float, name: str) -> float:
    t = max(0.0, min(1.0, t))
    if name == "ease_in": return t * t
    if name == "ease_out": return 1 - (1 - t) ** 3
    if name == "ease_in_out": return 3*t*t - 2*t*t*t
    return t


def _font(size: int, custom: str | None = None):
    candidates = [custom, "DejaVuSans-Bold.ttf", "Arial.ttf"]
    for candidate in candidates:
        if candidate:
            try: return ImageFont.truetype(candidate, size=size)
            except OSError: pass
    return ImageFont.load_default()


def render_frames(spec: dict[str, Any], output_dir: Path) -> dict[str, Any]:
    width, height, fps, duration, elements = validate(spec)
    output_dir.mkdir(parents=True, exist_ok=True)
    total = math.ceil(duration * fps)
    for frame_no in range(total):
        t = frame_no / fps
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        for e in elements:
            if not e["start"] <= t <= e["end"]:
                continue
            progress = _ease((t - e["start"]) / (e["end"] - e["start"]), e["easing"])
            x, y = int(e["x"] * width), int(e["y"] * height)
            opacity = int(255 * min(1, progress * 5 + .001) * min(1, (1-progress)*5 + .001))
            color = e["color"]
            accent = e["accent"]
            draw = ImageDraw.Draw(canvas, "RGBA")
            kind = e["type"]
            if kind in {"title", "lower_third", "callout", "counter"}:
                text = e["text"]
                if kind == "counter":
                    value = e["value"] * progress
                    text = f"{int(value):,}" + (e.get("suffix", ""))
                font = _font(max(8, int(e["font_size"] * e["scale"])), e.get("font"))
                bbox = draw.textbbox((0, 0), text, font=font, stroke_width=0)
                tw, th = bbox[2]-bbox[0], bbox[3]-bbox[1]
                slide = int((1-progress) * min(width*.12, 180))
                tx = x - tw//2 + slide
                ty = y - th//2
                if kind == "lower_third":
                    pad = 24
                    draw.rounded_rectangle((tx-pad, ty-pad, tx+tw+pad, ty+th+pad), radius=16,
                        fill=(*ImageColor(color), int(opacity*.88)))
                    draw.rectangle((tx-pad, ty-pad, tx-pad+8, ty+th+pad), fill=(*ImageColor(accent), opacity))
                elif kind == "callout":
                    draw.ellipse((tx-18, ty+th//2-8, tx-2, ty+th//2+8), fill=(*ImageColor(accent), opacity))
                draw.text((tx, ty), text, font=font, fill=(*ImageColor(color), opacity))
            elif kind == "bar":
                bw = int(e.get("bar_width", .35) * width)
                bh = int(e.get("bar_height",  .025) * height)
                left = x - bw//2
                draw.rounded_rectangle((left, y-bh//2, left+bw, y+bh//2), radius=bh//2, fill=(*ImageColor(color), 70))
                draw.rounded_rectangle((left, y-bh//2, left+int(bw*progress), y+bh//2), radius=bh//2, fill=(*ImageColor(accent), opacity))
            elif kind == "circle":
                radius = int(e.get("radius", .08) * min(width, height) * progress)
                draw.ellipse((x-radius, y-radius, x+radius, y+radius), outline=(*ImageColor(accent), opacity), width=max(2, int(e.get("stroke", 5))))
            elif kind == "line":
                length = int(e.get("length", .25) * width * progress)
                draw.line((x-length//2, y, x+length//2, y), fill=(*ImageColor(accent), opacity), width=max(2, int(e.get("stroke", 5))))
        canvas.save(output_dir / f"frame-{frame_no:06d}.png")
    manifest = {"schema_version":"1.0", "width":width, "height":height, "fps":fps,
                "duration_seconds":duration, "frame_count":total, "format":"rgba-png-sequence",
                "approval":"pending_review", "frames":[f"frame-{i:06d}.png" for i in range(total)]}
    (output_dir / "motion-graphics-manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def ImageColor(value: str) -> tuple[int, int, int]:
    from PIL import ImageColor as _ImageColor
    try: return _ImageColor.getrgb(value)
    except ValueError as exc: raise ValueError(f"invalid colour: {value}") from exc


def encode_mov(frames_dir: Path, output: Path, fps: int, ffmpeg: str = "ffmpeg", overwrite: bool = False) -> None:
    binary = shutil.which(ffmpeg)
    if not binary: raise RuntimeError("FFmpeg was not found")
    if output.exists() and not overwrite: raise FileExistsError(f"refusing to overwrite {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [binary, "-hide_banner", "-loglevel", "error", "-y" if overwrite else "-n",
               "-framerate", str(fps), "-i", str(frames_dir / "frame-%06d.png"),
               "-c:v", "qtrle", "-pix_fmt", "argb", str(output)]
    subprocess.run(command, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--mov", type=Path, help="optional transparent QuickTime Animation MOV (qtrle)")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    manifest = render_frames(spec, args.output_dir)
    if args.mov: encode_mov(args.output_dir, args.mov, manifest["fps"], args.ffmpeg, args.overwrite)
    print(json.dumps({**manifest, "output_dir":str(args.output_dir), "mov":str(args.mov) if args.mov else None}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
