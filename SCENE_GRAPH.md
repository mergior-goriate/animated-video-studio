# Scene Graph and declarative scene engine

The scene graph is the authoring layer for composing visual, character, text, camera and audio nodes. It compiles to the existing render-timeline contract; it does not replace the FFmpeg compositor, Whiteboard renderer, character tools or Blender adapter.

## Compile

Register media with scripts/asset_manager.py, complete rights and editorial review, and ensure every referenced asset is approved in asset-manifest.json. The compiler verifies each asset's provenance fields, SHA-256, file size, media kind, approval state and usage-rights status. Then run:

    python scripts/scene_graph.py examples/scene-graph.json --assets projects/demo/asset-manifest.json --project-root projects/demo --output projects/demo/scene-timeline.json

Render the compiled timeline using the existing renderer:

    python scripts/render_timeline.py projects/demo/scene-timeline.json --project-root projects/demo --output projects/demo/exports/scene.mp4 --profile youtube-1080p

The example paths are illustrative. Copy the JSON into a project and update media paths to files that exist inside that project. Compilation does not render media, call providers, spend credits, upload or publish.

## Graph model

Each scene has a stable scene_id, duration, an explicit approval status of approved and an ordered collection of nodes. Pending scenes are blocked. Node IDs are unique within a scene. Supported types:

- group: hierarchy and inherited static transform.
- image, video, svg: visual assets consumed by the current renderer.
- text: text combined into the existing screen-text overlay.
- audio: narration, music, sound effect or ambience track.
- camera: one camera movement directive per scene.

A node can define parent, z_index, transform and keyframes. Parent references must resolve to a group in the same scene. Cycles, duplicate IDs, invalid media paths, unsupported node types, invalid keyframes and invalid audio roles are rejected. Group transforms are static; animate the child nodes.

## Transform and animation

Transforms use normalized scene coordinates (x, y in 0–1), uniform scale (0.05–4), opacity (0–1) and rotation in degrees. Group position, scale, opacity and rotation are inherited by child nodes. Keyframes are shot-relative and support linear, ease_in, ease_out and ease_in_out. Eased segments are baked into linear samples for compatibility with the current FFmpeg renderer (maximum 100 keyframes per rendered layer).

The renderer currently animates position and rotation. Scale and opacity are static per layer; text styling and independent text animation are not yet represented by the existing compositor. Use pre-rendered transparent image/SVG layers for styled typography and graphic elements. SVG vector layers use the existing whiteboard_draw pipeline.

## Validation and safety

Every scene must be explicitly approved, and every media node must reference an approved asset_id in the asset manifest. The asset manager verifies project-relative paths, current file hashes, file sizes, provenance, reviewer and rights metadata. The compiler does not overwrite its output. The renderer retains its existing no-overwrite default and checks that exports do not replace source assets. Keep approval, asset provenance and rights review in the existing asset manager and timeline builder before production renders.
