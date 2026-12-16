# Layered 2D and 2.5D composition

The local FFmpeg renderer accepts multiple approved visual assets in each shot. Layers are composited in ascending `z_index` order: the lowest value is the background and the highest is the foreground. Single-layer timelines remain compatible.

## Layer metadata

Optional asset fields:
- `z_index`: integer draw order (default 0).
- `depth`: normalized depth from 0 (far) to 1 (near), used to scale parallax displacement (default 0).
- `position`: normalized centre position, `{"x":0.5,"y":0.5}` by default.
- `scale`: relative layer scale (0.05–4; default 1).
- `opacity`: alpha multiplier (0–1; default 1).

Transparent PNG/WebP artwork is suitable for foreground layers. Supply separate background, middle-ground and foreground source files. The renderer does not extract layers or infer depth from a flattened image.

## Parallax

Set a directional camera mode (`pan_left`, `pan_right`, `pan_up` or `pan_down`) in the shot animation. Layer offsets vary deterministically with declared depth. This is 2.5D-style compositing, not a 3D scene or physical camera simulation.

## Workflow

Register each file separately with the same `shot_id`, a unique `asset_id` and its composition metadata. Approve the assets and clear their usage rights before compiling the timeline. The timeline builder sorts layers by `z_index` and preserves the metadata.

```bash
python scripts/render_timeline.py projects/demo/timeline.json --project-root projects/demo --output projects/demo/exports/final.mp4 --profile youtube-1080p
```

Masks/rotoscoping, character rigs, frame-by-frame 2D authoring, vector handwriting, motion tracking, Blender/3D rendering, generative media APIs and YouTube publishing remain outside this stage.
