import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "skills/zh-CN/workflow/agent-session"
SCRIPT = SKILL_ROOT / "scripts/open_session.py"


class AgentSessionCliContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.source = SCRIPT.read_text(encoding="utf-8")
        self.skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")

    def parser_flags(self) -> set[str]:
        return set(re.findall(r'add_argument\(\s*["\'](--[A-Za-z0-9-]+)["\']', self.source))

    def documented_flags(self) -> set[str]:
        return set(re.findall(r"(?<![\w-])(--[A-Za-z][A-Za-z0-9-]*)", self.skill))

    def test_documented_flags_exist_in_parser(self) -> None:
        missing = self.documented_flags() - self.parser_flags() - {"--help"}
        self.assertEqual(missing, set())

    def test_core_flags_are_declared(self) -> None:
        required = {
            "--agent",
            "--task",
            "--cwd",
            "--argv",
            "--resume",
            "--resume-argv",
            "--backend",
            "--option",
            "--focus",
            "--list-backends",
        }
        self.assertLessEqual(required, self.parser_flags())

    def test_examples_use_packaged_script(self) -> None:
        self.assertIn("python3 scripts/open_session.py", self.skill)

    def test_help_exits_successfully(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--help"],
            cwd=SKILL_ROOT / "scripts",
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--list-backends", result.stdout)


if __name__ == "__main__":
    unittest.main()