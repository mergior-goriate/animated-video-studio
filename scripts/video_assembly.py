#!/usr/bin/env python3
"""Concatenate compatible existing clips with FFmpeg; does not create animation."""
import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

from validate_project import validate_manifest


def concat_entry(path):
    """Format a path for FFmpeg's concat demuxer single-quoted syntax."""
    value = path.as_posix()
    if "\n" in value or "\r" in value:
        raise ValueError("media paths containing newline characters are unsupported")
    return "file '" + value.replace("'", "'\\''") + "'\n"


def main():
    parser = argparse.ArgumentParser(
        description="Assemble existing, compatible clips in manifest order."
    )
    parser.add_argument("manifest")
    parser.add_argument("--output", help="Override manifest output path")
    parser.add_argument(
        "--reencode", action="store_true",
        help="Re-encode to H.264/AAC instead of stream-copying compatible clips"
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="Allow replacing an existing output file"
    )
    args = parser.parse_args()

    manifest = Path(args.manifest).resolve()
    errors, data = validate_manifest(manifest)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 2

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("ERROR: FFmpeg was not found on PATH.")
        return 2

    clips = [(manifest.parent / shot["file"]).resolve() for shot in data["shots"]]
    output_value = args.output if args.output is not None else data.get(
        "output", "exports/final.mp4"
    )
    output = Path(output_value)
    if not output.is_absolute():
        output = (manifest.parent / output).resolve()
    else:
        output = output.resolve()

    if output in clips:
        print("ERROR: output path must not overwrite an input clip.")
        return 2
    if output.exists() and not args.overwrite:
        print("ERROR: output already exists; pass --overwrite to replace it.")
        return 2

    output.parent.mkdir(parents=True, exist_ok=True)
    concat_file = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8", newline="\n"
        ) as handle:
            concat_file = Path(handle.name)
            for clip in clips:
                handle.write(concat_entry(clip))

        command = [
            ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
            "-y" if args.overwrite else "-n",
            "-f", "concat", "-safe", "0", "-i", str(concat_file),
        ]
        if args.reencode:
            command += [
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-movflags", "+faststart",
            ]
        else:
            command += ["-c", "copy"]
        command.append(str(output))

        result = subprocess.run(command, check=False, capture_output=True, text=True)
        if result.returncode != 0:
            print("ERROR: FFmpeg could not assemble the clips.")
            if result.stderr:
                print(result.stderr.strip())
            return 1
        if not output.is_file() or output.stat().st_size == 0:
            print("ERROR: FFmpeg returned without producing a non-empty output.")
            return 1
        print(f"OK: created {output}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}")
        return 1
    finally:
        if concat_file is not None:
            concat_file.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
