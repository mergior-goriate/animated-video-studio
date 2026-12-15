#!/usr/bin/env python3
"""Peak-aware average-level adjustment using pydub; this is not LUFS mastering."""
import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(
        description="Adjust average audio level while respecting a peak ceiling."
    )
    parser.add_argument("input")
    parser.add_argument("--output", required=True)
    parser.add_argument("--target-dbfs", type=float, default=-18.0)
    parser.add_argument("--max-gain-db", type=float, default=12.0)
    parser.add_argument("--peak-ceiling-dbfs", type=float, default=-1.0)
    args = parser.parse_args()

    try:
        from pydub import AudioSegment
    except ImportError:
        print("Install optional dependency with: pip install pydub")
        return 2

    source = Path(args.input).resolve()
    output = Path(args.output).resolve()
    if not source.is_file():
        print(f"ERROR: input file not found: {source}")
        return 2
    if source == output:
        print("ERROR: output must be different from the input file.")
        return 2
    if args.max_gain_db < 0:
        print("ERROR: --max-gain-db must not be negative.")
        return 2
    if args.peak_ceiling_dbfs > 0:
        print("ERROR: --peak-ceiling-dbfs must be zero or negative.")
        return 2

    try:
        audio = AudioSegment.from_file(source)
        if audio.dBFS == float("-inf"):
            print("ERROR: input appears to be silent.")
            return 1

        requested_gain = args.target_dbfs - audio.dBFS
        peak_headroom = args.peak_ceiling_dbfs - audio.max_dBFS
        applied_gain = min(requested_gain, args.max_gain_db, peak_headroom)
        adjusted = audio.apply_gain(applied_gain)

        output.parent.mkdir(parents=True, exist_ok=True)
        export_format = output.suffix.lstrip(".") or "wav"
        adjusted.export(output, format=export_format)
        print(
            f"OK: exported {output}; applied {applied_gain:.2f} dB; "
            f"peak {adjusted.max_dBFS:.2f} dBFS. "
            "This is not standards-based LUFS loudness normalization."
        )
        return 0
    except Exception as exc:
        print(f"ERROR: audio processing failed: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
