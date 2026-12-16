# Changelog

## Unreleased
- Added a deterministic timeline compiler that requires approved shots, approved assets and cleared usage-rights metadata.
- Added asset-integrity checks, multi-track cue preservation and still-image capability detection.
- Added FFmpeg/FFprobe render preflight with safe project-path validation; it does not execute renders.
- Added timeline/preflight tests, an example timeline and production documentation.

- Added a deterministic visual prompt builder for Whiteboard, 2D, 2.5D, 3D, Motion Graphics and mixed shots.\n- Added project-wide visual bible continuity, character/asset anchors, exact overlay-text handling and missing-description blocking.\n- Added prompt-builder tests, example visual bible and usage documentation.\n\n## 1.1.0
- Hardened render-manifest validation, including duplicate IDs, finite numeric values and path traversal checks.
- Fixed FFmpeg concat-list line generation and added safe overwrite behaviour.
- Added peak-aware audio adjustment safeguards and clarified that it is not LUFS mastering.
- Added unit tests, package-installation tests and FFmpeg end-to-end tests using temporary synthetic clips.
- Added a GitHub Actions matrix for Python 3.10–3.13 with FFmpeg installed.
- Added integration adapter guidance and source/asset register templates.
- Added a packaging and installation helper for Codex and Claude Code.
- Documented ChatGPT Skills ZIP upload and fallback setup.
- Expanded setup, validation, assembly and test documentation.

- Added a deterministic structured-script-to-storyboard planner with shot timing, stable IDs and production fields.
- Added storyboard format documentation, a working example and validation tests.

## 1.0.0
- Initial release of the complete assisted YouTube animation workflow.
- Added hybrid whiteboard, 2D, 2.5D and 3D direction.
- Added research, scripting, storyboard, production, audio, editing, QC and publishing workflows.
- Added templates and optional Python utilities.
