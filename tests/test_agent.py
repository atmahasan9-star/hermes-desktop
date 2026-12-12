import json
import unittest
from unittest.mock import patch

from hermes_desktop.agent import HermesAgent


class AgentTests(unittest.TestCase):
    @patch("hermes_desktop.agent.urlopen")
    def test_sends_conversation_and_returns_provider_reply(self, urlopen):
        response = urlopen.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"choices": [{"message": {"content": "Hello from Hermes."}}]}
        ).encode()
        agent = HermesAgent(api_url="http://localhost/v1/chat/completions", model="test")

        result = agent.reply([{"role": "user", "content": "Hello"}])

        self.assertEqual(result, "Hello from Hermes.")
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(payload["model"], "test")
        self.assertEqual(payload["messages"][-1]["content"], "Hello")
        self.assertIn("cannot run commands", payload["messages"][0]["content"])


if __name__ == "__main__":
    unittest.main()
