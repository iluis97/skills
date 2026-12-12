import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "skills" / "zh-CN" / "workflow" / "agent-session"
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

import backends  # noqa: E402
DEFINITION_FILES = [
    SKILL_ROOT / "SKILL.md",
    SKILL_ROOT / "agents" / "openai.yaml",
    SKILL_ROOT / "references" / "contract.md",
    REPO_ROOT / "docs" / "workflow" / "agent-session" / "README.md",
]
INDEX_FILES = [
    REPO_ROOT / "README.md",
    REPO_ROOT / "skills" / "zh-CN" / "workflow" / "ask-me" / "SKILL.md",
    REPO_ROOT / "docs" / "maintenance.md",
]
PROVIDER_NAMES = re.compile(r"\b(herdr|rex|hc|plain)\b", re.IGNORECASE)
AGENT_NAMES = re.compile(
    r"\b(pi|codex|claude|opencode|gemini|aider)\b", re.IGNORECASE
)
IMPLEMENTATION_MARKERS = (
    "HC_TERMINAL_ID",
    "REX_BLOCK",
    "herdr-app",
    "rex run",
    "hc attach",
    "hc run",
)


class DefinitionSeparationTests(unittest.TestCase):
    def test_definition_files_have_no_provider_names(self) -> None:
        for path in DEFINITION_FILES:
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertIsNone(PROVIDER_NAMES.search(text), path.name)
                for marker in IMPLEMENTATION_MARKERS:
                    self.assertNotIn(marker, text, path.name)

    def test_definition_files_have_no_specific_agent_names(self) -> None:
        for path in DEFINITION_FILES:
            text = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertIsNone(AGENT_NAMES.search(text), path.name)

    def test_index_entries_have_no_provider_names(self) -> None:
        for path in INDEX_FILES:
            lines = [
                line
                for line in path.read_text(encoding="utf-8").splitlines()
                if "agent-session" in line
            ]
            self.assertTrue(lines, path.name)
            for line in lines:
                with self.subTest(path=path.name):
                    self.assertIsNone(PROVIDER_NAMES.search(line), line)
                    self.assertIsNone(AGENT_NAMES.search(line), line)

    def test_old_backend_reference_is_gone(self) -> None:
        self.assertFalse((SKILL_ROOT / "references" / "backends.md").exists())

    def test_skill_is_manual(self) -> None:
        skill = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        metadata = (SKILL_ROOT / "agents" / "openai.yaml").read_text(encoding="utf-8")
        self.assertIn("disable-model-invocation: true", skill)
        self.assertIn("allow_implicit_invocation: false", metadata)

    def test_implementation_registry_describes_providers(self) -> None:
        providers = {item["name"]: item for item in backends.list_providers()}
        self.assertEqual(set(providers), {"herdr", "rex", "hc", "plain"})
        for name, provider in providers.items():
            with self.subTest(provider=name):
                self.assertTrue(provider["capabilities"])
                self.assertIsInstance(provider["options"], dict)
                if provider["reuse_option"]:
                    self.assertIn(provider["reuse_option"], provider["options"])


if __name__ == "__main__":
    unittest.main()