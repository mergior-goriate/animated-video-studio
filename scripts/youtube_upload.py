#!/usr/bin/env python3
"""Preview, approve and upload an exact video to the authorized YouTube channel."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.readonly"]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):
            digest.update(chunk)
    return digest.hexdigest()


def digest(plan):
    return hashlib.sha256(json.dumps(plan,sort_keys=True,ensure_ascii=False,
                                     separators=(",",":")).encode()).hexdigest()


def prepare(video, metadata, receipt):
    if video.suffix.lower() != ".mp4" or not video.is_file() or video.stat().st_size == 0:
        raise ValueError("Use an existing non-empty MP4 file.")
    if not isinstance(metadata,dict):
        raise ValueError("Metadata must be an object.")
    title, description = metadata.get("title"), metadata.get("description","")
    if not isinstance(title,str) or not 1 <= len(title.strip()) <= 100:
        raise ValueError("Title must contain 1-100 characters.")
    if not isinstance(description,str) or len(description.encode("utf-8")) > 5000:
        raise ValueError("Description exceeds 5000 bytes.")
    channel = metadata.get("channel_id")
    if not isinstance(channel,str) or not re.fullmatch(r"UC[A-Za-z0-9_-]{22}",channel):
        raise ValueError("Supply the exact YouTube channel ID.")
    tags = metadata.get("tags",[])
    if not isinstance(tags,list) or any(not isinstance(t,str) or not t.strip() for t in tags):
        raise ValueError("Tags must be a list of non-empty strings.")
    if sum(len(t.encode("utf-8"))+3 for t in tags)>500:
        raise ValueError("Tags exceed the conservative 500-byte limit.")
    privacy=metadata.get("privacy","private")
    if privacy not in ("private","unlisted","public"):
        raise ValueError("Invalid privacy setting.")
    kids=metadata.get("made_for_kids")
    if type(kids) is not bool:
        raise ValueError("Explicit made_for_kids boolean is required.")
    synthetic=metadata.get("contains_synthetic_media")
    if type(synthetic) is not bool:
        raise ValueError("Explicit contains_synthetic_media boolean is required.")
    category=metadata.get("category_id","27")
    if not isinstance(category,str) or not category.isdigit():
        raise ValueError("Category ID must be numeric text.")
    status={"privacyStatus":privacy,"selfDeclaredMadeForKids":kids,
            "containsSyntheticMedia":synthetic}
    scheduled=metadata.get("publish_at")
    if scheduled is not None:
        if privacy!="private" or not isinstance(scheduled,str):
            raise ValueError("Scheduled release requires private status and RFC3339 timestamp.")
        date=datetime.fromisoformat(scheduled.replace("Z","+00:00"))
        if date.tzinfo is None or date<=datetime.now(timezone.utc):
            raise ValueError("Scheduled release must be in the future, with timezone.")
        status["publishAt"]=date.astimezone(timezone.utc).isoformat().replace("+00:00","Z")
    return {"video":str(video.resolve()),"sha256":sha256(video),"bytes":video.stat().st_size,
            "channel_id":channel,"receipt":str(receipt.absolute()),
            "body":{"snippet":{"title":title,"description":description,"tags":tags,"categoryId":category},
                    "status":status}}


def service_for(secrets):
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    flow=InstalledAppFlow.from_client_secrets_file(str(secrets),SCOPES)
    credentials=flow.run_local_server(host="localhost",port=0)
    return build("youtube","v3",credentials=credentials,cache_discovery=False)


def execute(plan, approval, secrets, service_factory=service_for, media_factory=None):
    if digest(plan)!=approval:
        raise ValueError("Exact upload approval digest required.")
    if not secrets.is_file():
        raise ValueError("Supply local OAuth desktop client secrets.")
    if "publishAt" in plan["body"]["status"]:
        scheduled=datetime.fromisoformat(plan["body"]["status"]["publishAt"].replace("Z","+00:00"))
        if scheduled<=datetime.now(timezone.utc):
            raise ValueError("Scheduled time has passed; review a new plan.")
    receipt=Path(plan["receipt"])
    if receipt.exists() or receipt.is_symlink():
        raise FileExistsError("Receipt already exists; do not duplicate uploads.")
    if media_factory is None:
        from googleapiclient.http import MediaFileUpload
        media_factory=lambda path: MediaFileUpload(str(path),mimetype="video/mp4",
                                                  chunksize=8*1024**2,resumable=True)
    if not shutil.disk_usage(receipt.parent).free>plan["bytes"]:
        raise OSError("Insufficient disk space for immutable upload copy.")
    with tempfile.TemporaryDirectory(dir=receipt.parent) as tmp:
        video=Path(tmp)/"upload.mp4"
        shutil.copyfile(plan["video"],video)
        if video.stat().st_size!=plan["bytes"] or sha256(video)!=plan["sha256"]:
            raise ValueError("Video changed after approval.")
        service=service_factory(secrets)
        channels=service.channels().list(part="id",mine=True).execute(num_retries=0)
        if [c["id"] for c in channels.get("items",[])] != [plan["channel_id"]]:
            raise ValueError("Authenticated channel does not match approved channel.")
        with receipt.open("x",encoding="utf-8") as file:
            json.dump({"status":"upload_started_verify_channel_before_retry",
                       "approval":approval,"sha256":plan["sha256"],"channel":plan["channel_id"]},file)
        try:
            request=service.videos().insert(part="snippet,status",body=plan["body"],
                                            media_body=media_factory(video),notifySubscribers=False)
            result=None
            while result is None:
                _,result=request.next_chunk(num_retries=0)
            if not result.get("id"):
                raise RuntimeError("Missing returned video ID.")
            report={"status":"uploaded","video_id":result["id"],"channel_id":plan["channel_id"],
                    "requested_privacy":plan["body"]["status"]["privacyStatus"],
                    "reported_privacy":result.get("status",{}).get("privacyStatus"),
                    "sha256":plan["sha256"]}
            receipt.write_text(json.dumps(report,indent=2),encoding="utf-8")
            return report
        except Exception:
            raise RuntimeError("Upload failed or status unknown. Check the channel before retrying.") from None


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video",type=Path)
    parser.add_argument("--metadata",type=Path,required=True)
    parser.add_argument("--receipt",type=Path,required=True)
    parser.add_argument("--client-secrets",type=Path)
    parser.add_argument("--approve")
    args=parser.parse_args()
    try:
        plan=prepare(args.video,json.loads(args.metadata.read_text(encoding="utf-8")),args.receipt)
        if not args.approve:
            print(json.dumps({"plan":plan,"approval_id":digest(plan)},ensure_ascii=False,indent=2))
        else:
            if args.client_secrets is None:
                raise ValueError("OAuth desktop client secrets are required.")
            print(json.dumps(execute(plan,args.approve,args.client_secrets),indent=2))
        return 0
    except (ValueError,OSError,RuntimeError,ImportError) as exc:
        parser.exit(2,f"Error: {exc}\n")


if __name__=="__main__":
    raise SystemExit(main())
