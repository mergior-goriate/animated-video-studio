# Character Animation Intelligence Engine (CAIE)

CAIE is a deterministic performance planner for the existing Animated Video Studio character pipeline. It does not replace the 2D mascot renderer, skeletal mesh tools, Blender or the existing timeline.

## What it compiles

- Speech intervals into the existing `falar` action.
- Emotion and expression cues into supported facial actions (`feliz`, `triste`, `zangado`, `surpreendido`, `assustado`, `confuso`, `pensativo`, `rir`, `chorar`).
- Gesture and body cues into actions already supported by `scripts/motion_library.py`.
- Normalized gaze targets into the existing `seguir` action.
- Explicit blink timestamps into `piscar` clips.
- Aligned phoneme/viseme timestamps into the existing mouth-shape sequence (`rest`, `A`, `E`, `O`, `M`).
- Optional semantic-to-controller labels for downstream 2D/3D adapters. These are descriptors only; CAIE never writes to a rig.

## Input example

```json
{
  "character": "presenter",
  "duration": 4,
  "fps": 24,
  "speech": [{
    "start": 0.5,
    "end": 2.5,
    "emotion": "happy",
    "gesture": "explain",
    "gaze": [0.7, 0.35],
    "phonemes": [
      {"time": 0.5, "viseme": "M"},
      {"time": 0.8, "viseme": "A"},
      {"time": 1.1, "viseme": "FV"},
      {"time": 2.4, "viseme": "sil"}
    ]
  }],
  "blinks": [0.2, 3.1]
}
```

## Compile and render

```bash
python scripts/character_animation.py examples/character-performance.json --output projects/demo/character-performance.caie.json
python scripts/motion_library.py --plan projects/demo/character-performance.caie.json --project-root projects/demo --asset-id presenter-performance --shot-id SC01-SH001
```

The `--output` file is written as a root-level motion plan and can be passed directly to `scripts/motion_library.py`. A sibling `.caie-report.json` file records semantic rig events, mappings and capability limits. CAIE output is a reviewable intermediate, not a rendered animation.

## Lip-sync boundary

CAIE consumes timestamps that are already aligned to phonemes or visemes. It does not perform speech recognition, forced alignment, phoneme extraction, or audio-to-mouth analysis. The current mascot renderer can also use voice amplitude to open the mouth, but amplitude-driven opening is not phoneme-accurate lip-sync. Connect a TTS timestamp output or a separately validated aligner before describing the result as automatic lip-sync.

## Timing and safety

All timestamps are seconds relative to the character performance. Speech and action intervals must fit inside the declared duration. Phoneme timestamps must be strictly increasing within their speech cue. Gaze uses normalized `[x, y]` coordinates in the range 0–1. Output files are never overwritten. Existing assets, rigs, transforms and keyframes remain unchanged; review the compiled plan before rendering.
