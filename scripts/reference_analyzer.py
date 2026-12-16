"""Analyze an authorized local copy. YouTube URLs are provenance only."""
import argparse
import json
import math
import re
import subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

from asset_manager import _sha256, _safe_project_file
from narrative_analyzer import analyze, brief
from scene_graph import RIGHTS_ALLOWED
from style_engineering import load_profile


def youtube(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.username or parts.port:
        raise ValueError("Expected an HTTPS YouTube URL")
    if parts.hostname == "youtu.be":
        video = parts.path[1:]
    elif parts.hostname in ("www.youtube.com", "m.youtube.com", "youtube.com"):
        if re.fullmatch(r"/(@[\w.-]+|(?:channel|user|c)/[\w.-]+)(?:/videos)?/?", parts.path):
            return "channel"
        if parts.path == "/watch":
            video = parse_qs(parts.query).get("v", [""])[0]
        elif parts.path.startswith(("/shorts/", "/live/", "/embed/")):
            video = parts.path.split("/")[2]
        else:
            video = ""
    else:
        raise ValueError("Unknown YouTube host")
    if not re.fullmatch(r"[\w-]{11}", video, re.ASCII):
        raise ValueError("Invalid YouTube video ID")
    return "video"


def profile_for(summary, narrative, digest, notes):
    """Build a new SEE profile. Art direction is separate from the observations."""
    colors = summary["dominant_colors"]
    stats = summary["sample_means"]
    movement = max(summary["camera_votes"], key=summary["camera_votes"].get, default="static")
    data = {
        "schema_version": "1.0", "id": "study-" + digest[:12], "name": "MindCurioso study",
        "description": "Sample-informed proposals. Review the evidence before use.",
        "style_anchor": "Original illustrated science journal, simple silhouettes and legible diagrams.",
        "palette": {"background": colors[0], "base": colors[1:3] or ["#132846"],
                    "accents": colors[3:5] or ["#f7aa36"]},
        "rendering": {"dimensionality": "Layered 2D", "linework": "Rounded contour",
                      "shading": "Separate light and shade", "surface": "Subtle paper grain"},
        "lighting": {"model": "Diffuse key", "edge_light": "Soft rim",
                     "contrast": "High" if stats["contrast_std"] > 55 else "Soft"},
        "character": {"silhouette": "Distinct original cast", "proportion_lock": "Keep model sheet",
                      "face_language": "Readable brows and eyes", "costume_lock": "Lock outfit per scene"},
        "camera": {"framing": "Leave space for diagrams", "movement": movement,
                   "screen_direction": "Keep subject eyelines consistent"},
        "acting": {"pose_readability": "Hold key poses", "anticipation": "Prepare then settle",
                   "gaze_continuity": "Look toward the object before reaching"},
        "continuity": {"identity_lock": "Reuse approved rigs", "prop_lock": "Track prop hands",
                       "environment_lock": "Preserve set geography"},
        "negative_constraints": ["No source logos, artwork, scripts or character likenesses"],
        "motion_constraints": ["Offset secondary motion after body", "Avoid camera shake"],
        "review_checks": ["Expression and gaze", "Object contact", "Dialogue and cut timing"],
        "editing": {"estimated_mean_seconds": summary["mean_shot_seconds"],
                    "transition": "cut", "sync": "Pause after questions",
                    "effects": "Accent reveals", "text": "One label per concept"},
        "evidence": {"source_sha256": digest, "sample_means": stats,
                     "estimated_palette": colors, "estimated_camera_votes": summary["camera_votes"],
                     "hypotheses": summary["technique_hypotheses"], "story_devices": narrative["pattern"],
                     "annotations": notes, "other_fields": "editorial proposals, not observations"},
    }
    return load_profile(data)


def sample_video(source, out, rate, limit, detector=None, cast=None):
    import cv2 as cv
    import numpy as np
    from visual_analysis import compare, measurements, summarize

    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_entries",
        "format=duration:stream=codec_type,width,height,duration", "-of", "json", str(source)
    ], timeout=30))
    video = next((s for s in probe["streams"] if s["codec_type"] == "video"), None)
    if not video:
        raise ValueError("No video stream")
    duration = float(video.get("duration", probe["format"].get("duration", 0)))
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Missing duration")
    window = min(duration, limit/rate)
    w, h = video["width"], video["height"]
    if w < 1 or h < 1:
        raise ValueError("Invalid video dimensions")
    scale = min(1, 320/max(w, h))
    w, h = max(1, round(w*scale)), max(1, round(h*scale))
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file",
           "-i", str(source), "-an", "-vf", f"fps={rate}:round=up,scale={w}:{h}",
           "-frames:v", str(limit), "-pix_fmt", "bgr24", "-f", "rawvideo", "-"]
    frames = out/"frames"
    frames.mkdir()
    previous, samples, palette = None, [], Counter()
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
        try:
            while raw := proc.stdout.read(w*h*3):
                image = np.frombuffer(raw, np.uint8).reshape(h, w, 3)
                motion, transition = compare(previous, image)
                stats, colors = measurements(image)
                palette.update(colors)
                index = len(samples)
                name = f"frames/{index:05d}.jpg"
                ok, encoded = cv.imencode(".jpg", image)
                if not ok:
                    raise ValueError("JPEG encoding failed")
                (out/name).write_bytes(encoded.tobytes())
                samples.append({"sample_seconds": round(index/rate, 3), "file": name,
                                "observed": stats, "estimate": motion, "transition": transition,
                                "dominant_colors": list(colors)[:5]})
                if detector:
                    samples[-1]["ai_inferred_objects"] = detector(image)
                if cast:
                    samples[-1]["estimated_cast"] = cast(image)
                previous = image
        except BaseException:
            proc.kill()
            raise
        if proc.wait() or not samples:
            raise ValueError("Could not decode samples")
    summary = summarize(samples, palette, window)
    if detector:
        from object_recognition import associate
        summary["ai_inferred_objects"] = associate(samples)
    if cast:
        from object_recognition import associate
        summary["estimated_cast"] = associate(samples, "estimated_cast")
        summary["estimated_cast"]["templates"] = cast.metadata
    for shot in summary["estimated_shots"]:
        mid = (shot["start"]+shot["end"])/2
        shot["representative"] = samples[min(round(mid*rate), len(samples)-1)]["file"]
    return {"streams": probe["streams"], "duration": duration, "sample_size": [w, h],
            "sample_rate": rate, "window_seconds": window, "truncated": duration > window,
            "samples": samples, "summary": summary}


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def run(manifest, out, rate=2, limit=600, topic=None, model=None, detector_dir=None,
        threshold=.5, language=None, cast_manifest=None, cast_ids=None):
    if not 1 <= rate <= 8 or not 1 <= limit <= 3600:
        raise ValueError("Use 1–8 samples/s and 1–3600 frames")
    spec = json.loads(manifest.read_text(encoding="utf-8"))
    if spec.get("channel") and youtube(spec["channel"]) != "channel":
        raise ValueError("Expected channel")
    entries = spec["references"]
    if not isinstance(entries, list) or not 1 <= len(entries) <= 50:
        raise ValueError("Supply 1–50 authorized references")
    detector = None
    if detector_dir:
        from visual_analysis import load_detector
        detector = load_detector(detector_dir, threshold)
    cast = None
    if cast_manifest or cast_ids:
        from object_recognition import CastMatcher
        if not cast_manifest or not cast_ids:
            raise ValueError("Supply both --cast-manifest and --cast-id")
        cast = CastMatcher(cast_manifest, cast_ids)
    out.mkdir(parents=True)
    index = []
    for i, item in enumerate(entries):
        if item.get("url") and youtube(item["url"]) != "video":
            raise ValueError("Expected video")
        if item.get("licence_status") not in RIGHTS_ALLOWED or not item.get("licence_name", "").strip():
            raise ValueError("A cleared licence is required for each reference")
        source = _safe_project_file(manifest.parent, item["file"])
        folder = out/f"ref-{i+1:02d}"
        folder.mkdir()
        report = sample_video(source, folder, rate, limit, detector, cast)
        if detector:
            report["detector"] = detector.metadata
            report["detector_sha256"] = detector.metadata["sha256"]
        transcript = None
        if item.get("transcript"):
            transcript = _safe_project_file(manifest.parent, item["transcript"])
        elif model and any(s["codec_type"] == "audio" for s in report["streams"]):
            from local_ai_media import transcribe
            transcript = folder/"local.srt"
            meta = transcribe(source, transcript, model, language=language)
            report["transcription"] = {"source": "local_whisper", "language": meta["language"],
                                       "review_status": "pending", "model_sha256": _sha256(model/"model.bin")}
        story = analyze(transcript.read_text(encoding="utf-8-sig") if transcript else "")
        if "transcription" in report:
            story["transcript_review"] = "pending"
        notes = item.get("annotations", [])
        for note in notes:
            if note["basis"] not in ("observed", "estimated", "ai_inferred") or not note["feature"].strip():
                raise ValueError("Label the basis and feature of every annotation")
        provenance = {k: item.get(k) for k in ("url", "file", "licence_status", "licence_name", "attribution")}
        provenance.update(channel=spec.get("channel"), sha256=_sha256(source),
                          transcript_sha256=_sha256(transcript) if transcript else None)
        report.update(schema_version="1.0", provenance=provenance, narrative=story, annotations=notes)
        profile = profile_for(report["summary"], story, provenance["sha256"], notes)
        write(folder/"report.json", report)
        write(folder/"profile.json", profile)
        if topic:
            (folder/"prompt.txt").write_text(brief(report, topic), encoding="utf-8")
        index.append({"directory": folder.name, "id": profile["id"], "summary": report["summary"],
                      "story_devices": story["pattern"]})
    write(out/"index.json", {"channel": spec.get("channel"), "results": index})
    return index


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rate", type=int, default=2)
    parser.add_argument("--limit", type=int, default=600)
    parser.add_argument("--topic")
    parser.add_argument("--whisper", type=Path)
    parser.add_argument("--detector", type=Path)
    parser.add_argument("--threshold", type=float, default=.5, help="Object score threshold 0.05 to 1")
    parser.add_argument("--language", help="Optional language hint for local Whisper, e.g. pt")
    parser.add_argument("--cast-manifest", type=Path, help="Asset manifest for approved character cutouts")
    parser.add_argument("--cast-id", action="append", help="Repeat for each approved RGBA template")
    args = parser.parse_args()
    try:
        print("References analyzed:", len(run(args.manifest, args.output, args.rate,
                                              args.limit, args.topic, args.whisper, args.detector,
                                              args.threshold, args.language, args.cast_manifest, args.cast_id)))
    except (ValueError, KeyError, TypeError, OSError, ImportError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
