import json
import unittest
from experiments.chatbot import run, scripted
from experiments.llm_storyboard import generate


class ModelContractTests(unittest.TestCase):
    def test_structured_output_is_still_rejected_for_bad_duration(self):
        def fake(payload):
            self.assertTrue(payload["response_format"]["json_schema"]["strict"])
            return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps({
                "shots": [{"id": "shot", "subject": "boat", "seconds": 4, "camera": "wide"}],
            })}}]}
        with self.assertRaisesRegex(ValueError, "DURATION_MISMATCH"):
            generate("fake", "paper boat", "wide", 5, fake)

    def test_chat_routes_tools_without_granting_access_to_another_studio(self):
        self.assertEqual("OK", run("studio-a", "查分镜 s1", "offline", scripted)[1][0]["code"])
        self.assertEqual("NOT_FOUND", run("studio-b", "查分镜 s1", "offline", scripted)[1][0]["code"])
        self.assertEqual([], run("studio-a", "你好", "offline", scripted)[1])

    def test_chat_stops_tool_loop(self):
        fake = {"tool_calls": [{"id": "x", "function": {"name": "get_shot", "arguments": '{"id":"s1"}'}}]}
        answer, trace = run("studio-a", "查询", "offline", lambda _: fake, max_rounds=5, max_calls=2)
        self.assertIn("上限", answer)
        self.assertEqual(2, len(trace))


if __name__ == "__main__":
    unittest.main()
