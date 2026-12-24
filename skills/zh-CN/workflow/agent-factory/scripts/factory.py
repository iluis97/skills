#!/usr/bin/env python3
"""Manage agent-factory runs: contract, issue, worktree, and status.

A run is one repository and one issue.  Multi-repository work uses several
runs linked with ``--parent-run``.  The manifest is the source of truth; the
issue is a frozen snapshot of the contract.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

def agent_data_root() -> Path:
    return Path(os.environ.get("AGENT_DATA_HOME", "~/agent-data")).expanduser()


DEFAULT_HOME = Path(
    os.environ.get("FACTORY_HOME") or agent_data_root() / "state" / "agent-factory"
).expanduser()
DEFAULT_WORK_HOME = agent_data_root() / "work" / "agent-factory" / "worktrees"
DEFAULT_LOG_HOME = agent_data_root() / "logs" / "agent-factory"
STATUSES = {
    "draft",
    "confirmed",
    "published",
    "running",
    "verified",
    "merge_ready",
    "merged",
    "blocked",
    "closed",
}
VERDICTS = {"PASS", "ISSUES", "BLOCKED"}
PROVIDERS = {"github", "gitlab", "local"}
REQUIRED_SECTIONS = (
    "目标",
    "范围",
    "验收清单",
    "构建与验证",
    "合并策略",
)
ACCEPTANCE_RE = re.compile(r"^\s*-\s*\[[ xX]\]\s*(A\d+)\s+(.+?)\s*$", re.MULTILINE)
CHECKBOX_RE = re.compile(r"^\s*-\s*\[[ xX]\]", re.MULTILINE)
SECTION_RE = re.compile(r"^##\s+(.+?)\s*$", re.MULTILINE)


class FactoryError(RuntimeError):
    """A user-facing factory error."""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )


def new_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"factory-{stamp}-{secrets.token_hex(2)}"


def clean_slug(value: str, limit: int = 40) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", value).strip("-").lower()
    return (slug[:limit].strip("-") or "task").strip("-")


def run_git(args: list[str], cwd: Path | str) -> str:
    try:
        completed = subprocess.run(
            ["git", "-C", str(cwd), *args],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as exc:
        raise FactoryError("找不到命令：git") from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise FactoryError(f"git {' '.join(args)} 失败：{detail[:500]}")
    return completed.stdout.strip()


def git_toplevel(path: Path) -> Path:
    if not path.exists():
        raise FactoryError(f"仓库路径不存在：{path}")
    try:
        return Path(run_git(["rev-parse", "--show-toplevel"], path)).resolve()
    except FactoryError as exc:
        raise FactoryError(f"{path} 不是 git 仓库") from exc


def git_default_base(repo: Path) -> str:
    try:
        remote_head = run_git(["symbolic-ref", "--short", "refs/remotes/origin/HEAD"], repo)
        return remote_head.removeprefix("origin/")
    except FactoryError:
        pass
    try:
        return run_git(["rev-parse", "--abbrev-ref", "HEAD"], repo)
    except FactoryError:
        return "main"


def git_verify_revision(repo: Path, revision: str) -> None:
    try:
        run_git(["rev-parse", "--verify", f"{revision}^{{commit}}"], repo)
    except FactoryError as exc:
        raise FactoryError(f"基线不存在：{revision}") from exc


def git_is_dirty(repo: Path) -> bool:
    return bool(run_git(["status", "--porcelain"], repo))


def git_remote(repo: Path) -> str | None:
    try:
        return run_git(["remote", "get-url", "origin"], repo) or None
    except FactoryError:
        return None


def parse_remote(url: str | None) -> str | None:
    if not url:
        return None
    text = url.strip()
    if text.startswith("git@"):
        host, _, path = text[4:].partition(":")
        if not host or not path:
            return None
    else:
        match = re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://(?:[^@/]+@)?([^/]+)/(.+)$", text)
        if not match:
            return None
        _, path = match.groups()
    path = path.removesuffix(".git").strip("/")
    return path if "/" in path else None


def detect_provider(remote: str | None, explicit: str) -> str:
    if explicit != "auto":
        if explicit not in PROVIDERS:
            raise FactoryError(f"未知 provider：{explicit}")
        return explicit
    if remote:
        host = ""
        if remote.startswith("git@"):
            host = remote[4:].split(":", 1)[0].lower()
        else:
            match = re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://(?:[^@/]+@)?([^/]+)/", remote)
            host = match.group(1).lower() if match else ""
        if "github" in host:
            return "github"
        if "gitlab" in host:
            return "gitlab"
    if command_exists("gh"):
        return "github"
    if command_exists("glab"):
        return "gitlab"
    return "local"


def command_exists(name: str) -> bool:
    return any(
        (Path(directory) / name).is_file()
        for directory in os.environ.get("PATH", "").split(os.pathsep)
        if directory
    )


def run_command(args: list[str], cwd: Path | None = None) -> str:
    try:
        completed = subprocess.run(
            args,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as exc:
        raise FactoryError(f"找不到命令：{args[0]}") from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise FactoryError(f"{args[0]} 失败：{detail[:800]}")
    return (completed.stdout or "").strip()


def contract_digest(text: str) -> str:
    """Return the SHA-256 of the contract text as stored."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def contract_file_digest(path: Path) -> str:
    """Return the SHA-256 of the contract file bytes."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def section_body(text: str, heading: str) -> str:
    pattern = re.compile(
        rf"^##\s+{re.escape(heading)}\s*$(.*?)(?=^##\s+|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(text)
    return match.group(1) if match else ""


def parse_acceptance(text: str) -> list[dict[str, str]]:
    body = section_body(text, "验收清单")
    return [
        {"id": match.group(1), "text": match.group(2).strip()}
        for match in ACCEPTANCE_RE.finditer(body)
    ]


def validate_contract(text: str) -> tuple[list[str], list[dict[str, str]]]:
    errors: list[str] = []
    headings = {match.group(1).strip() for match in SECTION_RE.finditer(text)}
    for heading in REQUIRED_SECTIONS:
        if heading not in headings:
            errors.append(f"缺少章节 ## {heading}")
    if "待填" in text:
        errors.append("合同仍有“待填”占位")
    items = parse_acceptance(text)
    if not items:
        errors.append("验收清单为空；至少写一项 - [ ] A1 ...")
    checkbox_count = len(CHECKBOX_RE.findall(section_body(text, "验收清单")))
    if checkbox_count != len(items):
        errors.append("验收清单存在没有 A<数字> 编号的勾选项")
    ids = [item["id"] for item in items]
    duplicates = sorted({item_id for item_id in ids if ids.count(item_id) > 1})
    if duplicates:
        errors.append(f"验收编号重复：{', '.join(duplicates)}")
    return errors, items


def extract_title(text: str, fallback: str = "factory task") -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()[:120]
    goal = section_body(text, "目标").strip()
    for line in goal.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith(("<!--", "```")):
            return stripped[:120]
    return (fallback.splitlines()[0].strip() if fallback else "factory task")[:120]


def render_issue_body(text: str, run_id: str, version: int, digest: str) -> str:
    replacements = {
        "Run ID": run_id,
        "Contract-Version": str(version),
        "Contract-SHA256": digest,
    }
    body = text.rstrip()
    factory_section = re.compile(
        r"(?ms)^##\s+Factory\s*$(.*?)(?=^##\s+|\Z)"
    )
    match = factory_section.search(body)
    if not match:
        body += "\n\n## Factory\n" + "\n".join(
            f"- {label}: {value}" for label, value in replacements.items()
        )
    else:
        section = match.group(0).rstrip()
        for label, value in replacements.items():
            line_pattern = re.compile(
                rf"^(\s*-\s*{re.escape(label)}:).*$", re.MULTILINE
            )
            if line_pattern.search(section):
                section = line_pattern.sub(rf"\1 {value}", section)
            else:
                section += f"\n- {label}: {value}"
        tail = body[match.end():].lstrip("\n")
        body = body[: match.start()] + section + ("\n\n" + tail if tail else "")
    return body.rstrip() + (
        f"\n\n<!-- factory-run: {run_id}; "
        f"contract-version: {version}; "
        f"contract-sha256: {digest} -->\n"
    )


def home_path(value: str) -> Path:
    return Path(value).expanduser().resolve()


def using_default_home(args: argparse.Namespace) -> bool:
    return home_path(args.home) == DEFAULT_HOME.resolve()


def work_home(args: argparse.Namespace) -> Path:
    value = getattr(args, "work_home", None)
    if value:
        return Path(value).expanduser().resolve()
    if using_default_home(args):
        return DEFAULT_WORK_HOME
    return home_path(args.home) / "worktrees"


def log_home(args: argparse.Namespace) -> Path:
    value = getattr(args, "log_home", None)
    if value:
        return Path(value).expanduser().resolve()
    if using_default_home(args):
        return DEFAULT_LOG_HOME
    return home_path(args.home) / "logs"


def log_event(args: argparse.Namespace, run_id: str, event: str) -> None:
    target = log_home(args) / f"{run_id}.log"
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as stream:
        stream.write(f"{now()} {event}\n")


def run_dir_for(home: Path, run_id: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", run_id) or ".." in run_id:
        raise FactoryError(f"run 标识只能包含字母、数字、点、下划线和连字符：{run_id!r}")
    return home / "runs" / run_id


def resolve_run_dir(home: Path, value: str) -> Path:
    candidate = Path(value).expanduser()
    if candidate.is_dir() and (candidate / "manifest.json").is_file():
        return candidate.resolve()
    return run_dir_for(home, value)


def manifest_path(run_dir: Path) -> Path:
    return run_dir / "manifest.json"


def load_manifest(run_dir: Path) -> dict[str, Any]:
    path = manifest_path(run_dir)
    if not path.is_file():
        raise FactoryError(f"找不到 manifest：{path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise FactoryError(f"manifest JSON 无效：{exc}") from exc
    if data.get("status") not in STATUSES:
        raise FactoryError(f"manifest 状态未知：{data.get('status')!r}")
    return data


def write_manifest(run_dir: Path, data: dict[str, Any]) -> None:
    data["updated_at"] = now()
    path = manifest_path(run_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def contract_path_for(run_dir: Path, manifest: dict[str, Any]) -> Path:
    path = Path(manifest["contract"]["path"])
    if not path.is_absolute():
        path = run_dir / path
    return path


def read_contract(run_dir: Path, manifest: dict[str, Any]) -> str:
    path = contract_path_for(run_dir, manifest)
    if not path.is_file():
        raise FactoryError(f"找不到合同：{path}")
    return path.read_text(encoding="utf-8")


def issue_line(issue: dict[str, Any] | None) -> str:
    if not issue:
        return "未创建"
    return f"{issue.get('provider', '?')} {issue.get('id', '?')} {issue.get('url', '')}".strip()


def next_step(status: str) -> str:
    return {
        "draft": "补全合同后运行 confirm",
        "confirmed": "运行 publish 创建 issue，或改为 claim 导入已有 issue",
        "published": "运行 start 创建独立 worktree",
        "running": "Builder 实现；Reviewer 按验收清单和构建命令验收",
        "verified": "核对 CI 和 patch-id 后 mark --status merge_ready",
        "merge_ready": "执行合并并读回目标分支",
        "merged": "关闭 issue，按需清理 worktree",
        "blocked": "处理阻塞；不要把阻塞写成完成",
        "closed": "完成",
    }.get(status, "检查 manifest")


def status_card(manifest: dict[str, Any]) -> str:
    contract = manifest.get("contract", {})
    repo = manifest.get("repo", {})
    merge = manifest.get("merge", {})
    verdicts = manifest.get("verdicts", [])
    last = verdicts[-1] if verdicts else None
    lines = [
        f"Run: {manifest.get('run_id', '?')}",
        f"模式: {manifest.get('mode', '?')}",
        f"状态: {manifest.get('status', '?')}",
        f"合同: v{contract.get('version', 1)} {contract.get('sha256') or '未确认'}",
        f"仓库: {repo.get('path', '?')} ({repo.get('base', '?')})",
        f"Issue: {issue_line(manifest.get('issue'))}",
        f"Worktree: {repo.get('worktree') or '未创建'}",
        f"分支: {repo.get('branch') or '未创建'}",
        f"验收: {last.get('verdict') + ' ' + (last.get('revision') or '') if last else '未验收'}",
        f"合并: {merge.get('status', 'pending')} {merge.get('sha') or ''}".strip(),
        f"下一步: {next_step(manifest.get('status', ''))}",
    ]
    if manifest.get("parent_run"):
        lines.insert(1, f"父 Run: {manifest['parent_run']}")
    return "\n".join(lines)


def cmd_plan(args: argparse.Namespace) -> int:
    requirement = args.requirement.strip()
    if not requirement:
        raise FactoryError("需求不能为空")
    home = home_path(args.home)
    repo = git_toplevel(Path(args.repo).expanduser())
    base = args.base or git_default_base(repo)
    git_verify_revision(repo, base)
    run_id = args.run_id or new_run_id()
    run_dir = run_dir_for(home, run_id)
    if run_dir.exists():
        if not args.force:
            raise FactoryError(f"run 已存在：{run_dir}（换 --run-id）")
        if any(run_dir.iterdir()):
            raise FactoryError(f"run 目录非空，拒绝覆盖：{run_dir}（换 --run-id）")
    run_dir.mkdir(parents=True, exist_ok=True)

    title = extract_title(requirement, requirement)
    contract = f"""# {title}

