"""Validate and digest structured storyboard proposals before requesting execution."""
import hashlib
import json

CAMERAS = {"wide", "tracking", "close"}


def validate_storyboard(value, expected_seconds):
    if not isinstance(value, dict) or set(value) != {"shots"}:
        raise ValueError("TOP_LEVEL_SCHEMA")
    shots = value["shots"]
    if not isinstance(shots, list) or not 1 <= len(shots) <= 4:
        raise ValueError("SHOT_COUNT")
    normalized = []
    seen = set()
    for shot in shots:
        if not isinstance(shot, dict) or set(shot) != {"id", "subject", "camera", "seconds"}:
            raise ValueError("SHOT_SCHEMA")
        identifier = shot["id"]
        if not isinstance(identifier, str) or not 1 <= len(identifier.strip()) <= 30:
            raise ValueError("SHOT_ID")
        identifier = identifier.strip()
        if identifier in seen:
            raise ValueError("DUPLICATE_SHOT")
        seen.add(identifier)
        subject = shot["subject"]
        if not isinstance(subject, str) or not 1 <= len(subject.strip()) <= 120:
            raise ValueError("SHOT_SUBJECT")
        if not isinstance(shot["camera"], str) or shot["camera"] not in CAMERAS:
            raise ValueError("SHOT_CAMERA")
        if type(shot["seconds"]) is not int or not 1 <= shot["seconds"] <= 8:
            raise ValueError("SHOT_SECONDS")
        normalized.append({**shot, "id": identifier, "subject": subject.strip()})
    if sum(shot["seconds"] for shot in normalized) != expected_seconds:
        raise ValueError("DURATION_MISMATCH")
    return {"shots": normalized}


def digest(value):
    canonical = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def baseline(subject, camera, seconds):
    return validate_storyboard(
        {"shots": [{"id": "s1", "subject": subject, "camera": camera, "seconds": seconds}]},
        seconds,
    )
