import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = ROOT / "shared" / "handoff.md"
COPIES = [
    ROOT / "skills/zh-CN/workflow/agent-team/references/handoff-format.md",
    ROOT / "skills/zh-CN/workflow/agent-session/references/handoff-format.md",
]


class SharedHandoffTest(unittest.TestCase):
    def test_canonical_exists(self) -> None:
        self.assertTrue(CANONICAL.is_file(), f"缺少 {CANONICAL}")

    def test_copies_match_canonical(self) -> None:
        expected = CANONICAL.read_text(encoding="utf-8")
        for copy in COPIES:
            with self.subTest(copy=str(copy)):
                self.assertTrue(copy.is_file(), f"缺少 {copy}")
                self.assertEqual(
                    copy.read_text(encoding="utf-8"),
                    expected,
                    f"{copy} 与 shared/handoff.md 不一致",
                )


if __name__ == "__main__":
    unittest.main()