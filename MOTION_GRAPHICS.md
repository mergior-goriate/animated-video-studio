# Motion Graphics Engine

The local procedural engine creates transparent, frame-accurate overlays for titles, lower thirds, callouts, progress bars, circles, lines and animated numeric counters. It complements the existing scene graph, 2D/2.5D compositor, Whiteboard renderer, cutout motion library and Blender workflow; it does not replace them.

## Install

```bash
python -m pip install Pillow
```

FFmpeg is optional unless exporting a transparent QuickTime Animation MOV.

## Generate an overlay

```bash
python scripts/motion_graphics.py examples/motion-graphics.json \
  --output-dir projects/demo/motion/title-card \
  --mov projects/demo/assets/title-card.mov
```

The output includes RGBA PNG frames and a manifest. The optional MOV uses the qtrle codec with an alpha channel. Import the MOV as a video asset through the normal asset manager, review the result, clear its usage rights, and approve it before timeline compilation. PNG frames remain available for frame-level inspection or other compositing tools.

## JSON schema

- `canvas`: width, height and fps.
- `duration_seconds`: total overlay duration.
- `elements`: ordered list of visual elements.
- Every element supports `id`, `type`, `start`, `end`, normalized `x` and `y`, `scale`, `easing`, `color` and `accent`.
- Text elements (`title`, `lower_third`, `callout`, `counter`) support `text`, `font_size` and optional `font`. Counters also support `value` and `suffix`.
- `bar` supports `bar_width` and `bar_height`; `circle` supports `radius`; `line` supports `length`. Circle and line support `stroke`.

Coordinates and dimensions are normalized to the canvas. Colours accept standard Pillow colour strings such as hex RGB. Supported easing functions are linear, ease_in, ease_out and ease_in_out. All generated output is marked pending review; the tool never auto-approves assets, verifies licences, calls external providers, spends credits or publishes.

## Current scope

This is a deterministic 2D overlay renderer, not a full node-based compositor or a substitute for After Effects. It does not generate artwork, infer animation from prompts, perform 3D motion, or automatically register and approve media. The generated transparent MOV can be layered over existing video using the current AVS asset/timeline workflow.
