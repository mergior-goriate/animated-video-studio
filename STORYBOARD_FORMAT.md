# Structured script and storyboard format

The shot planner accepts a UTF-8 JSON document with a `project` object and a non-empty `scenes` array. Each scene becomes one storyboard shot. The planner does not split prose automatically: scene boundaries must be supplied by the author or an upstream AI workflow and reviewed by a human.

## Project fields

| Field | Required | Meaning |
|---|---:|---|
| `title` | Yes | Project title |
| `language` | No | Language tag; defaults to `pt` |
| `fps` | No | Target frame rate; defaults to 30 |
| `narration_wpm` | No | Words-per-minute assumption for duration estimates; defaults to 135 |

## Scene fields

| Field | Required | Meaning |
|---|---:|---|
| `id` | Yes | Unique scene ID |
| `title` | No | Scene title |
| `narration` | No | Spoken narration |
| `duration_seconds` | No | Explicit duration; if absent, estimate from narration |
| `visual_description` | No | Human-authored visual description |
| `technique` | No | `whiteboard`, `2d`, `2.5d`, `3d`, `motion_graphics` or `mixed` |
| `on_screen_text` | No | Text displayed on screen |
| `camera_movement` | No | Camera direction; defaults to `static` |
| `framing` | No | Shot framing |
| `animation_direction` | No | Subject/action animation instructions |
| `whiteboard_hand` | No | Boolean. Use `true` for a visible hand holding a pen on an SVG whiteboard shot. See ANIMATION_RENDERING.md. |
| `transition_out` | No | Transition to next shot; defaults to `cut` |
| `audio` | No | Object containing `music`, `sound_effects` and `ambience` |
| `source_ids` | No | IDs from the project's source ledger |

## Timing

If a duration is supplied, it is used as given. Otherwise, narration duration is estimated as:

`duration = max(2 seconds, (word_count / narration_wpm) × 60 + 1 second)`

A scene without narration receives a two-second default. These values are planning estimates, not final edit decisions. The planner calculates cumulative start and end times in scene order.

## Output and limitations

The output is a draft with approval set to `pending`. Visual prompts remain null and are marked `not_generated`. The tool performs no AI inference, network access, media generation, provider routing, upload or publishing. Confirm scene boundaries, source references, timing, visual continuity and rights before production.

## Example

See `examples/structured-script.json`.

Run:

```bash
python scripts/shot_planner.py examples/structured-script.json --output projects/demo/storyboard.json
```
