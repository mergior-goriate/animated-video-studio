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

This compositor still requires approved prepared media. Optional tools for local foreground extraction, per-frame rotoscoping, authored mesh rigs, procedural primitive scenes, external generation and OAuth uploads are documented in ADVANCED_PRODUCTION.md.


## Vector Whiteboard stroke animation

Register SVG artwork as an asset with kind "vector". Set the storyboard shot animation mode to "whiteboard_draw". The renderer rasterises a deterministic frame sequence and reveals stroked SVG paths in document order. A white canvas is added when the SVG is the background layer; foreground SVG layers remain transparent.

Install optional dependencies:

    python -m pip install -r requirements-vector.txt

SVG files must be self-contained. Scripts, event handlers, external images, external references and XML entity declarations are rejected. Whiteboard strokes must be SVG path elements with explicit stroke attributes. Convert shapes to paths in a vector editor before registering them. This animates authored paths; it does not infer strokes from a PNG or photograph.

### Visible hand holding a pen

Set `"whiteboard_hand": true` on a scene in the structured script. For a storyboard edited directly, use `"animation": {"mode": "whiteboard_draw", "whiteboard_hand": true}`. The renderer adds one bundled vector illustration to the topmost vector layer. The pen tip follows the revealed stroke and lifts while travelling to the next stroke. Use a single vector layer for all strokes the hand should draw. Keep other foreground layers clear of the drawing area.

Supply a numeric SVG `viewBox`. Place each continuous stroke in its own path and order the paths as they should be drawn. Leave room below and to the right of the drawing for the hand. Omit the option to use the regular stroke reveal.

To preview the drawing as PNG frames:

    python scripts/vector_whiteboard.py drawing.svg --output-dir preview-frames --duration 4 --hand

## 2D cutout character motion

### Sussurros do Saber mascot

The character library contains six variants matching the original stylised reference. Use `presenter` for general explanations, `researcher` for the lab, `ecologist` for fieldwork, `astronaut` for space, `maker` for technology and `archivist` for historical scenes or books.

Register a character against an existing shot ID and its exact duration:

    python scripts/add_character.py --project-root projects/demo --manifest projects/demo/asset-manifest.json --character ecologist --asset-id ecologist-001 --shot-id dunes-SH001 --duration 4 --motion emphasis

Use `idle` for subtle sway, `emphasis` for a stronger shift and `entrance` for an arrival that eases into the resting position. Adjust `--x`, `--y` and `--scale` to fit the scene. Place a background in a lower layer. The character is registered as pending review and must be reviewed and rights-cleared before compiling the timeline. Approve the motion by watching the rendered scene.

The variants are transparent illustrations with whole-body motion. Independent limb gestures and speech require separate rig parts and mouth shapes.


Register character parts as separate transparent image assets. Keep the background as the lowest layer and assign increasing z_index values to the parts. Add ordered keyframes to each part asset:

    [
      {"time": 0, "x": 0.42, "y": 0.68, "rotation": -8},
      {"time": 1.2, "x": 0.48, "y": 0.62, "rotation": 12},
      {"time": 2.4, "x": 0.42, "y": 0.68, "rotation": -8}
    ]

Keyframe time is relative to the shot. Position is normalized from 0 to 1; rotation is in degrees. Each part rotates around the centre of its image canvas, so pad the source artwork around the intended joint. This is a basic cutout rig, not a full skeletal system with inverse kinematics, automatic joint detection or deformable meshes.

## 3D scenes with Blender

### Editable 3D mascot

In Blender 4.2 or newer, choose any of the same six role IDs to build a stylised 3D version:

    blender -b --factory-startup --python-exit-code 1 --python scripts/create_mascot_3d.py -- --character presenter --output projects/demo/mascot.blend --seconds 4

The result contains volumetric geometry, control objects for the torso, head, shoulders and elbows, and an editable gesture. Reposition the camera, adjust the control keyframes or combine the character with another Blender scene. The 3D costume and face are modelled interpretations of the flat reference. The mouth animation is a sample, with no audio alignment.

