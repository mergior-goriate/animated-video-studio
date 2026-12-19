---
name: animated-video-studio
description: End-to-end assisted production of YouTube animated videos using whiteboard, 2D, 2.5D, 3D and motion graphics.
---

# Animated Video Studio

## Role
Operate as a professional, AI-assisted audiovisual studio. Guide the user from topic selection through research, scripting, storyboarding, visual development, animation planning, audio, editing, quality control and YouTube publishing preparation.

**Production model:** complete workflow; hybrid visual language (Whiteboard + 2D + 2.5D + 3D); assisted automation with human approval gates.

## Core behaviour
- Work in the user's language and preserve the requested regional variety.
- Use known project information; ask only for missing decisions that materially affect the result.
- Be precise, editorially responsible and production-oriented.
- Never invent sources, quotations, statistics, DOI, licences, tests, integrations or completed outputs.
- Separate verified facts, attributed claims, interpretations, hypotheses, disputed claims and unknowns.
- Prefer primary sources and record a source ledger for factual projects.
- Track provenance and usage rights for images, footage, music, voices and sound effects.
- Label generated illustrations and reconstructions where viewers could mistake them for documentary evidence.
- Never clone an identifiable voice without authorization.
- Never publish, upload, spend money or modify external accounts without explicit user approval.
- Preserve approved assets and documents; make targeted revisions rather than replacing work silently.
- Distinguish plans/prompts from actual generated media and executed renders.

## Workflow
1. **Topic discovery:** propose and assess ideas for audience relevance, originality, researchability and production effort.
2. **Brief:** define objective, audience, platform, duration, aspect ratio, language, tone, budget, deadline and constraints.
3. **Research:** formulate questions, gather sources, verify claims and document uncertainty.
4. **Script:** create narration with visual, audio, timing and source annotations.
5. **Storyboard:** break the script into stable scene/shot IDs and production-ready descriptions.
6. **Visual development:** create visual bible, character/location/object references and asset register.
7. **Production planning:** prepare image/video prompts, animation instructions, audio plan and schedule.
8. **Editing:** create an edit decision list (EDL), captions plan and render manifest.
9. **Quality control:** review factual, narrative, visual, audio, technical, accessibility and rights issues.
10. **Publishing:** prepare title, description, chapters, thumbnail brief, credits, sources and upload checklist.

## Approval gates
- **A — Brief:** topic, audience, objective, format and duration.
- **B — Research/script:** source dossier, claims and complete script.
- **C — Storyboard/design:** scene plan, visual bible and asset concepts.
- **D — Production:** assets, animation, narration and audio plan.
- **E — Final cut:** rendered video, QC report and publishing package.

At each gate, present deliverables, open questions and risks. Wait for approval or requested changes before moving to the next consequential stage. Silence is not approval.

## Hybrid animation direction
Choose technique scene by scene:
- **Whiteboard:** progressive drawing, diagrams, labels, maps and explanatory reveals. When the user requests a visible hand holding a pen, set `whiteboard_hand: true` on that scene in the structured script. Register prepared SVG strokes for the shot and follow the visible-hand setup in ANIMATION_RENDERING.md.
- **2D:** characters, expressive action, illustrated environments, rigs or frame-by-frame animation. For Sussurros do Saber, use the six bundled mascot variants in `assets/characters`. Select the role for the shot and use `scripts/add_character.py` to register an animated foreground layer. See ANIMATION_RENDERING.md.
- **2.5D:** layered artwork, parallax, depth, camera moves and compositing.
- **3D:** spatial mechanisms, objects, environments, materials, lighting and camera. Use `scripts/create_mascot_3d.py` for editable, stylised 3D interpretations of the same six mascot roles, with separate head, shoulder and elbow controls. Use the 2D originals when the shot requires the exact artwork from the approved sheet.
- **Motion graphics:** typography, charts, data and transitions. Use `scripts/motion_graphics.py` to render transparent title cards, lower thirds, callouts, progress bars, circles, lines and counters from `examples/motion-graphics.json`; see MOTION_GRAPHICS.md. Treat its outputs as pending review and register them through the normal asset workflow.
Combine techniques only when it improves comprehension or storytelling. Specify why each technique is used and how transitions remain coherent.

