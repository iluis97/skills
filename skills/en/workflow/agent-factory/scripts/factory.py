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
    "Goal",
    "Scope",
    "Acceptance checklist",
    "Build and verification",
    "Merge strategy",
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
        raise FactoryError("command not found: git") from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise FactoryError(f"git {' '.join(args)} failed: {detail[:500]}")
    return completed.stdout.strip()


def git_toplevel(path: Path) -> Path:
    if not path.exists():
        raise FactoryError(f"repository path does not exist: {path}")
    try:
        return Path(run_git(["rev-parse", "--show-toplevel"], path)).resolve()
    except FactoryError as exc:
        raise FactoryError(f"{path} is not a git repository") from exc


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
        raise FactoryError(f"baseline does not exist: {revision}") from exc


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
            raise FactoryError(f"unknown provider: {explicit}")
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
        raise FactoryError(f"command not found: {args[0]}") from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        raise FactoryError(f"{args[0]} failed: {detail[:800]}")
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
    body = section_body(text, "Acceptance checklist")
    return [
        {"id": match.group(1), "text": match.group(2).strip()}
        for match in ACCEPTANCE_RE.finditer(body)
    ]


def validate_contract(text: str) -> tuple[list[str], list[dict[str, str]]]:
    errors: list[str] = []
    headings = {match.group(1).strip() for match in SECTION_RE.finditer(text)}
    for heading in REQUIRED_SECTIONS:
        if heading not in headings:
            errors.append(f"missing section ## {heading}")
    if "TBD" in text:
        errors.append('contract still contains "TBD" placeholders')
    items = parse_acceptance(text)
    if not items:
        errors.append("acceptance checklist is empty; add at least one item - [ ] A1 ...")
    checkbox_count = len(CHECKBOX_RE.findall(section_body(text, "Acceptance checklist")))
    if checkbox_count != len(items):
        errors.append("acceptance checklist has checked items without an A<number> id")
    ids = [item["id"] for item in items]
    duplicates = sorted({item_id for item_id in ids if ids.count(item_id) > 1})
    if duplicates:
        errors.append(f"duplicate acceptance ids: {', '.join(duplicates)}")
    return errors, items


