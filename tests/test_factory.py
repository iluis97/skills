from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
FACTORY_SCRIPTS = REPO_ROOT / "skills" / "zh-CN" / "workflow" / "agent-factory" / "scripts"
sys.path.insert(0, str(FACTORY_SCRIPTS))

import factory  # noqa: E402


def run(main, argv):
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


def git(repo: Path, *args: str) -> str:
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


def write_executable(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)


GH_FAKE = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
log = os.environ.get("FAKE_CLI_LOG")
if log:
    with open(log, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(args) + "\\n")
if args[:2] == ["issue", "create"]:
    print("https://github.com/owner/repo/issues/42")
elif args[:2] == ["issue", "view"]:
    body = open(os.environ["FAKE_ISSUE_BODY"], encoding="utf-8").read()
    print(json.dumps({"number": 42, "title": "Fake issue", "body": body,
                      "url": "https://github.com/owner/repo/issues/42",
                      "createdAt": "2026-12-12T00:00:00Z"}))
else:
    print("unexpected gh args: " + repr(args), file=sys.stderr)
    sys.exit(2)
"""

GLAB_FAKE = """#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
log = os.environ.get("FAKE_CLI_LOG")
if log:
    with open(log, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(args) + "\\n")
if args[:1] == ["api"] and len(args) > 1:
    target = args[1]
    if target.endswith("/issues") and "-X" in args:
        print(json.dumps({"iid": 7, "web_url": "https://gitlab.com/group/repo/-/issues/7",
                          "created_at": "2026-12-12T00:00:00Z"}))
    elif "/issues/" in target:
        body = open(os.environ["FAKE_ISSUE_BODY"], encoding="utf-8").read()
        print(json.dumps({"iid": 7, "title": "Fake GitLab issue", "description": body,
                          "web_url": "https://gitlab.com/group/repo/-/issues/7",
                          "created_at": "2026-12-12T00:00:00Z"}))
    else:
        print("unexpected glab target: " + target, file=sys.stderr)
        sys.exit(2)
else:
    print("unexpected glab args: " + repr(args), file=sys.stderr)
    sys.exit(2)
"""


VALID_CONTRACT = """# 实现订单导出

## 目标
为订单查询增加 CSV 导出。

## 范围
- 仓库：repo
- 基线：main
- 涉及模块：app

## 非目标
- 不改变权限范围

## 验收清单
- [ ] A1 `--help` 包含 export
- [ ] A2 `pytest tests/test_export.py` 全部通过

## 构建与验证
- 构建：`make build`
- 验证：`pytest tests/test_export.py`

## 依赖
- 无

## 合并策略
- PASS + 构建通过后自动合并
- 合并方式：squash
- 关闭条件：清单全过 + 合并读回成功

