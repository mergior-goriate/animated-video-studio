# Animated Video Studio

Professional, assisted production workflow for YouTube videos combining Whiteboard Animation, 2D, 2.5D, 3D and Motion Graphics.

## What it does

Animated Video Studio coordinates the production process:
- topic discovery and project briefing;
- source-based research and fact-checking;
- narration and script development;
- shot-level storyboards;
- visual bibles and asset registers;
- prompts and animation instructions;
- narration, music and sound planning;
- edit decision lists and render manifests;
- technical/editorial quality control;
- YouTube metadata and upload preparation.

It is an orchestration skill with local FFmpeg rendering for approved image, video and audio assets. It supports prepared layered 2D/2.5D composition, vector Whiteboard reveals and basic cutout animation. Authored 3D scenes require Blender; generative image, video and voice creation still require compatible providers. A prompt or production plan is not itself a rendered video.


## Visual 3D scene editor

A local Three.js editor is available for building and preparing environments before Blender rendering. It supports primitive and prop creation, GLB/glTF import, viewport selection, translate/rotate/scale gizmos, numeric transforms, material controls, lighting, JSON+GLB project saving and native Blender export.

Start the local editor from the repository root:

    python scripts/scene_editor_server.py

Open http://127.0.0.1:8765. The service binds to localhost. Python 3.10+ is required; Blender is required for the native `.blend` export. Set `BLENDER_BIN` if Blender is not on PATH. Read [SCENE_EDITOR_3D.md](SCENE_EDITOR_3D.md) for setup, outputs, tests and rigging limitations.

The Blender bridge creates independent Empty controllers for imported mesh objects, retains object parent hierarchies, and can add name-based door/hinge and wheel controls plus simple idle/turntable keyframes. This is object-level environment rigging, not automatic skeletal skinning or character deformation. Review generated pivots and animation in Blender before production.

## Animated Video Style Engineering & Production

See [the local production guide](STYLE_PRODUCTION.md) for reference sampling, narrative and style reports, optional Sculta props, local voice, reusable sets and the reviewed opening workflow. Run `python scripts/package_skill.py --style` to build the focused skill. The existing default package remains available.

## Start

1. Load SKILL.md in the AI environment you use.
2. Provide a topic or ask the assistant to propose topics.
3. Approve Gate A (brief), then review each later gate.
4. Keep media, source records, licences and exports in a project folder.
5. Use the templates in templates/ to keep production records consistent.

## Install or package

See INSTALLATION.md. To create a portable ZIP for a compatible Skills uploader:

    python scripts/package_skill.py

To install into the current Codex project:

    python scripts/package_skill.py --install codex --scope project --target-root .

The installer supports Claude Code, OpenAI Codex, Google Gemini CLI and Google Antigravity project and user-level skill directories. It refuses to overwrite an existing installation. See COMPATIBILITY.md and INSTALLATION.md for the exact host-specific paths. Gemini web and Google AI Studio use the portable instructions manually where supported; they do not share the local skill installer.

## Requirements

- Python 3.10+ for the utility scripts.
- FFmpeg (with libx264; drawtext is needed for text overlays) for local animation and video rendering.
- FFprobe for technical quality reports.
- Optional CairoSVG and svgpathtools (install requirements-vector.txt) for SVG Whiteboard stroke rendering.
- Optional Blender installation for rendering authored .blend 3D scenes.
- Optional pydub for audio level adjustment: install with pip install -r requirements-optional.txt.

The local renderer animates stills, composes prepared 2D/2.5D layers, reveals authored SVG strokes, animates basic cutout character parts with keyframes, composes video clips, overlays text, mixes registered audio tracks and exports MP4. Authored Blender scenes can be rendered through the optional Blender adapter. It does not generate original artwork, music or voice.

## Validate a project

From the repository root:

    python scripts/validate_project.py path/to/render-manifest.json

The validator checks manifest structure, unique shot IDs, positive durations, video settings, media existence and paths that attempt to escape the project directory.

## Build a storyboard

