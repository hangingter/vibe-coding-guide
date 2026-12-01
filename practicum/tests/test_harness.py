import unittest
from backend.harness import approve, run_tool
from backend.storyboard import baseline, validate_storyboard


class HarnessTests(unittest.TestCase):
    def test_mismatched_total_and_boolean_rejected(self):
        generated = {"shots": [
            {"id": "x", "subject": "小船", "camera": "tracking", "seconds": 3},
            {"id": "y", "subject": "小船", "camera": "close", "seconds": 3},
        ]}
        with self.assertRaisesRegex(ValueError, "DURATION_MISMATCH"):
            validate_storyboard(generated, 5)
        generated["shots"][1]["seconds"] = True
        with self.assertRaisesRegex(ValueError, "SHOT_SECONDS"):
            validate_storyboard(generated, 4)

    def test_paid_tool_needs_user_parameter_and_time_binding(self):
        calls = []
        approved = approve("studio-a", baseline("小船", "wide", 5), "intent-one", 0)
        options = {"read_shot": lambda owner, shot: None,
                   "submit_job": lambda *args: calls.append(args) or "job-1"}
        def run(owner="studio-a", now=1, approval=approved, proposal_digest=approved.proposal_digest):
            proposal = {"name": "submit_video", "arguments": {"proposal_digest": proposal_digest}}
            return run_tool(owner=owner, proposal=proposal, now=now, approval=approval, **options)
        self.assertEqual("USER_CONFIRMATION_REQUIRED", run(approval=None)["code"])
        self.assertEqual("USER_CONFIRMATION_REQUIRED", run("studio-b")["code"])
        self.assertEqual("USER_CONFIRMATION_REQUIRED", run(now=120)["code"])
        self.assertEqual("USER_CONFIRMATION_REQUIRED", run(proposal_digest="changed")["code"])
        self.assertEqual([], calls)
        self.assertEqual("job-1", run()["data"])
        self.assertEqual([("studio-a", approved.proposal_digest, "intent-one")], calls)

    def test_read_tool_tenant_and_external_text(self):
        def invoke(name, owner):
            return run_tool(owner=owner, proposal={"name": name, "arguments": {"id": "one"}},
                            now=0, approval=None, submit_job=lambda *_: self.fail("paid call"),
                            read_shot=lambda who, _: "untrusted text" if who == "studio-a" else None)
        self.assertEqual("untrusted text", invoke("get_shot", "studio-a")["data"])
        self.assertEqual("NOT_FOUND", invoke("get_shot", "studio-b")["code"])
        self.assertEqual("TOOL_NOT_ALLOWED", invoke("run_other_program", "studio-a")["code"])


if __name__ == "__main__":
    unittest.main()
