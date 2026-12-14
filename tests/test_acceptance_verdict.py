from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ACCEPTANCE_SCRIPTS = (
    REPO_ROOT / "skills" / "zh-CN" / "coding" / "acceptance" / "scripts"
)
sys.path.insert(0, str(ACCEPTANCE_SCRIPTS))

import validate_verdict  # noqa: E402


def run(argv):
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = validate_verdict.main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


def verdict(**overrides):
    data = {
        "verdict": "PASS",
        "object": "code",
        "scope": "订单导出改动",
        "revision": "abc1234",
        "evidence": [{"kind": "command", "ref": "pytest -q: 12 passed"}],
        "issues": [],
        "gaps": [],
    }
    data.update(overrides)
    return data


class ValidateVerdictTests(unittest.TestCase):
    def test_valid_pass(self) -> None:
        self.assertEqual(validate_verdict.validate(verdict()), [])

    def test_design_accepts_goal_scope_without_code_revision(self) -> None:
        data = verdict(object="design", scope="需求目标与验收标准")
        del data["revision"]
        self.assertEqual(validate_verdict.validate(data), [])

    def test_retired_goal_mode_is_rejected(self) -> None:
        errors = validate_verdict.validate(verdict(object="goal"))
        self.assertTrue(any("object" in error for error in errors))

    def test_code_pass_requires_revision(self) -> None:
        errors = validate_verdict.validate(verdict(revision=""))
        self.assertTrue(any("revision" in error for error in errors))

    def test_pass_requires_evidence(self) -> None:
        errors = validate_verdict.validate(verdict(evidence=[]))
        self.assertTrue(any("evidence" in error for error in errors))

    def test_issues_requires_issue(self) -> None:
        errors = validate_verdict.validate(verdict(verdict="ISSUES"))
        self.assertTrue(any("issues" in error for error in errors))

    def test_blocked_requires_gap(self) -> None:
        errors = validate_verdict.validate(
            verdict(verdict="BLOCKED", evidence=[], gaps=[])
        )
        self.assertTrue(any("gaps" in error for error in errors))

    def test_blocked_can_omit_evidence(self) -> None:
        data = verdict(verdict="BLOCKED", gaps=["network unavailable"])
        del data["evidence"]
        self.assertEqual(validate_verdict.validate(data), [])

    def test_pass_rejects_issues(self) -> None:
        errors = validate_verdict.validate(verdict(issues=["still broken"]))
        self.assertTrue(any("不应包含 issues" in error for error in errors))

    def test_bad_evidence_kind(self) -> None:
        errors = validate_verdict.validate(
            verdict(evidence=[{"kind": "vibes", "ref": "trust me"}])
        )
        self.assertTrue(any("kind" in error for error in errors))

    def test_cli_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "verdict.json"
            path.write_text(json.dumps(verdict()), encoding="utf-8")
            code, stdout, _ = run(["check", "--file", str(path)])
        self.assertEqual(code, 0)
        self.assertEqual(stdout.strip(), "ok")

    def test_cli_rejects_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "verdict.json"
            path.write_text(json.dumps(verdict(evidence=[], gaps=[])), encoding="utf-8")
            code, _, stderr = run(["check", "--file", str(path)])
        self.assertEqual(code, 2)
        self.assertIn("evidence", stderr)


if __name__ == "__main__":
    unittest.main()
