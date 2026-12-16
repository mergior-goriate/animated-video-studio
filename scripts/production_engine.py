"""Scene-cached AVS rendering with a review gate bound to the exact inputs."""
import argparse
import copy
import hashlib
import json
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from asset_manager import _sha256, _safe_project_file
from quality_report import inspect_video
from render_timeline import dimensions, render
from scene_graph import compile_scene_graph
from style_engineering import load_profile
from video_assembly import concat_entry
from timeline_builder import build_timeline


def digest(value):
    raw = json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, data):
    with path.open("x", encoding="utf-8") as fp:
        json.dump(data, fp, indent=2, ensure_ascii=False, allow_nan=False)


def build(root):
    inputs = [path for path in (root/"scene-graph.json", root/"storyboard.json") if path.exists()]
    if len(inputs) != 1:
        raise ValueError("Choose exactly one scene-graph.json or storyboard.json")
    graph = read(inputs[0])
    assets = read(root/"asset-manifest.json")
    config = graph["project"]
    profile = config.get("export", "youtube-1080p")
    dimensions(profile)
    style = load_profile(_safe_project_file(root, config["style_file"])) if "style_file" in config else None
    if inputs[0].name == "storyboard.json":
        timeline = build_timeline(graph, assets, root)
        timeline["timeline"]["total_duration_seconds"] = timeline["project"]["estimated_duration_seconds"]
        for shot in timeline["timeline"]["shots"]:
            if any(layer["kind"] == "svg" for layer in shot["visual_layers"]):
                shot["animation"]["mode"] = "whiteboard_draw"
            else:
                shot["animation"].setdefault("mode", shot["camera"].get("movement", "static"))
    else:
        timeline = compile_scene_graph(graph, root, assets, style)
    from motion_library import validate
    for shot in timeline["timeline"]["shots"]:
        actor = shot["animation"].get("actor")
        if actor is not None:
            validate(actor)
            if abs(actor["duration"] - shot["duration_seconds"]) > .001:
                raise ValueError("Actor and scene durations must match")
        if shot["narration"].strip() and not any(a["audio_role"] == "narration" for a in shot["audio_layers"]):
            raise ValueError("Missing narration for " + shot["shot_id"])
    engine = {name: _sha256(Path(__file__).with_name(name)) for name in
              ("production_engine.py", "render_timeline.py", "vector_whiteboard.py",
               "scene_graph.py", "timeline_builder.py", "motion_library.py", "mascot_pose.py")}
    hashes = {asset["file"]: asset["sha256"] for asset in assets["assets"]}
    return timeline, profile, hashes, digest([engine, graph, assets, style]), digest(engine)


def preview_size(profile):
    w, h = dimensions(profile)
    ratio = min(1, 640/max(w, h))
    return "x".join(str(max(64, 2*round(n*ratio/2))) for n in (w, h))


def scene_clip(root, cache, shot, fps, size, visible, fade, hashes, engine, preview):
    local = copy.deepcopy(shot)
    local.update(start_seconds=0, audio_layers=[])
    sources = [hashes[layer["file"]] for layer in local["visual_layers"]]
    actor = local["animation"].get("actor")
    voices = [a for a in shot["audio_layers"] if a["audio_role"] == "narration"]
    if actor and voices:
        if len(voices) != 1 or voices[0]["start_seconds"] != shot["start_seconds"]:
            raise ValueError("Actor lip sync needs one narration starting with the scene")
        sources.append(hashes[voices[0]["file"]])
    key = digest([engine, local, sources, size, fps, visible, fade, preview, shot["start_seconds"]])
    clip, checksum = cache/(key+".mp4"), cache/(key+".sha256")
    if clip.is_file() and checksum.is_file() and _sha256(clip) == checksum.read_text():
        return clip, True
    data = {"project": {"fps": fps, "frame_offset_seconds": shot["start_seconds"]}, "timeline": {"shots": [local]}}
    with tempfile.TemporaryDirectory(dir=cache) as work:
        temp = Path(work)/"clip.mp4"
        if actor:
            from motion_library import render as animate
            foreground = Path(work)/"actor.mov"
            voice = _safe_project_file(root, voices[0]["file"]) if voices else None
            animate(actor, foreground, voice, seconds=visible)
            local["visual_layers"].append({
                "file": foreground.relative_to(root).as_posix(), "kind": "video",
                "z_index": max(l["z_index"] for l in local["visual_layers"])+1,
                "depth": .85, "scale": actor.get("scale", .8), "anchor_center": True,
                "position": actor.get("position", {"x": .5, "y": .5}),
            })
        render(data, root, temp, size, fade_in=fade, opening_seconds=visible if preview else None)
        meta = json.loads(subprocess.check_output([
            "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
            "stream=duration", "-of", "json", str(temp)]))
        start = shot["start_seconds"]
        expected = round((start+visible)*fps)-round(start*fps)
        if expected < 1 or abs(float(meta["streams"][0]["duration"])*fps-expected) > .1:
            raise ValueError("Check layer length for " + shot["shot_id"])
        temp.replace(clip)
        checksum.write_text(_sha256(clip))
    return clip, False


