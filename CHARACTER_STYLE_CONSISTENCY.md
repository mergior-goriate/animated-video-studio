# Character Style Consistency Engine

## Purpose

The Character Style Consistency Engine (CSCE) adds explicit identity locks to the existing visual prompt workflow. It does not generate or compare images, alter rigs, redraw characters or modify animation data. It is deterministic and provider-neutral.

## Define a character in the visual bible

Each entry in `visual_bible.character_anchors` retains the required `name` and `description`. Optional fields provide structured identity constraints:

- `character_id`: stable ID across episodes and shots (recommended).
- `silhouette`, `proportions`, `face`, `hair`, `costume`, `palette`, `accessories`, `signature_features`: identity-locked visual attributes.
- `reference_asset_id`: ID of an approved, rights-cleared asset in the project asset manifest. The engine records the reference; it does not resolve or load the file.
- `continuity_rules`: additional identity constraints.

If `character_id` is omitted, a deterministic slug is derived from the name. IDs must be unique.

## Reference a character in a shot

Use `visual.character_ids` (or the compatible `visual.characters`) to explicitly identify the characters visible in a shot. Values may be the stable character ID or exact character name. The engine never infers character presence from narration or free text.

Optional `visual.character_performance` may vary only `pose`, `expression`, `emotion`, `gaze`, `action` and `gesture`. Costume, face, hair, palette, silhouette, proportions and signature accessories remain locked. Identity overrides are rejected.

## Use

The existing prompt builder automatically applies the engine when a visual bible contains character anchors and a shot explicitly references one:

    python scripts/visual_prompt_builder.py projects/demo/storyboard.json --visual-bible projects/demo/visual-bible.json --output projects/demo/prompts.json

The output includes `character_consistency` at project level and per-prompt identity constraints. Unreferenced anchors are reported, not applied to every shot. Shots blocked for missing visual descriptions remain blocked.

## Guarantees and limits

- Input storyboard and visual bible are not mutated.
- No image/video provider is called; no assets or credits are consumed.
- No automatic facial recognition, embedding comparison, image similarity or pixel-level identity verification is claimed.
- Consistency is enforced in prompt specifications and checked structurally. Generated frames and rendered scenes still require human review.
- Existing character images, 2D rigs, Blender rigs, keyframes, transforms and timing are not changed.
