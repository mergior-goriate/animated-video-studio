# Advanced production tools

These optional utilities extend the local compositor without changing its approved-asset workflow. New results require visual/audio and rights review before registration in the asset manifest. They are not automatically published.

## Local foreground extraction and frame-by-frame rotoscoping

Use a trusted, locally downloaded U2Net-compatible ONNX model (check its licence and integrity). Install requirements-segmentation.txt in a separate Python 3.11/3.12 environment. The CLI does not select arbitrary remote models. The rembg custom U2Net backend produces a foreground alpha matte; it is not general multi-instance object detection or SAM 2 tracking.

    python scripts/local_ai_media.py segment input.png --model /path/u2net.onnx --output foreground.png
    python scripts/local_ai_media.py rotoscope input.mp4 --model /path/u2net.onnx --fps 12 --seconds 10 --output alpha-frames

The second command decodes bounded clips with FFmpeg, processes individual frames and produces numbered transparent PNGs and frame timing metadata. Check edges, flicker, hair and occlusions; there is no temporal tracking or identity guarantee. Separate foreground characters/objects manually if the model merges them. Keep source media. To create an alpha-preserving editing clip, use a compatible editor or FFmpeg with an alpha-capable codec. Existing destinations are refused.

## Mesh rigs and inverse kinematics

Install requirements-vector.txt. The editable JSON example defines parent-first bones, rest positions, triangular mesh faces and per-vertex weights with sum 1. Local rotations accumulate along the skeleton. Two connected bones with a root parent may use a planar IK target and bend direction; unreachable targets are clamped. The renderer interpolates the authored keyframes, applies linear blend skinning and exports transparent PNG frames.

    python scripts/mesh_rig.py examples/mesh-rig.json examples/mesh-motion.json --output rig-frames

The example is a procedural two-link limb mesh, not an automatic character rig from photographs. Mesh construction, weights and joint placement remain authored. There are no textured/UV meshes, IK chains longer than two bones, automatic lip sync, collision constraints or facial rigs. Import the reviewed frame sequence into an editor or encode it before registering as an asset.

## Procedural Blender scenes

Install Blender locally; the generator uses a clean factory scene and accepts only cube, sphere and cylinder primitives, simple materials, camera, lighting and location keyframes.

    python scripts/procedural_scene.py examples/procedural-scene.json --output scene.blend
    python scripts/blender_render.py scene.blend --output scene.mp4 --start-frame 1 --end-frame 120

The editable .blend output avoids manual creation of basic illustrative scenes. Complex geometry, materials, physics and lighting still require normal Blender authoring. Blender runtime must be installed; the ordinary Python tests validate the JSON and embedded script, not the Blender render.

## Speech recognition

Install requirements-transcription.txt in a compatible environment and provide a trusted local multilingual CTranslate2 Whisper model directory (model.bin and tokenizer/configuration files). Model acquisition is a separate manual step. Recognition runs on CPU without transmitting audio.

    python scripts/local_ai_media.py transcribe narration.wav --model /path/whisper-model --language pt --output captions.srt

Review transcription and timestamps against narration. The SRT uses recognized segment timing, not word-level alignment or automatic lip sync. Use the existing captions.py for approved-script-based captions.

## External generation (disabled by default)

Install requirements-providers.txt and FFprobe. Start from examples/live-provider-registry.json and examples/live-generation-request.json. Copy to a project outside the repository, verify current account access, model, external data handling, terms, rights, estimated USD cost and budget, then enable only the selected provider. Set its API key through the environment. Supported operations are OpenAI text-to-image, Google Veo text-to-video and ElevenLabs text-to-speech; no image editing or image-to-video yet. The current request must declare human approval, terms/access verification, a known cost estimate and budget; voice use must also be authorized. Provider-side pricing is not calculated or guaranteed by this tool.

    python scripts/live_generation.py request.json --registry registry.json --output-dir job-001

This previews the specific provider, model, prompt, settings, estimated cost and output; no network call. Only after obtaining explicit approval for the exact preview, repeat with:

    python scripts/live_generation.py request.json --registry registry.json --output-dir job-001 --approve APPROVAL_ID

The dedicated directory must not already exist. A local attempt record is written before a request; media validation and hash precede completion. No automatic resubmission; if an operation fails or times out, inspect the provider and attempt record before manually authorizing a new job. Veo operation ID is recorded before polling. Actual provider charges may differ from the declared estimate. Check provider limits, invoices and project quotas directly. Do not commit job reports containing private prompts. No real account or credentials are needed by the automated tests; live availability is unverified until the owner runs an authorized job.

Official API references: https://developers.openai.com/api/reference/python/resources/images/methods/generate ; https://googleapis.github.io/python-genai/ ; https://elevenlabs.io/docs/api-reference/text-to-speech/convert . Check these before enabling an adapter. Generated speech must be disclosed as AI-generated where applicable.

## YouTube uploader

Install requirements-youtube.txt. Enable YouTube Data API v3 in your Google Cloud project and create a Desktop OAuth client. Keep the downloaded credentials JSON outside the repository. The adapter uses upload and read-only scopes, checks the authenticated channel against the approved channel ID and does not persist OAuth tokens. Use examples/youtube-metadata.json as the starting point. Review audience and synthetic-content declarations as well as title, description, tags, category, channel and visibility. Private is the default; public, unlisted and future publish_at (RFC3339 with private visibility) are consequential operations and require fresh approval.

    python scripts/youtube_upload.py final.mp4 --metadata metadata.json --receipt upload-receipt.json

Preview only. After explicit approval of the exact SHA-256, channel and metadata, add --client-secrets /secure/path/client.json --approve APPROVAL_ID. Complete browser OAuth as the owner and confirm the intended channel. The script uploads an immutable copy via resumable upload, disables subscriber notifications, records the returned video ID and refuses to overwrite the attempt receipt. A failed or interrupted attempt must be checked on YouTube before any retry. No automated account changes, uploads or publication happen during tests. Unverified API projects may be restricted to private uploads. Editing existing video metadata and managing existing publications are not included.

See https://developers.google.com/youtube/data/guides/uploading_a_video and https://developers.google.com/youtube/data/reference/rest/v3/videos/insert for details. Do not place credentials, receipts, or project files in source control.
