#!/usr/bin/env python3
"""Inspect a rendered video with FFprobe and extract beginning/middle/end review frames."""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def inspect_video(video: Path, output_dir: Path, expected_width: int | None = None,
                  expected_height: int | None = None, expected_fps: float | None = None,
                  require_audio: bool = False) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    ffmpeg = shutil.which("ffmpeg")
    errors: list[str] = []
    warnings: list[str] = []
    if not ffprobe or not ffmpeg:
        raise RuntimeError("FFmpeg and FFprobe must both be available on PATH.")
    video = video.resolve()
    if not video.is_file() or video.stat().st_size == 0:
        raise ValueError("rendered video is missing or empty.")
    probe = subprocess.run(
        [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)],
        capture_output=True, text=True, check=False, timeout=30,
    )
    if probe.returncode != 0:
        raise RuntimeError("FFprobe failed: " + probe.stderr.strip()[-2000:])
    data = json.loads(probe.stdout)
    streams = data.get("streams", [])
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    if not video_streams:
        errors.append("No video stream found.")
        stream = {}
    else:
        stream = video_streams[0]
    duration = float(data.get("format", {}).get("duration", 0) or 0)
    if not math.isfinite(duration) or duration <= 0:
        errors.append("Video duration is missing or invalid.")
    width, height = stream.get("width"), stream.get("height")
    if expected_width and width != expected_width:
        errors.append(f"Expected width {expected_width}, got {width}.")
    if expected_height and height != expected_height:
        errors.append(f"Expected height {expected_height}, got {height}.")
    if stream.get("codec_name") != "h264":
        warnings.append(f"Expected H.264 video for the default YouTube profile; got {stream.get('codec_name')}.")
    if stream.get("pix_fmt") != "yuv420p":
        warnings.append(f"Expected yuv420p pixel format; got {stream.get('pix_fmt')}.")
    rate = stream.get("avg_frame_rate", "0/1")
    try:
        numerator, denominator = rate.split("/", 1)
        fps = float(numerator) / float(denominator)
    except (ValueError, ZeroDivisionError):
        fps = 0.0
    if expected_fps and not math.isclose(fps, expected_fps, rel_tol=0.01, abs_tol=0.1):
        errors.append(f"Expected frame rate {expected_fps}, got {fps:.3f}.")
    if require_audio and not audio_streams:
        errors.append("Audio was required but no audio stream was found.")
    if audio_streams and audio_streams[0].get("codec_name") != "aac":
        warnings.append(f"Expected AAC audio; got {audio_streams[0].get('codec_name')}.")
    output_dir.mkdir(parents=True, exist_ok=True)
    sample_times = sorted(set([0.0, max(0.0, duration / 2), max(0.0, duration - max(0.25, 1.1/fps if fps else 0.25))]))
    samples = []
    for index, timestamp in enumerate(sample_times):
        frame = output_dir / f"review-frame-{index + 1}.jpg"
        result = subprocess.run(
            [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
             "-ss", f"{timestamp:.3f}", "-i", str(video), "-frames:v", "1", str(frame)],
            capture_output=True, text=True, check=False, timeout=30,
        )
        if result.returncode != 0 or not frame.is_file() or frame.stat().st_size == 0:
            errors.append(f"Could not extract review frame at {timestamp:.2f}s.")
        else:
            samples.append({"time_seconds": round(timestamp, 3), "file": str(frame)})
    status = "failed" if errors else ("needs_human_review" if warnings else "technical_checks_passed")
    return {
        "status": status,
        "duration_seconds": round(duration, 3),
        "video": {"path": str(video), "width": width, "height": height,
                  "fps": round(fps, 3), "codec": stream.get("codec_name"),
                  "pixel_format": stream.get("pix_fmt"), "audio_streams": len(audio_streams)},
        "errors": errors, "warnings": warnings, "review_frames": samples,
        "human_review_required": True,
        "scope": "Technical container/stream checks only; no factual, editorial, rights, loudness or visual-quality judgement.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--width", type=int)
    parser.add_argument("--height", type=int)
    parser.add_argument("--fps", type=float)
    parser.add_argument("--require-audio", action="store_true")
    args = parser.parse_args()
    try:
        report = inspect_video(args.video, args.output_dir, args.width, args.height,
                               args.fps, args.require_audio)
        rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(rendered, encoding="utf-8")
        print(rendered, end="")
        return 0 if report["status"] != "failed" else 1
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError, subprocess.TimeoutExpired) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
