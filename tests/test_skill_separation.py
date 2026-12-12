import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "skills" / "zh-CN" / "workflow" / "agent-session"
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

import backends  # noqa: E402


class DefinitionSeparationTests(unittest.TestCase):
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