from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
TEAM_SCRIPTS = (
    REPO_ROOT / "skills" / "zh-CN" / "workflow" / "agent-team" / "scripts"
)
sys.path.insert(0, str(TEAM_SCRIPTS))

import baseline  # noqa: E402
import validate_verdict  # noqa: E402


def run(argv):
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = validate_verdict.main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


def verdict(**overrides):
    data = {
        "spec_version": "V1",
        "design_version": "D1",
        "spec_sha256": "a" * 64,
        "design_sha256": "b" * 64,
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


def frozen_task(root):
    spec = "spec_version: V1\nsource: user\nconstraints: export\nauthority: user\nA1 export\n"
    (root / "spec.md").write_bytes(spec.encode())
    design = (f"design_version: D1\nspec_version: V1\nspec_sha256: {baseline.digest(spec.encode())}\n"
              "verify: csv test\nA1 use CSV\n")
    (root / "design.md").write_bytes(design.encode())
    fields = baseline.freeze(root, None, "initial", None)
    fields.pop("baseline")
    return fields


class ValidateVerdictTests(unittest.TestCase):
    def test_valid_pass(self) -> None:
        self.assertEqual(validate_verdict.validate(verdict()), [])

    def test_design_requires_snapshot(self) -> None:
        data = verdict(object="design", scope="需求目标与验收标准")
        self.assertEqual(validate_verdict.validate(data), [])
        del data["revision"]
        self.assertTrue(validate_verdict.validate(data))

    def test_binding(self) -> None:
        for version in (None, "V0", "V01", "v1", "V1.r1"):
            self.assertTrue(validate_verdict.validate(verdict(spec_version=version)))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "verdict.json"
            path.write_text(json.dumps(verdict(**frozen_task(Path(temp)))), encoding="utf-8")
            for version, revision, expected in (("V1", "abc1234", 0), ("V2", "abc1234", 2), ("V1", "other", 2)):
                args = ["check", "--task", temp, "--object", "code", "--file", str(path),
                        "--spec-version", version, "--revision", revision]
                self.assertEqual(run(args)[0], expected)

    def test_defect_contract(self) -> None:
        issue = dict(id="D1", anchor="AC1", actual="stale", expected="updated", evidence="report#1")
        self.assertEqual(validate_verdict.validate(verdict(verdict="ISSUES", issues=[issue])), [])
        for items in ([issue, issue], ["legacy"], *[[dict(issue, **{key: " "})] for key in issue]):
            self.assertTrue(validate_verdict.validate(verdict(verdict="ISSUES", issues=items)))

    def test_suggestions_and_gaps(self) -> None:
        self.assertEqual(validate_verdict.validate(verdict(suggestions=["purple"])), [])
        self.assertTrue(validate_verdict.validate(verdict(suggestions=[""])))
        self.assertTrue(validate_verdict.validate(verdict(gaps=["missing test"])))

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

    def test_drift_and_wrong_design(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fields = frozen_task(root)
            path = root / "verdict.json"
            args = ["check", "--task", temp, "--file", str(path), "--object", "code",
                    "--revision", "abc1234", "--merge"]
            path.write_text(json.dumps(verdict(**dict(fields, design_version="D2"))), encoding="utf-8")
            self.assertEqual(run(args)[0], 2)
            path.write_text(json.dumps(verdict(**fields)), encoding="utf-8")
            self.assertEqual(run(args)[0], 0)
            with (root / "design.md").open("a", encoding="utf-8") as stream:
                stream.write("changed")
            self.assertEqual(run(args)[0], 2)

    def test_cli_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "verdict.json"
            path.write_text(json.dumps(verdict(**frozen_task(Path(temp)))), encoding="utf-8")
            code, stdout, _ = run(["check", "--file", str(path), "--task", temp,
                                    "--object", "code", "--revision", "abc1234"])
        self.assertEqual(code, 0)
        self.assertEqual(stdout.strip(), "ok")

    def test_cli_rejects_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "verdict.json"
            path.write_text(json.dumps(verdict(evidence=[], gaps=[], **frozen_task(Path(temp)))), encoding="utf-8")
            code, _, stderr = run(["check", "--file", str(path), "--task", temp,
                                    "--object", "code", "--revision", "abc1234"])
        self.assertEqual(code, 2)
        self.assertIn("evidence", stderr)


class BaselinePrepareTests(unittest.TestCase):
    """prepare 重写待设计模板的分支曾因字符串转义损坏而出错，钉住其字节级行为。"""

    def test_prepare_rewrites_pending_design_header(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            self.assertEqual(baseline.main(["init", "--task", temp]), 0)
            spec = "spec_version: V1\nsource: user\nconstraints: keep\nauthority: user\n\nA1 plan\nA2 check\n"
            (Path(temp) / "spec.md").write_bytes(spec.encode())

            self.assertEqual(baseline.main(["prepare", "--task", temp]), 0)

            expected = (
                "design_version: 待设计\n"
                "spec_version: V1\n"
                f"spec_sha256: {baseline.digest(spec.encode())}\n"
                "verify: \n"
                "\n"
                "A1 \n"
                "A2 \n"
            )
            self.assertEqual((Path(temp) / "design.md").read_text(encoding="utf-8"), expected)


if __name__ == "__main__":
    unittest.main()
