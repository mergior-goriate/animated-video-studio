# Animation and rendering engine

This stage adds a local FFmpeg renderer for approved timelines. It is not a generative animation model and does not replace a professional nonlinear editor for complex layered work.

## Supported production

- Still images: static hold, gradual zoom-in, gradual zoom-out and Ken-Burns-style pan/zoom.
- Whiteboard-style stills: white fade-in reveal. This is not a simulated hand drawing or vector stroke animation.
- Video shots: trim to the shot duration, scale/crop to the chosen output profile and normalize frame rate.
- Transitions: cut or fade to/from black.
- Text: optional centred lower-third style overlay using FFmpeg drawtext.
- Audio: narration, music, sound effects and ambience assets, aligned to the shot or to the full timeline, gain-adjusted by role and mixed with a peak limiter.
- Output: H.264 video, yuv420p and AAC audio in MP4, with fast-start metadata.

The current renderer accepts one visual layer per shot. Layered 2.5D parallax, character rigging, true vector-handwriting animation, complex compositing, motion tracking and 3D scene rendering are not implemented yet. For a 2.5D look in this version, use deliberately designed source artwork and camera pan/zoom; do not describe it as true depth-based parallax.

## Workflow

1. Register image/video/audio assets and record provenance.
2. Review every asset and confirm its rights status.
3. Compile the approved storyboard into a timeline.
4. Run render preflight.
5. Render locally with `scripts/render_timeline.py`.
6. Run `scripts/quality_report.py` to inspect streams and extract three review frames.
7. Listen to the complete export and inspect the review frames. Complete the editorial, factual, accessibility and rights review before publishing.

See `TIMELINE_RENDERING.md` for CLI examples and limitations.
