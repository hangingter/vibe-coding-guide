import concurrent.futures
import json
from pathlib import Path
import tempfile
import unittest

from backend.__main__ import route
from backend.store import (
    Conflict, InsufficientCredits, account, claim, finish, get_job, initialize,
    open_store, provider_operation, submit,
)


class RainlaneTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "training.db"
        initialize(self.path)
        self.headers = {"Content-Type": "application/json", "Idempotency-Key": "boat"}
        self.payload = {"subject": "纸船", "duration_seconds": 5, "camera": "tracking"}

    def request(self, db, owner="studio-a", method="POST", path="/v1/jobs", payload=None):
        return route(db, owner, method, path, self.headers,
                     json.dumps(self.payload if payload is None else payload).encode(), 10)

    def test_contract_replay_conflict_and_ownership(self):
        with open_store(self.path) as db:
            status, original = self.request(db)
            self.assertEqual(202, status)
            self.assertFalse(original["reused"])
            again = self.request(db, payload={**self.payload, "subject": " 纸船 "})[1]
            self.assertTrue(again["reused"])
            self.assertEqual(original["id"], again["id"])
            conflict, problem = self.request(db, payload={**self.payload, "subject": "狐狸"})
            self.assertEqual((409, "IDEMPOTENCY_CONFLICT"), (conflict, problem["code"]))
            self.assertEqual(17, account(db, "studio-a"))
            self.assertEqual(20, account(db, "studio-b"))
            self.assertEqual(404, self.request(db, "studio-b", "GET", original["status_url"])[0])
            self.assertEqual(404, self.request(db, "studio-b", "GET", original["status_url"] + "/media")[0])
            self.assertEqual("queued", self.request(db, "studio-a", "GET", original["status_url"])[1]["status"])
            self.assertEqual(422, self.request(db, payload={**self.payload, "duration_seconds": True})[0])
            self.assertEqual(409, self.request(db, payload={**self.payload, "duration_seconds": 8})[0])

    def test_concurrent_replay_charges_only_once(self):
        def request(_):
            with open_store(self.path) as db:
                return submit(db, "studio-a", "same", self.payload, 10)
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
            accepted = list(executor.map(request, range(20)))
        self.assertEqual(1, len({result[0] for result in accepted}))
        self.assertEqual(1, sum(not result[2] for result in accepted))
        with open_store(self.path) as db:
            self.assertEqual(17, account(db, "studio-a"))
            self.assertEqual(1, db.execute("SELECT count(*) FROM ledger WHERE event='reserve'").fetchone()[0])

    def test_expired_worker_cannot_overwrite_and_provider_replays(self):
        with open_store(self.path) as old, open_store(self.path) as new:
            job = submit(old, "studio-a", "recover", self.payload, 10)[0]
            before = claim(old, 10, 5)
            accepted = provider_operation(old, job, 11, "succeeded")
            self.assertIsNone(claim(new, 14, 5))
            after = claim(new, 15, 5)
            self.assertEqual((job, 2), (after["id"], after["attempt"]))
            self.assertNotEqual(before["lease_token"], after["lease_token"])
            self.assertEqual(tuple(accepted), tuple(provider_operation(new, job, 16, "failed")))
            self.assertFalse(finish(old, job, before["lease_token"], 16, "failed"))
            self.assertTrue(finish(new, job, after["lease_token"], 17, "succeeded",
                                   result=accepted["result"]))
            self.assertFalse(finish(new, job, after["lease_token"], 18, "failed"))
            self.assertEqual("succeeded", get_job(old, "studio-a", job)["status"])
            status, video = self.request(new, "studio-a", "GET", f"/v1/jobs/{job}/media")
            self.assertEqual(200, status)
            self.assertEqual(b"ftyp", video[4:8])
            self.assertEqual(1, new.execute("SELECT count(*) FROM provider_calls").fetchone()[0])
            self.assertEqual(17, account(old, "studio-a"))

    def test_failed_releases_but_unknown_must_hold(self):
        with open_store(self.path) as db:
            failed = submit(db, "studio-a", "fail", self.payload, 1)[0]
            first = claim(db, 1, 10)
            self.assertTrue(finish(db, failed, first["lease_token"], 2, "failed", error="VENDOR_DECLINED"))
            self.assertFalse(finish(db, failed, first["lease_token"], 3, "failed"))
            self.assertEqual(20, account(db, "studio-a"))
            review = submit(db, "studio-a", "unknown", self.payload, 4)[0]
            second = claim(db, 4, 10)
            self.assertTrue(finish(db, review, second["lease_token"], 5, "review", error="VENDOR_UNKNOWN"))
            self.assertEqual(17, account(db, "studio-a"))
            self.assertIsNone(claim(db, 999, 10))
            self.assertEqual(17, db.execute("SELECT sum(delta) FROM ledger WHERE owner='studio-a'").fetchone()[0])

    def test_credits_never_go_negative(self):
        with open_store(self.path) as db:
            for index in range(4):
                submit(db, "studio-a", f"order-{index}", {**self.payload, "duration_seconds": 8}, 10)
            self.assertEqual(0, account(db, "studio-a"))
            with self.assertRaises(InsufficientCredits):
                submit(db, "studio-a", "order-extra", self.payload, 10)
            with self.assertRaises(Conflict):
                submit(db, "studio-a", "order-0", self.payload, 10)
            self.assertEqual(4, db.execute("SELECT count(*) FROM jobs").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
