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


## Vector Whiteboard stroke animation

Register SVG artwork as an asset with kind "vector". Set the storyboard shot animation mode to "whiteboard_draw". The renderer rasterises a deterministic frame sequence and reveals stroked SVG paths in document order. A white canvas is added when the SVG is the background layer; foreground SVG layers remain transparent.

Install optional dependencies:

    python -m pip install -r requirements-vector.txt

SVG files must be self-contained. Scripts, event handlers, external images, external references and XML entity declarations are rejected. Whiteboard strokes must be SVG path elements with explicit stroke attributes. Convert shapes to paths in a vector editor before registering them. This animates authored paths; it does not infer strokes from a PNG or photograph.

## 2D cutout character motion

Register character parts as separate transparent image assets. Keep the background as the lowest layer and assign increasing z_index values to the parts. Add ordered keyframes to each part asset:

    [
      {"time": 0, "x": 0.42, "y": 0.68, "rotation": -8},
      {"time": 1.2, "x": 0.48, "y": 0.62, "rotation": 12},
      {"time": 2.4, "x": 0.42, "y": 0.68, "rotation": -8}
    ]

Keyframe time is relative to the shot. Position is normalized from 0 to 1; rotation is in degrees. Each part rotates around the centre of its image canvas, so pad the source artwork around the intended joint. This is a basic cutout rig, not a full skeletal system with inverse kinematics, automatic joint detection or deformable meshes.

## 3D scenes with Blender

Create and animate a scene in Blender, then render it to MP4:

    python scripts/blender_render.py projects/demo/scene.blend --output projects/demo/assets/scene-3d.mp4 --fps 30 --start-frame 1 --end-frame 180 --width 1920 --height 1080

Register the resulting MP4 as a video asset and include it in the edit timeline. Blender must be installed locally. The adapter renders an authored .blend scene; it does not create a model, rig, materials, lighting or camera automatically.


## Vector Whiteboard stroke animation

Register SVG artwork as an asset with kind "vector". Set the storyboard shot animation mode to "whiteboard_draw". The renderer rasterises a deterministic frame sequence and reveals stroked SVG paths in document order. A white canvas is added when the SVG is the background layer; foreground SVG layers remain transparent.

Install optional dependencies:

    python -m pip install -r requirements-vector.txt

SVG files must be self-contained. Scripts, event handlers, external images, external references and XML entity declarations are rejected. Whiteboard strokes must be SVG path elements with explicit stroke attributes. Convert shapes to paths in a vector editor before registering them. This animates authored paths; it does not infer strokes from a PNG or photograph.

## 2D cutout character motion

Register character parts as separate transparent image assets. Keep the background as the lowest layer and assign increasing z_index values to the parts. Add ordered keyframes to each part asset:

    [
      {"time": 0, "x": 0.42, "y": 0.68, "rotation": -8},
      {"time": 1.2, "x": 0.48, "y": 0.62, "rotation": 12},
      {"time": 2.4, "x": 0.42, "y": 0.68, "rotation": -8}
    ]

Keyframe time is relative to the shot. Position is normalized from 0 to 1; rotation is in degrees. Each part rotates around the centre of its image canvas, so pad the source artwork around the intended joint. This is a basic cutout rig, not a full skeletal system with inverse kinematics, automatic joint detection or deformable meshes.

## 3D scenes with Blender

Create and animate a scene in Blender, then render it to MP4:

    python scripts/blender_render.py projects/demo/scene.blend --output projects/demo/assets/scene-3d.mp4 --fps 30 --start-frame 1 --end-frame 180 --width 1920 --height 1080

Register the resulting MP4 as a video asset and include it in the edit timeline. Blender must be installed locally. The adapter renders an authored .blend scene; it does not create a model, rig, materials, lighting or camera automatically.

## Captions from approved narration

Create an SRT or WebVTT sidecar from the narration and shot timing stored in the compiled timeline:

    python scripts/captions.py projects/demo/timeline.json --output projects/demo/exports/captions.srt
    python scripts/captions.py projects/demo/timeline.json --output projects/demo/exports/captions.vtt

Captions follow shot boundaries and wrap narration text into readable lines. This is not speech recognition or word-level alignment. Review timing against the final voice track before publication.

## Loudness mastering

Run two-pass EBU R128 loudness normalisation on the first audio stream, preserving the video stream when present:

    python scripts/loudness_master.py projects/demo/exports/final.mp4 --output projects/demo/exports/final-mastered.mp4

Defaults are -14 LUFS integrated loudness, -1 dBTP true peak and 11 LU loudness range. Adjust targets for the destination and programme. The utility does not replace critical listening, dialogue editing or a broadcast compliance review.