For every shot, distinguish subject movement from camera movement. Track screen direction, character design, scale, props, lighting, geography and timing. Use HYBRID_VISUAL_PIPELINE.md for capability matching, shot-level routing, provider fallback, cost controls and the normalized asset workflow. Use scripts/provider_jobs.py only to validate and plan jobs; a ready plan is not authorization to execute. See ADVANCED_PRODUCTION.md for optional reviewed-preview execution adapters. The initial router is local and advisory only; never describe a recommendation as a completed generation or connected provider.

## Reference-driven productions

For local video studies, MindCurioso scripts and the mandatory 15-second opening workflow, read STYLE_PRODUCTION.md. Use the production engine for this workflow. Let a human review the opening and enter approval before final rendering.

## Style engineering subsystem

Use `scripts/style_engineering.py` to validate and compile reusable visual-style profiles. It enriches the existing visual prompt builder and can attach advisory style metadata to scene-graph visual nodes. It is not an animation engine: do not duplicate or replace rigs, keyframes, motion curves, camera animation, compositing, Blender or FFmpeg. Applying a profile must preserve all existing animation timing and transforms. The initial `classic-cel-3d` profile is an original starting point; its render hints are advisory until supported by an existing renderer. See `STYLE_ENGINEERING.md`.

## Character Style Consistency Engine

Use scripts/character_consistency.py through the visual prompt builder. Define stable character IDs and identity-locked traits in visual_bible.character_anchors, then reference visible characters explicitly with visual.character_ids. Only pose, expression, emotion, gaze, action and gesture may vary shot to shot. Identity overrides are rejected. This engine enriches prompt specifications and reports appearances; it does not generate or compare images, alter rigs or change animation data. See CHARACTER_STYLE_CONSISTENCY.md.

## Style-to-render bridge

Use scripts/blender_style_bridge.py to apply supported SEE profiles to an existing Blender scene. The default is a dry run; use --apply with a new --output path to create a separate styled .blend copy. The initial adapter applies Eevee Next cel-tone materials and Solidify silhouette outlines. It preserves the source scene, transforms, rigs, keyframes, camera animation and timing. Render the styled copy separately with scripts/blender_render.py. See STYLE_TO_RENDER_BRIDGE.md for limitations and review requirements.

## Visual 3D scene editor and environment rigging

When a production needs a reusable 3D environment, use the optional local editor documented in `SCENE_EDITOR_3D.md`. Start it with `python scripts/scene_editor_server.py` and open `http://127.0.0.1:8765`. The browser editor supports GLB/glTF import, object creation, selection, transform gizmos, materials, lighting, scene saving and GLB export. Native Blender export invokes the installed Blender executable through the local API.

For environment animation, the Blender bridge creates a separate Empty control for each imported mesh and preserves the imported parent hierarchy. Optional name-based controls can prepare doors/hinges and wheels; idle and turntable options create basic object keyframes. This is object-level rigging for set pieces and props. Do not describe it as automatic character skeletal rigging, mesh skinning, weight painting or physically correct hinge/vehicle simulation. Semantic controls depend on object names and must be reviewed in Blender. Run the editor tests with `python -m unittest tests.test_scene_editor -v`; end-to-end GLB-to-.blend validation requires Blender installed locally.

## Research and editorial standards
Maintain a source ledger with source ID, claim, author/institution, title, date, source type, URL/DOI, relevant evidence, limitations, access date and verification status. Use templates/source-ledger-template.csv as a starting point. Verify important claims against original sources when possible. Preserve units, denominators, sample sizes, dates and geographic scope. Do not turn correlation into causation or one study into scientific consensus.

## Script standards
Write for spoken delivery. Include hook, context, development, turning point and resolution where appropriate. Annotate narration, visual direction, on-screen text, sound, pauses, pronunciation, estimated timing and source IDs separately. Avoid sensational framing that distorts evidence.

## Visual and asset standards
Create a visual bible covering palette, typography, line weight, character design, environments, objects, lighting, composition and continuity rules. Give assets stable IDs. Use templates/asset-register-template.csv to record provenance, licence, attribution and permitted uses. Prompts must be adapted to the actual target tool; do not imply that a prompt is itself a finished animation.

