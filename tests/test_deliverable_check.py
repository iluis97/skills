from __future__ import annotations

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
TEAM_SCRIPTS = REPO_ROOT / "skills" / "zh-CN" / "workflow" / "agent-team" / "scripts"
sys.path.insert(0, str(TEAM_SCRIPTS))

import deliverable_check  # noqa: E402


def run(main, argv):
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


def git(repo: Path, *args: str):
    completed = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.com",
            *args,
        ],
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        raise AssertionError(completed.stderr)
    return completed.stdout.strip()


class DeliverableCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name) / "repo"
        (self.repo / "src").mkdir(parents=True)
        (self.repo / "src" / "config.py").write_text("TIMEOUT = 30\n", encoding="utf-8")
        git(self.repo, "init", "-q")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "init")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_pass_with_git_change(self) -> None:
        (self.repo / "src" / "config.py").write_text("TIMEOUT = 45\n", encoding="utf-8")
        code, stdout, _ = run(
            deliverable_check.main,
            ["check", "--files", "src/config.py", "--git", str(self.repo)],
        )
        self.assertEqual(code, 0)
        self.assertIn("deliverable_check: PASS", stdout)

    def test_missing_file_fails(self) -> None:
        code, stdout, _ = run(
            deliverable_check.main,
            ["check", "--files", "src/missing.py", "--git", str(self.repo)],
        )
        self.assertEqual(code, 2)
        self.assertIn("文件不存在", stdout)

    def test_empty_file_fails(self) -> None:
        (self.repo / "src" / "empty.py").write_text("", encoding="utf-8")
        code, stdout, _ = run(
            deliverable_check.main,
            ["check", "--files", str(self.repo / "src" / "empty.py")],
        )
        self.assertEqual(code, 2)
        self.assertIn("文件为空", stdout)

    def test_unchanged_file_fails_in_git_mode(self) -> None:
        code, stdout, _ = run(
            deliverable_check.main,
            ["check", "--files", "src/config.py", "--git", str(self.repo)],
        )
        self.assertEqual(code, 2)
        self.assertIn("无变更", stdout)

    def test_allow_unchanged_skips_git_check(self) -> None:
        code, stdout, _ = run(
            deliverable_check.main,
            [
                "check",
                "--files",
                "src/config.py",
                "--git",
                str(self.repo),
                "--allow-unchanged",
            ],
        )
        self.assertEqual(code, 0)

    def test_marker_fails_and_allow_marker_passes(self) -> None:
        target = self.repo / "src" / "config.py"
        target.write_text("RETRY_LIMIT = 3  # TODO 补充默认值来源\n", encoding="utf-8")
        code, stdout, _ = run(
            deliverable_check.main,
            ["check", "--files", str(target)],
        )
        self.assertEqual(code, 2)
        self.assertIn("TODO", stdout)
        code, stdout, _ = run(
            deliverable_check.main,
            ["check", "--files", str(target), "--allow-marker", "TODO"],
        )
        self.assertEqual(code, 0)

    def test_binary_file_skips_marker_scan(self) -> None:
        target = self.repo / "src" / "logo.bin"
        target.write_bytes(b"\x00\x01TODO-not-text\x00")
        code, stdout, _ = run(
            deliverable_check.main,
            ["check", "--files", str(self.repo / "src" / "logo.bin")],
        )
        self.assertEqual(code, 0)
        self.assertIn("跳过占位符扫描", stdout)

    def test_custom_markers_replace_defaults(self) -> None:
        target = self.repo / "src" / "config.py"
        target.write_text("FIXME later\n", encoding="utf-8")
        code, _, _ = run(
            deliverable_check.main,
            ["check", "--files", str(target), "--markers", "待补"],
        )
        self.assertEqual(code, 0)

    def test_git_mode_without_repo_fails(self) -> None:
        plain = Path(self.temp.name) / "plain"
        plain.mkdir()
        target = plain / "note.md"
        target.write_text("ok\n", encoding="utf-8")
        code, stdout, _ = run(
            deliverable_check.main,
            ["check", "--files", str(target), "--git", str(plain)],
        )
        self.assertEqual(code, 2)
        self.assertIn("无法读取 git 状态", stdout)


if __name__ == "__main__":
    unittest.main()