def extract_title(text: str, fallback: str = "factory task") -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()[:120]
    goal = section_body(text, "Goal").strip()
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
        raise FactoryError(f"run id may contain only letters, digits, dots, underscores, and hyphens: {run_id!r}")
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
        raise FactoryError(f"manifest not found: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise FactoryError(f"invalid manifest JSON: {exc}") from exc
    if data.get("status") not in STATUSES:
        raise FactoryError(f"unknown manifest status: {data.get('status')!r}")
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
        raise FactoryError(f"contract not found: {path}")
    return path.read_text(encoding="utf-8")


def issue_line(issue: dict[str, Any] | None) -> str:
    if not issue:
        return "not created"
    return f"{issue.get('provider', '?')} {issue.get('id', '?')} {issue.get('url', '')}".strip()


def next_step(status: str) -> str:
    return {
        "draft": "complete the contract, then run confirm",
        "confirmed": "run publish to create an issue, or claim to import an existing issue",
        "published": "run start to create an isolated worktree",
        "running": "Builder implements; Reviewer accepts against the acceptance checklist and build commands",
        "verified": "verify CI and patch-id, then mark --status merge_ready",
        "merge_ready": "merge and read back the target branch",
        "merged": "close the issue and clean up the worktree as needed",
        "blocked": "resolve the blockage; do not record a blockage as complete",
        "closed": "done",
    }.get(status, "check the manifest")


def status_card(manifest: dict[str, Any]) -> str:
    contract = manifest.get("contract", {})
    repo = manifest.get("repo", {})
    merge = manifest.get("merge", {})
    verdicts = manifest.get("verdicts", [])
    last = verdicts[-1] if verdicts else None
    lines = [
        f"Run: {manifest.get('run_id', '?')}",
        f"Mode: {manifest.get('mode', '?')}",
        f"State: {manifest.get('status', '?')}",
        f"Contract: v{contract.get('version', 1)} {contract.get('sha256') or 'unconfirmed'}",
        f"Repository: {repo.get('path', '?')} ({repo.get('base', '?')})",
        f"Issue: {issue_line(manifest.get('issue'))}",
        f"Worktree: {repo.get('worktree') or 'not created'}",
        f"Branch: {repo.get('branch') or 'not created'}",
        f"Acceptance: {last.get('verdict') + ' ' + (last.get('revision') or '') if last else 'not accepted'}",
        f"Merge: {merge.get('status', 'pending')} {merge.get('sha') or ''}".strip(),
        f"Next step: {next_step(manifest.get('status', ''))}",
    ]
    if manifest.get("parent_run"):
        lines.insert(1, f"Parent run: {manifest['parent_run']}")
    return "\n".join(lines)


def cmd_plan(args: argparse.Namespace) -> int:
    requirement = args.requirement.strip()
    if not requirement:
        raise FactoryError("requirement must not be empty")
    home = home_path(args.home)
    repo = git_toplevel(Path(args.repo).expanduser())
    base = args.base or git_default_base(repo)
    git_verify_revision(repo, base)
    run_id = args.run_id or new_run_id()
    run_dir = run_dir_for(home, run_id)
    if run_dir.exists():
        if not args.force:
            raise FactoryError(f"run already exists: {run_dir} (use a different --run-id)")
        if any(run_dir.iterdir()):
            raise FactoryError(f"run directory is not empty; refusing to overwrite: {run_dir} (use a different --run-id)")
    run_dir.mkdir(parents=True, exist_ok=True)

    title = extract_title(requirement, requirement)
    contract = f"""# {title}

## Goal
{requirement}

## Scope
- Repository: {repo.name}
- Baseline: {base}
- Affected modules: TBD

## Non-goals
- TBD

## Acceptance checklist
- [ ] A1 TBD: observable completion condition
- [ ] A2 TBD: build or regression condition

## Build and verification
- Build: `TBD`
- Verification: `TBD`

## Dependencies
- None

## Merge strategy
- Merge automatically after PASS + build/CI passing
- Merge method: squash
- Close condition: all acceptance checklist items pass + merge readback succeeds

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
    print("next: complete the contract and have the user confirm it, then run:")
    print(f"  python3 scripts/factory.py confirm --run {run_id}")
    log_event(args, run_id, f"plan repo={repo} base={base}")
    return 0


def cmd_confirm(args: argparse.Namespace) -> int:
    home = home_path(args.home)
    run_dir = resolve_run_dir(home, args.run)
    manifest = load_manifest(run_dir)
    if manifest.get("issue"):
        raise FactoryError("issue already exists and the contract is frozen; create a new run to change the contract")
    status = manifest.get("status")
    version = int(manifest["contract"].get("version", 1))
    if status == "draft":
        pass
    elif status == "confirmed" and args.force:
        version += 1
    else:
        raise FactoryError(
            f"cannot confirm in state {status}; only draft or an unpublished confirmed (--force) can be confirmed"
        )
    contract_path = contract_path_for(run_dir, manifest)
    text = read_contract(run_dir, manifest)
    errors, items = validate_contract(text)
    if errors:
        raise FactoryError("contract is incomplete:\n- " + "\n- ".join(errors))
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
    if "merge automatically" not in section_body(text, "Merge strategy").lower():
        print("warning: the merge strategy does not say to merge automatically; subsequent work should stop at merge_ready")
    print("confirmed: no further acceptance confirmation is needed after the user confirms")
    print("next: publish the issue")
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
        raise FactoryError("cannot infer the repository from origin; use --repo-slug owner/repo")
    if provider == "github" and slug.count("/") != 1:
        raise FactoryError(f"GitHub repository must be in owner/repo form: {slug}")
    return slug


def cmd_publish(args: argparse.Namespace) -> int:
    home = home_path(args.home)
    run_dir = resolve_run_dir(home, args.run)
    manifest = load_manifest(run_dir)
    if manifest.get("issue"):
        raise FactoryError(f"issue already exists: {issue_line(manifest['issue'])}")
    if manifest.get("status") != "confirmed":
        raise FactoryError(f"cannot publish in state {manifest.get('status')}; run confirm first")
    text = read_contract(run_dir, manifest)
    digest = contract_file_digest(contract_path_for(run_dir, manifest))
    if digest != manifest["contract"].get("sha256"):
        raise FactoryError("contract has changed; run confirm again before publishing")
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
            raise FactoryError(f"glab output is not JSON: {output[:300]}") from exc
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
    print("next: create an isolated worktree")
    print(f"  python3 scripts/factory.py start --run {manifest['run_id']}")
    log_event(args, manifest["run_id"], f"publish provider={issue['provider']} id={issue['id']}")
    return 0


def issue_number(value: str) -> str:
    match = re.search(r"/issues/(\d+)", value)
    if match:
        return match.group(1)
    if value.isdigit():
        return value
    raise FactoryError(f"cannot parse an issue number from the argument: {value}")


def cmd_claim(args: argparse.Namespace) -> int:
    home = home_path(args.home)
    repo = git_toplevel(Path(args.repo).expanduser())
    base = args.base or git_default_base(repo)
    git_verify_revision(repo, base)
    run_id = args.run_id or new_run_id()
    run_dir = run_dir_for(home, run_id)
    if run_dir.exists():
        raise FactoryError(f"run already exists: {run_dir}")

    created = now()
    issue: dict[str, Any]
    text: str
    title: str

    if args.issue_file:
        path = Path(args.issue_file).expanduser()
        if not path.is_file():
            raise FactoryError(f"issue file does not exist: {path}")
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
            raise FactoryError("--issue or --issue-file is required")
        provider = detect_provider(git_remote(repo), args.provider)
        if provider == "local":
            raise FactoryError("claim requires github/gitlab or --issue-file")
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
                raise FactoryError(f"gh output is not JSON: {output[:300]}") from exc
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
                raise FactoryError(f"glab output is not JSON: {output[:300]}") from exc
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
        raise FactoryError("issue is not a valid contract:\n- " + "\n- ".join(errors))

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
    print("next: create an isolated worktree")
    print(f"  python3 scripts/factory.py start --run {run_id}")
    log_event(args, run_id, f"claim provider={issue['provider']} id={issue['id']}")
    return 0


def cmd_start(args: argparse.Namespace) -> int:
    home = home_path(args.home)
    run_dir = resolve_run_dir(home, args.run)
    manifest = load_manifest(run_dir)
    if manifest.get("status") != "published":
        raise FactoryError(f"cannot start in state {manifest.get('status')}; run publish/claim first")
    repo_meta = manifest["repo"]
    if repo_meta.get("worktree"):
        raise FactoryError(f"worktree already exists: {repo_meta['worktree']}")
    repo = Path(repo_meta["path"])
    base = args.base or repo_meta["base"]
    git_verify_revision(repo, base)
    if git_is_dirty(repo) and not args.allow_dirty:
        raise FactoryError("repository has uncommitted changes; commit, stash, or use --allow-dirty")
    title = extract_title(
        read_contract(run_dir, manifest),
        manifest.get("requirement", repo.name),
    )
    branch = f"factory/{clean_slug(manifest['run_id'], 60)}/{clean_slug(title, 40)}"
    worktree = work_home(args) / manifest["run_id"] / repo.name
    if worktree.exists():
        raise FactoryError(f"worktree path already exists: {worktree}")
    try:
        run_git(["show-ref", "--verify", "--quiet", f"refs/heads/{branch}"], repo)
    except FactoryError:
        pass
    else:
        raise FactoryError(f"branch already exists: {branch}")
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
    print("next: invoke agent-team in the worktree; the Reviewer accepts only against the contract")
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
                raise FactoryError("PASS requires --revision")
            if not args.evidence:
                raise FactoryError("PASS requires at least one --evidence")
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
            raise FactoryError("state must be merge_ready before merging")
        last = manifest["verdicts"][-1] if manifest.get("verdicts") else None
        if not last or last.get("verdict") != "PASS":
            raise FactoryError("a PASS verdict is required before merging")
        if not args.readback:
            raise FactoryError("merging requires --readback to prove the readback")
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
            raise FactoryError(f"unknown state: {status}")
        if status == "merge_ready":
            last = manifest["verdicts"][-1] if manifest.get("verdicts") else None
            if not last or last.get("verdict") != "PASS":
                raise FactoryError("merge_ready requires a PASS verdict")
        if status == "merged" and not manifest.get("merge", {}).get("sha"):
            raise FactoryError("merged state requires --merge-sha and --readback")
        manifest["status"] = status
        changed = True
    if not changed:
        raise FactoryError("no changes to record")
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
        errors.append("contract hash does not match the manifest")
    if [item["id"] for item in items] != [
        item["id"] for item in manifest.get("acceptance", [])
    ]:
        errors.append("acceptance checklist does not match the manifest")
    if errors:
        for error in errors:
            print(f"error: {error}", file=sys.stderr)
        return 2
    print("ok")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manage agent-factory contracts, issues, worktrees, and state.",
        epilog=(
            "Examples:\n"
            "  factory.py plan --requirement 'Implement order export' --repo .\n"
            "  factory.py confirm --run factory-...\n"
            "  factory.py publish --run factory-... --provider local\n"
            "  factory.py start --run factory-...\n"
            "  factory.py mark --run factory-... --verdict PASS "
            "--revision HEAD --evidence 'pytest: 12 passed'\n"
            "  factory.py mark --run factory-... --status merge_ready\n"
            "  factory.py mark --run factory-... --merge-sha <sha> "
            "--readback 'git log origin/main contains <sha>'\n"
            "  factory.py status --run factory-...\n"
            "One run corresponds to one repository/issue; link multiple runs with --parent-run for multiple repositories."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--home",
        default=str(DEFAULT_HOME),
        help="run root directory; defaults to $FACTORY_HOME or $AGENT_DATA_HOME/state/agent-factory",
    )
    common.add_argument(
        "--work-home",
        help="worktree root directory; defaults to $AGENT_DATA_HOME/work/agent-factory/worktrees",
    )
    common.add_argument(
        "--log-home",
        help="run log directory; defaults to $AGENT_DATA_HOME/logs/agent-factory",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    plan = sub.add_parser("plan", parents=[common], help="Create the contract draft and manifest")
    plan.add_argument("--requirement", required=True, help="user requirement")
    plan.add_argument("--repo", required=True, help="git repository path")
    plan.add_argument("--base", help="baseline branch; defaults to origin/HEAD or the current branch")
    plan.add_argument("--run-id", help="run id; generated automatically by default")
    plan.add_argument("--parent-run", help="parent run linking multiple repositories")
    plan.add_argument("--force", action="store_true", help="overwrite an empty run directory with the same name")
    plan.set_defaults(func=cmd_plan)

    confirm = sub.add_parser("confirm", parents=[common], help="Validate and freeze the contract")
    confirm.add_argument("--run", required=True, help="run id or run directory")
    confirm.add_argument(
        "--force", action="store_true", help="re-confirm and bump the version before publication; refused after publication"
    )
    confirm.set_defaults(func=cmd_confirm)

    publish = sub.add_parser("publish", parents=[common], help="Create an issue or local ticket")
    publish.add_argument("--run", required=True, help="run id or run directory")
    publish.add_argument(
        "--provider",
        choices=("auto", "github", "gitlab", "local"),
        default="auto",
        help="issue provider; inferred from the remote and available CLIs by default",
    )
    publish.add_argument("--repo-slug", help="owner/repo; inferred from origin by default")
    publish.add_argument("--title", help="issue title; defaults to the contract title")
    publish.add_argument("--label", default="factory", help="issue label")
    publish.add_argument("--assignee", help="assignee, for example @me")
    publish.add_argument("--dry-run", action="store_true", help="print the command only")
    publish.set_defaults(func=cmd_publish)

    claim = sub.add_parser("claim", parents=[common], help="Import an existing issue as the contract")
    claim.add_argument("--repo", required=True, help="git repository path")
    claim.add_argument("--issue", help="issue URL or number")
    claim.add_argument("--issue-file", help="local issue/contract file for offline import")
    claim.add_argument(
        "--provider",
        choices=("auto", "github", "gitlab"),
        default="auto",
        help="issue provider",
    )
    claim.add_argument("--repo-slug", help="owner/repo; inferred from origin by default")
    claim.add_argument("--base", help="baseline branch; defaults to origin/HEAD or the current branch")
    claim.add_argument("--run-id", help="run id; generated automatically by default")
    claim.add_argument("--parent-run", help="parent run linking multiple repositories")
    claim.add_argument("--dry-run", action="store_true", help="print the command only")
    claim.set_defaults(func=cmd_claim)

    start = sub.add_parser("start", parents=[common], help="Create an isolated worktree and branch")
    start.add_argument("--run", required=True, help="run id or run directory")
    start.add_argument("--base", help="override the baseline branch")
    start.add_argument("--allow-dirty", action="store_true", help="allow uncommitted changes in the repository")
    start.add_argument("--dry-run", action="store_true", help="print the command only")
    start.set_defaults(func=cmd_start)

    status = sub.add_parser("status", parents=[common], help="Show the run status card")
    status.add_argument("--run", required=True, help="run id or run directory")
    status.add_argument("--json", action="store_true", help="output the full manifest")
    status.set_defaults(func=cmd_status)

    mark = sub.add_parser("mark", parents=[common], help="Record a verdict, merge, or state")
    mark.add_argument("--run", required=True, help="run id or run directory")
    mark.add_argument("--status", choices=sorted(STATUSES), help="set the state")
    mark.add_argument("--verdict", choices=sorted(VERDICTS), help="acceptance verdict")
    mark.add_argument("--revision", help="commit SHA or diff range that PASS corresponds to")
    mark.add_argument("--evidence", action="append", help="reviewable evidence; repeatable")
    mark.add_argument("--note", help="append a note")
    mark.add_argument("--merge-sha", help="merge commit SHA")
    mark.add_argument("--readback", help="merge readback evidence")
    mark.set_defaults(func=cmd_mark)

    check = sub.add_parser("check", parents=[common], help="Validate that the manifest and contract are consistent")
    check.add_argument("--run", required=True, help="run id or run directory")
    check.set_defaults(func=cmd_check)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except FactoryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())