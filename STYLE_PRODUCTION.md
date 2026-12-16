# Animated Video Style Engineering & Production

## Audit and scope

At base d3e579f, the style compiler accepts SEE 1.0 profiles and adds advisory metadata. The shot planner, visual prompt builder, asset manager, timeline builder and Scene Graph already handle approved inputs. The FFmpeg renderer handles compositing, depth offsets, easing, SVG sequences and cutouts. CAIE, the six mascot roles and Blender adapters handle authored performance. Local Whisper, ElevenLabs and YouTube adapters have distinct dependencies and consent requirements. The initial Windows tests exposed a WAV MIME alias mismatch. Registered optional fields can also contain null. These cases are covered by the media tests.

This workflow reuses those components. New code samples local files, extracts narrative structure, prepares local speech, renders bounded scenes and binds a human review to the inputs. Use Python 3.10+, FFmpeg with libx264, amix normalize and FFprobe on PATH. FFmpeg 7.1 was used for local testing. Drawtext requires font support.

    python -m pip install -r requirements-analysis.txt
    python -m pip install -r requirements-vector.txt jsonschema
    python -m unittest discover -s tests -p test_style_production.py -v

The second installation is for SVG and schema tests. CairoSVG also needs system Cairo. No paid service or downloaded model is required. Keep projects outside the checkout or under ignored projects/. Outputs, transcripts, cached clips and input manifests may contain private data.

## Study an authorized reference

Copy examples/reference-manifest.json beside the original file. Replace pending_verification with user_owned, verified or public_domain only after rights review. Record the actual licence, attribution and optional HTTPS url. Omit transcript when unavailable. To study a channel, add a top-level channel URL and one entry per authorized local copy with its own url and licence. No network retrieval, scraping, provider or paid calls occur. Link-only inputs cannot yield measurements.

    python scripts/reference_analyzer.py project/references.json project/study --rate 2 --limit 600 --topic "Porque muda a Lua?"
    python scripts/style_engineering.py --profile project/study/ref-01/profile.json --validate-only
    python scripts/scene_library.py observatory project/sky.png --style project/study/ref-01/profile.json

Use a fresh output directory. Each entry yields sampled JPEGs, report.json, profile.json and an optional prompt.txt. index.json compares the videos. Up to 50 videos, 1–8 samples per second and 1–3600 samples per video. A truncated window covers the beginning only. Analysis scales the long edge to at most 320 pixels. Stream statistics and frame measurements describe this sample. Coordinates use the sampled frame. The colour histogram uses 32-level bins per channel. Luma, contrast deviation and HSV saturation use an 8-bit scale. The edge centroid is normalized. Texture uses the standard deviation of the Laplacian.

Cuts use colour histogram and frame differences. Adjacent dips can merge. Optical flow and an affine fit estimate pan, tilt and scale. Moving regions can reflect parallax, a moving prop, an actor or noise. Zoom, tracking, lighting, shadow, technique and depth need visual confirmation. Rapid cuts, low texture, large foregrounds, camera shake and variable frame rates can mislead the estimates. Frame timestamps are sample-grid positions. Confirm a candidate against the source before adding a labelled annotation with basis observed, estimated or ai_inferred. Do not treat a suggested style as measured ground truth.

### Optional local recognition

    python scripts/reference_analyzer.py project/references.json project/study-02 --detector models/yolox --threshold 0.5 --cast-manifest project/asset-manifest.json --cast-id host

Use either option independently or combine them. Supply one trusted, licensed model directory. No model is bundled or fetched.

