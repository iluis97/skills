"""Provider backed by a visible block workspace."""

from __future__ import annotations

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
        "session": "reuse an existing Rex session name or ID; creates a new one when omitted",
        "bin": "path to the rex executable",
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
                "visible session component not found; run from the corresponding terminal or use another backend"
            )
        rex_bin = rex_bin or "rex"
        session = option_value(request.options, "session")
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
                        f"{exc}\nhint: the --option session target is ambiguous or does not exist; use the full session ID."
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
                    "session created, but no terminal block was found; cannot confirm task delivery"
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
            f"{detail}\nhint: enable Remote Control in Rex Settings → General."
        )
    return exc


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
        raise LaunchError(f"session block ID not found: {text.strip()[:200]}")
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