#!/usr/bin/env python3
"""Concatenate compatible existing clips with FFmpeg; does not create animation."""
import argparse, json, shutil, subprocess, tempfile
from pathlib import Path

def main():
    p = argparse.ArgumentParser()
    p.add_argument("manifest")
    p.add_argument("--output")
    p.add_argument("--reencode", action="store_true")
    a = p.parse_args()
    manifest = Path(a.manifest).resolve()
    data = json.loads(manifest.read_text(encoding="utf-8"))
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("ERROR: FFmpeg not found on PATH.")
        return 2
    clips = [(manifest.parent / s["file"]).resolve() for s in data.get("shots", [])]
    if not clips or any(not c.is_file() for c in clips):
        print("ERROR: no clips or one or more clip paths are missing.")
        return 2
    output = Path(a.output or data.get("output", "exports/final.mp4"))
    if not output.is_absolute():
        output = (manifest.parent / output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            temp = Path(f.name)
            for clip in clips:
                f.write("file '" + str(clip).replace("'", "'\\''") + "'\\n")
        cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(temp)]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac"] if a.reencode else ["-c", "copy"]
        cmd.append(str(output))
        result = subprocess.run(cmd, check=False)
        if result.returncode or not output.is_file() or output.stat().st_size == 0:
            print("ERROR: FFmpeg failed; check codec and stream compatibility.")
            return 1
        print(f"OK: created {output}")
        return 0
    finally:
        if temp:
            temp.unlink(missing_ok=True)

if __name__ == "__main__":
    raise SystemExit(main())
