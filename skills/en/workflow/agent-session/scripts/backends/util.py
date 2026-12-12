"""Small shared helpers used by the concrete providers."""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import time
from typing import Mapping, Sequence

from .base import LaunchError

DELIVERY_TIMEOUT_SECONDS = 8
DELIVERY_POLL_SECONDS = 0.4


def run_process(args: Sequence[str]) -> str:
    try:
        completed = subprocess.run(
            list(args),
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise LaunchError(f"command not found: {args[0]}") from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()
        if detail:
            detail = detail[:800]
        raise LaunchError(f"command failed (exit code {completed.returncode}): {args[0]}\n{detail}")
    return completed.stdout


def parse_json_output(text: str) -> dict:
    """Read a JSON object from command output, allowing leading log lines."""
    text = text.strip()
    if not text:
        raise LaunchError("command output is empty; cannot read the result")
    try:
        value = json.loads(text)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            value, _ = decoder.raw_decode(text[match.start() :])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    raise LaunchError("cannot parse JSON from the command output")


def normalized(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def task_fragment(task: str, limit: int = 12) -> str:
    first_line = task.strip().splitlines()[0] if task.strip() else ""
    return normalized(first_line)[:limit]


def read_hc_screen(hc: str, terminal: str) -> str:
    try:
        return run_process([hc, "read", "--lines", "0", terminal])
    except LaunchError:
        return ""


def confirm_hc_task(
    hc: str,
    terminal: str,
    task: str,
    timeout: float = DELIVERY_TIMEOUT_SECONDS,
    poll: float = DELIVERY_POLL_SECONDS,
) -> tuple[bool | None, dict, str]:
    """Confirm an hc-backed task inside a bounded window.

    Returns (sent, last_state, last_screen). False means the provider reported
    that the task was not delivered; None means it could not be confirmed.
    """
    if not task:
        return None, {}, ""
    fragment = task_fragment(task)
    deadline = time.monotonic() + timeout
    state: dict = {}
    screen = ""
    while True:
        try:
            state = parse_json_output(run_process([hc, "get", terminal]))
        except LaunchError:
            state = {}
        first = state.get("first_message")
        if isinstance(first, dict) and first.get("sent") is False:
            return False, state, read_hc_screen(hc, terminal)
        screen = read_hc_screen(hc, terminal)
        if fragment and fragment in normalized(screen):
            return True, state, screen
        turn = state.get("turn")
        status = state.get("status")
        status_state = status.get("state") if isinstance(status, dict) else None
        if (isinstance(turn, int) and turn >= 1) or status_state in ("working", "done"):
            return True, state, screen
        if time.monotonic() >= deadline:
            return None, state, screen
        time.sleep(poll)


def option_bool(value: str | None) -> bool:
    return bool(value) and value.strip().lower() in {"1", "true", "yes", "on"}


def option_value(options: Mapping[str, str], key: str) -> str | None:
    value = options.get(key)
    return value if value else None


def hc_attach_command(hc: str, target: str) -> str:
    return shlex.join([hc, "attach", target])


def hc_wait_command(hc: str, target: str, timeout: int = 180) -> str:
    return shlex.join([hc, "wait", target, "--json", "--timeout", str(timeout)])


def hc_poll_command(hc: str, target: str) -> str:
    return shlex.join([hc, "get", target, "--json"])


def herdr_focus_command(herdr_app: str, terminal: str, tab: str | None = None) -> str:
    if tab:
        return shlex.join([herdr_app, "do", "tab.select", "--id", tab])
    return shlex.join([herdr_app, "do", "agent.focus", "--terminal", terminal])


def rex_focus_command(rex: str, session: str, block: str) -> str:
    return shlex.join([rex, "focus", "-s", session, block])


def rex_poll_command(rex: str, session: str, block: str) -> str:
    args = [
        rex,
        "api",
        "call",
        "-s",
        session,
        "com.superlogical.terminal.program_status",
        json.dumps({"block_id": block}, ensure_ascii=False),
    ]
    return shlex.join(args)
