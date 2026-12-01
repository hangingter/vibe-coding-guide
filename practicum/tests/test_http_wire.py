import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from backend.__main__ import make_handler
from backend.store import claim, finish, initialize, open_store


class FakeConnection:
    """Exercise BaseHTTPRequestHandler parsing and response serialization without a TCP listener."""
    def __init__(self, request):
        self.input = io.BytesIO(request)
        self.output = bytearray()

    def makefile(self, mode, *_):
        assert mode == "rb"
        return self.input

    def sendall(self, data):
        self.output.extend(data)

    def settimeout(self, _):
        pass


class HttpWireTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "wire.db"
        initialize(self.path)
        self.handler = make_handler(self.path)

    def call(self, path, token=None, request_body=None):
        method = "POST" if request_body is not None else "GET"
        lines = [f"{method} {path} HTTP/1.1", "Host: localhost", "Connection: close"]
        if token:
            lines.append(f"Authorization: Bearer {token}")
        if request_body is not None:
            lines.extend(["Content-Type: application/json", "Idempotency-Key: wire-test",
                          f"Content-Length: {len(request_body)}"])
        message = "\r\n".join(lines).encode() + b"\r\n\r\n" + (request_body or b"")
        conn = FakeConnection(message)
        logfile = io.StringIO()
        with contextlib.redirect_stdout(logfile):
            self.handler(conn, ("local-test", 0), None)
        header, body = bytes(conn.output).split(b"\r\n\r\n", maxsplit=1)
        if token:
            self.assertNotIn(token, logfile.getvalue())
        return int(header.split()[1]), header, body

    def test_full_http_boundary_and_preview(self):
        self.assertEqual(200, self.call("/health")[0])
        self.assertEqual(401, self.call("/v1/account")[0])
        self.assertIn(b"Content-Type: text/html", self.call("/workbench/")[1])
        self.assertIn(b"Content-Type: text/javascript", self.call("/workbench/workbench.js")[1])
        self.assertEqual(401, self.call("/workbench/unlisted")[0])

        submission = b'{"subject":"paper boat","camera":"tracking","duration_seconds":5}'
        code, headers, body = self.call("/v1/jobs", "local-a", submission)
        self.assertEqual(202, code)
        self.assertIn(b"X-Request-Id: ", headers)
        queued = json.loads(body)
        location = queued["status_url"]
        self.assertEqual(404, self.call(location, "local-b")[0])
        self.assertEqual("queued", json.loads(self.call(location, "local-a")[2])["status"])
        self.assertEqual(404, self.call(location + "/media", "local-a")[0])

        with open_store(self.path) as db:
            job = claim(db, 100, 5)
            self.assertTrue(finish(db, job["id"], job["lease_token"], 101,
                                   "succeeded", result="preview.mp4"))
        media_url = json.loads(self.call(location, "local-a")[2])["media_url"]
        self.assertEqual(404, self.call(media_url, "local-b")[0])
        code, headers, media = self.call(media_url, "local-a")
        self.assertEqual(200, code)
        self.assertIn(b"Content-Type: video/mp4", headers)
        self.assertEqual(b"ftyp", media[4:8])


if __name__ == "__main__":
    unittest.main()
