import json
import unittest
from unittest.mock import patch

from hermes_desktop.agent import AgentError, HermesAgent


class AgentTests(unittest.TestCase):
    @patch("hermes_desktop.agent.urlopen")
    def test_sends_conversation_and_returns_provider_reply(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"choices": [{"message": {"content": "Hello from Hermes."}}]}
        ).encode()
        agent = HermesAgent(api_url="http://localhost/v1/chat/completions", model="test")

        result = agent.reply([{"role": "user", "content": "Hello"}])

        self.assertEqual(result.text, "Hello from Hermes.")
        self.assertIsNone(result.tool_call)
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(payload["model"], "test")
        self.assertEqual(payload["messages"][-1]["content"], "Hello")
        self.assertIn("approval", payload["messages"][0]["content"])
        self.assertTrue(payload["tools"])

    @patch("hermes_desktop.agent.urlopen")
    def test_returns_a_requested_skill_call_without_running_it(self, urlopen):
        tool_call = {
            "id": "call-1",
            "type": "function",
            "function": {
                "name": "system_overview",
                "arguments": "{}",
            },
        }
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"choices": [{"message": {"content": None, "tool_calls": [tool_call]}}]}
        ).encode()
        agent = HermesAgent(api_url="http://localhost/v1/chat/completions")

        result = agent.reply([])

        self.assertEqual(result.tool_call, tool_call)
        self.assertIsNone(result.text)
        self.assertEqual(result.assistant_message["tool_calls"], [tool_call])

    @patch("hermes_desktop.agent.urlopen")
    def test_rejects_malformed_provider_message(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"choices": [{"message": None}]}
        ).encode()

        with self.assertRaisesRegex(AgentError, "unsupported response"):
            HermesAgent(api_url="http://localhost/v1/chat/completions").reply([])


if __name__ == "__main__":
    unittest.main()