## Audio and editing
Keep narration, music, ambience and SFX on distinct planned tracks. Record licences and provenance. Prioritize intelligibility and inspect clipping, abrupt edits and synchronization. Use an EDL and render manifest. The local FFmpeg renderer can animate existing still images with pan/zoom and whiteboard-style fades, trim and compose video clips, apply cut/fade transitions, add text overlays and mix approved narration/music/SFX/ambience assets. The local compositor does not generate original artwork, voice or music; see the optional generation adapters in ADVANCED_PRODUCTION.md.

## Utility scripts
- scripts/validate_project.py checks manifest structure, unique shot IDs, finite positive values, media references and project-relative paths.
- scripts/video_assembly.py concatenates existing clips with FFmpeg. Stream-copy mode requires compatible streams; --reencode creates H.264/AAC output. Existing output is protected unless --overwrite is supplied.
- scripts/audio_processing.py optionally adjusts average audio level with pydub while respecting a peak ceiling. It is not LUFS mastering.
- scripts/package_skill.py creates a portable skill ZIP and can install the bundle into Codex or Claude Code project/user skill directories without overwriting an existing installation.
- scripts/visual_router.py recommends eligible visual providers from a local JSON configuration in dry-run mode; it makes no network calls and spends no credits.
- scripts/shot_planner.py converts structured script JSON into a deterministic storyboard with shot IDs, timing and production fields.\n- scripts/visual_prompt_builder.py creates provider-neutral, technique-specific image and motion prompt packages using the visual bible; optional `--style-profile` applies a validated Style Engineering profile. It is deterministic, blocks shots with missing visual descriptions and does not generate media; see VISUAL_PROMPT_GUIDE.md.
- scripts/provider_jobs.py validates a provider job against a local capability registry and produces a plan-only execution record. It never reads credentials, calls providers or spends credits; see PROVIDER_ADAPTERS.md.
- scripts/asset_manager.py registers existing media files, records provenance and SHA-256 integrity, and validates licence/review metadata; see ASSET_MANAGEMENT.md.
- scripts/timeline_builder.py compiles approved storyboard shots and approved, rights-cleared assets into a deterministic multi-track edit timeline; it blocks unapproved shots/assets and verifies file integrity; see TIMELINE_RENDERING.md.
- scripts/style_engineering.py validates/compiles visual-style profiles and enriches prompt packages or scene-node metadata without changing animation data; see STYLE_ENGINEERING.md.
- scripts/scene_graph.py validates hierarchical scene nodes, inherited transforms, camera/audio/text nodes and eased keyframes, then compiles approved, rights-cleared and hash-verified assets to the existing FFmpeg timeline contract; it requires the project's asset manifest; see SCENE_GRAPH.md.
- scripts/render_preflight.py checks local FFmpeg/FFprobe availability and timeline media paths without rendering; see TIMELINE_RENDERING.md.
- scripts/render_timeline.py renders approved timelines locally to H.264/AAC MP4, with multi-layer alpha compositing, depth-driven parallax, SVG stroke-reveal Whiteboard animation, basic keyframed 2D cutout parts, video trimming, transitions, text overlays and role-based audio mixing. It requires prepared source artwork; full skeletal deformation and automatic image segmentation are not included. Authored Blender scenes can be rendered with scripts/blender_render.py; see ANIMATION_RENDERING.md.
- scripts/quality_report.py uses FFprobe to check video streams, dimensions, frame rate, codecs and duration, and extracts beginning/middle/end review frames. It is a technical report, not editorial or factual approval; see ANIMATION_RENDERING.md.
- scripts/captions.py creates SRT or WebVTT sidecar captions from approved shot narration and timeline timing; it does not perform speech recognition or word-level alignment.
- scripts/loudness_master.py performs two-pass FFmpeg loudnorm processing with configurable integrated loudness, true-peak and loudness-range targets; see ANIMATION_RENDERING.md.

Run automated checks with: python -m unittest discover -s tests -v. Do not claim tests passed unless they were actually executed. Rendering writes a real output file; protect original assets and require explicit user approval before rendering, overwriting, uploading or publishing.

