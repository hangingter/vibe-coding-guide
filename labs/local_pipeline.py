"""Single-user localhost reference for HTTP -> SQLite -> fake video worker."""
import argparse
import json
import time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from job_store import claim, finish, open_store, submit

OWNER = "local-learner"


def handle_request(db, method, target, headers, raw_body=b""):
    path = urlparse(target).path
    if method == "POST" and path == "/jobs":
        key = headers.get("Idempotency-Key", "").strip()
        if not key or len(key) > 80:
            return 400, {"code": "BAD_REQUEST_KEY"}
        try:
            fields = json.loads(raw_body)
            if not isinstance(fields, dict):
                return 400, {"code": "BAD_PAYLOAD"}
            subject = fields.get("subject")
            duration = fields.get("duration_seconds")
            if not isinstance(subject, str) or not 1 <= len(subject.strip()) <= 100:
                return 400, {"code": "BAD_SUBJECT"}
            if type(duration) is not int or duration not in {3, 5, 8}:
                return 400, {"code": "BAD_DURATION"}
            payload = json.dumps({"subject": subject.strip(), "duration_seconds": duration},
                                 sort_keys=True, ensure_ascii=False)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return 400, {"code": "BAD_JSON"}
        try:
            job_id = submit(db, OWNER, key, payload)
        except ValueError:
            return 409, {"code": "KEY_PAYLOAD_CONFLICT"}
        return 202, {"id": job_id, "status_url": f"/jobs/{job_id}"}
    if method == "GET" and path.startswith("/jobs/"):
        job_id = path.removeprefix("/jobs/")
        if job_id.isascii() and job_id.isdecimal() and len(job_id) <= 18:
            row = db.execute("SELECT id, status, result FROM jobs WHERE id = ? AND owner = ?",
                             (int(job_id), OWNER)).fetchone()
            if row is not None:
                return 200, dict(row)
    return 404, {"code": "NOT_FOUND"}


def serve(db_path, port):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, payload):
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def dispatch(self):
            self.connection.settimeout(5)
            raw_body = b""
            if self.command == "POST":
                length = self.headers.get("Content-Length", "0")
                if not length.isascii() or not length.isdecimal() or len(length) > 6:
                    self.respond(400, {"code": "BAD_CONTENT_LENGTH"})
                    return
                if int(length) > 4096:
                    self.respond(413, {"code": "INPUT_TOO_LARGE"})
                    return
                raw_body = self.rfile.read(int(length))
            with closing(open_store(db_path)) as db:
                self.respond(*handle_request(db, self.command, self.path, self.headers, raw_body))

        do_GET = dispatch
        do_POST = dispatch

    with closing(open_store(db_path)):
        pass
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"Listening on http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


def work(db_path):
    with closing(open_store(db_path)) as db:
        while True:
            job = claim(db, time.time(), lease_seconds=10)
            if job is None:
                time.sleep(0.25)
                continue
            print(f"claimed {job['id']}", flush=True)
            time.sleep(3)
            result = f"mock://video/{job['id']}"
            accepted = finish(db, job["id"], job["token"], time.time(), result)
            print(f"finished {job['id']}: {accepted}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("api", "worker"))
    parser.add_argument("--db", type=Path, default=Path("course-jobs.db"))
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    try:
        if args.role == "api":
            serve(args.db, args.port)
        else:
            work(args.db)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