def assemble(root, folder, clips, layers, seconds, target):
    listing = folder/"clips.txt"
    listing.write_text("".join(concat_entry(c)+"\n" for c in clips), encoding="utf-8")
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "concat", "-safe", "0", "-i", str(listing)]
    filters, labels = [], []
    for i, layer in enumerate(layers, 1):
        cmd.extend(["-protocol_whitelist", "file", "-i", str(_safe_project_file(root, layer["file"]))])
        start = layer["start_seconds"]
        length = min(layer["duration_seconds"], seconds-start)
        delay = round(start*1000)
        labels.append(f"[a{i}]")
        filters.append(f"[{i}:a]atrim=duration={length:.6f},asetpts=PTS-STARTPTS,"
                       f"aformat=sample_rates=48000:channel_layouts=stereo,volume={layer['volume_db']}dB,"
                       f"adelay={delay}|{delay}[a{i}]")
    if labels:
        filters.append("".join(labels)+f"amix=inputs={len(labels)}:duration=longest:normalize=0,"
                       f"alimiter=limit=0.95,apad,atrim=duration={seconds:.6f}[mix]")
        cmd += ["-filter_complex", ";".join(filters), "-map", "[mix]", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-map", "0:v:0", "-c:v", "copy", "-t", str(seconds), "-movflags", "+faststart", str(target)]
    subprocess.run(cmd, check=True)


def inspect(target, size, fps, seconds, audio):
    report = inspect_video(target, target.parent, *dimensions(size), fps, audio)
    if abs(report["duration_seconds"]-seconds) > max(.1, 1/fps):
        report["errors"].append("Duration differs from approved timeline")
    filters = ["-vf", "blackdetect=d=0.5:pix_th=0.10,freezedetect=n=-55dB:d=2"]
    if audio:
        filters += ["-af", "silencedetect=n=-45dB:d=0.6,volumedetect"]
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-xerror", "-progress", "pipe:1",
           "-i", str(target), *filters, "-vsync", "0", "-f", "null", "-"]
    result = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if result.returncode and "freezedetect" in result.stderr and "No such filter" in result.stderr:
        cmd[cmd.index("-vf")+1] = "blackdetect=d=0.5:pix_th=0.10"
        report["warnings"].append("Freeze detection unavailable in this FFmpeg build")
        result = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if result.returncode:
        raise ValueError(result.stderr[-1000:])
    if re.search(r"Error while decoding|Invalid data found|corrupt decoded frame", result.stderr, re.I):
        report["errors"].append("Media decoding errors")
    counts = re.findall(r"^frame=\s*(\d+)", result.stdout, re.MULTILINE)
    decoded = int(counts[-1]) if counts else 0
    expected = round(seconds*fps)
    report["video"].update(decoded_frames=decoded, expected_frames=expected)
    if decoded != expected:
        report["errors"].append(f"Expected {expected} decoded video frames, got {decoded}")
    events = re.findall(r"(?:black_start|freeze_start|silence_start|silence_end|max_volume):[^\r\n]+",
                        result.stderr)
    report["signal_events"] = events
    if any("black_start" in s or "freeze_start" in s or "silence_start" in s for s in events):
        report["warnings"].append("Review detected black, static or quiet intervals")
    if audio and any(s.startswith("max_volume") and float(s.split()[1]) <= -60 for s in events):
        report["errors"].append("Audio mix is effectively silent")
    report["status"] = "failed" if report["errors"] else "needs_human_review"
    report["video"]["path"] = target.name
    for frame in report["review_frames"]:
        frame["file"] = Path(frame["file"]).name
    report["scope"] = "Stream, duration and signal checks. Review the opening and final cut manually."
    report["review"] = ["Identity, light and continuity", "Motion, framing, fades and pacing",
                        "Narration sync, mouth motion, music and effects", "Story, rights and credits"]
    return report


