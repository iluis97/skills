#!/usr/bin/env python3
"""Open a visible or attachable session for an external coding agent.

The core is provider-agnostic: concrete backends live in ``backends/`` and are
selected by the registry. The skill definition must not depend on any provider.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import shlex
import shutil
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Mapping, Sequence

from backends import LaunchError, list_providers, select_provider
from backends.base import SessionRequest

AGENT_COMMANDS = {
    "pi": {"new": ["pi"], "resume": ["pi", "--continue"]},
    "codex": {"new": ["codex"], "resume": ["codex", "resume", "--last"]},
    "claude": {"new": ["claude"], "resume": ["claude", "--continue"]},
}

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_LAUNCH = 3
EXIT_UNDELIVERED = 4
EXIT_MEANINGS = {
    EXIT_OK: "session created; task delivered or delivery unconfirmed",
    EXIT_USAGE: "parameter or option error",
    EXIT_LAUNCH: "launch failed; no session created",
    EXIT_UNDELIVERED: "session created, but the task was explicitly not delivered",
}
EPILOG = "\n".join(
    [
        "Examples:",
        '  open_session.py --agent my-agent --task "Inspect this repository"',
        '  open_session.py --agent my-agent --argv my-agent --argv run --task "Investigate failing test cases"',
        '  open_session.py --agent my-agent --task "Organize the API documentation" --dry-run --json',
        "",
        "Exit codes: "
        + "; ".join(f"{code} {text}" for code, text in EXIT_MEANINGS.items()),
        "Run --list-backends to see backends, capabilities, private options, and reuse targets.",
    ]
)


def agent_data_root() -> Path:
    return Path(os.environ.get("AGENT_DATA_HOME", "~/agent-data")).expanduser()


def session_log_path(args: argparse.Namespace) -> Path:
    if args.log_file:
        return Path(args.log_file).expanduser()
    return agent_data_root() / "logs" / "agent-session" / f"{datetime.now():%Y-%m-%d}.jsonl"


def write_log(args: argparse.Namespace, result, cwd: str) -> None:
    if not (args.log or args.log_file):
        return
    target = session_log_path(args)
    target.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
        "skill": "agent-session",
        "backend": result.provider,
        "session": result.session,
        "placement": result.placement,
        "state": result.state or result.status,
        "delivery": result.delivery,
        "cwd": cwd,
        "dry_run": bool(result.details.get("dry_run")),
    }
    with target.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(entry, ensure_ascii=False) + "\n")
    try:
        os.chmod(target, 0o600)
    except OSError:
        pass


def sanitize_name(value: str) -> str:
    """Constrain a name to the implementation's accepted character set."""
    name = value.strip().lower()
    name = re.sub(r"[^a-z0-9-]+", "-", name)
    name = re.sub(r"-+", "-", name).strip("-")
    return name[:32] or "agent-session"


def default_name(
    agent: str,
    now: datetime | None = None,
    suffix: str | None = None,
) -> str:
    stamp = (now or datetime.now()).strftime("%m%d-%H%M%S")
    suffix = suffix or secrets.token_hex(2)
    agent = sanitize_name(agent)[: 32 - len(stamp) - len(suffix) - 2]
    return sanitize_name(f"{agent}-{stamp}-{suffix}")


def agent_argv(
    agent: str,
    resume: bool = False,
    new_argv: Sequence[str] | None = None,
    resume_argv: Sequence[str] | None = None,
) -> list[str]:
    agent = agent.strip()
    if not agent:
        raise ValueError("agent name must not be empty")
    if resume:
        if resume_argv:
            return list(resume_argv)
        commands = AGENT_COMMANDS.get(agent)
        if commands:
            return list(commands["resume"])
        raise ValueError(
            f"unknown agent {agent!r} has no built-in resume command; specify the full argv with --resume-argv"
        )
    if new_argv:
        return list(new_argv)
    commands = AGENT_COMMANDS.get(agent)
    if commands:
        return list(commands["new"])
    return [agent]


