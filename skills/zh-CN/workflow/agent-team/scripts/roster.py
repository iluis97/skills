#!/usr/bin/env python3
"""Task roster with per-row ownership, token authorization, and file locking.

members.tsv format (tab separated):
    name	role	task	state	note	token_hash
    # orch:<sha256-of-orchestrator-token>

Ownership:
  - init    (orchestrator token)  create the file or append a row; prints the
            row token once for the orchestrator to hand to that member;
  - set     (row token)           a member updates ONLY its own row, and only
            to working or waiting; waiting requires a note;
  - release (orchestrator token)  mark a row released with a handover note;
  - check   (anyone)              validate schema, enums, and uniqueness.

An exclusive OS file lock on <file>.lock serializes concurrent read-modify-write,
so members updating their own rows never corrupt each other's changes.

Exit codes: 0 success, 2 validation or authorization failure.
"""

from __future__ import annotations

import argparse
import hashlib
import secrets
import sys
from pathlib import Path

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

HEADER = ["name", "role", "task", "state", "note", "token_hash"]
MEMBER_STATES = ("working", "waiting")
ALL_STATES = MEMBER_STATES + ("released",)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def render(header: list[str], orch_hash: str, rows: list[list[str]]) -> str:
    lines = ["\t".join(header), f"# orch:{orch_hash}"]
    lines.extend("\t".join(row) for row in rows)
    return "\n".join(lines) + "\n"


def parse(path: Path) -> tuple[list[str], str, list[list[str]]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines:
        raise ValueError("名册为空")
    header = lines[0].split("\t")
    if header != HEADER:
        raise ValueError("名册表头不符")
    orch_hash = ""
    rows: list[list[str]] = []
    for line in lines[1:]:
        if line.startswith("# orch:"):
            orch_hash = line[len("# orch:") :]
            continue
        if not line.strip():
            continue
        fields = line.split("\t")
        if len(fields) != len(HEADER):
            raise ValueError(f"行字段数不符：{fields[0]}")
        rows.append(fields)
    if not orch_hash:
        raise ValueError("缺少 orch 令牌哈希行")
    return header, orch_hash, rows


def find_row(rows: list[list[str]], name: str) -> list[str]:
    for row in rows:
        if row[0] == name:
            return row
    raise ValueError(f"名册中不存在 {name}")


def require_note(state: str, note: str) -> None:
    if state in ("waiting", "released") and not note.strip():
        raise ValueError(f"{state} 必须写原因或移交去向")


def lock_exclusive(lock_file) -> None:
    if sys.platform == "win32":
        lock_file.seek(0)
        msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
    else:
        fcntl.flock(lock_file, fcntl.LOCK_EX)


def unlock(lock_file) -> None:
    if sys.platform == "win32":
        lock_file.seek(0)
        msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        fcntl.flock(lock_file, fcntl.LOCK_UN)


def mutate(path: Path, change):
    """Apply `change(header, orch_hash, rows) -> rows` under an exclusive lock."""
    lock = Path(str(path) + ".lock")
    with lock.open("a+") as lock_file:
        lock_exclusive(lock_file)
        try:
            header, orch_hash, rows = parse(path)
            new_rows = change(header, orch_hash, rows)
            path.write_text(render(header, orch_hash, new_rows), encoding="utf-8")
        finally:
            unlock(lock_file)


def cmd_init(args: argparse.Namespace) -> int:
    path = Path(args.file)
    orch_hash = sha256(args.orch_token)
    token = secrets.token_hex(8)

    def change(header: list[str], current: str, rows: list[list[str]]):
        if path.exists() and current != orch_hash:
            raise ValueError("orch 令牌不匹配")
        if any(row[0] == args.name for row in rows):
            raise ValueError(f"{args.name} 已在名册中")
        require_note("waiting", args.note) if args.state == "waiting" else None
        rows.append(
            [args.name, args.role, args.task, args.state, args.note or "-", sha256(token)]
        )
        return rows

    if args.bootstrap:
        if path.exists():
            raise ValueError("文件已存在，bootstrap 仅用于首次创建")
        lock = Path(str(path) + ".lock")
        with lock.open("a+") as lock_file:
            lock_exclusive(lock_file)
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(
                    render(HEADER, orch_hash, []), encoding="utf-8"
                )
            finally:
                unlock(lock_file)
    mutate(path, change)
    print(f"row-token: {token}")
    return 0


def cmd_set(args: argparse.Namespace) -> int:
    path = Path(args.file)
    if args.state not in MEMBER_STATES:
        raise ValueError(f"成员只能把状态改为 {'/'.join(MEMBER_STATES)}")

    def change(header: list[str], orch_hash: str, rows: list[list[str]]):
        row = find_row(rows, args.name)
        if row[5] != sha256(args.token):
            raise ValueError("行令牌不匹配，只能修改自己的行")
        require_note(args.state, args.note)
        row[3] = args.state
        if args.note:
            row[4] = args.note
        return rows

    mutate(path, change)
    print("ok")
    return 0


def cmd_release(args: argparse.Namespace) -> int:
    path = Path(args.file)

    def change(header: list[str], orch_hash: str, rows: list[list[str]]):
        if orch_hash != sha256(args.orch_token):
            raise ValueError("orch 令牌不匹配")
        row = find_row(rows, args.name)
        require_note("released", args.note)
        row[3] = "released"
        row[4] = args.note
        return rows

    mutate(path, change)
    print("ok")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    _, _, rows = parse(Path(args.file))
    errors: list[str] = []
    names = [row[0] for row in rows]
    if len(names) != len(set(names)):
        errors.append("存在重复的 name")
    for row in rows:
        if row[3] not in ALL_STATES:
            errors.append(f"{row[0]}: 非法状态 {row[3]}")
        if row[3] in ("waiting", "released") and row[4].strip() in ("", "-"):
            errors.append(f"{row[0]}: {row[3]} 必须写原因或移交去向")
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 2
    print("ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="成员名册：行级令牌鉴权 + 文件锁，成员只能改自己的行。",
        epilog=(
            "示例：\n"
            "  roster.py init --file m.tsv --bootstrap --orch-token S --name builder-b --role Builder --task t-101\n"
            "  roster.py set --file m.tsv --name builder-b --token ROW_TOK --state waiting --note 等设计确认\n"
            "  roster.py release --file m.tsv --name builder-b --orch-token S --note 移交builder-c\n"
            "  roster.py check --file m.tsv"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p, with_token: bool):
        p.add_argument("--file", required=True)
        if with_token == "orch":
            p.add_argument("--orch-token", required=True)
        else:
            p.add_argument("--token", required=True)
        p.add_argument("--name", required=True)
        p.add_argument("--note", default="")

    init = sub.add_parser("init", help="建文件或追加一行（Orchestrator）")
    add_common(init, "orch")
    init.add_argument("--bootstrap", action="store_true", help="首次创建名册文件")
    init.add_argument("--role", required=True)
    init.add_argument("--task", required=True)
    init.add_argument("--state", default="working", choices=ALL_STATES)
    init.set_defaults(func=cmd_init)

    set_cmd = sub.add_parser("set", help="成员更新自己一行（working/waiting）")
    add_common(set_cmd, "row")
    set_cmd.add_argument("--state", required=True, choices=ALL_STATES)
    set_cmd.set_defaults(func=cmd_set)

    release = sub.add_parser("release", help="释放或换人标记（Orchestrator）")
    add_common(release, "orch")
    release.set_defaults(func=cmd_release)

    check = sub.add_parser("check", help="校验名册")
    check.add_argument("--file", required=True)
    check.set_defaults(func=cmd_check)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, OSError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
