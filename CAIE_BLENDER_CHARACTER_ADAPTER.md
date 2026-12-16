# CAIE Blender Character Animation Adapter

The Blender adapter connects the existing CAIE performance report to an existing Blender 4.2+ character rig. It does not create, rename or infer bones, controls or shape keys.

## Input and output

CAIE writes two files. The primary motion-plan JSON remains compatible with the existing motion library. The companion `.caie-report.json` contains the same `motion_plan` plus semantic `rig_events`; use that report with this adapter.

The adapter supports:
- mouth visemes mapped to facial shape keys or jaw pose bones;
- blink events mapped to eyelid shape keys or eyelid bones;
- gaze X/Y mapped to explicit eye-target bones or controls;
- gestures and body actions mapped to pose bones;
- expressions and emotions mapped through the action table to shape keys or bones;
- Blender timeline keyframes generated from CAIE seconds and FPS.

Phoneme/viseme timestamps must already be aligned by the TTS provider or an external aligner. This adapter does not perform speech recognition, forced alignment or audio analysis.

## Mapping format

Create one mapping JSON for each character rig. Names and axes below are examples only; replace them with the exact names in the Blender file.

```json
{
  "armature": "CharacterRig",
  "channels": {
    "mouth": {
      "A": {
        "target": {"type": "shapekey", "object": "Face", "key": "Mouth_A"},
        "value": 1
      },
      "M": {
        "target": {"type": "bone", "bone": "jaw", "channel": "rotation_euler", "index": 2, "unit": "degrees"},
        "value": 0
      }
    },
    "eye_action": {
      "blink": {
        "target": {"type": "shapekey", "object": "Face", "key": "Blink"},
        "value": 1
      }
    },
    "gesture": {
      "wave": {
        "target": {"type": "bone", "bone": "hand.R", "channel": "rotation_euler", "index": 2, "unit": "degrees"},
        "value": 35
      }
    },
    "gaze": {
      "x": {
        "min": -12,
        "max": 12,
        "target": {"type": "bone", "bone": "eye_target", "channel": "rotation_euler", "index": 2, "unit": "degrees"}
      },
      "y": {
        "min": -8,
        "max": 8,
        "target": {"type": "bone", "bone": "eye_target", "channel": "rotation_euler", "index": 1, "unit": "degrees"}
      }
    }
  },
  "actions": {
    "feliz": {
      "target": {"type": "shapekey", "object": "Face", "key": "Smile"},
      "value": 1
    }
  }
}
```

A target is either:
- `bone`: a named pose bone, an allowed transform channel (`rotation_euler`, `location` or `scale`), a component index (0, 1 or 2), and optional rest value, scale and units;
- `shapekey`: a mesh object and exact shape-key name, with optional rest value and scale.

Bone rotation values are in degrees by default and are converted to radians for Blender. Shape-key values are normalized to 0–1. Gaze coordinates are normalized to 0–1 and remapped to the configured minimum and maximum.

## Run

First compile CAIE performance as usual:

```bash
python scripts/character_animation.py examples/character-performance.json \
  --output projects/demo/performance.json
```

Then validate and preview the Blender curve plan. Dry-run is the default:

```bash
python scripts/blender_character_adapter.py \
  projects/demo/performance.json.caie-report.json \
  --mapping profiles/rigs/character-3d.json \
  --scene projects/demo/character-source.blend \
  --output projects/demo/character-caie-animation.blend
```

Apply only after reviewing the mapping and dry-run plan:

```bash
python scripts/blender_character_adapter.py \
  projects/demo/performance.json.caie-report.json \
  --mapping profiles/rigs/character-3d.json \
  --scene projects/demo/character-source.blend \
  --output projects/demo/character-caie-animation.blend \
  --apply
```

Blender must be installed and available on PATH; alternatively pass `--blender /path/to/blender`.

## Preservation and review

- The source `.blend` file is never overwritten; the output path must be new.
- Existing active actions are retained in NLA before the generated CAIE action is assigned.
- Meshes, materials, shape-key datablocks, armatures and scene objects are not rebuilt.
- The adapter adds animation data and extends the scene end frame when necessary.
- The output is marked for human review. Inspect action blending, constraints, controller limits, eye direction, mouth shapes, interpolation and any existing NLA tracks before rendering.

The adapter is a mapping-driven bridge, not a universal rig recognizer. Complex facial rigs may need corrective shapes, driver logic, custom properties or dedicated controller mappings that are not yet supported. Only the channels represented in the mapping are animated; unmapped CAIE events remain unapplied.
