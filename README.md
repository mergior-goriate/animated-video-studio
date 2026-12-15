# Animated Video Studio

Professional, assisted production workflow for YouTube videos combining Whiteboard Animation, 2D, 2.5D, 3D and Motion Graphics.

## What it does

Animated Video Studio coordinates the production process:
- topic discovery and project briefing;
- source-based research and fact-checking;
- narration and script development;
- shot-level storyboards;
- visual bibles and asset registers;
- prompts and animation instructions;
- narration, music and sound planning;
- edit decision lists and render manifests;
- technical/editorial quality control;
- YouTube metadata and upload preparation.

It is an orchestration skill. Actual image, video, voice generation, editing and publishing require compatible tools and permissions. A prompt or production plan is not itself a rendered video.

## Start

1. Load SKILL.md in the AI environment you use.
2. Provide a topic or ask the assistant to propose topics.
3. Approve Gate A (brief), then review each later gate.
4. Keep media, source records, licences and exports in a project folder.
5. Use the templates in templates/ to keep production records consistent.

## Install or package

See INSTALLATION.md. To create a portable ZIP for a compatible Skills uploader:

    python scripts/package_skill.py

To install into the current Codex project:

    python scripts/package_skill.py --install codex --scope project --target-root .

The installer also supports Claude Code project and user-level skill directories. It refuses to overwrite an existing installation.

## Requirements

- Python 3.10+ for the utility scripts.
- FFmpeg for video assembly.
- Optional pydub for audio level adjustment: install with pip install -r requirements-optional.txt.

The scripts process existing media; they do not generate original animation, music or voice.

## Validate a project

From the repository root:

    python scripts/validate_project.py path/to/render-manifest.json

The validator checks manifest structure, unique shot IDs, positive durations, video settings, media existence and paths that attempt to escape the project directory.

## Assemble clips

    python scripts/video_assembly.py path/to/render-manifest.json

Use --reencode to encode clips to H.264/AAC. Existing output files are not overwritten unless --overwrite is supplied. Stream-copy mode requires compatible input streams. For mixed resolutions, frame rates, codecs or audio layouts, prepare normalized clips or use --reencode and inspect the result.

## Audio level adjustment

    python scripts/audio_processing.py narration.wav --output exports/narration-adjusted.wav

This utility performs a peak-aware average-level adjustment. It is not EBU R128/ITU loudness mastering and should not replace listening tests or a final loudness meter.

## Tests

Run:

    python -m unittest discover -s tests -v
    python -m compileall -q scripts tests

The suite includes manifest and packaging unit tests plus FFmpeg integration tests that generate temporary synthetic clips, assemble them and inspect the result. FFmpeg integration tests are skipped when FFmpeg/FFprobe are unavailable. GitHub Actions installs FFmpeg and runs the suite on Python 3.10–3.13.

## Integrations

See INTEGRATIONS.md for adapter design, credential handling, human approval and publishing boundaries. Provider examples describe categories, not guaranteed or connected services.
