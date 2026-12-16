# Timeline compilation and render preflight

## Compile an approved edit timeline

```bash
python scripts/timeline_builder.py projects/demo/storyboard.json \
  --assets projects/demo/asset-manifest.json \
  --project-root projects/demo \
  --output projects/demo/timeline.json
```

Every shot must be approved and have at least one registered image or video asset. Visual and audio assets must pass SHA-256/file-size/provenance validation, be approved by a reviewer and carry a cleared rights state: `verified`, `public_domain` or `user_owned`. Audio assets also require an `audio_role`: narration, music, sound_effect or ambience.

Audio assets may be associated with a shot through `shot_id`, or registered without a shot ID to span the complete timeline. The compiler preserves shot timing, camera/animation instructions, transitions, text overlays, source IDs and audio layers.

## Check the render environment

```bash
python scripts/render_preflight.py projects/demo/timeline.json \
  --project-root projects/demo \
  --output projects/demo/render-preflight.json
```

Preflight checks FFmpeg, FFprobe, media paths and the presence of referenced files. It does not render or decode media. Use `scripts/render_timeline.py` for the actual local render; see `ANIMATION_RENDERING.md` for supported motion modes, audio mixing, output profiles and limitations.

## Safety

Timeline compilation and preflight are deterministic local operations. Rendering is a separate operation that writes a real video file. No provider APIs, network access, uploads or publishing are performed. The software records rights decisions but cannot independently establish whether a licence claim is legally valid. Human reviewers remain responsible for checking rights, listening to the full mix and inspecting the final video.
