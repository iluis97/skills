"""Provider backed by a visible block workspace."""

from __future__ import annotations

import json
import os
import re
import shutil
import time
from pathlib import Path
from typing import Mapping, Sequence

from .base import LaunchError, Provider, SessionRequest, SessionResult, delivery_from_sent
from .util import (
    DELIVERY_POLL_SECONDS,
    DELIVERY_TIMEOUT_SECONDS,
    normalized,
    option_value,
    parse_json_output,
    rex_focus_command,
    rex_poll_command,
    run_process,
    task_fragment,
)

DEFAULT_REX_PATHS = (
    str(
        Path.home()
        / "Library"
        / "Application Support"
        / "com.superlogical.rex"
        / "RexServer"
        / "Versions"
        / "Current"
        / "Rex Server.app"
        / "Contents"
        / "MacOS"
        / "rex"
    ),
)


class RexProvider(Provider):
    name = "rex"
    capabilities = frozenset({"visible", "attachable"})
    options = {
        "session": "复用现有 Rex 会话名或 ID；省略时新建",
        "host_session": "true 时把新终端放进宿主所在 Rex 会话（新建窗口）；需显式传入",
        "bin": "rex 可执行文件路径",
    }
    reuse_option = "session"

    def detect(self, env: Mapping[str, str], which) -> int | None:
        return 20 if env.get("REX_BLOCK") else None

    def open(self, request: SessionRequest, dry_run: bool) -> SessionResult:
        rex_bin = resolve_rex_bin(
            option_value(request.options, "bin"),
            request.env,
            shutil.which,
        )
        if not rex_bin and not dry_run:
            raise LaunchError(
                "找不到可见会话组件；请从对应终端内运行或改用其他后端"
            )
        rex_bin = rex_bin or "rex"
        session = option_value(request.options, "session")
        host_session = host_session_requested(request.options)
        if session and host_session:
            raise LaunchError("--option session 与 --option host_session=true 不能同时指定")
        if host_session:
            session = resolve_host_session(rex_bin, request.env)
        label = f"{request.agent} · {request.name}"
        if session:
            command = build_rex_launch(
                rex_bin,
                request.agent_argv,
                request.task,
                request.cwd,
                label,
                request.focus,
                session,
            )
        else:
            command = build_rex_new(
                rex_bin,
                request.agent_argv,
                request.task,
                request.cwd,
                label,
            )
        result = SessionResult(
            provider=self.name,
            placement="existing" if session else "new",
            command=command if dry_run else None,
            details={"session": session, "block": None, "dry_run": dry_run},
        )
        if dry_run:
            return result

        if session:
            try:
                block = parse_rex_block(run_process(command))
            except LaunchError as exc:
                if "ambiguous" in str(exc):
                    raise LaunchError(
                        f"{exc}\n提示：--option session 的目标不唯一或不存在；请用完整 session ID。"
                    ) from exc
                raise rex_error_hint(exc) from exc
            result.session = block
            result.details["block"] = block
            result.state = "unknown"
            result.enter = rex_focus_command(rex_bin, session, block)
            result.poll = rex_poll_command(rex_bin, session, block)
        else:
            try:
                created = parse_json_output(run_process(command))
            except LaunchError as exc:
                raise rex_error_hint(exc) from exc
            session_id = created.get("session_id")
            block = block_from_created(created)
            if not block:
                block = find_block_for_session(rex_bin, session_id)
            result.session = _new_session_label(session_id, block)
            result.details["session"] = session_id
            result.details["block"] = block
            result.state = "unknown"
            if session_id and block:
                result.enter = rex_focus_command(rex_bin, session_id, block)
                result.poll = rex_poll_command(rex_bin, session_id, block)
            if not block:
                result.delivery = "unconfirmed"
                result.details["note"] = (
                    "会话已创建，但未找到终端 block；无法确认任务送达"
                )
                return result

        if request.task:
            sent, screen = confirm_rex_task(rex_bin, block, request.task)
            result.delivery = delivery_from_sent(sent)
            if sent is not True:
                result.screen_tail = screen[-800:]
        return result


def rex_error_hint(exc: LaunchError) -> LaunchError:
    detail = str(exc)
    if "not accepting actions" in detail.lower():
        return LaunchError(
            f"{detail}\n提示：在 Rex 设置 → General 打开 Remote Control。"
        )
    return exc


def host_session_requested(options: Mapping[str, str]) -> bool:
    raw = options.get("host_session")
    if raw is None or not raw.strip():
        return False
    value = raw.strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise LaunchError(
        f"无效的 host_session 值：{raw!r}；用 true 表示与宿主同会话，false 表示新建"
    )


