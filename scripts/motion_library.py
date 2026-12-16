"""Compose timed mascot actions into a transparent QuickTime foreground."""
import argparse
import json
import math
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from add_character import CHARACTERS
from asset_manager import SAFE_ID, register_asset

LIBRARY = {
    "locomocao": "parado andar correr saltar ajoelhar",
    "gestos": "acenar apontar cumprimentar levantar_maos baixar_bracos esticar cruzar agarrar",
    "comunicacao": "falar explicar apresentar",
    "emocoes": "curioso neutro feliz triste surpreendido zangado confuso assustado pensativo rir chorar",
    "interaccao": "pegar largar segurar empurrar",
    "accoes": "sentar sentado levantar dancar cair levantar_do_chao rodopiar mudar_posicao",
    "transicoes": "entrar sair desaparecer",
    "cabeca": "virar inclinar baixar_cabeca levantar_cabeca seguir camara",
    "olhos": "piscar olhar_cima olhar_baixo olhar_esquerda olhar_direita",
    "tronco": "inclinar_tronco rodar balancar pausa",
}
ACTIONS = {name for group in LIBRARY.values() for name in group.split()}


def number(value, low, high):
    if type(value) not in (float, int) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError(f"Expected a number between {low} and {high}, got {value!r}")
    return value


def validate(plan):
    if not isinstance(plan, dict) or plan.get("character") not in CHARACTERS:
        raise ValueError(f"Choose a character from {CHARACTERS}")
    duration = number(plan.get("duration"), 0.1, 600)
    fps = plan.get("fps", 24)
    if type(fps) is not int or not 1 <= fps <= 60:
        raise ValueError("fps must be an integer from 1 to 60")
    clips = plan.get("clips")
    if not isinstance(clips, list) or not clips or len(clips) > 500:
        raise ValueError("Provide 1 to 500 clips")
    for clip in clips:
        if not isinstance(clip, dict) or clip.get("action") not in ACTIONS:
            raise ValueError(f"Unknown action in {clip!r}")
        start = number(clip.get("start"), 0, duration)
        length = number(clip.get("duration"), 0.01, duration)
        if start + length > duration + 1e-8:
            raise ValueError("Clip extends beyond the timeline")
        number(clip.get("speed", 1), 0.1, 5)
        number(clip.get("intensity", 1), 0, 1)
        number(clip.get("blend", min(length, 0.15)), 0, length)
        if clip["action"] == "seguir":
            targets = clip.get("targets")
            if not isinstance(targets, list) or not targets:
                raise ValueError("seguir requires [time, x, y] targets")
            previous = -1
            for time, x, y in targets:
                if number(time, 0, length) <= previous:
                    raise ValueError("Target times must increase")
                previous = time
                number(x, 0, 1)
                number(y, 0, 1)
    previous = -1
    for time, shape in plan.get("visemes", []):
        if number(time, 0, duration) <= previous or shape not in ("rest", "A", "E", "O", "M"):
            raise ValueError("Use increasing viseme times and rest/A/E/O/M")
        previous = time


def smooth(value):
    value = max(0, min(1, value))
    return value * value * (3 - 2 * value)


def target_at(points, time):
    previous, x, y = points[0]
    for end, tx, ty in points[1:]:
        if time <= end:
            mix = smooth((time - previous) / (end - previous))
            return x + (tx - x) * mix, y + (ty - y) * mix
        previous, x, y = end, tx, ty
    return x, y


def pose_time(plan, time):
    for clip in plan["clips"]:
        if clip["action"] == "pausa" and clip["start"] <= time < clip["start"] + clip["duration"]:
            return clip["start"]
    return time


