## 2026-12-16 — Blender, visual analysis and UHD verification

- Preserve bone and shape-key animation across legacy and slotted Blender actions. Verify real CPU-rendered MP4 output on Blender 4.2 and 4.5 in CI.
- Add local YOLOX-S, short object tracks, approved cutout matching and a Whisper language hint.
- Limit UHD encoder resource usage and check decoded frame counts. Exercise preview through 4K delivery on synthetic footage.

## 2026-12-16 — Animated Video Style Engineering & Production

- Added authorized local reference and narrative analysis, SEE profiles, original sets, optional Sculta props and local voice cues.
- Connected approved storyboards and graphs to cached scene rendering, opening review, an approval receipt and signal checks.
- Added a standalone skill variant, schemas, examples and media regression tests. Fixed optional layer defaults and cross-platform WAV MIME aliases.

## 2026-12-16 — CAIE 2D Rig Adapter

- Added an explicit mapping adapter from CAIE semantic events to the existing 2D `mesh_rig.py` keyframe format.
- Added bone mapping validation, normalized gaze mapping, overlap rejection, tests and documentation.
- Updated the CAIE sidecar to retain its motion plan so downstream adapters can consume the complete report.
- No source rig mutation; Blender/3D application remains outside this change.

## 2026-12-16 — Character Animation Intelligence Engine

- Added CAIE to compile speech, facial emotion, gaze, blink, gesture, body-action and aligned viseme cues into the existing mascot motion-plan contract.
- Added optional semantic rig-controller mapping without writing to 2D/3D rigs or altering existing keyframes.
- Added input validation, regression tests and explicit documentation of the ASR/forced-alignment boundary.

## 2026-12-16 — Character Style Consistency Engine

- Added deterministic identity locks for explicitly referenced recurring characters in visual prompt packages.
- Added stable character IDs, structured identity traits, restricted performance variations, appearance reports and regression tests.
- No image generation, automated visual recognition, rig changes or animation-data changes are performed.

## 2026-12-16 — Style-to-Render Bridge

- Added an opt-in Blender Eevee Next adapter for profile-driven cel-tone materials and silhouette outlines.
- The bridge defaults to dry-run, writes a separate .blend copy, and protects source and existing output files.
- Added configuration and safety tests plus STYLE_TO_RENDER_BRIDGE.md.

# Changelog

## Unreleased
- Added the Style Engineering Engine as a style-specification subsystem, not a second animation/rendering engine.
- Added validated reusable style profiles, prompt-builder integration, scene-node style metadata, review constraints and regression tests that protect keyframes/transforms.
- Added an original cel-inspired 3D profile and documented the Estilo Zelva reference and its restrictive source licence; no source code or assets are redistributed.
- Added progressive SVG stroke rendering for Whiteboard shots, with SVG sanitisation and optional CairoSVG/svgpathtools dependencies.
- Added keyframed position and rotation for transparent 2D cutout character parts.
- Added an optional Blender CLI adapter for rendering authored .blend scenes to MP4.
- Added SRT and WebVTT sidecar caption generation from approved narration and shot timing.
- Added two-pass EBU R128 loudness normalisation with configurable integrated loudness, true-peak and LRA targets.
- Added progressive SVG stroke rendering for Whiteboard shots, with SVG sanitisation and optional CairoSVG/svgpathtools dependencies.
- Added keyframed position and rotation for transparent 2D cutout character parts.
- Added an optional Blender CLI adapter for rendering authored .blend scenes to MP4.
- Added multi-layer 2D composition with alpha overlays, z-order, normalized positioning, scale and opacity controls.
- Added deterministic depth-driven directional parallax for prepared background, middle-ground and foreground artwork.
- Extended asset metadata, timeline compilation, render preflight, tests and documentation for layered shots while retaining single-layer timeline compatibility.
- Added a local FFmpeg renderer for approved timelines with still-image pan/zoom, directional camera moves, whiteboard-style fades, clip normalization, transitions and text overlays.
- Added role-based narration, music, sound-effect and ambience tracks with timeline alignment, gain staging and peak limiting.
- Added YouTube MP4 profiles for 720p, 1080p, 4K and vertical Shorts.
- Added FFprobe technical QC reporting and beginning/middle/end review-frame extraction.
- Added audio-role asset metadata, render-engine tests, FFmpeg integration coverage and updated production documentation.

- Added a deterministic timeline compiler that requires approved shots, approved assets and cleared usage-rights metadata.
- Added asset-integrity checks, multi-track cue preservation and still-image capability detection.
- Added FFmpeg/FFprobe render preflight with safe project-path validation; it does not execute renders.
- Added timeline/preflight tests, an example timeline and production documentation.
- Added a deterministic visual prompt builder for Whiteboard, 2D, 2.5D, 3D, Motion Graphics and mixed shots.
- Added project-wide visual bible continuity, character/asset anchors, exact overlay-text handling and missing-description blocking.
- Added prompt-builder tests, example visual bible and usage documentation.

## 1.1.0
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


## Unreleased

- Added a CAIE-to-Blender 3D character animation adapter with explicit armature, bone, controller and shape-key mappings; dry-run validation is the default and application creates a separate .blend copy.
- CAIE now exposes blink cues as semantic rig events so 2D and 3D adapters can consume the same performance report.
