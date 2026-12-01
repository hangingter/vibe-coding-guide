"""Manual, single-job staging probe using the documented Replicate official-model API."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import urllib.error
import urllib.request

ORIGIN = "https://api.replicate.com"
MODEL = re.compile(r"^[a-zA-Z0-9_-]+/[a-zA-Z0-9_-]+$")
PREDICTION_ID = re.compile(r"^[a-zA-Z0-9_-]{1,120}$")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@contextmanager
def exclusive_record(path):
    # Opening in exclusive mode prevents re-submission with the same record.
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as record:
        yield record


def snapshot(record, item):
    record.write(json.dumps(item, ensure_ascii=False) + "\n")
    record.flush()
    os.fsync(record.fileno())


def request_json(path, key, body=None, opener=None):
    if opener is None:
        opener = urllib.request.build_opener(NoRedirect())
    model_prefix, model_suffix = "/v1/models/", "/predictions"
    prediction_prefix = "/v1/predictions/"
    path_is_model = (path.startswith(model_prefix) and path.endswith(model_suffix)
                     and MODEL.fullmatch(path.removeprefix(model_prefix).removesuffix(model_suffix)))
    path_is_prediction = (path.startswith(prediction_prefix)
                          and PREDICTION_ID.fullmatch(path.removeprefix(prediction_prefix)))
    if not path_is_model and not path_is_prediction:
        raise ValueError("unexpected Replicate endpoint")
    headers = {"Authorization": "Bearer " + key}
    if body is not None:
        headers.update({"Content-Type": "application/json", "Cancel-After": "2m"})
    request = urllib.request.Request(
        ORIGIN + path, data=None if body is None else json.dumps(body).encode(), headers=headers,
    )
    with opener.open(request, timeout=8) as response:
        raw = response.read(65537)
    if len(raw) > 65536:
        raise ValueError("vendor response too large")
    data = json.loads(raw)
    prediction_id = data.get("id") if isinstance(data, dict) else None
    if not isinstance(prediction_id, str) or not PREDICTION_ID.fullmatch(prediction_id):
        raise ValueError("vendor prediction ID missing or invalid")
    return data


def start(model, source, record_path, key, request=request_json):
    if not MODEL.fullmatch(model) or not isinstance(source, dict) or not source:
        raise ValueError("expected official-model owner/name and a nonempty JSON dictionary")
    with exclusive_record(record_path) as record:
        snapshot(record, {"state": "creating", "model": model})
        try:
            data = request(f"/v1/models/{model}/predictions", key, {"input": source})
        except (OSError, ValueError, urllib.error.URLError):
            snapshot(record, {"state": "review_unknown_acceptance"})
            raise
        snapshot(record, {"state": "accepted", "prediction_id": data["id"]})
    return data["id"]


def read_existing(record_path, key, request=request_json):
    rows = [json.loads(line) for line in record_path.read_text(encoding="utf-8").splitlines()]
    last = rows[-1] if rows else {}
    identifier = last.get("prediction_id")
    if not isinstance(identifier, str) or not PREDICTION_ID.fullmatch(identifier):
        raise ValueError("record has no confirmed ID; reconcile in vendor dashboard before doing anything else")
    return request(f"/v1/predictions/{identifier}", key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare", help="validate the inputs without contacting the vendor")
    begin = commands.add_parser("start", help="make a single potentially billable request")
    for command in (prepare, begin):
        command.add_argument("--model", required=True)
        command.add_argument("--input", type=Path, required=True)
    begin.add_argument("--record", type=Path, required=True)
    begin.add_argument("--authorized-staging-charge", action="store_true")
    inspect = commands.add_parser("inspect")
    inspect.add_argument("--record", type=Path, required=True)
    args = parser.parse_args()

    try:
        if args.command in {"prepare", "start"}:
            source = json.loads(args.input.read_text(encoding="utf-8"))
            if not MODEL.fullmatch(args.model) or not isinstance(source, dict) or not source:
                parser.error("expected official-model owner/name and nonempty input JSON object")
            if args.command == "prepare":
                print(json.dumps({"model": args.model, "input_fields": sorted(source), "network": False}))
                return
            if not args.authorized_staging_charge:
                parser.error("verify the vendor account, price and budget before authorizing one staging charge")
        key = os.environ.get("REPLICATE_API_TOKEN")
        if not key:
            parser.error("REPLICATE_API_TOKEN is missing from this environment")
        if args.command == "start":
            print("accepted prediction:", start(args.model, source, args.record, key))
        else:
            data = read_existing(args.record, key)
            print(json.dumps({"id": data["id"], "status": data.get("status"),
                              "has_output": bool(data.get("output"))}))
    except FileExistsError:
        parser.exit(2, "record already exists; inspect it or reconcile in the vendor dashboard\n")
    except (OSError, ValueError, urllib.error.URLError):
        parser.exit(2, "probe failed; the record may require supplier reconciliation. No automatic retry.\n")


if __name__ == "__main__":
    main()
