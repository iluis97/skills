from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
TEAM_SCRIPTS = REPO_ROOT / "skills" / "zh-CN" / "workflow" / "agent-team" / "scripts"
sys.path.insert(0, str(TEAM_SCRIPTS))

import roster  # noqa: E402


def run(main, argv):
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


class RosterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.file = str(Path(self.temp.name) / "members.tsv")
        code, out, _ = run(
            roster.main,
            [
                "init", "--file", self.file, "--bootstrap",
                "--orch-token", "orch-secret",
                "--name", "orchestrator-main", "--role", "Orchestrator",
                "--task", "-", "--state", "working",
            ],
        )
        self.assertEqual(code, 0)
        self.orch_row_token = out.replace("row-token: ", "").strip()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def add_member(self, name: str, role: str = "Builder", task: str = "t-101") -> str:
        code, out, _ = run(
            roster.main,
            [
                "init", "--file", self.file, "--orch-token", "orch-secret",
                "--name", name, "--role", role, "--task", task,
            ],
        )
        self.assertEqual(code, 0)
        return out.replace("row-token: ", "").strip()

    def test_init_appends_row_and_prints_token(self) -> None:
        token = self.add_member("builder-b")
        self.assertTrue(token)
        code, _, _ = run(roster.main, ["check", "--file", self.file])
        self.assertEqual(code, 0)

    def test_member_updates_own_row(self) -> None:
        token = self.add_member("builder-b")
        code, _, _ = run(
            roster.main,
            ["set", "--file", self.file, "--name", "builder-b", "--token", token,
             "--state", "waiting", "--note", "等设计确认"],
        )
        self.assertEqual(code, 0)
        _, _, rows = roster.parse(Path(self.file))
        self.assertEqual(find_row(rows := rows, "builder-b")[3], "waiting")

    def test_wrong_token_rejected(self) -> None:
        self.add_member("builder-b")
        code, _, err = run(
            roster.main,
            ["set", "--file", self.file, "--name", "designer-a2", "--token", "bad",
             "--state", "waiting", "--note", "x"],
        )
        self.assertEqual(code, 2)
        self.assertIn("不存在", err)

    def test_member_cannot_touch_other_row(self) -> None:
        token_b = self.add_member("builder-b")
        token_d = self.add_member("designer-a2", role="Designer", task="t-101设计")
        code, _, err = run(
            roster.main,
            ["set", "--file", self.file, "--name", "designer-a2", "--token", token_b,
             "--state", "waiting", "--note", "冒充"],
        )
        self.assertEqual(code, 2)
        self.assertIn("只能修改自己的行", err)
        code, _, _ = run(
            roster.main,
            ["set", "--file", self.file, "--name", "designer-a2", "--token", token_d,
             "--state", "working"],
        )
        self.assertEqual(code, 0)

    def test_member_cannot_set_released(self) -> None:
        token = self.add_member("builder-b")
        code, _, err = run(
            roster.main,
            ["set", "--file", self.file, "--name", "builder-b", "--token", token,
             "--state", "released", "--note", "自删"],
        )
        self.assertEqual(code, 2)
        self.assertIn("只能把状态改为", err)

    def test_waiting_requires_note(self) -> None:
        token = self.add_member("builder-b")
        code, _, err = run(
            roster.main,
            ["set", "--file", self.file, "--name", "builder-b", "--token", token,
             "--state", "waiting"],
        )
        self.assertEqual(code, 2)
        self.assertIn("必须写原因", err)

    def test_release_requires_orch_token(self) -> None:
        token = self.add_member("builder-b")
        code, _, err = run(
            roster.main,
            ["release", "--file", self.file, "--name", "builder-b",
             "--orch-token", "wrong", "--note", "移交"],
        )
        self.assertEqual(code, 2)
        self.assertIn("orch 令牌不匹配", err)
        code, _, _ = run(
            roster.main,
            ["release", "--file", self.file, "--name", "builder-b",
             "--orch-token", "orch-secret", "--note", "移交builder-c"],
        )
        self.assertEqual(code, 0)
        _, _, rows = roster.parse(Path(self.file))
        self.assertEqual(roster.find_row(rows, "builder-b")[3], "released")

    def test_check_flags_missing_note(self) -> None:
        token = self.add_member("builder-b")
        run(
            roster.main,
            ["set", "--file", self.file, "--name", "builder-b", "--token", token,
             "--state", "waiting", "--note", "等依赖"],
        )
        with open(self.file, "a", encoding="utf-8") as handle:
            handle.write("builder-c\tBuilder\tt-101\twaiting\t-\tdeadbeef\n")
        code, _, err = run(roster.main, ["check", "--file", self.file])
        self.assertEqual(code, 2)
        self.assertIn("必须写原因或移交去向", err)

    def test_duplicate_name_rejected(self) -> None:
        self.add_member("builder-b")
        code, _, err = run(
            roster.main,
            ["init", "--file", self.file, "--orch-token", "orch-secret",
             "--name", "builder-b", "--role", "Builder", "--task", "t-102"],
        )
        self.assertEqual(code, 2)
        self.assertIn("已在名册中", err)

    def test_wrong_orch_token_cannot_init(self) -> None:
        code, _, err = run(
            roster.main,
            ["init", "--file", self.file, "--orch-token", "bad",
             "--name", "builder-b", "--role", "Builder", "--task", "t-101"],
        )
        self.assertEqual(code, 2)
        self.assertIn("orch 令牌不匹配", err)


def find_row(rows: list[list[str]], name: str) -> list[str]:
    return roster.find_row(rows, name)


if __name__ == "__main__":
    unittest.main()
