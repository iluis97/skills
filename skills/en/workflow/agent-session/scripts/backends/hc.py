"""Provider backed by hc persistent terminals."""

from __future__ import annotations

import shutil
from typing import Mapping, Sequence

from .base import LaunchError, SessionRequest, SessionResult, delivery_from_sent, Provider
from .util import (
    confirm_hc_task,
    hc_attach_command,
    hc_poll_command,
    hc_wait_command,
    parse_json_output,
    run_process,
)


class HcProvider(Provider):
    name = "hc"
    capabilities = frozenset({"attachable", "persistent"})
    options: Mapping[str, str] = {}
    reuse_option = None

    def detect(self, env: Mapping[str, str], which) -> int | None:
        return 10 if which("hc") else None

    def open(self, request: SessionRequest, dry_run: bool) -> SessionResult:
        hc = shutil.which("hc")
        if not hc and not dry_run:
            raise LaunchError(
                "hc not found; install the persistent terminal component, or use command-only mode"
            )
        hc = hc or "hc"
        command = build_hc_launch(request.agent_argv, request.task, request.cwd, request.name)
        result = SessionResult(
            provider=self.name,
            session=request.name,
            enter=hc_attach_command(hc, request.name),
            placement="new",
            command=command if dry_run else None,
            details={"dry_run": dry_run},
        )
        if dry_run:
            return result

        try:
            run_process(command)
        except LaunchError as exc:
            detail = str(exc)
            if "name_taken" in detail or "already named" in detail:
                raise LaunchError(
                    f"session name {request.name!r} is already in use; choose another name or explicitly end the old session.\n{detail}"
                ) from exc
            raise LaunchError(
                f"{detail}\nhint: start the persistent terminal service first, or use command-only mode."
            ) from exc
        if request.task:
            sent, state, screen = confirm_hc_task(hc, request.name, request.task)
            result.delivery = delivery_from_sent(sent)
            if sent is not True:
                result.screen_tail = screen[-800:]
        else:
            try:
                state = parse_json_output(run_process([hc, "get", request.name]))
            except LaunchError as exc:
                raise LaunchError(f"session started ({request.name}) but reading its state failed: {exc}") from exc
        result.status = _status(state)
        result.state = result.status
        result.wait = hc_wait_command(hc, request.name)
        result.poll = hc_poll_command(hc, request.name)
        result.details["terminal"] = state.get("address")
        return result


def build_hc_launch(
    agent_args: Sequence[str],
    task: str | None,
    cwd: str,
    name: str,
) -> list[str]:
    args = [
        "hc",
        "run",
        "--bg",
        "--outlive-parent",
        "--no-notify",
        "--name",
        name,
        "--cwd",
        cwd,
    ]
    args += list(agent_args)
    if task:
        args.append(task)
    return args


def _status(state: dict) -> str | None:
    status = state.get("status")
    if isinstance(status, dict):
        return status.get("state")
    return None