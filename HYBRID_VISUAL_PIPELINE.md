# Hybrid Visual Production Pipeline

## Purpose

Animated Video Studio uses a provider-neutral orchestration layer. It selects a suitable visual engine for each asset or shot instead of binding the entire project to one vendor.

This document defines the architecture and operating rules. Listing a provider does not mean its API is connected, available to this installation, or included in a subscription.

## 1. Production layers

1. **Creative specification** — convert the approved script and storyboard into shot specifications.
2. **Capability matching** — identify the required operation: image generation, image-to-video, text-to-video, 2D animation, compositing, or 3D rendering.
3. **Provider selection** — compare declared capabilities, quality requirements, aspect ratio, duration, resolution, cost, latency, licence and availability.
4. **Execution adapter** — call the selected provider only when a valid integration and credentials exist.
5. **Normalization** — convert the result into a standard asset record with stable ID, file path, dimensions, duration, frame rate, provider, model, prompt version and provenance.
6. **Review and continuity** — inspect the result against the visual bible and neighbouring shots.
7. **Fallback or escalation** — retry safely, select an approved alternative, or ask the user to decide.
8. **Edit and render** — assemble approved assets through the editing pipeline.

## 2. Capability registry

Providers must declare capabilities rather than being selected solely by brand.

| Capability | Candidate engines | Typical use |
|---|---|---|
| Text-to-image / image editing | OpenAI image tools, Google Imagen, Stable Diffusion | Characters, props, backgrounds, diagrams and thumbnails |
| Text-to-video / image-to-video | Google Veo, Runway, Kling and other compatible providers | Short motion shots and animated transitions |
| Local image generation | Stable Diffusion with ComfyUI | Repeatable workflows and local control, subject to hardware |
| 2D animation | Blender Grease Pencil, OpenToonz, Krita and compatible tools | Drawn scenes, character animation and frame-based work |
| 2.5D / compositing | Blender, Natron and compatible compositors | Parallax, layered scenes, camera moves and compositing |
| 3D | Blender and compatible render engines | Objects, environments, simulations and camera animation |
| Assembly / transcode | FFmpeg and compatible editors | Editing, audio/video assembly, subtitles and export |

The list is illustrative. Before implementation, verify current API access, terms, pricing, regional availability, rate limits and supported output formats.

## 3. Shot-level routing

Every storyboard shot should declare:

- shot ID and narrative purpose;
- visual technique (whiteboard, 2D, 2.5D, 3D or motion graphics);
- required capability;
- input assets and reference images;
- output aspect ratio, resolution and duration;
- continuity constraints;
- maximum approved cost or credit budget;
- preferred provider, if the user has selected one;
- allowed fallback providers;
- review status.

The router must not silently change the approved visual style. If the preferred provider cannot satisfy a requirement, it should report the limitation and offer a compatible fallback for approval.

## 4. Selection policy

Rank eligible providers in this order:

1. Meets the shot's technical and creative requirements.
2. Has valid access and credentials.
3. Is within the approved budget and usage limits.
4. Meets rights, privacy and data-retention requirements.
5. Provides acceptable quality and continuity.
6. Has reasonable latency and reliability.

Do not assume the cheapest provider is suitable. Do not assume a provider supports character consistency, reference control, commercial use, a specific duration or a particular resolution without checking current documentation.

## 5. Fallback policy

- A fallback is allowed only if it is listed in the project's approved provider policy.
- Preserve the original prompt, settings and failed-attempt metadata.
- Do not incur a second paid generation without checking the remaining budget.
- If no eligible fallback exists, pause and ask the user.
- Never silently replace a generated asset that has already been approved.

## 6. Human approval and cost controls

Require explicit approval before:
- the first paid generation in a project;
- exceeding the per-shot or project budget;
- using a new provider or a provider that sends data to a new third party;
- switching to a materially different visual technique;
- uploading source media to an external provider;
- publishing or scheduling the final video.

Before execution, show provider, model, operation, estimated cost or credit use (if available), input data, expected output and fallback. If cost cannot be estimated reliably, state that clearly and ask whether to proceed.

## 7. Adapter contract

Each provider adapter should implement a small, documented interface:

- `capabilities()` — supported operations and constraints;
- `validate_request(request)` — reject unsupported inputs before spending credits;
- `estimate_cost(request)` — return a documented estimate or an explicit unknown;
- `generate(request)` — submit the job and return a job reference;
- `get_status(job_id)` — report queued, running, completed or failed;
- `download_result(job_id)` — retrieve output to the project's asset store;
- `normalize_result(result)` — produce the standard asset metadata;
- `cancel(job_id)` — cancel when the provider supports cancellation.

Adapters must use environment variables or a secret manager for credentials. Never place API keys in project manifests, logs, prompts, source control or generated reports.

## 8. Standard asset provenance

For every generated or imported asset, record at least:

- asset ID and related shot ID;
- provider, model and operation;
- generation date;
- prompt and prompt version;
- reference asset IDs;
- output path, media type, dimensions and duration;
- generation cost or credit usage, if known;
- licence/terms verification status;
- human review status and reviewer decision;
- any edits made after generation.

Use the existing asset register as the project-facing record. Preserve original outputs when making revisions.

## 9. Asset registry and integrity

Use `scripts/asset_manager.py` to register existing image, video, audio and other project files. The registry stores stable IDs, shot association, source/provider/model, prompt reference, licence and attribution fields, review state, file size and SHA-256. It rejects project-path traversal and detects later file changes. It does not inspect media content or independently establish copyright ownership. See `ASSET_MANAGEMENT.md`.

## 10. Initial implementation sequence

1. Keep the existing workflow provider-neutral.
2. Define and test the normalized request, job and asset metadata structures.
3. Add a dry-run router that recommends a provider without making network calls or spending credits.
4. Add one real adapter at a time after the user selects a provider and supplies authorized credentials.
5. Add mocked adapter tests before live API tests.
6. Add live integration tests only where they can run without unexpected charges.
7. Keep Blender and FFmpeg local workflows available for deterministic production and final assembly.

## 11. Prompt preparation\n\nUse `scripts/visual_prompt_builder.py` after the storyboard has been reviewed. It produces separate image and motion prompt fields using deterministic technique templates and a project visual bible. It propagates style, palette, character and recurring-asset anchors to each shot. Shots without a human-authored visual description are blocked instead of inferred. Prompt packages remain provider-neutral and require review before execution.\n\n## 12. Current integration status

The repository includes a local provider job planner in `scripts/provider_jobs.py`. It validates declared capabilities, provider enablement, approval, budget and credential-variable naming, then emits a plan-only record. It never reads secret values or makes network calls. The repository still does not contain authenticated production adapters for commercial providers. The next stage is to select a provider and implement its adapter only after access, pricing, terms and authorization are verified.
