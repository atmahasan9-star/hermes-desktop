from dataclasses import dataclass
import platform
import shutil
from collections.abc import Callable


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    run: Callable[[], str]


def system_overview() -> str:
    """Return a short read-only summary of this machine."""
    return "\n".join(
        (
            f"Operating system: {platform.system()} {platform.release()}",
            f"Architecture: {platform.machine()}",
            f"Python: {platform.python_version()}",
            f"Disk space at /: {shutil.disk_usage('/').free // (1024 ** 3)} GiB free",
        )
    )


SKILLS = (
    Skill(
        name="system-overview",
        description="Show basic operating system, architecture, Python, and free disk information.",
        run=system_overview,
    ),
)


def run_skill(name: str) -> str:
    for skill in SKILLS:
        if skill.name == name:
            return skill.run()
    raise KeyError(f"Unknown skill: {name}")
