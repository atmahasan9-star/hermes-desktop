import unittest

from hermes_desktop.skills import SKILLS, run_skill


class SkillTests(unittest.TestCase):
    def test_registered_skills_are_named_and_read_only(self):
        self.assertEqual([skill.name for skill in SKILLS], ["system-overview"])
        self.assertIn("Architecture:", run_skill("system-overview"))

    def test_unknown_skill_is_rejected(self):
        with self.assertRaisesRegex(KeyError, "Unknown skill"):
            run_skill("run-shell-command")


if __name__ == "__main__":
    unittest.main()
