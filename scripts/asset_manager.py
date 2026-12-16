#!/usr/bin/env python3
"""Register and validate project media assets with provenance and SHA-256 checks."""
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ASSET_KINDS = {"image", "video", "vector", "audio", "font", "document", "other"}
AUDIO_ROLES = {"narration", "music", "sound_effect", "ambience"}
SOURCE_TYPES = {"generated", "imported", "original_recording", "created_in_project"}
LICENCE_STATES = {"unknown", "pending_verification", "verified", "restricted", "public_domain", "user_owned"}
REVIEW_STATES = {"pending", "approved", "rejected"}
SAFE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
MANIFEST_VERSION = "1.0"


def _valid_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def _safe_project_file(project_root: Path, relative_path: Any) -> Path:
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise ValueError("file must be a non-empty project-relative path.")
    candidate = Path(relative_path)
    if candidate.is_absolute():
        raise ValueError("absolute asset paths are not allowed.")
    root = project_root.resolve()
    resolved = (root / candidate).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError("asset path escapes the project directory.") from exc
    if not resolved.is_file():
        raise ValueError(f"asset file does not exist: {relative_path}")
    return resolved


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_manifest(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"schema_version": MANIFEST_VERSION, "assets": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"asset manifest is unreadable or invalid JSON: {exc}") from exc
    if not isinstance(data, dict) or data.get("schema_version") != MANIFEST_VERSION:
        raise ValueError(f"asset manifest must be an object with schema_version {MANIFEST_VERSION!r}.")
    if not isinstance(data.get("assets"), list):
        raise ValueError("asset manifest assets must be an array.")
    return data


def validate_asset_record(project_root: Path, record: dict[str, Any]) -> list[str]:
    """Validate one stored record against the actual project file."""
    errors: list[str] = []
    if not isinstance(record, dict):
        return ["asset record must be an object."]
    asset_id = record.get("asset_id")
    if not isinstance(asset_id, str) or not SAFE_ID.fullmatch(asset_id):
        errors.append("asset_id must be a safe identifier (letters, numbers, dot, underscore, hyphen).")
    if record.get("kind") not in ASSET_KINDS:
        errors.append(f"kind must be one of: {', '.join(sorted(ASSET_KINDS))}.")
    if record.get("source_type") not in SOURCE_TYPES:
        errors.append(f"source_type must be one of: {', '.join(sorted(SOURCE_TYPES))}.")
    if record.get("licence_status") not in LICENCE_STATES:
        errors.append(f"licence_status must be one of: {', '.join(sorted(LICENCE_STATES))}.")
    if record.get("review_status") not in REVIEW_STATES:
        errors.append(f"review_status must be one of: {', '.join(sorted(REVIEW_STATES))}.")
    if not _valid_timestamp(record.get("created_at")):
        errors.append("created_at must be an ISO-8601 timestamp.")
    for field in ("shot_id", "provider", "model", "prompt_reference", "licence_name", "licence_url", "attribution"):
        value = record.get(field)
        if value is not None and not isinstance(value, str):
            errors.append(f"{field} must be a string or null.")
    for field in ("z_index",):
        value = record.get(field)
        if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
            errors.append(f"{field} must be an integer.")
    for field, low, high in (("depth", 0, 1), ("scale", 0.05, 4), ("opacity", 0, 1)):
        value = record.get(field)
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or value < low or value > high):
            errors.append(f"{field} must be between {low} and {high}.")
    keyframes = record.get("keyframes")
    if keyframes is not None:
        if not isinstance(keyframes, list) or len(keyframes) < 2 or len(keyframes) > 100:
            errors.append("keyframes must contain between 2 and 100 entries.")
        else:
            previous = -1.0
            for index, point in enumerate(keyframes):
                if not isinstance(point, dict):
                    errors.append(f"keyframes[{index}] must be an object.")
                    continue
                time = point.get("time")
                if isinstance(time, bool) or not isinstance(time, (int, float)) or not math.isfinite(time) or time < 0 or time <= previous:
                    errors.append("keyframe times must be finite, non-negative and strictly increasing.")
                else:
                    previous = float(time)
                for field, low, high in (("x",0,1),("y",0,1),("rotation",-360,360)):
                    value = point.get(field)
                    if value is not None and (isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not low <= value <= high):
                        errors.append(f"keyframes[{index}].{field} must be between {low} and {high}.")
    position = record.get("position")
    if position is not None:
        if not isinstance(position, dict):
            errors.append("position must be an object with normalized x and y.")
        else:
            for axis in ("x", "y"):
                value = position.get(axis)
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
                    errors.append(f"position.{axis} must be between 0 and 1.")
    role = record.get("audio_role")
    if role is not None and role not in AUDIO_ROLES:
        errors.append("audio_role must be narration, music, sound_effect or ambience.")
    if record.get("kind") == "audio" and role is None:
        errors.append("audio assets must declare audio_role.")
    if record.get("kind") != "audio" and role is not None:
        errors.append("audio_role may only be set for audio assets.")
    if record.get("source_type") == "generated" and not record.get("provider"):
        errors.append("generated assets must identify their provider.")
    if record.get("licence_status") == "verified" and not record.get("licence_name"):
        errors.append("verified licence status requires licence_name.")
    if record.get("review_status") in {"approved", "rejected"}:
        if not record.get("reviewer") or not _valid_timestamp(record.get("reviewed_at")):
            errors.append("approved/rejected assets require reviewer and ISO-8601 reviewed_at.")

    try:
        path = _safe_project_file(project_root, record.get("file"))
    except ValueError as exc:
        errors.append(str(exc))
        return errors

    actual_hash = _sha256(path)
    if record.get("sha256") != actual_hash:
        errors.append("sha256 does not match the current asset file.")
    if record.get("file_size_bytes") != path.stat().st_size:
        errors.append("file_size_bytes does not match the current asset file.")
    mime_type, _ = mimetypes.guess_type(path.name)
    declared_mime = record.get("mime_type")
    if not isinstance(declared_mime, str) or "/" not in declared_mime:
        errors.append("mime_type must be a valid type/subtype string.")
    elif (mime_type and declared_mime != mime_type
          and {declared_mime, mime_type} != {"audio/wav", "audio/x-wav"}):
        errors.append(f"mime_type {declared_mime!r} does not match filename-detected type {mime_type!r}.")
    return errors