## 目标
{requirement}

## 范围
- 仓库：{repo.name}
- 基线：{base}
- 涉及模块：待填

## 非目标
- 待填

## 验收清单
- [ ] A1 待填：可观察的完成条件
- [ ] A2 待填：构建或回归条件

## 构建与验证
- 构建：`待填`
- 验证：`待填`

## 依赖
- 无

## 合并策略
- PASS + 构建/CI 通过后自动合并
- 合并方式：squash
- 关闭条件：验收清单全部通过 + 合并读回成功

## Factory
- Run ID: {run_id}
- Contract-Version: 1
"""
    contract_path = run_dir / "contract.md"
    contract_path.write_text(contract, encoding="utf-8")
    created = now()
    manifest: dict[str, Any] = {
        "version": 1,
        "run_id": run_id,
        "parent_run": args.parent_run,
        "mode": "intake",
        "status": "draft",
        "requirement": requirement,
        "created_at": created,
        "updated_at": created,
        "contract": {
            "path": str(contract_path),
            "version": 1,
            "sha256": None,
            "confirmed_at": None,
        },
        "repo": {
            "path": str(repo),
            "name": repo.name,
            "base": base,
            "branch": None,
            "worktree": None,
        },
        "issue": None,
        "timeline": {
            "requirement_started_at": created,
            "plan_confirmed_at": None,
            "issue_created_at": None,
            "started_at": None,
            "verified_at": None,
            "merged_at": None,
        },
        "acceptance": [],
        "verdicts": [],
        "merge": {"status": "pending", "sha": None, "readback": None},
        "notes": [],
    }
    write_manifest(run_dir, manifest)
    print(f"run: {run_id}")
    print(f"run_dir: {run_dir}")
    print(f"contract: {contract_path}")
    print(f"repo: {repo} (base: {base})")
    print("next: 补全合同并让用户确认，然后运行：")
    print(f"  python3 scripts/factory.py confirm --run {run_id}")
    log_event(args, run_id, f"plan repo={repo} base={base}")
    return 0


def cmd_confirm(args: argparse.Namespace) -> int:
    home = home_path(args.home)
    run_dir = resolve_run_dir(home, args.run)
    manifest = load_manifest(run_dir)
    if manifest.get("issue"):
        raise FactoryError("issue 已存在，合同已冻结；修改合同请新建 run")
    status = manifest.get("status")
    version = int(manifest["contract"].get("version", 1))
    if status == "draft":
        pass
    elif status == "confirmed" and args.force:
        version += 1
    else:
        raise FactoryError(
            f"当前状态 {status} 不能确认；只有 draft 或未发布的 confirmed（--force）可确认"
        )
    contract_path = contract_path_for(run_dir, manifest)
    text = read_contract(run_dir, manifest)
    errors, items = validate_contract(text)
    if errors:
        raise FactoryError("合同不完整：\n- " + "\n- ".join(errors))
    version_line = re.compile(r"(?m)^(\s*-\s*Contract-Version:).*$")
    if version_line.search(text):
        text = version_line.sub(rf"\1 {version}", text)
    else:
        text = text.rstrip() + f"\n- Contract-Version: {version}\n"
    contract_path.write_text(text, encoding="utf-8")
    digest = contract_file_digest(contract_path)
    manifest["contract"].update(
        {"version": version, "sha256": digest, "confirmed_at": now()}
    )
    manifest["acceptance"] = items
    manifest["status"] = "confirmed"
    manifest["timeline"]["plan_confirmed_at"] = now()
    write_manifest(run_dir, manifest)
    print(f"run: {manifest['run_id']}")
    print(f"contract: v{version} {digest}")
    print(f"acceptance: {', '.join(item['id'] for item in items)}")
    if "自动合并" not in section_body(text, "合并策略"):
        print("warning: 合并策略未写“自动合并”；后续应停在 merge_ready")
    print("confirmed: 用户确认后不再需要验收确认")
    print("next: 发布 issue")
    print(f"  python3 scripts/factory.py publish --run {manifest['run_id']}")
    log_event(args, manifest["run_id"], f"confirm v{version} sha={digest}")
    return 0


def repo_slug_for(manifest: dict[str, Any], override: str | None) -> str | None:
    if override:
        return override
    repo = Path(manifest["repo"]["path"])
    return parse_remote(git_remote(repo))


def check_repo_slug(provider: str, slug: str | None) -> str:
    if provider == "local":
        return "local"
    if not slug:
        raise FactoryError("无法从 origin 推断仓库；用 --repo-slug owner/repo")
    if provider == "github" and slug.count("/") != 1:
        raise FactoryError(f"GitHub 仓库格式应为 owner/repo：{slug}")
    return slug


def cmd_publish(args: argparse.Namespace) -> int:
    home = home_path(args.home)
    run_dir = resolve_run_dir(home, args.run)
    manifest = load_manifest(run_dir)
    if manifest.get("issue"):
        raise FactoryError(f"issue 已存在：{issue_line(manifest['issue'])}")
    if manifest.get("status") != "confirmed":
        raise FactoryError(f"当前状态 {manifest.get('status')} 不能发布；先 confirm")
    text = read_contract(run_dir, manifest)
    digest = contract_file_digest(contract_path_for(run_dir, manifest))
    if digest != manifest["contract"].get("sha256"):
        raise FactoryError("合同已变化；重新运行 confirm 后再发布")
    repo = Path(manifest["repo"]["path"])
    provider = detect_provider(git_remote(repo), args.provider)
    slug = check_repo_slug(provider, repo_slug_for(manifest, args.repo_slug))
    title = args.title or extract_title(text, manifest.get("requirement", "factory task"))
    body = render_issue_body(
        text,
        manifest["run_id"],
        manifest["contract"]["version"],
        digest,
    )
    body_path = run_dir / "issue-body.md"
    body_path.write_text(body, encoding="utf-8")

    if args.dry_run:
        print(f"provider: {provider}")
        print(f"repo: {slug}")
        print(f"title: {title}")
        print(f"body: {body_path}")
        if provider == "github":
            print(
                "command: gh issue create --repo "
                f"{slug} --title {title!r} --body-file {body_path} --label {args.label}"
            )
        elif provider == "gitlab":
            print(
                "command: glab api projects/"
                f"{quote(slug, safe='')}/issues -X POST "
                f"-f title={title!r} -f description=<body> -f labels={args.label}"
            )
        else:
            print(f"local issue: {run_dir / 'issue.md'}")
        log_event(args, manifest["run_id"], f"publish dry-run provider={provider}")
        return 0

    created = now()
    issue: dict[str, Any]
    if provider == "github":
        command = [
            "gh",
            "issue",
            "create",
            "--repo",
            slug,
            "--title",
            title,
            "--body-file",
            str(body_path),
            "--label",
            args.label,
        ]
        if args.assignee:
            command.extend(["--assignee", args.assignee])
        output = run_command(command)
        match = re.search(r"https?://\S+/issues/(\d+)", output)
        issue_id = match.group(1) if match else output.splitlines()[-1]
        issue_url = match.group(0) if match else output
        issue = {
            "provider": "github",
            "id": issue_id,
            "url": issue_url,
            "created_at": created,
        }
    elif provider == "gitlab":
        command = [
            "glab",
            "api",
            f"projects/{quote(slug, safe='')}/issues",
            "-X",
            "POST",
            "-f",
            f"title={title}",
            "-f",
            f"description={body}",
            "-f",
            f"labels={args.label}",
        ]
        output = run_command(command)
        try:
            payload = json.loads(output)
        except json.JSONDecodeError as exc:
            raise FactoryError(f"glab 输出不是 JSON：{output[:300]}") from exc
        issue = {
            "provider": "gitlab",
            "id": str(payload.get("iid", "")),
            "url": payload.get("web_url", ""),
            "created_at": payload.get("created_at", created),
        }
    else:
        issue_path = run_dir / "issue.md"
        issue_path.write_text(body, encoding="utf-8")
        issue = {
            "provider": "local",
            "id": "local",
            "url": str(issue_path),
            "created_at": created,
        }

    manifest["issue"] = issue
    manifest["status"] = "published"
    manifest["timeline"]["issue_created_at"] = created
    write_manifest(run_dir, manifest)
    print(f"run: {manifest['run_id']}")
    print(f"issue: {issue_line(issue)}")
    print("next: 创建隔离 worktree")
    print(f"  python3 scripts/factory.py start --run {manifest['run_id']}")
    log_event(args, manifest["run_id"], f"publish provider={issue['provider']} id={issue['id']}")
    return 0


def issue_number(value: str) -> str:
    match = re.search(r"/issues/(\d+)", value)
    if match:
        return match.group(1)
    if value.isdigit():
        return value
    raise FactoryError(f"无法从 issue 参数解析编号：{value}")


def cmd_claim(args: argparse.Namespace) -> int:
    home = home_path(args.home)
    repo = git_toplevel(Path(args.repo).expanduser())
    base = args.base or git_default_base(repo)
    git_verify_revision(repo, base)
    run_id = args.run_id or new_run_id()
    run_dir = run_dir_for(home, run_id)
    if run_dir.exists():
        raise FactoryError(f"run 已存在：{run_dir}")

    created = now()
    issue: dict[str, Any]
    text: str
    title: str

    if args.issue_file:
        path = Path(args.issue_file).expanduser()
        if not path.is_file():
            raise FactoryError(f"issue 文件不存在：{path}")
        if args.dry_run:
            print(f"issue_file: {path}")
            print(f"repo: {repo} (base: {base})")
            return 0
        text = path.read_text(encoding="utf-8")
        title = extract_title(text, path.stem)
        issue = {
            "provider": "file",
            "id": str(path),
            "url": str(path),
            "created_at": created,
        }
    else:
        if not args.issue:
            raise FactoryError("需要 --issue 或 --issue-file")
        provider = detect_provider(git_remote(repo), args.provider)
        if provider == "local":
            raise FactoryError("claim 需要 github/gitlab 或 --issue-file")
        slug = check_repo_slug(provider, args.repo_slug or parse_remote(git_remote(repo)))
        number = issue_number(args.issue)
        if provider == "github":
            command = [
                "gh",
                "issue",
                "view",
                number,
                "--repo",
                slug,
                "--json",
                "number,title,body,url,createdAt",
            ]
            if args.dry_run:
                print("command: " + " ".join(command))
                return 0
            output = run_command(command)
            try:
                payload = json.loads(output)
            except json.JSONDecodeError as exc:
                raise FactoryError(f"gh 输出不是 JSON：{output[:300]}") from exc
            text = payload.get("body", "")
            title = payload.get("title", "")
            issue = {
                "provider": "github",
                "id": str(payload.get("number", number)),
                "url": payload.get("url", ""),
                "created_at": payload.get("createdAt", created),
            }
        else:
            command = [
                "glab",
                "api",
                f"projects/{quote(slug, safe='')}/issues/{number}",
            ]
            if args.dry_run:
                print("command: " + " ".join(command))
                return 0
            output = run_command(command)
            try:
                payload = json.loads(output)
            except json.JSONDecodeError as exc:
                raise FactoryError(f"glab 输出不是 JSON：{output[:300]}") from exc
            text = payload.get("description", "")
            title = payload.get("title", "")
            issue = {
                "provider": "gitlab",
                "id": str(payload.get("iid", number)),
                "url": payload.get("web_url", ""),
                "created_at": payload.get("created_at", created),
            }

    errors, items = validate_contract(text)
    if errors:
        raise FactoryError("issue 不是有效合同：\n- " + "\n- ".join(errors))

    run_dir.mkdir(parents=True, exist_ok=True)
    contract_path = run_dir / "contract.md"
    contract_path.write_text(text, encoding="utf-8")
    digest = contract_file_digest(contract_path)
    first_line = text.splitlines()[0] if text.splitlines() else ""
    manifest: dict[str, Any] = {
        "version": 1,
        "run_id": run_id,
        "parent_run": args.parent_run,
        "mode": "claim",
        "status": "published",
        "requirement": title or first_line,
        "created_at": created,
        "updated_at": created,
        "contract": {
            "path": str(contract_path),
            "version": 1,
            "sha256": digest,
            "confirmed_at": issue.get("created_at", created),
        },
        "repo": {
            "path": str(repo),
            "name": repo.name,
            "base": base,
            "branch": None,
            "worktree": None,
        },
        "issue": issue,
        "timeline": {
            "requirement_started_at": issue.get("created_at", created),
            "plan_confirmed_at": created,
            "issue_created_at": issue.get("created_at", created),
            "claimed_at": created,
            "started_at": None,
            "verified_at": None,
            "merged_at": None,
        },
        "acceptance": items,
        "verdicts": [],
        "merge": {"status": "pending", "sha": None, "readback": None},
        "notes": [],
    }
    write_manifest(run_dir, manifest)
    print(f"run: {run_id}")
    print(f"issue: {issue_line(issue)}")
    print(f"contract: {digest}")
    print("next: 创建隔离 worktree")
    print(f"  python3 scripts/factory.py start --run {run_id}")
    log_event(args, run_id, f"claim provider={issue['provider']} id={issue['id']}")
    return 0


def cmd_start(args: argparse.Namespace) -> int:
    home = home_path(args.home)
    run_dir = resolve_run_dir(home, args.run)
    manifest = load_manifest(run_dir)
    if manifest.get("status") != "published":
        raise FactoryError(f"当前状态 {manifest.get('status')} 不能 start；先 publish/claim")
    repo_meta = manifest["repo"]
    if repo_meta.get("worktree"):
        raise FactoryError(f"worktree 已存在：{repo_meta['worktree']}")
    repo = Path(repo_meta["path"])
    base = args.base or repo_meta["base"]
    git_verify_revision(repo, base)
    if git_is_dirty(repo) and not args.allow_dirty:
        raise FactoryError("仓库有未提交改动；提交、stash 或用 --allow-dirty")
    title = extract_title(
        read_contract(run_dir, manifest),
        manifest.get("requirement", repo.name),
    )
    branch = f"factory/{clean_slug(manifest['run_id'], 60)}/{clean_slug(title, 40)}"
    worktree = work_home(args) / manifest["run_id"] / repo.name
    if worktree.exists():
        raise FactoryError(f"worktree 路径已存在：{worktree}")
    try:
        run_git(["show-ref", "--verify", "--quiet", f"refs/heads/{branch}"], repo)
    except FactoryError:
        pass
    else:
        raise FactoryError(f"分支已存在：{branch}")
    command = ["git", "-C", str(repo), "worktree", "add", "-b", branch, str(worktree), base]
    if args.dry_run:
        print("command: " + " ".join(command))
        return 0
    worktree.parent.mkdir(parents=True, exist_ok=True)
    run_command(command)
    repo_meta["branch"] = branch
    repo_meta["worktree"] = str(worktree)
    manifest["status"] = "running"
    manifest["timeline"]["started_at"] = now()
    write_manifest(run_dir, manifest)
    print(f"run: {manifest['run_id']}")
    print(f"worktree: {worktree}")
    print(f"branch: {branch}")
    print(f"acceptance: {', '.join(item['id'] for item in manifest['acceptance'])}")
    print("next: 在 worktree 中调用 agent-team；Reviewer 按合同验收并报告已证实的安全、正确性和回归问题")
    log_event(args, manifest["run_id"], f"start worktree={worktree} branch={branch}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    home = home_path(args.home)
    run_dir = resolve_run_dir(home, args.run)
    manifest = load_manifest(run_dir)
    if args.json:
        print(json.dumps(manifest, ensure_ascii=False, indent=2))
    else:
        print(status_card(manifest))
    return 0


def cmd_mark(args: argparse.Namespace) -> int:
    home = home_path(args.home)
    run_dir = resolve_run_dir(home, args.run)
    manifest = load_manifest(run_dir)
    changed = False
    status = args.status
    if args.verdict:
        if args.verdict == "PASS":
            if not args.revision:
                raise FactoryError("PASS 需要 --revision")
            if not args.evidence:
                raise FactoryError("PASS 需要至少一条 --evidence")
        entry = {
            "verdict": args.verdict,
            "revision": args.revision,
            "evidence": args.evidence or [],
            "at": now(),
        }
        manifest["verdicts"].append(entry)
        if not status:
            status = {
                "PASS": "verified",
                "ISSUES": "running",
                "BLOCKED": "blocked",
            }[args.verdict]
        if args.verdict == "PASS":
            manifest["timeline"]["verified_at"] = now()
        changed = True
    if args.merge_sha:
        if manifest.get("status") != "merge_ready":
            raise FactoryError("合并前状态必须是 merge_ready")
        last = manifest["verdicts"][-1] if manifest.get("verdicts") else None
        if not last or last.get("verdict") != "PASS":
            raise FactoryError("合并前必须有 PASS verdict")
        if not args.readback:
            raise FactoryError("合并需要 --readback 证明已读回")
        manifest["merge"] = {
            "status": "merged",
            "sha": args.merge_sha,
            "readback": args.readback,
        }
        manifest["timeline"]["merged_at"] = now()
        status = status or "merged"
        changed = True
    if args.note:
        manifest["notes"].append({"at": now(), "note": args.note})
        changed = True
    if status:
        if status not in STATUSES:
            raise FactoryError(f"未知状态：{status}")
        if status == "merge_ready":
            last = manifest["verdicts"][-1] if manifest.get("verdicts") else None
            if not last or last.get("verdict") != "PASS":
                raise FactoryError("merge_ready 需要 PASS verdict")
        if status == "merged" and not manifest.get("merge", {}).get("sha"):
            raise FactoryError("merged 状态需要 --merge-sha 和 --readback")
        manifest["status"] = status
        changed = True
    if not changed:
        raise FactoryError("没有可记录的变更")
    write_manifest(run_dir, manifest)
    print(status_card(manifest))
    log_event(args, manifest["run_id"], f"mark status={manifest['status']}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    home = home_path(args.home)
    run_dir = resolve_run_dir(home, args.run)
    manifest = load_manifest(run_dir)
    text = read_contract(run_dir, manifest)
    errors, items = validate_contract(text)
    digest = contract_file_digest(contract_path_for(run_dir, manifest))
    if digest != manifest["contract"].get("sha256"):
        errors.append("合同 hash 与 manifest 不一致")
    if [item["id"] for item in items] != [
        item["id"] for item in manifest.get("acceptance", [])
    ]:
        errors.append("验收清单与 manifest 不一致")
    if errors:
        for error in errors:
            print(f"错误：{error}", file=sys.stderr)
        return 2
    print("ok")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="管理 agent-factory 的合同、issue、worktree 和状态。",
        epilog=(
            "示例：\n"
            "  factory.py plan --requirement '实现订单导出' --repo .\n"
            "  factory.py confirm --run factory-...\n"
            "  factory.py publish --run factory-... --provider local\n"
            "  factory.py start --run factory-...\n"
            "  factory.py mark --run factory-... --verdict PASS "
            "--revision HEAD --evidence 'pytest: 12 passed'\n"
            "  factory.py mark --run factory-... --status merge_ready\n"
            "  factory.py mark --run factory-... --merge-sha <sha> "
            "--readback 'git log origin/main 包含 <sha>'\n"
            "  factory.py status --run factory-...\n"
            "一个 run 对应一个仓库/issue；多仓库用 --parent-run 关联多个 run。"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--home",
        default=str(DEFAULT_HOME),
        help="run 根目录；默认 $FACTORY_HOME 或 $AGENT_DATA_HOME/state/agent-factory",
    )
    common.add_argument(
        "--work-home",
        help="worktree 根目录；默认 $AGENT_DATA_HOME/work/agent-factory/worktrees",
    )
    common.add_argument(
        "--log-home",
        help="运行日志目录；默认 $AGENT_DATA_HOME/logs/agent-factory",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    plan = sub.add_parser("plan", parents=[common], help="创建合同草案和 manifest")
    plan.add_argument("--requirement", required=True, help="用户需求")
    plan.add_argument("--repo", required=True, help="git 仓库路径")
    plan.add_argument("--base", help="基线分支；默认 origin/HEAD 或当前分支")
    plan.add_argument("--run-id", help="run 标识；默认自动生成")
    plan.add_argument("--parent-run", help="关联的多仓库父 run")
    plan.add_argument("--force", action="store_true", help="覆盖空的同名 run 目录")
    plan.set_defaults(func=cmd_plan)

    confirm = sub.add_parser("confirm", parents=[common], help="校验并冻结合同")
    confirm.add_argument("--run", required=True, help="run 标识或 run 目录")
    confirm.add_argument(
        "--force", action="store_true", help="未发布时重新确认并升版本；已发布后拒绝"
    )
    confirm.set_defaults(func=cmd_confirm)

    publish = sub.add_parser("publish", parents=[common], help="创建 issue 或本地工单")
    publish.add_argument("--run", required=True, help="run 标识或 run 目录")
    publish.add_argument(
        "--provider",
        choices=("auto", "github", "gitlab", "local"),
        default="auto",
        help="issue 提供方；默认按 remote 和可用 CLI 推断",
    )
    publish.add_argument("--repo-slug", help="owner/repo；默认从 origin 推断")
    publish.add_argument("--title", help="issue 标题；默认取合同标题")
    publish.add_argument("--label", default="factory", help="issue 标签")
    publish.add_argument("--assignee", help="指派人，例如 @me")
    publish.add_argument("--dry-run", action="store_true", help="只打印命令")
    publish.set_defaults(func=cmd_publish)

    claim = sub.add_parser("claim", parents=[common], help="导入已有 issue 作为合同")
    claim.add_argument("--repo", required=True, help="git 仓库路径")
    claim.add_argument("--issue", help="issue URL 或编号")
    claim.add_argument("--issue-file", help="本地 issue/合同文件，离线导入")
    claim.add_argument(
        "--provider",
        choices=("auto", "github", "gitlab"),
        default="auto",
        help="issue 提供方",
    )
    claim.add_argument("--repo-slug", help="owner/repo；默认从 origin 推断")
    claim.add_argument("--base", help="基线分支；默认 origin/HEAD 或当前分支")
    claim.add_argument("--run-id", help="run 标识；默认自动生成")
    claim.add_argument("--parent-run", help="关联的多仓库父 run")
    claim.add_argument("--dry-run", action="store_true", help="只打印命令")
    claim.set_defaults(func=cmd_claim)

    start = sub.add_parser("start", parents=[common], help="创建独立 worktree 和分支")
    start.add_argument("--run", required=True, help="run 标识或 run 目录")
    start.add_argument("--base", help="覆盖基线分支")
    start.add_argument("--allow-dirty", action="store_true", help="允许仓库有未提交改动")
    start.add_argument("--dry-run", action="store_true", help="只打印命令")
    start.set_defaults(func=cmd_start)

    status = sub.add_parser("status", parents=[common], help="显示 run 状态卡")
    status.add_argument("--run", required=True, help="run 标识或 run 目录")
    status.add_argument("--json", action="store_true", help="输出完整 manifest")
    status.set_defaults(func=cmd_status)

    mark = sub.add_parser("mark", parents=[common], help="记录 verdict、合并或状态")
    mark.add_argument("--run", required=True, help="run 标识或 run 目录")
    mark.add_argument("--status", choices=sorted(STATUSES), help="设置状态")
    mark.add_argument("--verdict", choices=sorted(VERDICTS), help="验收结论")
    mark.add_argument("--revision", help="PASS 对应的 commit SHA 或差异范围")
    mark.add_argument("--evidence", action="append", help="可复核证据；可重复")
    mark.add_argument("--note", help="追加备注")
    mark.add_argument("--merge-sha", help="合并提交 SHA")
    mark.add_argument("--readback", help="合并读回证据")
    mark.set_defaults(func=cmd_mark)

    check = sub.add_parser("check", parents=[common], help="校验 manifest 与合同一致")
    check.add_argument("--run", required=True, help="run 标识或 run 目录")
    check.set_defaults(func=cmd_check)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except FactoryError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