- For [MobileNet SSD](https://github.com/chuanqi305/MobileNet-SSD/tree/bb17b6c3eef36d80be441ae8e5339be66e8e3b7a), use mobilenet_iter_73000.caffemodel renamed to model.caffemodel, deploy.prototxt and labels.json mapping VOC class numbers as strings to names. Input is BGR at 300 square with mean 127.5 and scale 1/127.5.
- For [OpenCV Zoo YOLOX-S](https://github.com/opencv/opencv_zoo/tree/main/models/object_detection_yolox), rename object_detection_yolox_2022nov.onnx to model.onnx. The loader checks SHA-256 before decoding the model-specific COCO outputs.
- Repeat --cast-id for approved, detailed RGBA cutouts in the asset manifest. Use the same artwork as in the scene. Template matching tolerates a limited range of sizes and rotations. Changes of pose, occlusion and redrawing can break matches.

Review sample boxes and scores. A track proposes continuity by label and overlap across adjacent samples. Cuts reset associations. These observations cannot establish identity. In two short CC0 photo tests both detectors found the cat and YOLOX found the cup. YOLOX also produced false positives on illustration. A separate astronaut template matched 19 of 30 sampled frames in one animated opening. This count only describes that clip.

For local speech, --language pt supplies a language hint to --whisper. Review the transcript against the audio. The Portuguese smoke test used faster-whisper 1.2.1, CTranslate2 4.6.0 and setuptools 80.9.0 for pkg_resources. Tiny confused similar words.

## Write an original story

Supply UTF-8 prose or SRT. With --whisper DIR the existing CPU transcription adapter uses a trusted local model if a transcript is absent. See ADVANCED_PRODUCTION.md. Audio transcription covers the source, even if frame sampling stops earlier. Review generated subtitles. English and Portuguese keyword rules tag possible hooks, questions, mystery, suspense, reveals, surprise, ending and CTA. Only timed subtitles yield pace estimates. No transcript means no story claims. The prompt uses aggregate devices, excludes source text and does not call an LLM.

Use the host assistant to write a new script based on independent research. See templates/style-review.md and examples/structured-script.json. Example request follows.

> Escreve um guião original do MindCurioso sobre as fases da Lua. Abre com uma pergunta de observação, usa uma demonstração com uma bola e uma lanterna e termina com uma previsão verificável. Inclui fontes, cenas, narração, texto no ecrã e instruções distintas para personagem e câmara. Não reutilizes frases, personagens ou sequências do vídeo estudado.

    python scripts/shot_planner.py project/script.json --output project/storyboard.json
    python scripts/visual_prompt_builder.py project/storyboard.json --style-profile project/study/ref-01/profile.json --output project/prompts.json

Review factual claims and all shots. Schemas under schemas/ cover the reference input, sampled report, generated study profile and storyboard fields. The existing SEE validator, asset manager and graph compiler enforce the full runtime contracts.

## Local assets and sound

    python scripts/motion_library.py --list
    python scripts/scene_library.py laboratory project/lab.png
    python scripts/sculta_asset.py lens project/lens
    python scripts/voice_engine.py examples/voice-pt.json project/speech
    python scripts/moon_example.py projects/moon

The seven sets are editable Python drawing recipes. Use --phase 0.5 for a half-lit disk. The astronaut example is a teaching illustration. Sculta is an optional local tool for three parametric prop recipes. Use a native sculta executable or --wasm-cli PATH to the installed sculta-3d bin/sculta.mjs with Node. Review the GLB, PNG and source record. Import GLB in Blender for authored 3D animation. See CAIE_BLENDER_CHARACTER_ADAPTER.md and ANIMATION_RENDERING.md. Sculta does not animate rigs. Use only trusted local installations.

For speech, install eSpeak NG or pass --mespeak DIR pointing to a trusted local mespeak 2.0.2 package with Node. Presets pt, br and en select stock synthetic voices. For imports provide recordings as a list of project-relative paths, one per sentence in text, split at newlines or whitespace following . ! ? …. Only set voice_authorized after confirming permission. speed ranges from 0.5 to 2. pause is seconds between phrases. The adapter normalizes each phrase, writes mono voice.wav at 24 kHz and a cues.json with durations and silence offsets. Check the voice and pronunciation. For ElevenLabs use the reviewed external job in ADVANCED_PRODUCTION.md, then import authorized files. VoiceBox has no verified adapter here. No cloning or automatic external fallback.

The Moon example prepares three scenes, text, backgrounds and local speech as pending assets. It does not approve anything. For your project use either scene-graph.json as in examples/mindcurioso-graph.json or storyboard.json with shot-linked assets. Keep asset-manifest.json beside it. Register assets using scripts/asset_manager.py. See ASSET_MANAGEMENT.md. After human review record actual licence_status, licence_name, review_status, reviewer and reviewed_at (ISO 8601) and set each reviewed shot or scene approval to approved. Unapproved inputs and changed files fail validation.

Set project.export to youtube-1080p, youtube-4k, youtube-shorts, youtube-720p or even WIDTHxHEIGHT between 64 and 4096 pixels per side. Set project.fps explicitly. Optional project.style_file references a local SEE profile for validation and graph metadata. Apply colours when creating sets. Existing art is not recoloured automatically. Compose vertical sets for Shorts and check the crop. For music or effects add approved audio nodes with role music or sound_effect, offset, duration and volume_db. The graph supports scene-relative timing. Storyboard assets without a shot ID can supply a continuous music bed.

Use animation.actor with a motion plan matching the scene duration, optional scale and normalized position at the actor centre. A single narration starting at scene time zero drives mouth opening during falar, apresentar or explicar. Use reviewed visemes for explicit mouth shapes. This is amplitude sync without phoneme recognition. Match speech to the scene length using cues.json. More complex multi-actor shots can use prepared transparent clips. Keep the first visual layer as the background. Easing and parallax use the existing renderer.

## Opening, review and final

    python scripts/production_engine.py preview projects/moon projects/moon/review-01

Watch opening.mp4, inspect qc.json and the three stills, and review speech, timing, music, effects, performance, lighting, transitions and visual continuity. Empty destination names must be unused. The opening is at most 15 seconds, with a 640-pixel long edge or smaller. Scene timing, zoom progress, SVG reveals and actor movement retain the full shot clock. Clips are cached under .avs-cache with hashes. Delete that generated directory when no longer needed. The composer concatenates video streams and mixes audio at absolute offsets. A brief frozen image or silence may be intentional. Address errors before approval.

The human reviewer runs the next command after watching and types the displayed phrase. No response means no approval.

    python scripts/production_engine.py approve projects/moon projects/moon/review-01 --reviewer "Reviewer name"

Only after the reviewer completes that step, render locally.

    python scripts/production_engine.py final projects/moon projects/moon/review-01 --output projects/moon/export-01

Changing media, manifest, project, style, core rendering scripts, review report or preview invalidates the receipt. Make a new review directory after revisions. This is a local workflow gate. It assumes trusted operators and storage, and provides no cryptographic identity verification. Legacy standalone utilities remain available for compatibility. Use this gated entry point throughout this workflow. A successful technical report still requires a human final-cut review. No publishing is performed.

## Blender and native 4K checks

Use a trusted local scene and put Blender and FFprobe on PATH. The frame range includes both endpoints. Omit --cpu-samples to retain the authored engine. Rendering uses a temporary destination and verifies decoded H.264 frame count, dimensions and rate before delivery.

    python scripts/blender_render.py scene.blend --output shot.mp4 --start-frame 2 --end-frame 5 --fps 24 --width 320 --height 180 --cpu-samples 2
    python -m unittest discover -s tests -p test_blender_runtime.py -v
    python -m unittest discover -s tests -p test_media_validation.py -v

Set AVS_TEST_UHD=1 before running the media suite to exercise two generated UHD plates with audio through preview, simulated test approval and final export. Expect 48 decoded frames at 3840 by 2160 and 24 fps. This fixture uses a temporary project. Production still requires the reviewer above. Set AVS_SSD and AVS_YOLOX to the respective detector directories and AVS_SAMPLES to the [scikit-image 0.25.2 data directory](https://github.com/scikit-image/scikit-image/tree/v0.25.2/skimage/data) containing the CC0 images chelsea.png and coffee.png to run the optional live model test.

## Package and host adapters

Run from the checkout. The packaged name is animated-video-style-engineering-production.

    python scripts/package_skill.py --style
    python scripts/package_skill.py --style --install codex --target-root /path/to/project

- Codex uses --install codex and project .agents/skills. Run scripts from the installed root with absolute project paths.
- Claude Code uses --install claude and .claude/skills. Invoke the skill in the project and allow only required local shell commands.
- Gemini CLI uses --install gemini and the repository installer’s project .agents/skills mapping. Check skill discovery in the host before using local execution.
- Antigravity uses --install antigravity with that same project layout. Use the workspace terminal if available and verify tool access separately.
- ChatGPT can use the ZIP where a Skills uploader exists or SKILL.md as project instructions. With no local runtime, return the files and exact commands for a local operator.
- Google AI Studio can use the instructions manually with the JSON contracts as structured response examples. Supply only content explicitly authorized for the service. Run local scripts separately.

The installer refuses overwrites. See COMPATIBILITY.md for user scope. Project installation tests check files and CLI startup in temporary directories. Discovery and execution inside each vendor application need separate host testing.
