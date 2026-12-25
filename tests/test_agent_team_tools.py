from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
TEAM_SCRIPTS = REPO_ROOT / "skills" / "zh-CN" / "workflow" / "agent-team" / "scripts"
sys.path.insert(0, str(TEAM_SCRIPTS))

import decision_log  # noqa: E402
import patch_id  # noqa: E402


def run(main, argv):
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


def git(repo: Path, *args: str, input_text: str | None = None):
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
        input=input_text,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        raise AssertionError(completed.stderr)
    return completed.stdout.strip()


class DecisionLogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "decisions.tsv"

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_start_append_and_check(self) -> None:
        code, stdout, _ = run(
            decision_log.main,
            ["start", "--path", str(self.path), "--run-id", "run-1"],
        )
        self.assertEqual(code, 0)
        self.assertIn("run: run-1", stdout)
        rows = self.path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(rows[0], decision_log.HEADER)
        self.assertEqual(rows[1].split("\t")[1:], ["run", "start", "begin run-1", "run:run-1", "started"])

        code, _, _ = run(
            decision_log.main,
            [
                "append",
                "--path",
                str(self.path),
                "--phase",
                "design",
                "--decision",
                "选择增量迁移",
                "--why",
                "保留回滚",
                "--evidence",
                "design.md:42",
                "--result",
                "chosen",
            ],
        )
        self.assertEqual(code, 0)
        code, stdout, _ = run(
            decision_log.main, ["check", "--path", str(self.path)]
        )
        self.assertEqual(code, 0)
        self.assertEqual(stdout.strip(), "ok")

    def test_cells_are_sanitized(self) -> None:
        run(decision_log.main, ["start", "--path", str(self.path)])
        code, _, _ = run(
            decision_log.main,
            [
                "append",
                "--path",
                str(self.path),
                "--phase",
                "build",
                "--decision",
                "a\tb",
                "--why",
                "line1\nline2",
                "--evidence",
                "=cmd",
                "--result",
                "ok",
            ],
        )
        self.assertEqual(code, 0)
        row = self.path.read_text(encoding="utf-8").splitlines()[-1].split("\t")
        self.assertEqual(len(row), 6)
        self.assertEqual(row[2], "a b")
        self.assertEqual(row[3], "line1 line2")
        self.assertEqual(row[4], "'=cmd")

    def test_check_rejects_bad_row(self) -> None:
        self.path.write_text(
            decision_log.HEADER + "\nnot-enough-columns\n", encoding="utf-8"
        )
        code, _, stderr = run(
            decision_log.main, ["check", "--path", str(self.path)]
        )
        self.assertEqual(code, 2)
        self.assertIn("期望 6 列", stderr)

    def test_list_limit(self) -> None:
        run(decision_log.main, ["start", "--path", str(self.path)])
        for phase in ("design", "build"):
            run(
                decision_log.main,
                [
                    "append",
                    "--path",
                    str(self.path),
                    "--phase",
                    phase,
                    "--decision",
                    "d",
                    "--why",
                    "w",
                    "--evidence",
                    "e",
                ],
            )
        code, stdout, _ = run(
            decision_log.main, ["list", "--path", str(self.path), "--limit", "1"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(stdout.count("\n"), 1)
        self.assertIn("\tbuild\t", stdout)

    def test_list_limit_zero_outputs_nothing(self) -> None:
        run(decision_log.main, ["start", "--path", str(self.path)])
        code, stdout, _ = run(
            decision_log.main, ["list", "--path", str(self.path), "--limit", "0"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "")

    def test_list_rejects_negative_limit(self) -> None:
        run(decision_log.main, ["start", "--path", str(self.path)])
        code, _, stderr = run(
            decision_log.main, ["list", "--path", str(self.path), "--limit", "-1"]
        )
        self.assertEqual(code, 2)
        self.assertIn("--limit", stderr)


class PatchIdTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name) / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        (self.repo / "a.txt").write_text("one\n", encoding="utf-8")
        git(self.repo, "add", "a.txt")
        git(self.repo, "commit", "-q", "-m", "base")
        self.base = git(self.repo, "rev-parse", "HEAD")

        (self.repo / "a.txt").write_text("two\n", encoding="utf-8")
        git(self.repo, "commit", "-q", "-am", "change")
        self.change = git(self.repo, "rev-parse", "HEAD")

        git(self.repo, "checkout", "-q", "-b", "copy", self.base)
        (self.repo / "a.txt").write_text("two\n", encoding="utf-8")
        git(self.repo, "commit", "-q", "-am", "same change elsewhere")
        self.copy = git(self.repo, "rev-parse", "HEAD")

        (self.repo / "a.txt").write_text("three\n", encoding="utf-8")
        git(self.repo, "commit", "-q", "-am", "different change")
        self.different = git(self.repo, "rev-parse", "HEAD")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_same_patch_has_same_id(self) -> None:
        self.assertEqual(
            patch_id.patch_id(self.change, str(self.repo)),
            patch_id.patch_id(self.copy, str(self.repo)),
        )

    def test_changed_patch_has_different_id(self) -> None:
        self.assertNotEqual(
            patch_id.patch_id(self.change, str(self.repo)),
            patch_id.patch_id(self.different, str(self.repo)),
        )

    def test_range_patch_ids(self) -> None:
        self.assertEqual(
            patch_id.patch_id(f"{self.base}..{self.change}", str(self.repo)),
            patch_id.patch_id(f"{self.base}..{self.copy}", str(self.repo)),
        )

    def test_compare_exit_codes(self) -> None:
        code, stdout, _ = run(
            patch_id.main,
            [
                "compare",
                "--verified",
                self.change,
                "--head",
                self.copy,
                "--repo",
                str(self.repo),
            ],
        )
        self.assertEqual(code, 0)
        self.assertIn("same", stdout)

        code, stdout, _ = run(
            patch_id.main,
            [
                "compare",
                "--verified",
                self.change,
                "--head",
                self.different,
                "--repo",
                str(self.repo),
            ],
        )
        self.assertEqual(code, 1)
        self.assertIn("different", stdout)

    def test_compare_json(self) -> None:
        code, stdout, _ = run(
            patch_id.main,
            [
                "compare",
                "--verified",
                self.change,
                "--head",
                self.copy,
                "--repo",
                str(self.repo),
                "--json",
            ],
        )
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(stdout)["same"])


if __name__ == "__main__":
    unittest.main()