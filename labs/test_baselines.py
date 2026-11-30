import io
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from job_store import claim, finish, open_store, submit
from local_pipeline import handle_request
from paired_evaluation import estimate, load_differences
from queue_experiment import simulate


class BaselineChecks(unittest.TestCase):
    def test_stale_worker_is_fenced_after_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "jobs.db"
            with closing(open_store(path)) as first, closing(open_store(path)) as second:
                job = submit(first, "learner", "one", "paper boat")
                self.assertEqual(job, submit(second, "learner", "one", "paper boat"))
                with self.assertRaises(ValueError):
                    submit(second, "learner", "one", "other")
                old = claim(first, now=10, lease_seconds=5)
                self.assertIsNone(claim(second, now=14, lease_seconds=5))
                new = claim(second, now=15, lease_seconds=5)
                self.assertEqual(job, new["id"])
                self.assertFalse(finish(first, job, old["token"], 16, "old.mp4"))
                self.assertTrue(finish(second, job, new["token"], 16, "new.mp4"))
                self.assertFalse(finish(second, job, new["token"], 17, "replay.mp4"))
                self.assertEqual(first.execute("SELECT result FROM jobs WHERE id = ?", (job,)).fetchone()[0], "new.mp4")

    def test_http_contract_from_acceptance_to_completion(self):
        with closing(open_store(":memory:")) as db:
            headers = {"Idempotency-Key": "api-test"}
            payload = b'{"subject":"paper boat","duration_seconds":5}'
            status, data = handle_request(db, "POST", "/jobs", headers, payload)
            self.assertEqual(status, 202)
            self.assertEqual(handle_request(db, "POST", "/jobs", headers, payload), (status, data))
            self.assertEqual(handle_request(db, "POST", "/jobs", headers,
                                           b'{"subject":"fox","duration_seconds":5}')[0], 409)
            self.assertEqual(handle_request(db, "GET", data["status_url"], {})[1]["status"], "queued")
            job = claim(db, 100, 10)
            self.assertTrue(finish(db, job["id"], job["token"], 102, "mock://video/1"))
            self.assertEqual(handle_request(db, "GET", data["status_url"], {})[1]["status"], "succeeded")

    def test_workers_and_queue_limit(self):
        rows = list(simulate(2, 0, 200, 30, 5, 11))
        self.assertTrue(any(row[4] == "rejected" for row in rows))
        accepted = [row for row in rows if row[4] == "accepted"]
        for _, arrival, start, _, _ in accepted:
            self.assertEqual(arrival, start)
            active = sum(other_start <= start < other_end for _, _, other_start, other_end, _ in accepted)
            self.assertLessEqual(active, 2)

    def test_pairing_checks_and_ties(self):
        balanced = io.StringIO("prompt_id,a,b\nx,4,4\ny,5,5\n")
        self.assertEqual(estimate(load_differences(balanced))["bootstrap_percentile_95"], [0, 0])
        bad = io.StringIO("prompt_id,a,b\nx,4,4\ny,5,\n")
        with self.assertRaises(ValueError):
            load_differences(bad)


if __name__ == "__main__":
    unittest.main()
