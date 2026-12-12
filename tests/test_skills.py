import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from hermes_desktop.skills import SKILLS, SkillError, run_skill


class SkillTests(unittest.TestCase):
    def test_system_skill_is_read_only(self):
        self.assertIn("Architecture:", run_skill("system_overview", {}))

    def test_unknown_skill_is_rejected(self):
        with self.assertRaisesRegex(SkillError, "Unknown skill"):
            run_skill("unknown", {})

    def test_project_files_are_confined_to_workspace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.py").write_text("print('hello')", encoding="utf-8")
            (root / ".env").write_text("TOKEN=secret", encoding="utf-8")
            (root / "credentials.json").write_text("{}", encoding="utf-8")
            with patch.dict(os.environ, {"HERMES_WORKSPACE": directory}):
                listing = run_skill("list_project_files", {})
                self.assertIn("main.py", listing)
                self.assertNotIn(".env", listing)
                self.assertEqual(
                    run_skill("read_project_file", {"path": "main.py"}),
                    "print('hello')",
                )
                with self.assertRaisesRegex(SkillError, "hidden path"):
                    run_skill("read_project_file", {"path": ".env"})
                with self.assertRaisesRegex(SkillError, "relative path"):
                    run_skill("read_project_file", {"path": "../outside.txt"})
                with self.assertRaisesRegex(SkillError, "credential"):
                    run_skill("read_project_file", {"path": "credentials.json"})

    def test_project_file_symlink_cannot_escape_workspace(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory)
            (Path(outside) / "outside.txt").write_text("private", encoding="utf-8")
            (root / "link.txt").symlink_to(Path(outside) / "outside.txt")
            with patch.dict(os.environ, {"HERMES_WORKSPACE": directory}):
                with self.assertRaisesRegex(SkillError, "outside"):
                    run_skill("read_project_file", {"path": "link.txt"})

    def test_command_runs_as_argument_list_inside_workspace(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"HERMES_WORKSPACE": directory}):
                result = run_skill(
                    "run_workspace_command",
                    {"command": [sys.executable, "-c", "print('ok')"]},
                )
        self.assertIn("Exit code: 0", result)
        self.assertTrue(result.endswith("ok"))

    def test_command_arguments_are_validated(self):
        with self.assertRaisesRegex(SkillError, "list"):
            run_skill("run_workspace_command", {"command": "echo unsafe"})

    def test_every_skill_has_a_tool_schema(self):
        self.assertGreaterEqual(len(SKILLS), 4)
        self.assertTrue(all(skill.as_tool()["type"] == "function" for skill in SKILLS))
        command_skill = next(
            skill for skill in SKILLS if skill.name == "run_workspace_command"
        )
        self.assertTrue(command_skill.requires_approval)


if __name__ == "__main__":
    unittest.main()
