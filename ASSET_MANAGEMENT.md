# Asset management and provenance

The asset manager records existing media files in a project-level JSON manifest. It calculates SHA-256 and file size locally, validates project-relative paths and stores provenance, licence and human-review status.

## Register an asset

Place the media file inside the project folder, then create a JSON specification. Use `examples/asset-record.json` as a template. Update the path, date, source, licence and attribution fields to match the actual asset.

```bash
python scripts/asset_manager.py register --project-root projects/demo --manifest projects/demo/asset-manifest.json --spec projects/demo/asset-record.json
```

The record is appended to the manifest. Existing IDs cannot be overwritten. The default review state is `pending`; registration does not mean the asset is approved for use.

For audio assets, add `"kind": "audio"` and an `audio_role` with one of these values: `narration`, `music`, `sound_effect` or `ambience`. Audio files can be assigned to a shot through `shot_id`, or left without a shot ID to span the complete timeline.

## Validate the asset manifest

```bash
python scripts/asset_manager.py validate --project-root projects/demo --manifest projects/demo/asset-manifest.json
```

Validation checks record structure, unique IDs, project-contained file paths, file existence, SHA-256, byte size, filename-derived MIME type, source fields, licence metadata and review metadata.

## Record fields

- Identity: `asset_id` and optional `shot_id`.
- File: project-relative `file`, `kind`, MIME type, byte size and SHA-256.
- Provenance: `source_type`, provider, model, prompt reference and creation timestamp.
- Audio: optional `audio_role` for audio assets.
- Rights: licence status, licence name/URL and attribution.
- Review: pending, approved or rejected, with reviewer and timestamp for a decision.

Licence states are descriptive records, not legal determinations. `verified` means the project team has checked the named licence; it is not a guarantee that the use is lawful. Do not mark a licence verified without checking the original terms and the intended use.

The manager does not inspect media contents, prove authorship, verify remote licence pages, generate media, upload files or modify the media itself. It detects later file changes through the hash check. Keep original assets and register edited derivatives under new IDs.

## Layered 2D/2.5D composition

For each visual asset, optional composition fields may be supplied in the registration specification: `z_index` (integer draw order), `depth` (0–1), `position` (normalized `x` and `y` centre coordinates), `scale` (0.05–4) and `opacity` (0–1). Defaults preserve a centred, fully opaque layer. Register separate image files for background, middle-ground and foreground; transparent PNG/WebP files work well for overlays. The timeline compiler preserves these fields and sorts visual layers by ascending `z_index`.

## Vector and character animation metadata

Vector artwork may be registered with kind "vector" and an SVG file. Character cutout assets may include keyframes, an ordered array of shot-relative time, normalized x and y, and rotation in degrees. Keyframe times must be strictly increasing. The timeline compiler preserves this data for the local renderer.
