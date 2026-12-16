#!/usr/bin/env python3
"""Render an approved edit timeline locally with FFmpeg (no provider or network calls)."""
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

PROFILES = {
    "youtube-1080p": (1920, 1080, 30),
    "youtube-4k": (3840, 2160, 30),
    "youtube-720p": (1280, 720, 30),
    "youtube-shorts": (1080, 1920, 30),
}
AUDIO_GAIN_DB = {"narration": 0, "music": -18, "sound_effect": -6, "ambience": -20}


def _escape_filter_path(path: Path) -> str:
    value = path.resolve().as_posix()
    return value.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _load_timeline(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"timeline is unreadable or invalid JSON: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("project"), dict):
        raise ValueError("timeline must contain a project object.")
    if not isinstance(data.get("timeline"), dict) or not isinstance(data["timeline"].get("shots"), list):
        raise ValueError("timeline must contain timeline.shots.")
    return data


def build_render_command(timeline: dict[str, Any], project_root: Path, output: Path,
                         ffmpeg: str, profile: str = "youtube-1080p",
                         work_dir: Path | None = None, overwrite: bool = False) -> tuple[list[str], list[Path]]:
    if profile not in PROFILES:
        raise ValueError(f"unknown output profile: {profile}")
    width, height, profile_fps = PROFILES[profile]
    project = timeline["project"]
    fps = project.get("fps", profile_fps)
    if isinstance(fps, bool) or not isinstance(fps, (int, float)) or not math.isfinite(fps) or fps <= 0:
        raise ValueError("timeline project fps must be a positive finite number.")
    shots = timeline["timeline"]["shots"]
    if not shots:
        raise ValueError("timeline must contain at least one shot.")
    root = project_root.resolve()
    inputs: list[str] = [ffmpeg, "-nostdin", "-hide_banner", "-n"]
    filters: list[str] = []
    audio_filters: list[str] = []
    temp_texts: list[Path] = []
    visual_labels: list[str] = []
    audio_labels: list[str] = []
    input_index = 0
    expected_start = 0.0
    total_duration = 0.0
    previous_transition = "cut"

    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            raise ValueError(f"shot {index} must be an object.")
        duration = shot.get("duration_seconds")
        start = shot.get("start_seconds")
        if (isinstance(duration, bool) or not isinstance(duration, (int, float))
                or not math.isfinite(duration) or duration <= 0
                or isinstance(start, bool) or not isinstance(start, (int, float))
                or not math.isfinite(start) or not math.isclose(start, expected_start, abs_tol=0.03)):
            raise ValueError(f"shot {shot.get('shot_id', index)} has invalid or non-contiguous timing.")
        layers = shot.get("visual_layers")
        if not isinstance(layers, list) or len(layers) != 1:
            raise ValueError(f"shot {shot.get('shot_id', index)} must have exactly one visual layer in this renderer.")
        layer = layers[0]
        if not isinstance(layer, dict) or layer.get("kind") not in {"image", "video"}:
            raise ValueError(f"shot {shot.get('shot_id', index)} has an unsupported visual layer.")
        relative = layer.get("file")
        if not isinstance(relative, str) or not relative.strip() or Path(relative).is_absolute():
            raise ValueError("visual media paths must be project-relative.")
        media_path = (root / relative).resolve()
        try:
            media_path.relative_to(root)
        except ValueError as exc:
            raise ValueError(f"media path escapes project root: {relative}") from exc
        if not media_path.is_file():
            raise ValueError(f"media file is missing: {relative}")
        if layer["kind"] == "image":
            inputs += ["-loop", "1", "-framerate", str(fps), "-t", f"{duration:.3f}", "-i", str(media_path)]
        else:
            inputs += ["-i", str(media_path)]
        source = f"[{input_index}:v]"
        label = f"v{index}"
        animation = shot.get("animation") or {}
        mode = animation.get("mode", "pan_zoom" if layer["kind"] == "image" else "static")
        if mode not in {"pan_zoom", "zoom_in", "zoom_out", "pan_left", "pan_right",
                        "pan_up", "pan_down", "static", "whiteboard_reveal"}:
            raise ValueError(f"shot {shot.get('shot_id')} uses unsupported animation mode {mode!r}.")
        chain = (
            f"scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},fps={fps},setsar=1,format=yuv420p,"
            f"trim=duration={duration:.3f},setpts=PTS-STARTPTS"
        )
        if layer["kind"] == "image" and mode in {"pan_zoom", "zoom_in", "zoom_out",
                                                  "pan_left", "pan_right", "pan_up", "pan_down"}:
            frames = max(1, round(float(duration) * float(fps)))
            if mode == "zoom_out":
                zoom = f"max(1.0,1.12-on/({frames}*8))"
            elif mode == "zoom_in":
                zoom = f"min(1.12,1+on/({frames}*8))"
            else:
                zoom = f"min(1.10,1+on/({frames}*12))"
            x_expr = "iw/2-(iw/zoom/2)"
            y_expr = "ih/2-(ih/zoom/2)"
            if mode == "pan_left":
                x_expr = f"(iw-iw/zoom)*(1-on/{frames})"
            elif mode == "pan_right":
                x_expr = f"(iw-iw/zoom)*on/{frames}"
            elif mode == "pan_up":
                y_expr = f"(ih-ih/zoom)*on/{frames}"
            elif mode == "pan_down":
                y_expr = f"(ih-ih/zoom)*(1-on/{frames})"
            chain += f",zoompan=z='{zoom}':x='{x_expr}':y='{y_expr}':d=1:s={width}x{height}:fps={fps}"
        if layer["kind"] == "image" and mode == "whiteboard_reveal":
            chain += ",fade=t=in:st=0:d=0.9:color=white"
        if previous_transition == "fade":
            chain += ",fade=t=in:st=0:d=0.45:color=black"
        transition = shot.get("transition_out", "cut")
        if transition not in {"cut", "fade"}:
            raise ValueError(f"unsupported transition {transition!r}; use cut or fade.")
        if transition == "fade":
            fade_start = max(0, float(duration) - 0.45)
            chain += f",fade=t=out:st={fade_start:.3f}:d=0.45:color=black"
        text_overlay = shot.get("on_screen_text")
        if text_overlay:
            if not isinstance(text_overlay, str):
                raise ValueError(f"shot {shot.get('shot_id')} on_screen_text must be a string.")
            if work_dir is None:
                raise ValueError("work_dir is required for text overlays.")
            text_path = work_dir / f"overlay-{index}.txt"
            text_path.write_text(text_overlay, encoding="utf-8")
            temp_texts.append(text_path)
            chain += (
                f",drawtext=textfile='{_escape_filter_path(text_path)}':"
                "fontcolor=white:fontsize=48:box=1:boxcolor=black@0.55:boxborderw=18:"
                "x=(w-text_w)/2:y=h-text_h-72"
            )
        filters.append(f"{source}{chain}[{label}]")
        visual_labels.append(f"[{label}]")
        previous_transition = transition
        expected_start += float(duration)
        total_duration += float(duration)
        input_index += 1

    for shot_index, shot in enumerate(shots):
        shot_audio_layers = shot.get("audio_layers", [])
        if not isinstance(shot_audio_layers, list):
            raise ValueError(f"shot {shot_index} audio_layers must be an array.")
        for layer in shot_audio_layers:
            if not isinstance(layer, dict) or layer.get("kind") != "audio":
                raise ValueError(f"shot {shot_index} contains an invalid audio layer.")
            role = layer.get("audio_role")
            if role not in AUDIO_GAIN_DB:
                raise ValueError(f"audio layer has unsupported role: {role!r}")
            relative = layer.get("file")
            if not isinstance(relative, str) or not relative.strip() or Path(relative).is_absolute():
                raise ValueError("audio paths must be project-relative.")
            media_path = (root / relative).resolve()
            try:
                media_path.relative_to(root)
            except ValueError as exc:
                raise ValueError(f"audio path escapes project root: {relative}") from exc
            if not media_path.is_file():
                raise ValueError(f"audio file is missing: {relative}")
            inputs += ["-i", str(media_path)]
            duration = layer.get("duration_seconds", shots[shot_index]["duration_seconds"])
            start = layer.get("start_seconds", shots[shot_index]["start_seconds"])
            if (isinstance(duration, bool) or not isinstance(duration, (int, float))
                    or not math.isfinite(duration) or duration <= 0
                    or isinstance(start, bool) or not isinstance(start, (int, float))
                    or not math.isfinite(start) or start < 0):
                raise ValueError("audio start_seconds and duration_seconds must be finite, non-negative/positive numbers.")
            gain = layer.get("volume_db", AUDIO_GAIN_DB[role])
            if isinstance(gain, bool) or not isinstance(gain, (int, float)) or not math.isfinite(gain):
                raise ValueError("audio volume_db must be a finite number.")
            duration = float(duration)
            start = float(start)
            delay = max(0, round(start * 1000))
            label = f"a{len(audio_labels)}"
            filters.append(
                f"[{input_index}:a]atrim=duration={duration:.3f},asetpts=PTS-STARTPTS,"
                f"volume={gain:.2f}dB,adelay={delay}|{delay}[{label}]"
            )
            audio_labels.append(f"[{label}]")
            input_index += 1

    filters.append("".join(visual_labels) + f"concat=n={len(visual_labels)}:v=1:a=0[vout]")
    if audio_labels:
        filters.append("".join(audio_labels) +
                       f"amix=inputs={len(audio_labels)}:duration=longest:normalize=0,"
                       f"alimiter=limit=0.95,atrim=duration={total_duration:.3f}[aout]")
    if overwrite:
        inputs[inputs.index("-n")] = "-y"
    command = inputs + ["-filter_complex", ";".join(filters), "-map", "[vout]"]
    if audio_labels:
        command += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    else:
        command += ["-an"]
    command += [
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-r", str(fps), "-t", f"{total_duration:.3f}",
        "-movflags", "+faststart", str(output),
    ]
    return command, temp_texts


def render(timeline: dict[str, Any], project_root: Path, output: Path,
           profile: str = "youtube-1080p", overwrite: bool = False) -> dict[str, Any]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is not installed or not available on PATH.")
    output = output.expanduser().resolve()
    if output.exists() and not overwrite:
        raise FileExistsError(f"output already exists: {output}; use --overwrite to replace it.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="av-studio-render-") as temporary:
        referenced = []
        root = project_root.resolve()
        for shot in timeline["timeline"]["shots"]:
            for layer in shot.get("visual_layers", []):
                referenced.append((root / layer["file"]).resolve())
            for layer in shot.get("audio_layers", []):
                referenced.append((root / layer["file"]).resolve())
        if output in referenced:
            raise ValueError("output path must not overwrite a source media asset.")
        command, text_files = build_render_command(
            timeline, project_root, output, ffmpeg, profile, Path(temporary), overwrite
        )
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise RuntimeError("FFmpeg render failed: " + (result.stderr.strip()[-3000:] or "no error output"))
    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError("FFmpeg did not produce a non-empty output file.")
    return {
        "status": "rendered",
        "output": str(output),
        "file_size_bytes": output.stat().st_size,
        "profile": profile,
        "render_executed": True,
        "provider_calls": False,
        "network_calls": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline", type=Path)
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile", choices=tuple(PROFILES), default="youtube-1080p")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        report = render(_load_timeline(args.timeline), args.project_root, args.output,
                        args.profile, args.overwrite)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
