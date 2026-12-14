import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = ROOT / "shared/code"


class SharedCodeTest(unittest.TestCase):
    def test_implementation_references_match_canonical(self) -> None:
        for name in (
            "design.md",
            "java.md",
            "simplification.md",
            "triage.md",
            "verification.md",
        ):
            expected = (CANONICAL / name).read_text(encoding="utf-8")
            for skill in ("code-like-me", "code-refactor"):
                copy = ROOT / "skills/zh-CN/coding" / skill / "references" / name
                with self.subTest(skill=skill, reference=name):
                    self.assertEqual(copy.read_text(encoding="utf-8"), expected)


if __name__ == "__main__":
    unittest.main()