Create and animate a scene in Blender, then render it to MP4:

    python scripts/blender_render.py projects/demo/scene.blend --output projects/demo/assets/scene-3d.mp4 --fps 30 --start-frame 1 --end-frame 180 --width 1920 --height 1080

Register the resulting MP4 as a video asset and include it in the edit timeline. Blender must be installed locally. The adapter renders an authored .blend scene; it does not create a model, rig, materials, lighting or camera automatically.


## Captions from approved narration

Create an SRT or WebVTT sidecar from the narration and shot timing stored in the compiled timeline:

    python scripts/captions.py projects/demo/timeline.json --output projects/demo/exports/captions.srt
    python scripts/captions.py projects/demo/timeline.json --output projects/demo/exports/captions.vtt

Captions follow shot boundaries and wrap narration text into readable lines. This is not speech recognition or word-level alignment; local_ai_media.py provides a separate optional speech recognition command. Review timing against the final voice track before publication.

## Loudness mastering

Run two-pass EBU R128 loudness normalisation on the first audio stream, preserving the video stream when present:

    python scripts/loudness_master.py projects/demo/exports/final.mp4 --output projects/demo/exports/final-mastered.mp4

Defaults are -14 LUFS integrated loudness, -1 dBTP true peak and 11 LU loudness range. Adjust targets for the destination and programme. The utility does not replace critical listening, dialogue editing or a broadcast compliance review.

## 2D movement library

Install Pillow (python -m pip install Pillow) and FFmpeg. Run python scripts/motion_library.py --list for the supported role IDs and Portuguese actions. Copy examples/mascot-motion.json into your project and edit its timeline in seconds. From the skill root run

    python scripts/motion_library.py --plan examples/mascot-motion.json --voice projects/demo/voice.wav --project-root projects/demo --asset-id presenter01 --shot-id intro-SH001

Use a new asset ID per shot. The transparent QTRLE MOV is a silent foreground for the existing asset-manifest.json. Register the narration separately at the same start time. Review rights, add a background below the character, approve and compile the timeline as usual. Use a directional pan and layers at different depths for parallax.

Each clip has action, start and duration. Overlap different body channels. Optional speed (0.1–5) changes cycle rate or one-shot progress, intensity (0–1) scales the contribution and blend controls fade time in seconds for temporary gestures. Slower one-shot actions can stop partway. Sitting, falling, raising hands, grabbing and exiting hold their state until a corresponding reverse action. Use pausa for a pose hold. Target tracking interpolates manually keyed [local seconds, x, y] points on a normalized canvas. The arm and leg solver uses two rigid links. Props are illustrative. Timing, flexion and delayed backpack movement approximate anticipation, stretch and follow-through.

With a voice file, falar, explicar and apresentar open the mouth according to frame-level amplitude. Use a clean isolated voice file aligned to the shot. For manually timed articulation add a top-level visemes array such as [[1,"A"],[1.18,"M"],[1.3,"O"],[1.55,"rest"]]. Each cue overrides amplitude until the next one. Without audio or cues the mouth follows a demonstration cycle. This version has no automatic phoneme recognition or object detector.


### Seleccionar os seis personagens em português

O comando `scripts/add_character.py` aceita também os nomes em português, encaminhando cada um para o ficheiro WebP correspondente já existente em `assets/characters`:

| Nome no comando | Personagem interno | Ficheiro utilizado |
|---|---|---|
| `astronauta` | `astronaut` | `assets/characters/astronaut.webp` |
| `cientista` | `researcher` | `assets/characters/researcher.webp` |
| `explorador` | `ecologist` | `assets/characters/ecologist.webp` |
| `guia` | `presenter` | `assets/characters/presenter.webp` |
| `leitor` | `archivist` | `assets/characters/archivist.webp` |
| `tecnico` | `maker` | `assets/characters/maker.webp` |

Exemplo:

```bash
python scripts/add_character.py --project-root projects/demo --manifest projects/demo/asset-manifest.json --character explorador --asset-id explorador-001 --shot-id cena-001 --duration 4 --motion emphasis
```

Os nomes em português são aliases de interface: reutilizam os seis ficheiros existentes, sem duplicar imagens nem alterar os IDs internos dos personagens. Cada registo continua pendente de revisão antes de entrar na timeline.
