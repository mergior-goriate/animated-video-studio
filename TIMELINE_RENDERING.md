# Timeline and render preflight

## Compile an edit timeline

The timeline builder consumes a storyboard whose shots have been explicitly approved and an asset manifest produced by `scripts/asset_manager.py`.

```bash
python scripts/timeline_builder.py projects/demo/storyboard.json \
  --assets projects/demo/asset-manifest.json \
  --project-root projects/demo \
  --output projects/demo/timeline.json
```

Every shot must have at least one registered image or video asset associated through `shot_id`. Each shot must be approved. Each visual asset must be approved, pass its SHA-256/file-size/provenance checks, and carry one of these rights states: `verified`, `public_domain` or `user_owned`. Unknown, pending or restricted rights block timeline compilation.

The output preserves shot timing, narration, visual technique, camera and animation directions, on-screen text, transitions, audio cues and source IDs. It also identifies the visual layers and the render capabilities still required.

## Run local render preflight

```bash
python scripts/render_preflight.py projects/demo/timeline.json \
  --project-root projects/demo \
  --output projects/demo/render-preflight.json
```

Preflight checks FFmpeg, FFprobe, project-relative media paths and the presence of every referenced file. It does not decode or quality-inspect media streams.

A timeline containing only approved video clips can proceed to the existing FFmpeg clip-assembly utility after a separate render manifest is prepared. Still images are explicitly blocked from basic clip assembly and require a still-image animation/compositing stage. This prevents a static image from being misrepresented as a finished animated shot.

## Scope and safety

Both utilities are deterministic local tools. They do not generate animation, synthesize narration, mix audio, call providers, make network requests, render, upload or publish. They do not independently establish whether a licence claim is legally valid. Human reviewers remain responsible for checking rights and approving every shot and asset.
