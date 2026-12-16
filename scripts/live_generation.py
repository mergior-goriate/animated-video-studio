#!/usr/bin/env python3
"""Opt-in generation adapters; preview and approve the exact paid request."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from provider_jobs import build_job_plan

ADAPTERS = {
    "openai-images": ("text_to_image", "OPENAI_API_KEY", ".png"),
    "google-veo": ("text_to_video", "GEMINI_API_KEY", ".mp4"),
    "elevenlabs-voice": ("text_to_speech", "ELEVENLABS_API_KEY", ".mp3"),
}
MAX_BYTES = 128 * 1024**2


def approval_id(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def prepare(request, registry, output_dir):
    plan = build_job_plan(request, registry)
    provider = plan["provider"]
    if provider not in ADAPTERS:
        raise ValueError("No reviewed adapter for this provider.")
    capability, credential, suffix = ADAPTERS[provider]
    if plan["capability"] != capability or plan["credential_env_name"] != credential:
        raise ValueError("Capability or credential variable does not match adapter.")
    model = request.get("model")
    if not isinstance(model, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", model):
        raise ValueError("Specify the exact provider model.")
    expected_prefix = {"openai-images":"gpt-image-", "google-veo":"veo-", "elevenlabs-voice":"eleven_"}[provider]
    if not model.startswith(expected_prefix):
        raise ValueError("Model family does not match adapter.")
    if len(plan["prompt"]) > 4000:
        raise ValueError("Prompt exceeds the local 4000-character limit.")
    # A declared estimate is not a provider quote. An explicit fresh estimate
    # and verified rights/access are required by the human reviewer.
    if request.get("terms_and_access_verified") is not True:
        plan["blocking_reasons"].append("terms_and_access_not_verified")
    if request.get("currency") != "USD":
        raise ValueError("Record the estimate and approved budget in USD.")
    settings = {}
    if provider == "openai-images":
        settings["size"] = request.get("size", "1024x1024")
        if settings["size"] not in ("1024x1024", "1024x1536", "1536x1024"):
            raise ValueError("Unsupported image size.")
        settings["quality"] = request.get("quality", "medium")
        if settings["quality"] not in ("low", "medium", "high"):
            raise ValueError("Unsupported quality.")
    elif provider == "google-veo":
        settings["duration_seconds"] = request.get("duration_seconds", 8)
        settings["aspect_ratio"] = request.get("aspect_ratio", "16:9")
        if type(settings["duration_seconds"]) is not int or settings["duration_seconds"] not in (4,6,8):
            raise ValueError("Choose a supported duration (4, 6 or 8 seconds).")
        if settings["aspect_ratio"] not in ("16:9","9:16"):
            raise ValueError("Invalid video aspect ratio.")
    else:
        voice = request.get("voice_id")
        if not isinstance(voice, str) or not re.fullmatch(r"[A-Za-z0-9]{1,64}", voice):
            raise ValueError("Specify an authorized voice ID.")
        if request.get("voice_use_authorized") is not True:
            plan["blocking_reasons"].append("voice_use_not_authorized")
        settings["voice_id"] = voice
    plan.update({"model":model, "settings":settings, "currency":"USD",
                 "output_dir":str(output_dir.absolute()), "output_name":"asset"+suffix,
                 "status":"blocked" if plan["blocking_reasons"] else "awaiting_exact_approval",
                 "next_step":"Review exact request; pass approval_id only after explicit consent."})
    return plan


def openai_image(plan, target, key, record):
    from openai import OpenAI
    with OpenAI(api_key=key, base_url="https://api.openai.com/v1",
                max_retries=0, timeout=180) as client:
        result = client.images.generate(model=plan["model"], prompt=plan["prompt"],
            n=1, size=plan["settings"]["size"], quality=plan["settings"]["quality"],
            output_format="png")
    data = base64.b64decode(result.data[0].b64_json, validate=True)
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Invalid image response size.")
    target.write_bytes(data)


def veo_video(plan, target, key, record):
    from google import genai
    from google.genai import types
    options = types.HttpOptions(timeout=60000, retry_options=types.HttpRetryOptions(attempts=1))
    with genai.Client(api_key=key, vertexai=False, http_options=options) as client:
        operation = client.models.generate_videos(model=plan["model"],
            source=types.GenerateVideosSource(prompt=plan["prompt"]),
            config=types.GenerateVideosConfig(number_of_videos=1, **plan["settings"]))
        record({"operation_id":operation.name, "status":"submitted"})
        deadline = time.monotonic()+900
        while not operation.done:
            if time.monotonic() >= deadline:
                raise TimeoutError("Video pending; inspect operation ID before any new request.")
            time.sleep(15)
            operation = client.operations.get(operation)
        if operation.error or not operation.response or not operation.response.generated_videos:
            raise RuntimeError("Provider did not return a completed video.")
        video = operation.response.generated_videos[0].video
        client.files.download(file=video)
        video.save(str(target))


def eleven_voice(plan, target, key, record):
    import httpx
    url = "https://api.elevenlabs.io/v1/text-to-speech/" + plan["settings"]["voice_id"]
    with httpx.Client(timeout=180, follow_redirects=False) as client:
        with client.stream("POST", url, params={"output_format":"mp3_44100_128"},
                headers={"xi-api-key":key}, json={"text":plan["prompt"],"model_id":plan["model"]}) as response:
            response.raise_for_status()
            if not response.headers.get("content-type","").startswith("audio/"):
                raise RuntimeError("Provider returned non-audio content.")
            count = 0
            with target.open("xb") as stream:
                for chunk in response.iter_bytes():
                    count += len(chunk)
                    if count > MAX_BYTES:
                        raise RuntimeError("Audio response exceeds local limit.")
                    stream.write(chunk)


def validate_asset(path, capability):
    if not path.is_file() or not 0 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("Missing or oversized media result.")
    if capability == "text_to_image":
        from PIL import Image
        with Image.open(path) as img:
            if img.format != "PNG" or img.width*img.height > 20_000_000:
                raise ValueError("Unexpected image format or dimensions.")
            img.verify()
    else:
        ffprobe = shutil.which("ffprobe")
        if not ffprobe:
            raise RuntimeError("FFprobe is required for media validation.")
        result = subprocess.run([ffprobe,"-v","error","-protocol_whitelist","file,pipe",
            "-show_streams","-show_format","-of","json",str(path)],
            capture_output=True,text=True,check=True,timeout=60)
        metadata = json.loads(result.stdout)
        stream_type = "video" if capability == "text_to_video" else "audio"
        if not any(s.get("codec_type")==stream_type for s in metadata.get("streams",[])):
            raise ValueError("Unexpected generated media type.")


def execute(plan, user_approval, adapter=None, validator=validate_asset, environ=None):
    if plan["status"] != "awaiting_exact_approval" or plan["blocking_reasons"]:
        raise ValueError("Plan is blocked.")
    if user_approval != approval_id(plan):
        raise ValueError("Exact approval digest required.")
    key = (os.environ if environ is None else environ).get(plan["credential_env_name"])
    if not key:
        raise ValueError("Credential environment variable not configured.")
    if adapter is None and plan["capability"] != "text_to_image" and not shutil.which("ffprobe"):
        raise RuntimeError("Install FFprobe before requesting paid media.")
    adapter = adapter or {"openai-images":openai_image,"google-veo":veo_video,
                          "elevenlabs-voice":eleven_voice}[plan["provider"]]
    directory = Path(plan["output_dir"])
    # Exclusive job directory is a persistent duplicate-submission guard.
    directory.mkdir()
    ledger = directory / "attempt.json"
    state = {"request":plan, "approval_id":user_approval, "status":"attempt_started",
             "review_status":"pending", "rights_status":"unverified"}
    def record(update):
        state.update(update)
        tmp = directory / "attempt.tmp"
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2),encoding="utf-8")
        tmp.replace(ledger)
    record({})
    partial = directory / ("partial"+Path(plan["output_name"]).suffix)
    try:
        adapter(plan,partial,key,record)
        validator(partial,plan["capability"])
        target = directory / plan["output_name"]
        partial.rename(target)
        record({"status":"media_generated","file":target.name,
                "sha256":hashlib.sha256(target.read_bytes()).hexdigest(),
                "size_bytes":target.stat().st_size,"actual_cost":None})
    except Exception:
        record({"status":"failed_or_pending_check_provider_before_retry"})
        raise RuntimeError("Generation did not complete; inspect local attempt and provider before retrying.") from None
    return state


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request",type=Path)
    parser.add_argument("--registry",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--approve",help="Exact digest from reviewed preview; omit for dry run.")
    args=parser.parse_args()
    try:
        plan=prepare(json.loads(args.request.read_text(encoding="utf-8")),
                     json.loads(args.registry.read_text(encoding="utf-8")),args.output_dir)
        if args.approve is None:
            print(json.dumps({"plan":plan,"approval_id":approval_id(plan)},ensure_ascii=False,indent=2))
        else:
            result=execute(plan,args.approve)
            print(json.dumps({"status":result["status"],"file":result["file"],"review_status":"pending"}))
        return 0
    except (ValueError,OSError,RuntimeError,ImportError) as exc:
        parser.exit(2,f"Error: {exc}\n")


if __name__=="__main__":
    raise SystemExit(main())