def verify(review, expected):
    record = read(review/"review.json")
    if record["inputs"] != expected:
        raise ValueError("Inputs changed. Create a new preview")
    if record["video"] != _sha256(review/"opening.mp4") or record["qc"] != _sha256(review/"qc.json"):
        raise ValueError("Preview or report changed")
    if read(review/"qc.json")["errors"]:
        raise ValueError("Correct quality errors before approval")
    return digest(record)


def approve(root, review, reviewer):
    if not reviewer.strip():
        raise ValueError("Identify the human reviewer")
    key = verify(review, build(root)[3])
    if input(f"After watching opening.mp4 and checking qc.json, type APPROVE {key[:12]}: ") != "APPROVE "+key[:12]:
        raise ValueError("Approval declined")
    save(review/"approval.json", {"reviewer": reviewer, "review": key,
                                  "approved_at": datetime.now(timezone.utc).isoformat()})


def produce(root, folder, review=None):
    root, folder = root.resolve(), folder.resolve()
    data, profile, hashes, identity, engine = build(root)
    preview = review is None
    if not preview:
        key = verify(review, identity)
        approval = read(review/"approval.json")
        if approval["review"] != key or not approval["reviewer"].strip() or not approval["approved_at"]:
            raise ValueError("Missing or stale human approval")
    size = preview_size(profile) if preview else profile
    fps = data["project"]["fps"]
    total = data["timeline"]["total_duration_seconds"]
    seconds = min(15, total) if preview else total
    folder.mkdir(parents=True)
    cache = root/".avs-cache"
    if cache.is_symlink() or cache.resolve().parent != root:
        raise ValueError("Cache must be inside the project")
    cache.mkdir(exist_ok=True)
    clips, layers, log, fade = [], [], [], False
    for shot in data["timeline"]["shots"]:
        remaining = seconds-shot["start_seconds"]
        if remaining <= .0001:
            break
        visible = round(min(remaining, shot["duration_seconds"]), 3)
        clip, hit = scene_clip(root, cache, shot, fps, size, visible, fade, hashes, engine, preview)
        fade = shot["transition_out"] == "fade"
        clips.append(clip)
        layers.extend(layer for layer in shot["audio_layers"] if layer["start_seconds"] < seconds)
        log.append({"id": shot["shot_id"], "seconds": visible, "cache_hit": hit})
    target = folder/("opening.mp4" if preview else "final.mp4")
    assemble(root, folder, clips, layers, seconds, target)
    report = inspect(target, size, fps, seconds, bool(layers))
    report.update(scenes=log, export=profile, inputs=identity)
    if build(root)[3] != identity:
        report["errors"].append("Inputs changed during rendering")
        report["status"] = "failed"
    save(folder/"qc.json", report)
    if report["errors"]:
        raise ValueError("See qc.json: " + ", ".join(report["errors"]))
    if preview:
        save(folder/"review.json", {"inputs": identity, "video": _sha256(target),
                                    "qc": _sha256(folder/"qc.json")})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["preview", "approve", "final"])
    parser.add_argument("project", type=Path)
    parser.add_argument("review", type=Path)
    parser.add_argument("--reviewer")
    parser.add_argument("--output", type=Path)
    a = parser.parse_args()
    try:
        if a.action == "preview":
            produce(a.project, a.review)
        elif a.action == "approve" and a.reviewer:
            approve(a.project, a.review, a.reviewer)
        elif a.action == "final" and a.output:
            produce(a.project, a.output, a.review)
        else:
            parser.error("Supply --reviewer for approval or --output for final")
    except (OSError, EOFError, ValueError, TypeError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