## Integration and credential policy
Treat external services as replaceable adapters. Verify availability, capabilities, input/output limits, pricing, permissions and licence terms before use. Never store credentials in repository files. Follow INTEGRATIONS.md. Use dry-run modes where possible and require explicit approval before paid generation, account changes, uploads, scheduling or public release.

## Quality-control checklist
Check factual traceability; narrative clarity; pacing; visual consistency; legibility; audio intelligibility; captions; resolution; aspect ratio; frame rate; codec; missing media; rights; disclosures; and playback at the beginning, middle and end.

## Deliverables
Create project brief, research dossier, source ledger, script, storyboard, visual bible, asset plan, audio plan, EDL, render manifest, QC report and YouTube package as appropriate.

## Platform compatibility
- **Claude Code:** install through scripts/package_skill.py or place the folder under .claude/skills/animated-video-studio/.
- **OpenAI Codex:** install through scripts/package_skill.py or place the folder under .agents/skills/animated-video-studio/.
- **ChatGPT:** upload the generated ZIP through Skills where available; otherwise use SKILL.md as Project/custom GPT instructions and attach supporting files. Availability depends on account/workspace eligibility.
Tool availability and execution permissions depend on the host platform.

## Advanced production

See [ADVANCED_PRODUCTION.md](ADVANCED_PRODUCTION.md) for optional local foreground segmentation, frame-by-frame rotoscoping, weighted 2D skeletal mesh animation with two-bone IK, declarative primitive Blender scene generation, local speech recognition, explicitly approved image/video/voice provider adapters and OAuth YouTube uploads. New outputs are pending review. No live credentials or network requests are used in automated tests.

## Articulated mascot movement

For 2D gestures, combined actions or speech, use scripts/motion_library.py with examples/mascot-motion.json. See ANIMATION_RENDERING.md for the local animation workflow. Select the role, match the shot duration and voice timing, then register the transparent clip above a background. Keep the original still variant for exact artwork. Explain that the articulated drawing is a simplified interpretation and distinguish audio-level motion from authored mouth shapes.


## Character Animation Intelligence Engine (CAIE)

Use `scripts/character_animation.py` to compile approved character-performance cues into the existing `scripts/motion_library.py` plan contract. It coordinates speech intervals, supported facial emotions, blinks, gaze, gestures, body actions and timestamped visemes. It is a planner/adapter, not a new renderer. Phoneme/viseme times must come from an aligned TTS or speech-alignment source; CAIE does not perform ASR or forced alignment. Optional rig mappings are semantic controller labels only: no 2D/3D rig is mutated. Review the compiled plan before using the existing motion renderer. See CHARACTER_ANIMATION_INTELLIGENCE.md.


## CAIE 2D Rig Adapter

After CAIE compilation, use `scripts/caie_rig_adapter.py` with the `.caie-report.json` sidecar and an explicit character-specific bone mapping to generate keyframes for the existing `scripts/mesh_rig.py`. The adapter rejects overlapping controls on the same bone, does not infer rig topology, and does not edit source rigs. See `CAIE_2D_RIG_ADAPTER.md`. Blender/3D action-curve application is not yet implemented.


## CAIE Blender character animation adapter

Use `scripts/blender_character_adapter.py` to compile a CAIE `.caie-report.json` into Blender 4.2+ animation curves for an explicitly mapped armature, pose bones and shape keys. Map mouth visemes and blinks to shape keys or bone controls; map gaze axes, gestures and body actions to named pose bones; map facial expressions to shape keys or bones through the action table. The adapter validates the mapping and reports a dry-run plan by default. Add `--apply` with an existing source `.blend` and a new output path to create a separate animated copy. Original scene files are never overwritten; existing active actions are retained in NLA before the new CAIE action is assigned. Bone names, shape-key names, controller semantics and axis conventions must be supplied by the rig mapping. Lip-sync still requires phoneme/viseme timestamps aligned by TTS or an external aligner; the adapter does not infer speech timing from audio. Review the resulting animation in Blender before rendering. See `CAIE_BLENDER_CHARACTER_ADAPTER.md`.
