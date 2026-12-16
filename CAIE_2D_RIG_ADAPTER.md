# CAIE 2D Rig Adapter

This adapter connects the CAIE semantic sidecar to the existing `scripts/mesh_rig.py` keyframe renderer. It does not replace the rig, infer bone names, edit source artwork or mutate a project.

## Mapping contract

Create a mapping JSON for the target character rig. Bone IDs must match the rig's `bones[].id` values.

```json
{
  "bones": ["jaw", "arm.R", "smile", "eye.target.x", "eye.target.y"],
  "channels": {
    "mouth": {
      "A": {"bone": "jaw", "angle": 24},
      "E": {"bone": "jaw", "angle": 12},
      "O": {"bone": "jaw", "angle": 20},
      "M": {"bone": "jaw", "angle": 0},
      "rest": {"bone": "jaw", "angle": 0}
    },
    "gesture": {
      "wave": {"bone": "arm.R", "angle": 35}
    },
    "gaze": {
      "x": {"bone": "eye.target.x", "min_angle": -10, "max_angle": 10},
      "y": {"bone": "eye.target.y", "min_angle": -8, "max_angle": 8}
    }
  },
  "actions": {
    "feliz": {"bone": "smile", "angle": 12}
  }
}
```

Only mapped channels/actions are emitted. Angles are degrees. Gaze coordinates are normalized from 0 to 1 and linearly mapped to the configured angular range. A target rig may need separate bones for the two gaze axes.

## Workflow

1. Compile the performance using `scripts/character_animation.py`, retaining its `.caie-report.json` sidecar.
2. Create and review a character-specific mapping JSON.
3. Convert the report:

```bash
python scripts/caie_rig_adapter.py projects/demo/performance.json.caie-report.json \
  --mapping profiles/rigs/presenter-2d.json \
  --output projects/demo/presenter-mesh-motion.json
```

4. Render through the existing mesh rig:

```bash
python scripts/mesh_rig.py projects/demo/presenter-rig.json \
  projects/demo/presenter-mesh-motion.json \
  --output projects/demo/presenter-frames
```

The adapter emits the `fps` and `keyframes` fields consumed by `mesh_rig.render_frames`. The renderer writes a new frame directory and refuses to overwrite an existing one.

## Safety and current scope

- Bone mapping is explicit; there is no automatic facial landmark or rig detection.
- Overlapping controls targeting the same bone are rejected rather than silently blended.
- Unmapped channels are ignored and reported in the output metadata count.
- This adapter targets the existing 2D mesh rig. Blender/3D action-curve application is a separate future adapter and is not claimed here.
- Review the mapping and generated keyframes before rendering or publishing.