Create a structured script using `examples/structured-script.json` as a reference, then run:

    python scripts/shot_planner.py examples/structured-script.json --output projects/demo/storyboard.json

The local planner creates one shot per supplied scene, assigns stable shot IDs, calculates cumulative timing and estimates missing durations from narration length and the configured words-per-minute assumption. Explicit durations take precedence. It preserves source IDs and records visual technique, camera, animation and audio directions.

This is a deterministic planning utility, not an AI scriptwriter or prompt generator. It makes no network calls, generates no media and leaves prompts blank for later development and human review. Review shot boundaries and timing before production. See STORYBOARD_FORMAT.md for the input schema.

## Generate visual prompt packages

Use the storyboard produced above and the optional visual bible:

    python scripts/visual_prompt_builder.py projects/demo/storyboard.json --visual-bible examples/visual-bible.json --output projects/demo/storyboard-prompts.json

The builder creates separate image and motion prompts for Whiteboard, 2D, 2.5D, 3D, Motion Graphics and mixed shots. It carries project-wide palette, style rules, character anchors and recurring assets into every prompt, keeps camera direction separate from subject animation, and preserves on-screen text as an exact overlay instruction. Shots without a concrete visual description are blocked rather than guessed.

This is deterministic prompt templating, not LLM inference or media generation. Review all prompt packages before using an image/video provider. The source storyboard is never overwritten. See VISUAL_PROMPT_GUIDE.md.

## Plan a provider generation job

Create a request based on an approved shot and a local provider registry:

    python scripts/provider_jobs.py examples/generation-request.json --registry examples/provider-registry.json --output projects/demo/job-plan.json

The planner checks declared capability, provider enablement, approval state, budget and credential-variable naming. The example is intentionally blocked because the cost is unknown, the provider is disabled and approval is absent. It never reads secret values, contacts a provider, generates media or spends credits. A plan marked ready is only eligible for adapter review, not execution. See PROVIDER_ADAPTERS.md.

## Register and validate media assets

Register an existing project file with its provenance and rights information:

    python scripts/asset_manager.py register --project-root projects/demo --manifest projects/demo/asset-manifest.json --spec projects/demo/asset-record.json

Validate the manifest and confirm that the files have not changed:

    python scripts/asset_manager.py validate --project-root projects/demo --manifest projects/demo/asset-manifest.json

The manager records file size and SHA-256, rejects paths outside the project, prevents duplicate asset IDs and keeps new assets pending human review. It does not verify copyright or licence claims; those must be checked against the original terms. See ASSET_MANAGEMENT.md.

## Build the edit timeline and check render readiness

After every shot and visual asset has been approved, compile the storyboard and asset register:

    python scripts/timeline_builder.py projects/demo/storyboard.json --assets projects/demo/asset-manifest.json --project-root projects/demo --output projects/demo/timeline.json

The builder requires approved shots, approved visual assets and a cleared rights state (verified, public domain or user-owned). It verifies each asset's SHA-256 and file size, then preserves timing, visual direction, camera, animation, transitions, narration and audio cues in a structured timeline. It blocks shots without visual assets or with unapproved/uncleared assets.

Check the local render environment:

    python scripts/render_preflight.py projects/demo/timeline.json --project-root projects/demo --output projects/demo/render-preflight.json

Preflight checks FFmpeg, FFprobe and media paths. Render an approved timeline with:

    python scripts/render_timeline.py projects/demo/timeline.json --project-root projects/demo --output projects/demo/exports/final.mp4 --profile youtube-1080p

The renderer supports image pan/zoom, transparent multi-layer compositing, z-order, normalized position, scale, opacity and depth-driven directional parallax, alongside video trimming, cut/fade transitions, text overlays and role-based audio mixing. Supply separate background, middle-ground and foreground artwork; flattened images are not automatically separated into layers. Prepared cutout rigs and authored Blender rendering are supported; optional advanced mesh and procedural scene tools are described below. See ANIMATION_RENDERING.md and TIMELINE_RENDERING.md.

