# Integrations and execution boundaries

Animated Video Studio is the workflow orchestrator. It should use external tools through explicit, replaceable adapters rather than assuming that one provider is always available.

## Integration categories

| Capability | Adapter contract | Examples of tool category | Required confirmation |
|---|---|---|---|
| Research | Search, open, extract, cite | Web search, scholarly databases | Verify source and claim |
| Image generation | Prompt-to-image, reference input, export | Image generation services | Review image and usage terms |
| Video generation | Prompt/image-to-video, duration, aspect ratio, export | Video generation services | Review output, credits and limits |
| Voice | Text-to-speech, voice selection, export | TTS services | Confirm voice rights and pronunciation |
| Audio | Import, edit, mix, export | DAW/audio utilities | Review licence and mix |
| Animation | Timeline, layers, keyframes, render | 2D tools, Blender | Review scene and render |
| Editing | Import, timeline, transitions, export | Video editors, FFmpeg | Approve final cut |
| Publishing | Upload metadata, captions, thumbnail, visibility | YouTube Data API or authorized UI | Explicit approval before upload |

These are integration categories, not claims that a specific provider is connected or enabled. Candidate visual engines and the provider-neutral routing policy are documented in HYBRID_VISUAL_PIPELINE.md. Treat every named provider as an example until its current access, API, terms, pricing and capabilities have been verified.

## Adapter design

Each adapter should declare:
- provider and tool name;
- supported operations;
- accepted input formats and limits;
- authentication method (never store credentials in the repository);
- pricing/quota implications;
- output format and storage location;
- rights, attribution and retention terms;
- error handling and retry policy;
- whether an operation is reversible.

Keep provider-specific prompts and payloads outside the core workflow. Normalize outputs into project assets with stable IDs and provenance records.

## Asset provenance

Register and validate generated or imported project media with `scripts/asset_manager.py`. Store source, provider, prompt reference, licence, attribution, review state and a SHA-256 file hash. See ASSET_MANAGEMENT.md. The tool records supplied rights information; it does not independently verify licence claims.

## Local provider job planning

Use `scripts/provider_jobs.py` to validate a request against a local provider capability registry. It checks static configuration, explicit approval, declared capability and budget constraints. It does not read secret values or make network calls. See PROVIDER_ADAPTERS.md. A plan marked ready is not a live integration and does not authorize execution.

## Credential handling

Use environment variables or the platform's secret manager. Never commit API keys, OAuth tokens, passwords, cookies or private user data. Provide a dotenv example only with placeholder names and never real values.

## Human approval

Require user approval before paid generation, account changes, upload, scheduling, public release or deletion. An API being technically callable is not permission to use it.

## YouTube publishing

The publishing adapter must support a dry-run/package-only mode. Before an actual upload, show the channel, title, description, thumbnail, audience setting, visibility and schedule. Require explicit approval of that exact upload. Do not claim upload success until the API confirms it.