def register_asset(project_root: Path, manifest_path: Path, spec: dict[str, Any]) -> dict[str, Any]:
    """Register an existing file. The asset is always pending review unless reviewed explicitly."""
    if not isinstance(spec, dict):
        raise ValueError("asset specification must be a JSON object.")
    asset_id = spec.get("asset_id")
    if not isinstance(asset_id, str) or not SAFE_ID.fullmatch(asset_id):
        raise ValueError("asset_id must be a safe identifier.")
    data = _load_manifest(manifest_path)
    if any(isinstance(item, dict) and item.get("asset_id") == asset_id for item in data["assets"]):
        raise ValueError(f"asset_id already exists: {asset_id}")
    path = _safe_project_file(project_root, spec.get("file"))
    mime_type = spec.get("mime_type") or mimetypes.guess_type(path.name)[0]
    if not mime_type:
        raise ValueError("mime_type is required when it cannot be inferred from the file extension.")
    record = {
        "asset_id": asset_id,
        "shot_id": spec.get("shot_id"),
        "kind": spec.get("kind"),
        "file": spec.get("file"),
        "mime_type": mime_type,
        "file_size_bytes": path.stat().st_size,
        "sha256": _sha256(path),
        "source_type": spec.get("source_type"),
        "provider": spec.get("provider"),
        "model": spec.get("model"),
        "prompt_reference": spec.get("prompt_reference"),
        "created_at": spec.get("created_at"),
        "audio_role": spec.get("audio_role"),
        "z_index": spec.get("z_index"),
        "depth": spec.get("depth"),
        "position": spec.get("position"),
        "scale": spec.get("scale"),
        "opacity": spec.get("opacity"),
        "keyframes": spec.get("keyframes"),
        "licence_status": spec.get("licence_status", "unknown"),
        "licence_name": spec.get("licence_name"),
        "licence_url": spec.get("licence_url"),
        "attribution": spec.get("attribution"),
        "review_status": spec.get("review_status", "pending"),
        "reviewer": spec.get("reviewer"),
        "reviewed_at": spec.get("reviewed_at"),
        "notes": spec.get("notes"),
    }
    errors = validate_asset_record(project_root, record)
    if errors:
        raise ValueError("asset record rejected: " + " ".join(errors))
    data["assets"].append(record)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return record


def validate_manifest(project_root: Path, manifest_path: Path) -> list[str]:
    data = _load_manifest(manifest_path)
    errors: list[str] = []
    seen: set[str] = set()
    for index, record in enumerate(data["assets"]):
        prefix = f"assets[{index}]"
        if not isinstance(record, dict):
            errors.append(f"{prefix}: asset record must be an object.")
            continue
        asset_id = record.get("asset_id")
        if isinstance(asset_id, str):
            if asset_id in seen:
                errors.append(f"{prefix}: duplicate asset_id {asset_id!r}.")
            seen.add(asset_id)
        errors.extend(f"{prefix}: {item}" for item in validate_asset_record(project_root, record))
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    register = sub.add_parser("register", help="register an existing project media file")
    register.add_argument("--project-root", type=Path, required=True)
    register.add_argument("--manifest", type=Path, required=True)
    register.add_argument("--spec", type=Path, required=True)
    validate = sub.add_parser("validate", help="validate every asset and its provenance record")
    validate.add_argument("--project-root", type=Path, required=True)
    validate.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "register":
            spec = json.loads(args.spec.read_text(encoding="utf-8"))
            register_asset(args.project_root, args.manifest, spec)
            print(f"Registered asset in {args.manifest}; review status remains pending.")
            return 0
        errors = validate_manifest(args.project_root, args.manifest)
        if errors:
            for error in errors:
                print(f"ERROR: {error}")
            return 1
        print("OK: all asset files, hashes and provenance records are valid.")
        return 0
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
