#!/usr/bin/env python3
"""Compile character performance cues into the existing 2D mascot motion plan."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

from motion_library import ACTIONS, CHARACTERS, validate as validate_motion_plan

EMOTIONS = {
    "joy": "feliz", "happy": "feliz", "sad": "triste", "anger": "zangado",
    "angry": "zangado", "surprise": "surpreendido", "fear": "assustado",
    "confusion": "confuso", "thinking": "pensativo", "laugh": "rir",
    "cry": "chorar", "curious": "curioso", "neutral": "neutro",
}
VISEME_ALIASES = {"sil": "rest", "MBP": "M", "FV": "E", "AI": "A", "O": "O", "E": "E", "A": "A", "M": "M"}
GESTURE_ALIASES = {"wave": "acenar", "point": "apontar", "explain": "explicar",
                   "greet": "cumprimentar", "raise_hands": "levantar_maos",
                   "lower_arms": "baixar_bracos", "nod": "baixar_cabeca",
                   "turn_head": "virar", "look_camera": "camara"}
POSE_ALIASES = {"walk": "andar", "run": "correr", "sit": "sentar",
                "stand": "levantar", "dance": "dancar", "lean": "inclinar_tronco"}
EYE_ACTIONS = {"blink": "piscar"}


def _time(value: Any, label: str, duration: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    if not 0 <= value <= duration:
        raise ValueError(f"{label} must be within the performance duration")
    return float(value)


def _cue_action(value: Any, aliases: dict[str, str], label: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{label} must be a string")
    action = aliases.get(value, value)
    if action not in ACTIONS:
        raise ValueError(f"Unsupported {label}: {value!r}")
    return action


def compile_performance(performance: dict[str, Any],
                        rig_mapping: dict[str, str] | None = None) -> dict[str, Any]:
    """Return a validated motion_library plan plus optional abstract rig events.

    Phoneme/viseme timestamps must already be aligned by a TTS provider or aligner.
    This function does not perform ASR, forced alignment, audio analysis or rig writes.
    """
    if not isinstance(performance, dict):
        raise ValueError("performance must be an object")
    duration = performance.get("duration")
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or not 0.1 <= duration <= 600:
        raise ValueError("duration must be between 0.1 and 600 seconds")
    duration = float(duration)
    character = performance.get("character")
    if character not in CHARACTERS:
        raise ValueError(f"character must be one of {CHARACTERS}")
    fps = performance.get("fps", 24)
    if type(fps) is not int or not 1 <= fps <= 60:
        raise ValueError("fps must be an integer from 1 to 60")

    clips: list[dict[str, Any]] = []
    viseme_events: dict[float, str] = {}
    rig_events: list[dict[str, Any]] = []

    def add(action: str, start: float, end: float, intensity: float = 1.0,
            blend: float = 0.12, targets: list | None = None) -> None:
        if end <= start:
            raise ValueError("cue end must be later than cue start")
        clip = {"action": action, "start": start, "duration": end-start,
                "intensity": intensity, "blend": min(blend, (end-start)/2)}
        if targets is not None:
            clip["targets"] = targets
        clips.append(clip)

    speech = performance.get("speech", [])
    if not isinstance(speech, list) or len(speech) > 500:
        raise ValueError("speech must be an array with at most 500 entries")
    for index, cue in enumerate(speech):
        if not isinstance(cue, dict):
            raise ValueError(f"speech[{index}] must be an object")
        start = _time(cue.get("start"), f"speech[{index}].start", duration)
        end = _time(cue.get("end"), f"speech[{index}].end", duration)
        add("falar", start, end, float(cue.get("intensity", 1)))
        emotion = cue.get("emotion")
        if emotion:
            action = _cue_action(emotion, EMOTIONS, "emotion")
            add(action, start, end, float(cue.get("intensity", 1)))
        expression = cue.get("expression")
        if expression:
            action = _cue_action(expression, EMOTIONS, "expression")
            add(action, start, end, float(cue.get("intensity", 1)))
        for field, aliases in (("gesture", GESTURE_ALIASES), ("pose", POSE_ALIASES),
                               ("eye_action", EYE_ACTIONS)):
            value = cue.get(field)
            if value:
                action = _cue_action(value, aliases, field)
                add(action, start, end, float(cue.get("intensity", 1)))
                rig_events.append({"time": start, "end": end, "channel": field, "value": value})
        gaze = cue.get("gaze")
        if gaze is not None:
            if not isinstance(gaze, list) or len(gaze) != 2:
                raise ValueError("gaze must be [x, y] normalized coordinates")
            x, y = gaze
            if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 1 for v in gaze):
                raise ValueError("gaze coordinates must be finite values from 0 to 1")
            add("seguir", start, end, 1, targets=[[0, float(x), float(y)], [end-start, float(x), float(y)]])
            rig_events.append({"time": start, "end": end, "channel": "gaze", "value": [x, y]})
        phonemes = cue.get("phonemes", [])
        if not isinstance(phonemes, list) or len(phonemes) > 5000:
            raise ValueError("phonemes must be an array with at most 5000 entries")
        previous = -1.0
        for p_index, phoneme in enumerate(phonemes):
            if not isinstance(phoneme, dict):
                raise ValueError(f"phonemes[{p_index}] must be an object")
            t = _time(phoneme.get("time"), f"phonemes[{p_index}].time", duration)
            if t < start or t >= end or t <= previous:
                raise ValueError("phoneme times must increase and fall inside their speech cue")
            previous = t
            symbol = phoneme.get("viseme")
            viseme = VISEME_ALIASES.get(symbol)
            if viseme is None:
                raise ValueError(f"unsupported viseme {symbol!r}; use rest, A, E, O or M")
            if t in viseme_events:
                raise ValueError("two visemes cannot start at the same timestamp")
            viseme_events[t] = viseme
            rig_events.append({"time": t, "channel": "mouth", "value": viseme})

    blinks = performance.get("blinks", [])
    if not isinstance(blinks, list) or len(blinks) > 1000:
        raise ValueError("blinks must be an array with at most 1000 timestamps")
    previous = -1.0
    for index, t_raw in enumerate(blinks):
        t = _time(t_raw, f"blinks[{index}]", duration)
        if t >= duration:
            raise ValueError("blink timestamps must be earlier than the performance end")
        if t <= previous:
            raise ValueError("blink timestamps must be strictly increasing")
        previous = t
        blink_end = min(duration, t+0.16)
        add("piscar", t, blink_end, 1, 0.03)
        rig_events.append({"time": t, "end": blink_end, "channel": "eye_action", "value": "blink"})

    # Explicitly supplied body/face events use the same normalized cue contract.
    for index, event in enumerate(performance.get("actions", [])):
        if not isinstance(event, dict):
            raise ValueError(f"actions[{index}] must be an object")
        action = _cue_action(event.get("action"), {}, "action")
        start = _time(event.get("start"), f"actions[{index}].start", duration)
        end = _time(event.get("end"), f"actions[{index}].end", duration)
        add(action, start, end, float(event.get("intensity", 1)))

    if not clips:
        # A neutral idle clip keeps compatibility with the existing motion renderer.
        add("parado", 0, duration, 1, 0)

    visemes = [[t, viseme] for t, viseme in sorted(viseme_events.items())]
    plan = {"character": character, "duration": duration, "fps": fps,
            "clips": sorted(clips, key=lambda c: (c["start"], c["action"])),
            "visemes": visemes}
    validate_motion_plan(plan)

    if rig_mapping is not None:
        if not isinstance(rig_mapping, dict) or any(
            not isinstance(k, str) or not isinstance(v, str) or not v.strip()
            for k, v in rig_mapping.items()
        ):
            raise ValueError("rig_mapping must map semantic channel names to non-empty controller IDs")
        for event in rig_events:
            controller = rig_mapping.get(event["channel"])
            if controller:
                event["controller"] = controller

    return {"engine": "CAIE", "version": 1, "motion_plan": plan,
            "rig_events": rig_events, "rig_mapping": rig_mapping or {},
            "capabilities": {"visemes_from_aligned_timestamps": True,
                             "automatic_asr": False, "forced_alignment": False,
                             "direct_rig_mutation": False, "human_review_required": True}}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("performance", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rig-mapping", type=Path)
    args = parser.parse_args()
    try:
        performance = json.loads(args.performance.read_text(encoding="utf-8"))
        mapping = json.loads(args.rig_mapping.read_text(encoding="utf-8")) if args.rig_mapping else None
        result = compile_performance(performance, mapping)
        if args.output.exists():
            raise ValueError("output already exists; choose a new path")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        # Primary output is directly consumable by the existing motion renderer.
        args.output.write_text(json.dumps(result["motion_plan"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report = args.output.with_suffix(args.output.suffix + ".caie-report.json")
        if report.exists():
            raise ValueError("CAIE report already exists; choose a new output path")
        report.write_text(json.dumps(result,
                                     ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": "compiled", "output": str(args.output),
                          "report": str(report),
                          "clips": len(result["motion_plan"]["clips"]),
                          "visemes": len(result["motion_plan"]["visemes"]),
                          "rig_events": len(result["rig_events"])}, indent=2))
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
