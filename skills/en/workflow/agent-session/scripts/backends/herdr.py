"""Provider backed by a visible multi-pane terminal workspace."""

from __future__ import annotations

import json
import shutil
from typing import Mapping, Sequence

from .base import LaunchError, Provider, SessionRequest, SessionResult, delivery_from_sent
from .util import (
    confirm_hc_task,
    hc_poll_command,
    hc_wait_command,
    herdr_focus_command,
    option_value,
    parse_json_output,
    run_process,
)


class HerdrProvider(Provider):
    name = "herdr"
    capabilities = frozenset({"visible", "attachable"})
    options = {
        "space": "reuse an existing space; creates a new one when omitted",
        "bin": "path to the herdr-app executable",
        "hc_bin": "path to the hc executable, used for state confirmation",
    }
    reuse_option = "space"

    def detect(self, env: Mapping[str, str], which) -> int | None:
        return 30 if env.get("HC_TERMINAL_ID") else None

    def open(self, request: SessionRequest, dry_run: bool) -> SessionResult:
        herdr_app = option_value(request.options, "bin") or shutil.which("herdr-app")
        hc = option_value(request.options, "hc_bin") or shutil.which("hc")
        if not dry_run and not herdr_app:
            raise LaunchError("visible session component not found; run from the corresponding terminal or use another backend")
        if not dry_run and not hc:
            raise LaunchError("terminal state component not found; cannot confirm the session or task delivery")
        herdr_app = herdr_app or "herdr-app"
        hc = hc or "hc"
        space = option_value(request.options, "space")
        command = build_herdr_launch(
            herdr_app,
            request.agent_argv,
            request.task,
            request.cwd,
            request.name,
            space,
            request.focus,
        )
        result = SessionResult(
            provider=self.name,
            placement="existing" if space else "new",
            command=command if dry_run else None,
            details={
                "space": space,
                "tab": None,
                "terminal": None,
                "dry_run": dry_run,
            },
        )
        if dry_run:
            return result

        created = parse_json_output(run_process(command))
        terminal = _terminal_from_launch(created)
        if not terminal:
            raise LaunchError(
                f"session component did not return a terminal address: {json.dumps(created, ensure_ascii=False)}"
            )
        created_space = created.get("space", space)
        if space and created_space and created_space != space:
            raise LaunchError(
                f"session was created in an unexpected space: expected {space}, got {created_space}"
            )
        result.details["space"] = created_space
        tab = created.get("tab")
        result.details["tab"] = tab
        result.details["terminal"] = terminal
        result.enter = herdr_focus_command(herdr_app, terminal, tab)
        result.session = _session_label(
            created_space,
            created.get("tab"),
            terminal,
        )

        if request.task:
            sent, state, screen = confirm_hc_task(hc, terminal, request.task)
            result.delivery = delivery_from_sent(sent)
            if sent is not True:
                result.screen_tail = screen[-800:]
        else:
            try:
                state = parse_json_output(run_process([hc, "get", terminal]))
            except LaunchError as exc:
                raise LaunchError(
                    f"session created ({terminal}) but reading its state failed: {exc}"
                ) from exc
        result.status = _status(state)
        result.state = result.status
        result.wait = hc_wait_command(hc, terminal)
        result.poll = hc_poll_command(hc, terminal)
        return result


def build_herdr_launch(
    herdr_app: str,
    agent_args: Sequence[str],
    task: str | None,
    cwd: str,
    name: str,
    space: str | None,
    focus: bool,
) -> list[str]:
    """Build a new space by default; only an explicit space reuses one."""
    args = [herdr_app, "do", "tab.new" if space else "space.new"]
    args += ["--name", name, "--folder", cwd]
    if space:
        args += ["--space", space]
    args += ["--argv", json.dumps(list(agent_args), ensure_ascii=False)]
    if task:
        args += ["--task", task]
    args += ["--focus", "true" if focus else "false"]
    return args


def _terminal_from_launch(created: dict) -> str | None:
    terminal = created.get("terminal")
    if terminal:
        return terminal
    terminals = created.get("terminals")
    if isinstance(terminals, list) and terminals:
        first = terminals[0]
        if isinstance(first, dict):
            return first.get("terminal")
    return None


def _session_label(space: str | None, tab: str | None, terminal: str) -> str:
    parts: list[str] = []
    if space:
        parts.append(f"space {space}")
    if tab:
        parts.append(f"tab {tab}")
    parts.append(f"terminal {terminal}")
    return ", ".join(parts)


def _status(state: dict) -> str | None:
    status = state.get("status")
    if isinstance(status, dict):
        return status.get("state")
    return None