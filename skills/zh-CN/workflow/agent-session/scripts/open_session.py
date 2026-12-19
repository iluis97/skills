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
    EXIT_OK: "会话已创建；任务已送达或送达未确认",
    EXIT_USAGE: "参数或选项错误",
    EXIT_LAUNCH: "启动失败；没有创建会话",
    EXIT_UNDELIVERED: "会话已创建，但任务明确未送达",
}
EPILOG = "\n".join(
    [
        "示例:",
        '  open_session.py --agent my-agent --task "检查这个仓库"',
        '  open_session.py --agent my-agent --argv my-agent --argv run --task "检查失败用例"',
        '  open_session.py --agent my-agent --task "整理接口文档" --dry-run --json',
        "",
        "退出码: "
        + "；".join(f"{code} {text}" for code, text in EXIT_MEANINGS.items()),
        "运行 --list-backends 查看后端、能力、私有选项和复用目标。",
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
        raise ValueError("代理名不能为空")
    if resume:
        if resume_argv:
            return list(resume_argv)
        commands = AGENT_COMMANDS.get(agent)
        if commands:
            return list(commands["resume"])
        raise ValueError(
            f"未知代理 {agent!r} 没有内置恢复命令；请用 --resume-argv 指定完整 argv"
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
            raise ValueError(f"无效的 --option：{pair!r}，格式为 key=value")
        options[key.strip().lower()] = value.strip()
    return options


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="为外部 CLI 代理打开可见或可进入的会话并下发任务（内置 pi/codex/claude 预设）。",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--agent",
        help="目标代理命令名；pi/codex/claude 有内置预设，其他名称按同名可执行文件启动",
    )
    parser.add_argument("--task", help="首条任务消息；省略时只打开会话")
    parser.add_argument("--cwd", help="工作目录；默认当前目录")
    parser.add_argument("--name", help="会话名；默认 <agent>-<MMDD-HHMMSS>-<4位随机后缀>")
    parser.add_argument("--resume", action="store_true", help="继续该代理最近的会话")
    parser.add_argument(
        "--argv",
        action="append",
        default=[],
        metavar="TOKEN",
        help="覆盖新会话 argv，可重复；以 -- 开头的 token 写成 --argv=TOKEN",
    )
    parser.add_argument(
        "--resume-argv",
        action="append",
        default=[],
        metavar="TOKEN",
        help="覆盖恢复会话 argv，可重复；需要配合 --resume",
    )
    parser.add_argument(
        "--backend",
        default="auto",
        metavar="NAME",
        help="auto 按当前环境选择；也可显式指定实现层注册的后端名称",
    )
    parser.add_argument(
        "--option",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="实现层私有选项，可重复；具体 key 用 --list-backends 查看",
    )
    parser.add_argument("--focus", action="store_true", help="创建后切换焦点；默认保持当前焦点")
    parser.add_argument("--dry-run", action="store_true", help="只生成计划，不执行")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument(
        "--log",
        action="store_true",
        help="把本次启动写入 $AGENT_DATA_HOME/logs/agent-session/YYYY-MM-DD.jsonl",
    )
    parser.add_argument(
        "--log-file",
        help="指定 JSONL 日志路径；默认使用 logs/agent-session/ 下的日期文件",
    )
    parser.add_argument("--list-backends", action="store_true", help="列出实现层已注册的后端")
    args = parser.parse_args(argv)
    if not args.list_backends and not args.agent:
        parser.error("--agent 是必填项")
    return args


def format_result(result) -> str:
    parts = [f"后端：{result.provider}"]
    if result.session:
        parts.append(f"会话：{result.session}")
    if result.enter:
        parts.append(f"进入：{result.enter}")
    if result.placement:
        placement = "新建" if result.placement == "new" else "复用现有"
        parts.append(f"隔离：{placement}")
    if result.state:
        parts.append(f"状态：{result.state}")
    elif result.status:
        parts.append(f"状态：{result.status}")
    if result.wait:
        parts.append(f"等待：{result.wait}")
    if result.poll:
        parts.append(f"轮询：{result.poll}")
    if result.command and (
        result.details.get("dry_run") or result.details.get("command_only")
    ):
        command = result.command
        if isinstance(command, list):
            command = shlex.join(command)
        parts.append(f"命令：{command}")
    if result.delivery == "delivered":
        parts.append("任务：已送达")
    elif result.delivery == "failed":
        parts.append("任务：未送达")
    elif result.delivery == "unconfirmed":
        parts.append("任务：未确认")
    line = "；".join(parts)
    if result.screen_tail:
        line += f"\n屏幕尾部：\n{result.screen_tail.rstrip()}"
    return line


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.list_backends:
        providers = list_providers()
        if args.json:
            print(json.dumps(providers, ensure_ascii=False, indent=2))
        else:
            for provider in providers:
                options = "；".join(
                    f"{key}（{help_text}）" if help_text else key
                    for key, help_text in provider["options"].items()
                )
                print(
                    f"{provider['name']}：{', '.join(provider['capabilities'])}"
                    f"；复用目标：{provider['reuse_option'] or '无'}"
                    f"；选项：{options or '无'}"
                )
        return EXIT_OK

    try:
        options = parse_options(args.option)
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return EXIT_USAGE
    if args.resume_argv and not args.resume:
        print("错误：--resume-argv 需要配合 --resume 使用", file=sys.stderr)
        return EXIT_USAGE
    if args.resume and args.argv and not args.resume_argv:
        print("错误：恢复会话请用 --resume-argv，不要用 --argv", file=sys.stderr)
        return EXIT_USAGE
    try:
        launch_argv = agent_argv(args.agent, args.resume, args.argv, args.resume_argv)
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return EXIT_USAGE

    env: Mapping[str, str] = os.environ
    try:
        provider = select_provider(args.backend, env, shutil.which)
    except LaunchError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return EXIT_LAUNCH
    unknown = sorted(set(options) - set(provider.options))
    if unknown:
        print(
            f"错误：后端 {provider.name} 不认识选项：{', '.join(unknown)}",
            file=sys.stderr,
        )
        return EXIT_USAGE

    cwd = os.path.abspath(args.cwd or os.getcwd())
    if not os.path.isdir(cwd):
        print(f"错误：工作目录不存在：{cwd}", file=sys.stderr)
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
        print(f"错误：{exc}", file=sys.stderr)
        return EXIT_LAUNCH

    write_log(args, result, cwd)

    if args.json:
        print(json.dumps(asdict(result), ensure_ascii=False, indent=2))
    else:
        print(format_result(result))
    return EXIT_UNDELIVERED if result.delivery == "failed" else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())