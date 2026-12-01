import unittest

from backend.vendor_contract import classify_start_failure, normalize_prediction


class VendorContractTests(unittest.TestCase):
    def test_provider_pending_success_and_missing_artifact(self):
        self.assertEqual("pending", normalize_prediction({"id": "p1", "status": "processing"}).phase)
        valid = normalize_prediction({"id": "p1", "status": "succeeded", "output": ["https://media.example/sample.mp4"]})
        self.assertEqual("ready_to_fetch", valid.phase)
        self.assertEqual("artifact_unavailable", normalize_prediction({"id": "p1", "status": "succeeded"}).phase)
        self.assertEqual("terminal_non_success", normalize_prediction({"id": "p1", "status": "canceled"}).phase)
        with self.assertRaisesRegex(ValueError, "UNKNOWN_VENDOR_STATUS"):
            normalize_prediction({"id": "p1", "status": "unknown"})

    def test_ambiguous_external_acceptance_needs_review(self):
        self.assertEqual("review_unknown_acceptance", classify_start_failure())
        self.assertEqual("review_unknown_acceptance", classify_start_failure(503))
        self.assertEqual("query_existing_prediction", classify_start_failure(503, remote_acceptance_known=True))
        self.assertEqual("rejected", classify_start_failure(422))


if __name__ == "__main__":
    unittest.main()