Generate a technical report and review frames:

    python scripts/quality_report.py projects/demo/exports/final.mp4 --output-dir projects/demo/qc-frames --report projects/demo/qc-report.json --width 1920 --height 1080 --fps 30

## Declarative scene graph

Compose each scene from hierarchical groups, image/video/SVG layers, text, camera and audio nodes. The compiler validates IDs, parent relationships and keyframes, and requires approved, rights-cleared assets with matching SHA-256 and file-size records before producing the timeline consumed by the existing renderer:

    python scripts/scene_graph.py examples/scene-graph.json --assets projects/demo/asset-manifest.json --project-root projects/demo --output projects/demo/scene-timeline.json
    python scripts/render_timeline.py projects/demo/scene-timeline.json --project-root projects/demo --output projects/demo/exports/scene.mp4 --profile youtube-1080p

See SCENE_GRAPH.md for the schema, transform inheritance, easing and current compositor limitations. Scene graph compilation does not generate assets, call providers or publish.

## Assemble clips

    python scripts/video_assembly.py path/to/render-manifest.json

Use --reencode to encode clips to H.264/AAC. Existing output files are not overwritten unless --overwrite is supplied. Stream-copy mode requires compatible input streams. For mixed resolutions, frame rates, codecs or audio layouts, prepare normalized clips or use --reencode and inspect the result.

## Audio level adjustment

    python scripts/audio_processing.py narration.wav --output exports/narration-adjusted.wav

This utility performs a peak-aware average-level adjustment. It is not EBU R128/ITU loudness mastering and should not replace listening tests or a final loudness meter.

## Tests

Run:

    python -m unittest discover -s tests -v
    python -m compileall -q scripts tests

The suite includes manifest and packaging unit tests plus FFmpeg integration tests that generate temporary synthetic clips, assemble them and inspect the result. FFmpeg integration tests are skipped when FFmpeg/FFprobe are unavailable. GitHub Actions installs FFmpeg and runs the suite on Python 3.10–3.13.

## Integrations

See INTEGRATIONS.md for adapter design, credential handling, human approval and publishing boundaries. Provider examples describe categories, not guaranteed or connected services.

## Advanced production

See [ADVANCED_PRODUCTION.md](ADVANCED_PRODUCTION.md) for optional local foreground segmentation, frame-by-frame rotoscoping, weighted 2D skeletal mesh animation with two-bone IK, declarative primitive Blender scene generation, local speech recognition, explicitly approved image/video/voice provider adapters and OAuth YouTube uploads. New outputs are pending review. No live credentials or network requests are used in automated tests.


### Sculta environment builder

Generate editable procedural environments (house, town, village, forest, beach, mountain, school, laboratory or office) with the optional Sculta CLI:

    python scripts/sculta_scene.py forest projects/demo/scenes/forest-01

This produces an editable `.sculta` source, a multi-part `.glb`, a PNG preview and a hash-bearing scene manifest. Add `--blender blender` to create an editable `.blend` with environment objects in a dedicated collection; optionally pass `--character-glb path/to/character.glb` to import a character into a separate collection. See [ANIMATION_RENDERING.md](ANIMATION_RENDERING.md#procedural-3d-environments-with-sculta) for installation, Blender rendering and review steps. The generated meshes are static and ready for later object animation or rigging; Sculta does not create character armatures or automatically rig environments.


## Procedural motion graphics

Generate transparent animated titles, lower thirds, callouts, progress bars, circles, lines and numeric counters from a JSON specification:

```bash
python -m pip install Pillow
python scripts/motion_graphics.py examples/motion-graphics.json --output-dir projects/demo/motion/title-card --mov projects/demo/assets/title-card.mov
```

The renderer exports RGBA PNG frames and a manifest; optional FFmpeg export creates an alpha-channel QuickTime Animation MOV for compositing as a video asset in the existing timeline. Outputs remain pending human review. See [MOTION_GRAPHICS.md](MOTION_GRAPHICS.md) for the schema, validation and limitations.
