from collections.abc import Callable
from dataclasses import dataclass
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import subprocess
from typing import Any


IGNORED_DIRECTORIES = {".git", ".venv", "venv", "node_modules", "__pycache__"}
SENSITIVE_NAMES = {
    ".env",
    ".netrc",
    ".npmrc",
    ".pypirc",
    "credentials",
    "credentials.json",
    "secrets",
    "secrets.json",
    "id_rsa",
    "id_ed25519",
}
MAX_FILE_BYTES = 100_000
MAX_COMMAND_SECONDS = 60


class SkillError(Exception):
    """Raised when a skill cannot safely complete the requested action."""


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    parameters: dict[str, Any]
    requires_approval: bool
    run: Callable[[dict[str, Any]], str]

    def as_tool(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def workspace_root() -> Path:
    configured = os.environ.get("HERMES_WORKSPACE") or "~/Projects"
    return Path(configured).expanduser().resolve()


def _project_path(relative_path: str) -> Path:
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise SkillError("A non-empty relative path is required.")
    candidate = Path(relative_path)
    if candidate.is_absolute() or any(part.startswith(".") for part in candidate.parts):
        raise SkillError("Use a relative path without hidden path components.")
    root = workspace_root()
    try:
        resolved = (root / candidate).resolve()
        resolved.relative_to(root)
    except (OSError, ValueError) as error:
        raise SkillError("The requested path is outside the configured workspace.") from error
    if any(part in IGNORED_DIRECTORIES for part in resolved.relative_to(root).parts):
        raise SkillError("Access to dependency and cache directories is disabled.")
    return resolved


def system_overview(_arguments: dict[str, Any]) -> str:
    """Return a short read-only summary of this machine."""
    return "\n".join(
        (
            f"Operating system: {platform.system()} {platform.release()}",
            f"Architecture: {platform.machine()}",
            f"Python: {platform.python_version()}",
            f"Disk space at /: {shutil.disk_usage('/').free // (1024 ** 3)} GiB free",
        )
    )


def list_project_files(arguments: dict[str, Any]) -> str:
    relative_path = arguments.get("path", ".")
    directory = _project_path(relative_path)
    if not directory.is_dir():
        raise SkillError(f"Not a directory: {relative_path}")
    files = []

    def raise_walk_error(error: OSError):
        raise error

    for current, directories, filenames in os.walk(
        directory,
        followlinks=False,
        onerror=raise_walk_error,
    ):
        directories[:] = sorted(
            name for name in directories
            if name not in IGNORED_DIRECTORIES and not name.startswith(".")
        )
        for filename in sorted(filenames):
            if filename.startswith("."):
                continue
            full_path = Path(current) / filename
            files.append(str(full_path.relative_to(workspace_root())))
            if len(files) >= 300:
                files.append("... (listing limited to 300 files)")
                return "\n".join(files)
    return "\n".join(files) if files else "No visible project files found."


def read_project_file(arguments: dict[str, Any]) -> str:
    relative_path = arguments.get("path")
    file_path = _project_path(relative_path)
    if (
        file_path.name.lower() in SENSITIVE_NAMES
        or file_path.suffix.lower() in {".pem", ".key", ".p12", ".pfx"}
    ):
        raise SkillError("Reading credential/configuration files is disabled.")
    if not file_path.is_file():
        raise SkillError(f"Not a file: {relative_path}")
    if file_path.stat().st_size > MAX_FILE_BYTES:
        raise SkillError(f"File exceeds the {MAX_FILE_BYTES}-byte read limit.")
    try:
        return file_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise SkillError("Only UTF-8 text files can be read.") from error


def run_workspace_command(arguments: dict[str, Any]) -> str:
    command = arguments.get("command")
    if (
        not isinstance(command, list)
        or not command
        or len(command) > 32
        or any(not isinstance(part, str) or not part or "\x00" in part for part in command)
    ):
        raise SkillError("Command must be a non-empty list of at most 32 text arguments.")
    root = workspace_root()
    if not root.is_dir():
        raise SkillError(f"Workspace does not exist: {root}")
    try:
        result = subprocess.run(
            command,
            cwd=root,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=MAX_COMMAND_SECONDS,
            shell=False,
        )
    except subprocess.TimeoutExpired as error:
        raise SkillError(f"Command exceeded the {MAX_COMMAND_SECONDS}-second limit.") from error
    except OSError as error:
        raise SkillError(f"Could not start command: {error}") from error
    output = (result.stdout + result.stderr).strip()
    if len(output) > 12_000:
        output = output[:12_000] + "\n... (output truncated)"
    return f"$ {shlex.join(command)}\nExit code: {result.returncode}\n{output}"


OBJECT_SCHEMA = {
    "type": "object",
    "properties": {},
    "additionalProperties": False,
}

SKILLS = (
    Skill(
        name="system_overview",
        description="Show basic operating system, architecture, Python, and free disk information.",
        parameters=OBJECT_SCHEMA,
        requires_approval=False,
        run=system_overview,
    ),
    Skill(
        name="list_project_files",
        description="List visible files under the configured workspace or a relative subdirectory.",
        parameters={
            "type": "object",
            "properties": {"path": {"type": "string", "default": "."}},
            "additionalProperties": False,
        },
        requires_approval=False,
        run=list_project_files,
    ),
    Skill(
        name="read_project_file",
        description="Read a UTF-8 project file in the workspace, excluding hidden and credential files.",
        parameters={
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
            "additionalProperties": False,
        },
        requires_approval=False,
        run=read_project_file,
    ),
    Skill(
        name="run_workspace_command",
        description="Run an argument-list command in the configured workspace. Requires user approval.",
        parameters={
            "type": "object",
            "properties": {
                "command": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 1,
                    "maxItems": 32,
                }
            },
            "required": ["command"],
            "additionalProperties": False,
        },
        requires_approval=True,
        run=run_workspace_command,
    ),
)


def get_skill(name: str) -> Skill:
    for skill in SKILLS:
        if skill.name == name:
            return skill
    raise SkillError(f"Unknown skill: {name}")


def run_skill(name: str, arguments: dict[str, Any] | None = None) -> str:
    if not isinstance(arguments, dict):
        raise SkillError("Skill arguments must be a JSON object.")
    return get_skill(name).run(arguments)


def parse_arguments(raw_arguments: str) -> dict[str, Any]:
    try:
        arguments = json.loads(raw_arguments)
    except json.JSONDecodeError as error:
        raise SkillError("The agent supplied invalid JSON arguments.") from error
    if not isinstance(arguments, dict):
        raise SkillError("Skill arguments must be a JSON object.")
    return arguments
