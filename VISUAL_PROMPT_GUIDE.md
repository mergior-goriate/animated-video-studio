# Visual prompt package guide

## Purpose

`scripts/visual_prompt_builder.py` converts a reviewed storyboard into provider-neutral prompt packages. It does not call a language model, image model, video model or external API. It does not create images or video.

## Command

```bash
python scripts/visual_prompt_builder.py projects/demo/storyboard.json \
  --visual-bible examples/visual-bible.json \
  --output projects/demo/storyboard-prompts.json
```

The source storyboard is read-only. The output is written to a separate path. Use `--strict` to return exit code 3 if one or more shots lack a visual description.

## Visual bible fields

- `style_anchor`: project-wide visual identity.
- `aspect_ratio`: target composition ratio, for example `16:9`.
- `palette`: controlled colour palette.
- `visual_rules`: rules that apply to every shot.
- `character_anchors`: objects with `name` and `description` for recurring characters.
- `recurring_assets`: objects with `name` and `description` for recurring props, motifs or environments.
- `global_negative_prompt`: exclusions applied to every prompt package.

See `examples/visual-bible.json`.

## Per-shot output

Each described shot receives:
- `image_prompt`: composition and still-image direction.
- `motion_prompt`: action, camera and transition direction.
- `negative_prompt`: technique-specific and project-wide exclusions.
- `continuity_constraints`: shared style, palette, character and asset rules.
- `exact_overlay_text`: exact supplied on-screen text, kept separate from image rendering.
- `human_approval_required`: always true.
- `provider` and `target_adapter`: null until a provider adapter is selected.

## Supported visual techniques

- `whiteboard`: progressive drawing and legible line-art reveals.
- `2d`: stable character models, silhouettes, poses and controlled animation.
- `2.5d`: depth-separated layers and restrained parallax.
- `3d`: coherent geometry, materials, lighting and spatial movement.
- `motion_graphics`: typography, data and layout fidelity.
- `mixed`: intentional combination of techniques with a coherent style.

## Editorial and technical limits

The builder will not infer a missing visual concept from narration. Add a concrete `visual.description` to the storyboard first. The generated text is a starting specification; adapt it to the selected provider's syntax and limits. Check current provider documentation, cost, regional access, data handling and commercial-use terms before generation. Review character identity, factual accuracy, text, continuity and rights before approving any asset.