def parse_options(pairs: Sequence[str]) -> dict[str, str]:
    options: dict[str, str] = {}
    for pair in pairs:
        key, separator, value = pair.partition("=")
        if not separator or not key.strip():
            raise ValueError(f"invalid --option: {pair!r}; the format is key=value")
        options[key.strip().lower()] = value.strip()
    return options


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Open a visible or attachable session for pi/codex/claude and deliver a task.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--agent",
        help="target agent command name; pi/codex/claude have built-in presets, other names launch as an executable of that name",
    )
    parser.add_argument("--task", help="first task message; when omitted, only open the session")
    parser.add_argument("--cwd", help="working directory; defaults to the current directory")
    parser.add_argument("--name", help="session name; defaults to <agent>-<MMDD-HHMMSS>")
    parser.add_argument("--resume", action="store_true", help="continue the agent's most recent session")
    parser.add_argument(
        "--argv",
        action="append",
        default=[],
        metavar="TOKEN",
        help="override the new-session argv; repeatable; write tokens starting with -- as --argv=TOKEN",
    )
    parser.add_argument(
        "--resume-argv",
        action="append",
        default=[],
        metavar="TOKEN",
        help="override the resume-session argv; repeatable; requires --resume",
    )
    parser.add_argument(
        "--backend",
        default="auto",
        metavar="NAME",
        help="auto selects for the current environment; alternatively specify a backend name registered by the implementation layer",
    )
    parser.add_argument(
        "--option",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="implementation-layer private option; repeatable; see --list-backends for concrete keys",
    )
    parser.add_argument("--focus", action="store_true", help="switch focus after creation; keeps the current focus by default")
    parser.add_argument("--dry-run", action="store_true", help="generate the plan only; do not execute")
    parser.add_argument("--json", action="store_true", help="output JSON")
    parser.add_argument(
        "--log",
        action="store_true",
        help="write this launch to $AGENT_DATA_HOME/logs/agent-session/YYYY-MM-DD.jsonl",
    )
    parser.add_argument(
        "--log-file",
        help="specify the JSONL log path; defaults to the date file under logs/agent-session/",
    )
    parser.add_argument("--list-backends", action="store_true", help="list backends registered by the implementation layer")
    args = parser.parse_args(argv)
    if not args.list_backends and not args.agent:
        parser.error("--agent is required")
    return args


def format_result(result) -> str:
    parts = [f"Backend: {result.provider}"]
    if result.session:
        parts.append(f"Session: {result.session}")
    if result.enter:
        parts.append(f"Enter: {result.enter}")
    if result.placement:
        placement = "new" if result.placement == "new" else "reuse existing"
        parts.append(f"Isolation: {placement}")
    if result.state:
        parts.append(f"State: {result.state}")
    elif result.status:
        parts.append(f"State: {result.status}")
    if result.wait:
        parts.append(f"Wait: {result.wait}")
    if result.poll:
        parts.append(f"Poll: {result.poll}")
    if result.command and (
        result.details.get("dry_run") or result.details.get("command_only")
    ):
        command = result.command
        if isinstance(command, list):
            command = shlex.join(command)
        parts.append(f"Command: {command}")
    if result.delivery == "delivered":
        parts.append("Task: delivered")
    elif result.delivery == "failed":
        parts.append("Task: not delivered")
    elif result.delivery == "unconfirmed":
        parts.append("Task: unconfirmed")
    line = "; ".join(parts)
    if result.screen_tail:
        line += f"\nScreen tail:\n{result.screen_tail.rstrip()}"
    return line


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.list_backends:
        providers = list_providers()
        if args.json:
            print(json.dumps(providers, ensure_ascii=False, indent=2))
        else:
            for provider in providers:
                options = "; ".join(
                    f"{key} ({help_text})" if help_text else key
                    for key, help_text in provider["options"].items()
                )
                print(
                    f"{provider['name']}: {', '.join(provider['capabilities'])}"
                    f"; reuse target: {provider['reuse_option'] or 'none'}"
                    f"; options: {options or 'none'}"
                )
        return EXIT_OK

    try:
        options = parse_options(args.option)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    if args.resume_argv and not args.resume:
        print("error: --resume-argv requires --resume", file=sys.stderr)
        return EXIT_USAGE
    if args.resume and args.argv and not args.resume_argv:
        print("error: use --resume-argv to resume a session, not --argv", file=sys.stderr)
        return EXIT_USAGE
    try:
        launch_argv = agent_argv(args.agent, args.resume, args.argv, args.resume_argv)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE

    env: Mapping[str, str] = os.environ
    try:
        provider = select_provider(args.backend, env, shutil.which)
    except LaunchError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_LAUNCH
    unknown = sorted(set(options) - set(provider.options))
    if unknown:
        print(
            f"error: backend {provider.name} does not recognize options: {', '.join(unknown)}",
            file=sys.stderr,
        )
        return EXIT_USAGE

    cwd = os.path.abspath(args.cwd or os.getcwd())
    if not os.path.isdir(cwd):
        print(f"error: working directory does not exist: {cwd}", file=sys.stderr)
        return EXIT_LAUNCH
    name = sanitize_name(args.name or default_name(args.agent))
    task = args.task.strip() if args.task and args.task.strip() else None
    request = SessionRequest(
        agent=args.agent,
        agent_argv=tuple(launch_argv),
        task=task,
        cwd=cwd,
        name=name,
        resume=args.resume,
        focus=args.focus,
        options=options,
        env=env,
    )

    try:
        result = provider.open(request, args.dry_run)
    except LaunchError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_LAUNCH

    write_log(args, result, cwd)

    if args.json:
        print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    else:
        print(format_result(result))
    return EXIT_UNDELIVERED if result.delivery == "failed" else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())