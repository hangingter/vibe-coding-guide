import json
from pathlib import Path
import tempfile
import unittest

from experiments.replicate_probe import read_existing, request_json, start


class TempProbeTests(unittest.TestCase):
    def test_start_does_not_repeat_when_record_exists(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "one.jsonl"
            calls = []
            def request(endpoint, key, body=None):
                calls.append((endpoint, body))
                return {"id": "p1", "status": "processing"}
            self.assertEqual("p1", start("demo/official", {"prompt": "paper boat"}, path, "fake-token", request))
            with self.assertRaises(FileExistsError):
                start("demo/official", {"prompt": "paper boat"}, path, "fake-token", request)
            self.assertEqual("processing", read_existing(path, "fake-token", request)["status"])
            self.assertEqual([("/v1/models/demo/official/predictions", {"input": {"prompt": "paper boat"}}),
                              ("/v1/predictions/p1", None)], calls)
            self.assertNotIn("fake-token", path.read_text())

    def test_ambiguous_start_persists_review_and_refuses_query(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "unknown.jsonl"
            def timed_out(*_):
                raise TimeoutError("uncertain")
            with self.assertRaises(TimeoutError):
                start("demo/official", {"prompt": "paper boat"}, path, "fake-token", timed_out)
            self.assertEqual("review_unknown_acceptance", json.loads(path.read_text().splitlines()[-1])["state"])
            with self.assertRaisesRegex(ValueError, "no confirmed ID"):
                read_existing(path, "fake-token", timed_out)

    def test_http_request_cannot_use_a_different_origin(self):
        class FixedOpener:
            def open(self, request, timeout):
                from io import BytesIO
                if request.full_url != "https://api.replicate.com/v1/models/demo/official/predictions":
                    raise AssertionError(request.full_url)
                return BytesIO(b'{"id":"test-id"}')
        self.assertEqual("test-id", request_json("/v1/models/demo/official/predictions", "fake-token", {},
                                                opener=FixedOpener())["id"])
        with self.assertRaises(ValueError):
            request_json("/v1/predictions/../../other", "fake-token", opener=FixedOpener())


if __name__ == "__main__":
    unittest.main()
