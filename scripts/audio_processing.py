#!/usr/bin/env python3
"""Optional loudness adjustment using pydub. Requires pydub and FFmpeg."""
import argparse
from pathlib import Path

def main():
    p = argparse.ArgumentParser()
    p.add_argument("input")
    p.add_argument("--output", required=True)
    p.add_argument("--target-dbfs", type=float, default=-18.0)
    a = p.parse_args()
    try:
        from pydub import AudioSegment
    except ImportError:
        print("Install optional dependency: pip install pydub")
        return 2
    source = Path(a.input)
    if not source.is_file():
        print(f"Input not found: {source}")
        return 2
    audio = AudioSegment.from_file(source)
    if audio.dBFS == float("-inf"):
        print("Input appears silent.")
        return 1
    adjusted = audio.apply_gain(a.target_dbfs - audio.dBFS)
    output = Path(a.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    adjusted.export(output, format=output.suffix.lstrip(".") or "wav")
    print(f"Exported {output}; duration {len(adjusted)/1000:.2f}s")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
