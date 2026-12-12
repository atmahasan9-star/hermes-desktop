from dataclasses import dataclass
import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .skills import SKILLS, workspace_root


DEFAULT_API_URL = "http://127.0.0.1:11434/v1/chat/completions"
DEFAULT_MODEL = "qwen2.5:7b"


class AgentError(Exception):
    """Raised when the configured chat provider cannot answer."""


@dataclass(frozen=True)
class AgentResponse:
    text: str | None
    tool_call: dict[str, Any] | None
    assistant_message: dict[str, Any]


class HermesAgent:
    def __init__(
        self,
        api_url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        timeout: int = 60,
    ):
        self.api_url = api_url or os.getenv("HERMES_API_URL", DEFAULT_API_URL)
        self.model = model or os.getenv("HERMES_MODEL", DEFAULT_MODEL)
        self.api_key = api_key if api_key is not None else os.getenv("HERMES_API_KEY")
        self.timeout = timeout

    def reply(self, messages: list[dict[str, Any]]) -> AgentResponse:
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are Hermes, the local coding assistant built into Hermes Desktop. "
                        "Use the supplied tools when useful. File access is restricted to the "
                        f"configured workspace at {workspace_root()}. Never claim an action "
                        "succeeded until its tool result confirms it. Commands are shown to "
                        "the user for approval before execution."
                    ),
                },
                *messages,
            ],
            "tools": [skill.as_tool() for skill in SKILLS],
            "tool_choice": "auto",
            "parallel_tool_calls": False,
            "stream": False,
        }
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = Request(
            self.api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read())
        except HTTPError as error:
            detail = error.read(2048).decode("utf-8", errors="replace")
            raise AgentError(
                f"Chat provider returned HTTP {error.code}: {detail}"
            ) from error
        except (URLError, TimeoutError, ValueError, UnicodeDecodeError) as error:
            raise AgentError(f"Could not contact chat provider: {error}") from error

        try:
            message = data["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as error:
            raise AgentError("Chat provider returned an unsupported response.") from error
        if not isinstance(message, dict):
            raise AgentError("Chat provider returned an unsupported response.")

        tool_calls = message.get("tool_calls") or []
        if tool_calls:
            if not isinstance(tool_calls, list) or len(tool_calls) != 1:
                raise AgentError("Provider returned unsupported parallel tool calls.")
            tool_call = tool_calls[0]
            try:
                function = tool_call["function"]
                name = function["name"]
                arguments = function["arguments"]
                call_id = tool_call["id"]
            except (KeyError, TypeError) as error:
                raise AgentError("Provider returned a malformed tool call.") from error
            if (
                not all(isinstance(value, str) for value in (name, arguments, call_id))
                or not call_id
            ):
                raise AgentError("Provider returned a malformed tool call.")
            assistant_message = {
                "role": "assistant",
                "content": message.get("content"),
                "tool_calls": tool_calls,
            }
            return AgentResponse(None, tool_call, assistant_message)

        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise AgentError("Chat provider returned an empty reply.")
        return AgentResponse(
            content.strip(),
            None,
            {"role": "assistant", "content": content.strip()},
        )