def resolve_host_session(rex_bin: str, env: Mapping[str, str]) -> str:
    block = (env.get("REX_BLOCK") or "").strip()
    if not block:
        raise LaunchError(
            "无法确定宿主会话：当前环境缺少 REX_BLOCK；"
            "请显式传 --option session=<会话名或 ID>"
        )
    payload = json.dumps({"kinds": ["session"], "queries": [block]}, ensure_ascii=False)
    try:
        output = run_process([rex_bin, "api", "call", "target.resolve", payload])
    except LaunchError as exc:
        raise rex_error_hint(exc) from exc
    data = parse_json_output(output)
    results = data.get("results")
    result = results[0] if isinstance(results, list) and results else {}
    target = result.get("target") if isinstance(result, dict) else None
    session_id = target.get("session_id") if isinstance(target, dict) else None
    if (
        result.get("status") == "resolved"
        and isinstance(target, dict)
        and target.get("kind") == "session"
        and isinstance(session_id, str)
        and session_id
    ):
        return session_id
    status = result.get("status") if isinstance(result, dict) else None
    reason = result.get("reason") if isinstance(result, dict) else None
    detail = status or "无结果"
    if reason:
        detail = f"{detail}：{reason}"
    raise LaunchError(
        f"无法把宿主 block {block} 解析到宿主会话（{detail}）；"
        "请显式传 --option session=<会话名或 ID>"
    )


def build_rex_new(
    rex_bin: str,
    agent_args: Sequence[str],
    task: str | None,
    cwd: str,
    label: str,
) -> list[str]:
    """Create a dedicated session instead of adding a block to an existing one."""
    args = [
        rex_bin,
        "new",
        label,
        "--cwd",
        cwd,
        "--interactive",
        "--keep-open",
        "--json",
        "--",
    ]
    args += list(agent_args)
    if task:
        args.append(task)
    return args


def build_rex_launch(
    rex_bin: str,
    agent_args: Sequence[str],
    task: str | None,
    cwd: str,
    label: str,
    focus: bool,
    rex_session: str | None = None,
) -> list[str]:
    """Add a block to an existing session; only used with an explicit target."""
    args = [
        rex_bin,
        "run",
        "--keep-open",
        "--interactive",
        "--focus=true" if focus else "--focus=false",
    ]
    if rex_session:
        args += ["-s", rex_session]
    args += ["-c", cwd, "--label", label, "--"]
    args += list(agent_args)
    if task:
        args.append(task)
    return args


def resolve_rex_bin(
    explicit: str | None,
    env: Mapping[str, str],
    which,
) -> str | None:
    candidates: list[str] = []
    if explicit:
        candidates.append(explicit)
    if env.get("REX_BIN"):
        candidates.append(env["REX_BIN"])
    found = which("rex")
    if found:
        candidates.append(found)
    candidates.extend(DEFAULT_REX_PATHS)
    for candidate in candidates:
        path = Path(candidate).expanduser()
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
    return None


def block_from_created(created: dict) -> str | None:
    windows = created.get("initial_windows")
    if isinstance(windows, list):
        for window in windows:
            if not isinstance(window, dict):
                continue
            ids = window.get("block_ids")
            if isinstance(ids, list) and ids:
                first = ids[0]
                if isinstance(first, str) and first:
                    return first
    for key in ("block", "block_id"):
        value = created.get(key)
        if isinstance(value, str) and value:
            return value
    return None


def find_block_for_session(rex_bin: str, session_id: str | None) -> str | None:
    """Fallback lookup when session creation does not return its blocks."""
    if not session_id:
        return None
    try:
        output = run_process(
            [rex_bin, "api", "call", "-s", session_id, "session.list_blocks"]
        )
        data = parse_json_output(output)
    except LaunchError:
        return None
    blocks = data.get("blocks")
    if not isinstance(blocks, list):
        return None
    for block in blocks:
        if not isinstance(block, dict):
            continue
        block_id = block.get("block_id")
        if isinstance(block_id, str) and block_id:
            return block_id
    return None


def _new_session_label(session_id: str | None, block: str | None) -> str | None:
    parts = [part for part in (session_id, block) if part]
    return ", ".join(parts) or None


def parse_rex_block(text: str) -> str:
    match = re.search(r"block:[0-9a-fA-F-]+", text)
    if not match:
        raise LaunchError(f"未找到会话 block ID：{text.strip()[:200]}")
    return match.group(0)


def confirm_rex_task(
    rex_bin: str,
    block: str,
    task: str,
    timeout: float = DELIVERY_TIMEOUT_SECONDS,
    poll: float = DELIVERY_POLL_SECONDS,
) -> tuple[bool | None, str]:
    """This provider has no first-message flag; confirm from the visible screen."""
    if not task:
        return None, ""
    fragment = task_fragment(task)
    deadline = time.monotonic() + timeout
    screen = ""
    while True:
        try:
            screen = run_process([rex_bin, "capture", "-b", block, "--trim"])
        except LaunchError:
            screen = ""
        if fragment and fragment in normalized(screen):
            return True, screen
        if time.monotonic() >= deadline:
            return None, screen
        time.sleep(poll)