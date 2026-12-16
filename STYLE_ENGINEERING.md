# Style Engineering Engine (SEE)

## Purpose and boundary

The Style Engineering Engine is a **style specification and consistency subsystem** inside Animated Video Studio. It is not a renderer, rig, timeline, compositor or second animation engine.

It converts reusable style profiles into validated visual directives, render hints, continuity constraints and review checks. Existing AVS systems remain responsible for scene graphs, rigs, keyframes, motion curves, camera animation, compositing, Blender/FFmpeg rendering and final assembly.

## Architecture

1. **Style profile:** JSON specification for rendering, palette, lighting, character design, camera language, acting and continuity.
2. **Validator/compiler:** validates profiles and compiles provider-neutral directives.
3. **Prompt integration:** enriches `visual_prompt_builder.py` output without replacing storyboard descriptions or motion instructions.
4. **Scene metadata adapter:** attaches profile IDs and render hints to visual nodes without changing transforms, keyframes, rig data or timing.
5. **Existing AVS renderers:** remain the only animation/rendering engines. Hints are advisory until a renderer explicitly supports them.
6. **Review gate:** checks character identity, palette, lighting, line treatment, facial readability, contacts, props and continuity.

## Commands

```bash
python scripts/style_engineering.py --profile classic-cel-3d --list
python scripts/style_engineering.py --profile classic-cel-3d --validate-only
python scripts/style_engineering.py --profile classic-cel-3d
```

Integrate a storyboard through the existing prompt pipeline:

```bash
python scripts/style_engineering.py --profile classic-cel-3d \
  --storyboard projects/demo/storyboard.json \
  --visual-bible examples/visual-bible.json \
  --output projects/demo/storyboard-style-prompts.json
```

The scene graph compiler also accepts `--style-profile profiles/styles/classic-cel-3d.json` and carries the style metadata into the existing timeline contract without altering transforms or keyframes.

The existing prompt builder also accepts `--style-profile`:

```bash
python scripts/visual_prompt_builder.py projects/demo/storyboard.json \
  --visual-bible examples/visual-bible.json \
  --style-profile profiles/styles/classic-cel-3d.json \
  --output projects/demo/storyboard-prompts.json
```

## Profile contract

Schema `1.0`: `rendering`, `palette` (#RRGGBB), `lighting`, `character`, `camera`, `acting`, `continuity`, bounded `render_hints`, `negative_constraints`, `motion_constraints` and `review_checks`. Shot overrides are limited to palette, lighting, framing and linework. They cannot override timing, keyframes, rigs, transforms or motion curves.

## Safeguards and non-goals

- No media generation, network calls, paid credits or provider selection.
- No source storyboard, approved asset or animation-data mutation.
- No replacement of Blender, FFmpeg, timeline rendering, scene graph or motion library.
- No automatic style transfer or claim of pixel-level replication.
- Enriched prompts require human approval.
- Render hints remain advisory until explicitly implemented by an existing renderer.

## Reference and licensing

The design uses broad, publicly described workflow concepts from [99phx/estilo-zelva](https://github.com/99phx/estilo-zelva): style references, character/face continuity, acting and gaze, camera/light direction and iterative visual review.

The source repository's LICENSE states that no copying, modification or redistribution permission has been granted. This subsystem is an independent implementation and does **not** import or redistribute source code, assets, sample scenes, measurement tables, CSVs or bundled examples. The profile is newly authored and should be calibrated against references the user is authorized to use.

## Tests

```bash
python -m unittest tests.test_style_engineering -v
python -m unittest discover -s tests -v
```
