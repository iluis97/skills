"""Provider contract for opening visible or attachable agent sessions."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Protocol, Sequence


class LaunchError(RuntimeError):
    """The provider could not create or verify a session."""


@dataclass(frozen=True)
class SessionRequest:
    agent: str
    agent_argv: tuple[str, ...]
    task: str | None
    cwd: str
    name: str
    resume: bool
    focus: bool
    options: Mapping[str, str]
    env: Mapping[str, str]


@dataclass
class SessionResult:
    provider: str
    session: str | None = None
    enter: str | None = None
    delivery: str | None = None
    status: str | None = None
    placement: str | None = None
    state: str | None = None
    wait: str | None = None
    poll: str | None = None
    screen_tail: str | None = None
    command: list[str] | str | None = None
    details: dict = field(default_factory=dict)


class Provider(Protocol):
    name: str
    capabilities: frozenset[str]
    options: Mapping[str, str]
    reuse_option: str | None

    def detect(self, env: Mapping[str, str], which) -> int | None:
        """Return a priority when this provider can be used here; None otherwise."""

    def open(self, request: SessionRequest, dry_run: bool) -> SessionResult:
        """Create the session (or only plan it when dry_run is true)."""


def delivery_from_sent(sent: bool | None) -> str | None:
    if sent is True:
        return "delivered"
    if sent is False:
        return "failed"
    return "unconfirmed"