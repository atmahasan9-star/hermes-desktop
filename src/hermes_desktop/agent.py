import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .skills import SKILLS


DEFAULT_API_URL = "http://127.0.0.1:11434/v1/chat/completions"
DEFAULT_MODEL = "qwen2.5:7b"


class AgentError(Exception):
    """Raised when the configured chat provider cannot answer."""


class HermesAgent:
    def __init__(self, api_url: str | None = None, model: str | None = None,
                 api_key: str | None = None, timeout: int = 60):
        self.api_url = api_url or os.getenv("HERMES_API_URL", DEFAULT_API_URL)
        self.model = model or os.getenv("HERMES_MODEL", DEFAULT_MODEL)
        self.api_key = api_key if api_key is not None else os.getenv("HERMES_API_KEY")
        self.timeout = timeout

    def reply(self, messages: list[dict[str, str]]) -> str:
        skill_context = "\n".join(
            f"- {skill.name}: {skill.description}" for skill in SKILLS
        )
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are Hermes, the assistant built into Hermes Desktop. "
                        "Be clear that you cannot run commands or access files. "
                        "You may explain the built-in skills, but do not claim to "
                        "have run them. Available local skills:\n" + skill_context
                    ),
                },
                *messages,
            ],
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
            raise AgentError(f"Chat provider returned HTTP {error.code}: {detail}") from error
        except (URLError, TimeoutError, json.JSONDecodeError) as error:
            raise AgentError(f"Could not contact chat provider: {error}") from error
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise AgentError("Chat provider returned an unsupported response.") from error
        if not isinstance(content, str) or not content.strip():
            raise AgentError("Chat provider returned an empty reply.")
        return content.strip()
