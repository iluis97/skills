"""Provider that only returns a command for the user to run."""

from __future__ import annotations

import shlex
from typing import Mapping, Sequence

from .base import Provider, SessionRequest, SessionResult


class PlainProvider(Provider):
    name = "plain"
    capabilities = frozenset({"command"})
    options: Mapping[str, str] = {}
    reuse_option = None

    def detect(self, env: Mapping[str, str], which) -> int | None:
        return 0

    def open(self, request: SessionRequest, dry_run: bool) -> SessionResult:
        return SessionResult(
            provider=self.name,
            command=build_plain_command(request.agent_argv, request.task, request.cwd),
            details={"executed": False, "command_only": True},
        )


def build_plain_command(
    agent_args: Sequence[str],
    task: str | None,
    cwd: str,
) -> str:
    command = list(agent_args)
    if task:
        command.append(task)
    return f"cd {shlex.quote(cwd)} && {shlex.join(command)}"