## Factory
- Run ID: run-1
- Contract-Version: 1
"""


class FactoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.repo = Path(self.temp.name) / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        (self.repo / "a.txt").write_text("one\n", encoding="utf-8")
        git(self.repo, "add", "a.txt")
        git(self.repo, "commit", "-q", "-m", "base")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def plan(self, run_id: str = "run-1"):
        return run(
            factory.main,
            [
                "plan",
                "--home",
                str(self.home),
                "--requirement",
                "为订单查询增加 CSV 导出\n保留当前权限范围",
                "--repo",
                str(self.repo),
                "--run-id",
                run_id,
            ],
        )

    def confirm(self, run_id: str = "run-1"):
        contract_path = self.home / "runs" / run_id / "contract.md"
        contract_path.write_text(VALID_CONTRACT, encoding="utf-8")
        return run(
            factory.main,
            ["confirm", "--home", str(self.home), "--run", run_id],
        )

    def manifest(self, run_id: str = "run-1"):
        path = self.home / "runs" / run_id / "manifest.json"
        return json.loads(path.read_text(encoding="utf-8"))

    @contextlib.contextmanager
    def fake_cli(self):
        bin_dir = Path(self.temp.name) / "bin"
        bin_dir.mkdir(exist_ok=True)
        log = Path(self.temp.name) / "cli.log"
        body = Path(self.temp.name) / "claim-body.md"
        body.write_text(VALID_CONTRACT, encoding="utf-8")
        write_executable(bin_dir / "gh", GH_FAKE)
        write_executable(bin_dir / "glab", GLAB_FAKE)
        run_subprocess = subprocess.run

        def run_fake_cli(args, **kwargs):
            # Run the fixture through Python on every platform; never resolve
            # gh/glab from PATH, where a real authenticated CLI may be installed.
            if args[0] in {"gh", "glab"}:
                args = [sys.executable, str(bin_dir / args[0]), *args[1:]]
            return run_subprocess(args, **kwargs)

        with mock.patch.dict(
            os.environ,
            {
                "FAKE_CLI_LOG": str(log),
                "FAKE_ISSUE_BODY": str(body),
            },
        ), mock.patch.object(factory.subprocess, "run", side_effect=run_fake_cli):
            yield log

    def test_plan_creates_contract_and_manifest(self) -> None:
        code, stdout, stderr = self.plan()
        self.assertEqual(code, 0, stderr)
        self.assertIn("run: run-1", stdout)
        manifest = self.manifest()
        self.assertEqual(manifest["mode"], "intake")
        self.assertEqual(manifest["status"], "draft")
        self.assertEqual(manifest["repo"]["name"], "repo")
        contract = (self.home / "runs" / "run-1" / "contract.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("## 验收清单", contract)

    def test_plan_refuses_existing_run(self) -> None:
        self.plan()
        code, _, stderr = self.plan()
        self.assertEqual(code, 2)
        self.assertIn("run 已存在", stderr)

    def test_confirm_rejects_placeholders(self) -> None:
        self.plan()
        code, _, stderr = run(
            factory.main, ["confirm", "--home", str(self.home), "--run", "run-1"]
        )
        self.assertEqual(code, 2)
        self.assertIn("待填", stderr)

    def test_confirm_freezes_contract(self) -> None:
        self.plan()
        code, stdout, stderr = self.confirm()
        self.assertEqual(code, 0, stderr)
        self.assertIn("confirmed", stdout)
        manifest = self.manifest()
        self.assertEqual(manifest["status"], "confirmed")
        self.assertEqual([item["id"] for item in manifest["acceptance"]], ["A1", "A2"])
        contract_path = self.home / "runs" / "run-1" / "contract.md"
        self.assertEqual(
            manifest["contract"]["sha256"],
            hashlib.sha256(contract_path.read_bytes()).hexdigest(),
        )
        self.assertNotIn("Contract-SHA256", contract_path.read_text(encoding="utf-8"))

    def test_contract_digest_matches_text_hash(self) -> None:
        self.assertEqual(
            factory.contract_digest("abc"),
            hashlib.sha256(b"abc").hexdigest(),
        )

    def test_issue_metadata_stays_in_factory_section(self) -> None:
        body = factory.render_issue_body(VALID_CONTRACT, "run-1", 1, "abc123")
        factory_section = body.split("## Factory", 1)[1].split("<!--", 1)[0]
        self.assertIn("- Contract-SHA256: abc123", factory_section)
        self.assertIn("<!-- factory-run: run-1", body)

    def test_reconfirm_unpublished_increments_version(self) -> None:
        self.plan()
        self.confirm()
        contract_path = self.home / "runs" / "run-1" / "contract.md"
        contract_path.write_text(
            VALID_CONTRACT + "\n<!-- revised -->\n", encoding="utf-8"
        )
        code, _, stderr = run(
            factory.main,
            ["confirm", "--home", str(self.home), "--run", "run-1", "--force"],
        )
        self.assertEqual(code, 0, stderr)
        manifest = self.manifest()
        self.assertEqual(manifest["contract"]["version"], 2)
        self.assertIn("Contract-Version: 2", contract_path.read_text(encoding="utf-8"))

    def test_reconfirm_requires_force(self) -> None:
        self.plan()
        self.confirm()
        code, _, stderr = run(
            factory.main,
            ["confirm", "--home", str(self.home), "--run", "run-1"],
        )
        self.assertEqual(code, 2)
        self.assertIn("不能确认", stderr)

    def test_confirm_rejects_published_contract(self) -> None:
        self.plan()
        self.confirm()
        run(
            factory.main,
            [
                "publish",
                "--home",
                str(self.home),
                "--run",
                "run-1",
                "--provider",
                "local",
            ],
        )
        code, _, stderr = run(
            factory.main,
            ["confirm", "--home", str(self.home), "--run", "run-1", "--force"],
        )
        self.assertEqual(code, 2)
        self.assertIn("已冻结", stderr)

    def test_publish_rejects_changed_contract(self) -> None:
        self.plan()
        self.confirm()
        contract_path = self.home / "runs" / "run-1" / "contract.md"
        contract_path.write_text(
            contract_path.read_text(encoding="utf-8") + "\nchanged\n",
            encoding="utf-8",
        )
        code, _, stderr = run(
            factory.main,
            [
                "publish",
                "--home",
                str(self.home),
                "--run",
                "run-1",
                "--provider",
                "local",
            ],
        )
        self.assertEqual(code, 2)
        self.assertIn("合同已变化", stderr)

    def test_check_rejects_changed_contract(self) -> None:
        self.plan()
        self.confirm()
        contract_path = self.home / "runs" / "run-1" / "contract.md"
        contract_path.write_text(
            contract_path.read_text(encoding="utf-8") + "\nchanged\n",
            encoding="utf-8",
        )
        code, _, stderr = run(
            factory.main, ["check", "--home", str(self.home), "--run", "run-1"]
        )
        self.assertEqual(code, 2)
        self.assertIn("hash", stderr)

    def test_publish_github_with_fake_cli(self) -> None:
        self.plan()
        self.confirm()
        with self.fake_cli() as log:
            code, stdout, stderr = run(
                factory.main,
                [
                    "publish",
                    "--home",
                    str(self.home),
                    "--run",
                    "run-1",
                    "--provider",
                    "github",
                    "--repo-slug",
                    "owner/repo",
                ],
            )
            self.assertEqual(code, 0, stderr)
            self.assertIn("github 42", stdout)
            self.assertIn("issue", log.read_text(encoding="utf-8"))
        manifest = self.manifest()
        self.assertEqual(manifest["issue"]["provider"], "github")
        self.assertEqual(manifest["issue"]["id"], "42")

    def test_publish_gitlab_with_fake_cli(self) -> None:
        self.plan()
        self.confirm()
        with self.fake_cli():
            code, stdout, stderr = run(
                factory.main,
                [
                    "publish",
                    "--home",
                    str(self.home),
                    "--run",
                    "run-1",
                    "--provider",
                    "gitlab",
                    "--repo-slug",
                    "group/repo",
                ],
            )
            self.assertEqual(code, 0, stderr)
            self.assertIn("gitlab 7", stdout)
        manifest = self.manifest()
        self.assertEqual(manifest["issue"]["provider"], "gitlab")
        self.assertEqual(manifest["issue"]["id"], "7")

    def test_claim_github_with_fake_cli(self) -> None:
        with self.fake_cli():
            code, stdout, stderr = run(
                factory.main,
                [
                    "claim",
                    "--home",
                    str(self.home),
                    "--repo",
                    str(self.repo),
                    "--provider",
                    "github",
                    "--repo-slug",
                    "owner/repo",
                    "--issue",
                    "42",
                    "--run-id",
                    "gh-claim",
                ],
            )
            self.assertEqual(code, 0, stderr)
            self.assertIn("github 42", stdout)
        manifest = self.manifest("gh-claim")
        self.assertEqual(manifest["mode"], "claim")
        self.assertEqual(manifest["issue"]["id"], "42")
        self.assertEqual([item["id"] for item in manifest["acceptance"]], ["A1", "A2"])

    def test_claim_gitlab_with_fake_cli(self) -> None:
        with self.fake_cli():
            code, stdout, stderr = run(
                factory.main,
                [
                    "claim",
                    "--home",
                    str(self.home),
                    "--repo",
                    str(self.repo),
                    "--provider",
                    "gitlab",
                    "--repo-slug",
                    "group/repo",
                    "--issue",
                    "7",
                    "--run-id",
                    "gl-claim",
                ],
            )
            self.assertEqual(code, 0, stderr)
            self.assertIn("gitlab 7", stdout)
        manifest = self.manifest("gl-claim")
        self.assertEqual(manifest["mode"], "claim")
        self.assertEqual(manifest["issue"]["id"], "7")

    def test_missing_command_is_reported(self) -> None:
        with self.assertRaises(factory.FactoryError) as caught:
            factory.run_command(["factory-command-that-does-not-exist"])
        self.assertIn("找不到命令", str(caught.exception))

    def test_publish_local_and_start_worktree(self) -> None:
        self.plan()
        self.confirm()
        code, _, stderr = run(
            factory.main,
            [
                "publish",
                "--home",
                str(self.home),
                "--run",
                "run-1",
                "--provider",
                "local",
            ],
        )
        self.assertEqual(code, 0, stderr)
        manifest = self.manifest()
        self.assertEqual(manifest["status"], "published")
        self.assertEqual(manifest["issue"]["provider"], "local")
        issue_body = (self.home / "runs" / "run-1" / "issue.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("## Factory", issue_body)
        self.assertIn(manifest["contract"]["sha256"], issue_body)
        self.assertIn("factory-run: run-1", issue_body)
        self.assertTrue((self.home / "runs" / "run-1" / "issue-body.md").is_file())

        code, stdout, stderr = run(
            factory.main, ["start", "--home", str(self.home), "--run", "run-1"]
        )
        self.assertEqual(code, 0, stderr)
        manifest = self.manifest()
        self.assertEqual(manifest["status"], "running")
        self.assertTrue(Path(manifest["repo"]["worktree"]).is_dir())
        self.assertIn("worktree:", stdout)
        self.assertIn(manifest["repo"]["branch"], git(self.repo, "worktree", "list"))

    def test_claim_issue_file(self) -> None:
        issue_file = Path(self.temp.name) / "issue.md"
        issue_file.write_text(VALID_CONTRACT, encoding="utf-8")
        code, stdout, stderr = run(
            factory.main,
            [
                "claim",
                "--home",
                str(self.home),
                "--repo",
                str(self.repo),
                "--issue-file",
                str(issue_file),
                "--run-id",
                "claim-1",
            ],
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("issue: file", stdout)
        manifest = self.manifest("claim-1")
        self.assertEqual(manifest["mode"], "claim")
        self.assertEqual(manifest["status"], "published")
        self.assertEqual([item["id"] for item in manifest["acceptance"]], ["A1", "A2"])

    def test_mark_verdict_and_merge(self) -> None:
        self.plan()
        self.confirm()
        code, _, stderr = run(
            factory.main,
            [
                "mark",
                "--home",
                str(self.home),
                "--run",
                "run-1",
                "--verdict",
                "PASS",
                "--revision",
                "abc123",
            ],
        )
        self.assertEqual(code, 2)
        self.assertIn("evidence", stderr)

        code, stdout, stderr = run(
            factory.main,
            [
                "mark",
                "--home",
                str(self.home),
                "--run",
                "run-1",
                "--verdict",
                "PASS",
                "--revision",
                "abc123",
                "--evidence",
                "pytest: 12 passed",
            ],
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("状态: verified", stdout)
        manifest = self.manifest()
        self.assertEqual(manifest["verdicts"][-1]["verdict"], "PASS")

        code, _, stderr = run(
            factory.main,
            [
                "mark",
                "--home",
                str(self.home),
                "--run",
                "run-1",
                "--merge-sha",
                "def456",
                "--readback",
                "origin/main contains def456",
            ],
        )
        self.assertEqual(code, 2)
        self.assertIn("merge_ready", stderr)

        code, stdout, stderr = run(
            factory.main,
            [
                "mark",
                "--home",
                str(self.home),
                "--run",
                "run-1",
                "--status",
                "merge_ready",
            ],
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("状态: merge_ready", stdout)

        code, _, stderr = run(
            factory.main,
            [
                "mark",
                "--home",
                str(self.home),
                "--run",
                "run-1",
                "--merge-sha",
                "def456",
            ],
        )
        self.assertEqual(code, 2)
        self.assertIn("readback", stderr)

        code, stdout, stderr = run(
            factory.main,
            [
                "mark",
                "--home",
                str(self.home),
                "--run",
                "run-1",
                "--merge-sha",
                "def456",
                "--readback",
                "origin/main contains def456",
            ],
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("状态: merged", stdout)
        manifest = self.manifest()
        self.assertEqual(manifest["merge"]["sha"], "def456")
        self.assertEqual(manifest["status"], "merged")

    def test_status_json_and_check(self) -> None:
        self.plan()
        self.confirm()
        code, stdout, stderr = run(
            factory.main,
            ["status", "--home", str(self.home), "--run", "run-1", "--json"],
        )
        self.assertEqual(code, 0, stderr)
        self.assertEqual(json.loads(stdout)["run_id"], "run-1")
        code, stdout, stderr = run(
            factory.main, ["check", "--home", str(self.home), "--run", "run-1"]
        )
        self.assertEqual(code, 0, stderr)
        self.assertEqual(stdout.strip(), "ok")

    def test_parse_remote(self) -> None:
        self.assertEqual(
            factory.parse_remote("git@github.com:owner/repo.git"), "owner/repo"
        )
        self.assertEqual(
            factory.parse_remote("https://gitlab.com/group/sub/repo.git"),
            "group/sub/repo",
        )
        self.assertIsNone(factory.parse_remote("https://example.com/repo"))

    def test_dry_run_publish_does_not_publish(self) -> None:
        self.plan()
        self.confirm()
        code, stdout, stderr = run(
            factory.main,
            [
                "publish",
                "--home",
                str(self.home),
                "--run",
                "run-1",
                "--provider",
                "local",
                "--dry-run",
            ],
        )
        self.assertEqual(code, 0, stderr)
        self.assertIn("local issue", stdout)
        self.assertEqual(self.manifest()["status"], "confirmed")


if __name__ == "__main__":
    unittest.main()
