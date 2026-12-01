"""Loopback-only API and fake provider worker for the Rainlane practicum."""
import argparse
import json
import re
import secrets
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .store import (
    Conflict, InsufficientCredits, account, claim, finish, get_job, initialize,
    open_store, provider_operation, submit,
)

MEDIA = Path(__file__).with_name("preview.mp4")
ROOT = Path(__file__).resolve().parents[1]
STATIC = {
    "/workbench/": (ROOT / "workbench/index.html", "text/html; charset=utf-8"),
    "/workbench/app.css": (ROOT / "web/app.css", "text/css; charset=utf-8"),
    "/workbench/workbench.js": (ROOT / "workbench/workbench.js", "text/javascript; charset=utf-8"),
}
TOKENS = {"local-a": "studio-a", "local-b": "studio-b"}
JOB_ID = re.compile(r"^/v1/jobs/([a-f0-9]{32})(/media)?$")
REQUEST_KEY = re.compile(r"^[a-zA-Z0-9_-]{1,80}$")


def parse_payload(raw):
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) - {"subject", "duration_seconds", "camera"}:
        raise ValueError("BAD_FIELDS")
    subject = data.get("subject")
    if not isinstance(subject, str) or not 1 <= len(subject.strip()) <= 120:
        raise ValueError("BAD_SUBJECT")
    duration = data.get("duration_seconds")
    if type(duration) is not int or duration not in (3, 5, 8):
        raise ValueError("BAD_DURATION")
    camera = data.get("camera")
    if camera not in ("tracking", "wide", "close"):
        raise ValueError("BAD_CAMERA")
    return {"subject": subject.strip(), "duration_seconds": duration, "camera": camera}


def route(db, owner, method, path, headers, raw, now):
    if method == "GET" and path == "/v1/account":
        return 200, {"available_units": account(db, owner)}
    if method == "POST" and path == "/v1/jobs":
        if headers.get("Content-Type", "").split(";", 1)[0].strip().lower() != "application/json":
            return 415, {"code": "UNSUPPORTED_MEDIA_TYPE"}
        key = headers.get("Idempotency-Key", "")
        if not REQUEST_KEY.fullmatch(key):
            return 400, {"code": "BAD_IDEMPOTENCY_KEY"}
        try:
            payload = parse_payload(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return 400, {"code": "BAD_JSON"}
        except ValueError as error:
            return 422, {"code": str(error)}
        try:
            job_id, status, reused = submit(db, owner, key, payload, now)
        except Conflict:
            return 409, {"code": "IDEMPOTENCY_CONFLICT"}
        except InsufficientCredits:
            return 409, {"code": "INSUFFICIENT_CREDITS"}
        return 202, {"id": job_id, "status": status, "status_url": f"/v1/jobs/{job_id}", "reused": reused}
    match = JOB_ID.fullmatch(path)
    if method == "GET" and match:
        job = get_job(db, owner, match[1])
        if job and match[2] and job["status"] == "succeeded":
            return 200, MEDIA.read_bytes()
        if job and not match[2]:
            job.pop("result")
            if job["status"] == "succeeded":
                job["media_url"] = f"/v1/jobs/{match[1]}/media"
            return 200, job
    return 404, {"code": "NOT_FOUND"}


def make_handler(database):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            # Log only intentional diagnostic fields in dispatch.
            return

        def response(self, status, data, request_id, content_type=None):
            if isinstance(data, bytes):
                body, content_type = data, content_type or "video/mp4"
            else:
                body = json.dumps({**data, "request_id": request_id}, ensure_ascii=False).encode()
                content_type = "application/json; charset=utf-8"
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Request-Id", request_id)
            self.end_headers()
            self.wfile.write(body)
            print(json.dumps({"request_id": request_id, "http_status": status, "method": self.command}),
                  flush=True)

        def dispatch(self):
            request_id = uuid.uuid4().hex[:16]
            path = urlsplit(self.path).path
            if self.command == "GET" and path in STATIC:
                file, content_type = STATIC[path]
                self.response(200, file.read_bytes(), request_id, content_type)
                return
            if self.command == "GET" and path == "/health":
                self.response(200, {"status": "ok"}, request_id)
                return
            value = self.headers.get("Authorization", "")
            owner = next((owner for token, owner in TOKENS.items() if value.isascii()
                          and secrets.compare_digest(value, f"Bearer {token}")), None)
            if owner is None:
                self.response(401, {"code": "UNAUTHORIZED"}, request_id)
                return
            raw = b""
            if self.command == "POST":
                self.connection.settimeout(5)
                size = self.headers.get("Content-Length", "")
                if not size.isascii() or not size.isdecimal() or len(size) > 5:
                    self.response(400, {"code": "BAD_CONTENT_LENGTH"}, request_id)
                    return
                if int(size) > 4096:
                    self.response(413, {"code": "PAYLOAD_TOO_LARGE"}, request_id)
                    return
                raw = self.rfile.read(int(size))
            with open_store(database) as db:
                result = route(db, owner, self.command, path, self.headers, raw, time.time())
            self.response(*result, request_id)

        do_GET = dispatch
        do_POST = dispatch

    return Handler


def serve(path, port):
    with ThreadingHTTPServer(("127.0.0.1", port), make_handler(path)) as server:
        print(f"http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


def worker(path, delay, lease, outcome):
    with open_store(path) as db:
        while True:
            job = claim(db, time.time(), lease)
            if not job:
                time.sleep(0.2)
                continue
            time.sleep(delay)
            response = provider_operation(db, job["id"], time.time(), outcome)
            print(json.dumps({"event": "provider_accepted", "job": job["id"], "attempt": job["attempt"]}), flush=True)
            status = response["outcome"]
            error = {"failed": "PROVIDER_REJECTED", "review": "PROVIDER_STATE_UNKNOWN"}.get(status)
            committed = finish(db, job["id"], job["lease_token"], time.time(), status,
                               result=response["result"], error=error)
            print(json.dumps({"event": "finished", "job": job["id"], "accepted": committed}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("serve", "worker"))
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8081)
    parser.add_argument("--delay", type=float, default=2)
    parser.add_argument("--lease", type=float, default=10)
    parser.add_argument("--outcome", choices=("succeeded", "failed", "review"), default="succeeded")
    parser.add_argument("--initial-units", type=int, default=20)
    args = parser.parse_args()
    if args.delay < 0 or args.lease <= args.delay:
        parser.error("require 0 <= delay < lease")
    if not 1 <= args.initial_units <= 10000:
        parser.error("initial units must be between 1 and 10000")
    initialize(args.db, args.initial_units)
    try:
        if args.command == "serve":
            serve(args.db, args.port)
        else:
            worker(args.db, args.delay, args.lease, args.outcome)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
