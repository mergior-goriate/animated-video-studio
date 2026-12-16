# Style-to-Render Bridge (SRB)

The SRB connects Style Engineering Engine (SEE) profiles to the existing Blender renderer. It is an adapter, not a second animation engine.

## First supported Blender treatment

The initial adapter targets Blender 4.2+ Eevee Next and applies two executable treatments to an existing .blend scene:

- Cel-style tonal bands: duplicates eligible mesh materials, retains their Principled shader and upstream texture graph, then routes the lit shader through Shader to RGB, a stepped Color Ramp and Emission.
- Silhouette contours: adds a named Solidify modifier and a dark backface-culled ink material to eligible mesh objects. Thickness is derived from the profile outline_width_ratio and object dimensions.

Original material datablocks remain intact. The source .blend is never overwritten. The bridge creates a separate styled project and skips materials without a Principled BSDF/output pair. It does not alter object transforms, mesh data, rigs, keyframes, camera animation, frame range or scene timing.

## Usage

Dry run first; no Blender process or file writes:

    python scripts/blender_style_bridge.py projects/demo/mascot.blend --profile classic-cel-3d

Apply to a new copy:

    python scripts/blender_style_bridge.py projects/demo/mascot.blend --profile classic-cel-3d --output projects/demo/mascot-cel.blend --apply

Render the styled copy with the existing renderer:

    python scripts/blender_render.py projects/demo/mascot-cel.blend --output projects/demo/mascot-cel.mp4 --fps 24 --start-frame 1 --end-frame 96

Blender must be installed locally. The output path must be new. Rendering is separate and is never triggered by applying a profile.

## Current limits

- Supports mesh materials with a Principled BSDF and Material Output. Other shader types are skipped.
- Shader to RGB requires Eevee Next; the adapter sets the scene engine to BLENDER_EEVEE_NEXT.
- The outline is a Solidify-based inverted hull. Thin surfaces, open meshes, intersecting geometry and unusual normals require manual review.
- Existing lights are not repositioned or re-energised. Lighting language and edge-light hints remain advisory.
- Character identity, facial acting and prop continuity remain governed by approved assets, rigs and animation. The bridge does not generate expressions or modify motion.
- A rendered preview and visual inspection are required. No pixel-level reference match is claimed.

## Safety and validation

The default command is dry-run. --apply is required to write a new .blend copy. Existing outputs and the source scene are protected. Run python -m unittest discover -s tests -v. Blender integration tests require an installed Blender executable and a suitable test scene; pure Python tests validate configuration and overwrite safeguards.