def sample(plan, time):
    time = pose_time(plan, time)
    weights, phases, clocks = {}, {}, {}
    gaze = (0, 0)
    states = {}
    pairs = {"sentar": "seat", "levantar": "seat", "cair": "floor",
             "levantar_do_chao": "floor", "levantar_maos": "arms", "baixar_bracos": "arms",
             "pegar": "prop", "largar": "prop", "desaparecer": "visibility",
             "sair": "visibility", "entrar": "visibility"}
    for clip in sorted(plan["clips"], key=lambda item: item["start"]):
        elapsed = time - clip["start"]
        duration = clip["duration"]
        action = clip["action"]
        if elapsed < 0:
            continue
        if action in pairs:
            group = pairs[action]
            if group in states:
                old = states[group]
                for channel in (weights, phases, clocks):
                    channel.pop(old, None)
            states[group] = action
            weights[action] = clip.get("intensity", 1)
            clocks[action] = min(duration, elapsed * clip.get("speed", 1))
            phases[action] = smooth(clocks[action] / duration)
            continue
        if elapsed >= duration:
            continue
        blend = min(duration / 2, clip.get("blend", 0.15))
        weight = smooth(min(elapsed, duration - elapsed) / blend) if blend else 1
        weight *= clip.get("intensity", 1)
        if weight < weights.get(action, 0):
            continue
        weights[action] = weight
        clocks[action] = elapsed * clip.get("speed", 1)
        phases[action] = smooth(clocks[action] / duration)
        if action == "seguir":
            x, y = target_at(clip["targets"], clocks[action])
            gaze = ((2*x-1)*weight, (2*y-1)*weight)
    return weights, phases, clocks, gaze


def voice_levels(path, fps, count):
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file",
        "-i", str(path.resolve()), "-t", str(count / fps), "-ac", "1",
        "-ar", str(400 * fps), "-f", "s16le", "-",
    ])
    import array
    samples = array.array("h", raw)
    levels = []
    for index in range(count):
        block = samples[index*400:(index+1)*400]
        rms = math.sqrt(sum(v*v for v in block) / max(len(block), 1))
        levels.append(min(1, max(0, (rms - 120) / 2500)))
    return levels


def render(plan, output, voice=None, *, seconds=None):
    from mascot_pose import draw_frame
    validate(plan)
    fps = plan.get("fps", 24)
    duration = plan["duration"] if seconds is None else number(seconds, .001, plan["duration"])
    count = math.ceil(duration * fps)
    levels = voice_levels(voice, fps, count) if voice else [None] * count
    command = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "rawvideo",
               "-pix_fmt", "rgba", "-s", "768x576", "-r", str(fps), "-i", "-",
               "-c:v", "qtrle", "-pix_fmt", "argb", str(output)]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as proc:
        with proc.stdin:
            for index, level in enumerate(levels):
                time = index / fps
                frame = draw_frame(plan, pose_time(plan, time), sample(plan, time), level)
                proc.stdin.write(frame.tobytes())
        if proc.wait():
            raise RuntimeError("FFmpeg failed to encode mascot")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--voice", type=Path)
    parser.add_argument("--project-root", type=Path)
    parser.add_argument("--asset-id")
    parser.add_argument("--shot-id")
    args = parser.parse_args()
    if args.list:
        print(json.dumps({"characters": CHARACTERS, "actions": LIBRARY}, indent=2))
        return
    if not (args.plan and args.project_root and args.shot_id and SAFE_ID.fullmatch(args.asset_id or "")):
        parser.error("Supply --plan, --project-root, --asset-id and --shot-id")
    root = args.project_root.resolve(strict=True)
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    destination = root / (args.asset_id + ".mov")
    if destination.exists() or destination.is_symlink():
        parser.error("Choose an unused asset ID")
    with tempfile.TemporaryDirectory(dir=root) as folder:
        temp = Path(folder) / "layer.mov"
        render(plan, temp, args.voice)
        with destination.open("xb") as stream:
            try:
                with temp.open("rb") as source:
                    shutil.copyfileobj(source, stream)
                stream.flush()
                register_asset(root, root / "asset-manifest.json", {
                    "asset_id": args.asset_id, "shot_id": args.shot_id, "kind": "video",
                    "file": destination.name, "source_type": "created_in_project",
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "scale": 0.94, "position": {"x": 0.5, "y": 0.5}, "z_index": 10,
                    "depth": 0.85, "opacity": 1, "notes": "Sussurros 2D articulated mascot",
                })
            except Exception:
                destination.unlink(missing_ok=True)
                raise
    print(f"{destination} registered for review")


if __name__ == "__main__":
    main()
