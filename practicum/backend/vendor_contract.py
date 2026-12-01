"""Normalize a prediction and conservatively classify ambiguous start failures."""
from dataclasses import dataclass
import re

PREDICTION_ID = re.compile(r"^[a-zA-Z0-9_-]{1,120}$")


@dataclass(frozen=True)
class Prediction:
    id: str
    phase: str
    artifact: str = ""


def normalize_prediction(body):
    if not isinstance(body, dict) or not isinstance(body.get("id"), str) or not PREDICTION_ID.fullmatch(body["id"]):
        raise ValueError("INVALID_PREDICTION_ID")
    status = body.get("status")
    if status in ("starting", "processing"):
        return Prediction(body["id"], "pending")
    if status in ("failed", "canceled", "aborted"):
        return Prediction(body["id"], "terminal_non_success")
    if status == "succeeded":
        output = body.get("output")
        if isinstance(output, list) and len(output) == 1:
            output = output[0]
        if not isinstance(output, str) or not output.startswith("https://"):
            return Prediction(body["id"], "artifact_unavailable")
        # The download component must authorize this URL before resolving it.
        return Prediction(body["id"], "ready_to_fetch", output)
    raise ValueError("UNKNOWN_VENDOR_STATUS")


def classify_start_failure(http_status=None, remote_acceptance_known=False):
    if remote_acceptance_known:
        return "query_existing_prediction"
    if http_status in (400, 401, 403, 422):
        return "rejected"
    return "review_unknown_acceptance"
