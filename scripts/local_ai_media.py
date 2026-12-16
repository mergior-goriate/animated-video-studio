#!/usr/bin/env python3
"""Offline foreground extraction and speech recognition using installed models."""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path


def new_segmenter(model: Path):
    if not model.is_file() or model.suffix.lower() != ".onnx":
        raise ValueError("Supply a trusted local U2Net-compatible ONNX model.")
    from rembg import new_session, remove
    from PIL import Image
    session = new_session("u2net_custom", model_path=str(model.resolve()),
                          providers=["CPUExecutionProvider"])

    def apply(source: Path, output: Path):
        with Image.open(source) as image:
            if image.width * image.height > 20_000_000:
                raise ValueError("Image exceeds 20 megapixels.")
            result = remove(image.convert("RGB"), session=session)
            result.convert("RGBA").save(output, format="PNG")
    return apply


def extract(source: Path, output: Path, model: Path, *, video=False, fps=12,
            seconds=10, segmenter=None):
    source, output = source.resolve(), output.absolute()
    if not source.is_file() or source.stat().st_size > 512 * 1024**2:
        raise ValueError("Input must be an existing file up to 512 MiB.")
    if output.exists() or output.is_symlink():
        raise FileExistsError("Output already exists.")
    if not 1 <= fps <= 30 or not 1 <= seconds <= 60 or fps * seconds > 300:
        raise ValueError("Video extraction is limited to 300 frames per shot.")
    apply = segmenter or new_segmenter(model)
    if not video:
        if output.suffix.lower() != ".png":
            raise ValueError("Image output must be PNG.")
        with tempfile.TemporaryDirectory() as tmp:
            result = Path(tmp) / "asset.png"
            apply(source, result)
            with output.open("xb") as stream:
                stream.write(result.read_bytes())
        return {"frames": 1, "output": str(output), "review_status": "pending"}
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required for video rotoscoping.")
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        subprocess.run([ffmpeg, "-nostdin", "-loglevel", "error", "-protocol_whitelist",
                        "file,pipe", "-i", str(source), "-t", str(seconds), "-an",
                        "-vf", f"fps={fps},scale=1280:1280:force_original_aspect_ratio=decrease",
                        "-frames:v", str(fps * seconds), str(work / "%06d.png")],
                       check=True, timeout=120)
        frames = sorted(work.glob("*.png"))
        if not frames:
            raise RuntimeError("No frames decoded.")
        results = work / "alpha"
        results.mkdir()
        for frame in frames:
            apply(frame, results / frame.name)
        (results / "frames.json").write_text(json.dumps(
            {"fps": fps, "frame_count": len(frames), "review_status": "pending",
             "method": "independent_foreground_masks"}, indent=2), encoding="utf-8")
        output.mkdir()
        for file in results.iterdir():
            with (output / file.name).open("xb") as stream:
                stream.write(file.read_bytes())
    return {"frames": len(frames), "output": str(output), "review_status": "pending"}


def stamp(ms: int) -> str:
    hours, remainder = divmod(ms, 3600000)
    minutes, remainder = divmod(remainder, 60000)
    seconds, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02},{millis:03}"


def segments_to_srt(segments) -> str:
    entries = []
    previous_end = 0
    for segment in segments:
        start, end = float(segment.start), float(segment.end)
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
            raise ValueError("Invalid transcription timestamps.")
        start_ms = max(previous_end, round(start * 1000))
        end_ms = round(end * 1000)
        text = " ".join(segment.text.split()).replace("-->", "→")
        if not text or end_ms <= start_ms:
            continue
        lines = textwrap.fill(text, width=42, break_long_words=False)
        entries.append(f"{len(entries)+1}\n{stamp(start_ms)} --> {stamp(end_ms)}\n{lines}\n")
        previous_end = end_ms
    if not entries:
        raise ValueError("No speech detected.")
    return "\n".join(entries)


def transcribe(source: Path, output: Path, model: Path, language=None, *, recognizer=None):
    if not source.is_file() or output.suffix.lower() != ".srt":
        raise ValueError("Use an existing audio/video and an SRT destination.")
    if output.exists() or output.is_symlink():
        raise FileExistsError("Output already exists.")
    if recognizer is None:
        if not model.is_dir() or not (model / "model.bin").is_file():
            raise ValueError("Supply a trusted local CTranslate2 Whisper model directory.")
        from faster_whisper import WhisperModel
        recognizer = WhisperModel(str(model.resolve()), device="cpu", compute_type="int8",
                                  local_files_only=True)
    segments, info = recognizer.transcribe(str(source.resolve()), language=language,
                                          vad_filter=True, without_timestamps=False)
    rendered = segments_to_srt(segments)
    with output.open("x", encoding="utf-8") as stream:
        stream.write(rendered)
    return {"output": str(output), "language": info.language, "review_status": "pending"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("segment", "rotoscope", "transcribe"):
        p = sub.add_parser(name)
        p.add_argument("source", type=Path)
        p.add_argument("--model", type=Path, required=True)
        p.add_argument("--output", type=Path, required=True)
        if name == "rotoscope":
            p.add_argument("--fps", type=int, default=12)
            p.add_argument("--seconds", type=int, default=10)
        if name == "transcribe":
            p.add_argument("--language")
    args = parser.parse_args()
    try:
        if args.command == "transcribe":
            result = transcribe(args.source, args.output, args.model, args.language)
        else:
            result = extract(args.source, args.output, args.model,
                             video=args.command == "rotoscope", fps=getattr(args, "fps", 12),
                             seconds=getattr(args, "seconds", 10))
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError, RuntimeError, ImportError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
