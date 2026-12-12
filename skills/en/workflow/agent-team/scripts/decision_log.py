#!/usr/bin/env python3
"""Append-only decision log for agent-team runs.

The log is a TSV file with the columns:
    ts  phase  decision  why  evidence  result

Use ``start`` once per run, ``append`` for decisions and checkpoints, and
``check`` before handing the trail to a reviewer. History is never edited:
correct a row by appending a superseding row.
"""

from __future__ import annotations

import argparse
import re
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path

COLUMNS = ("ts", "phase", "decision", "why", "evidence", "result")
HEADER = "\t".join(COLUMNS)
DEFAULT_PATH = Path(".audit/agent-team.tsv")
FORMULA_PREFIXES = ("=", "+", "-", "@")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )


def default_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"run-{stamp}-{secrets.token_hex(2)}"


def sanitize(value: str) -> str:
    """Keep one TSV cell on one line and neutralize spreadsheet formulas."""
    text = re.sub(r"[\t\r\n]+", " ", value).strip()
    if text.startswith(FORMULA_PREFIXES):
        text = "'" + text
    return text


def require_text(value: str, name: str) -> str:
    text = sanitize(value)
    if not text:
        raise ValueError(f"{name} must not be empty")
    return text


def ensure_header(path: Path) -> None:
    if path.exists() and path.stat().st_size:
        first = path.read_text(encoding="utf-8").splitlines()[0]
        if first != HEADER:
            raise ValueError(f"header mismatch: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HEADER + "\n", encoding="utf-8")


def append_row(path: Path, row: list[str]) -> None:
    ensure_header(path)
    if len(row) != len(COLUMNS):
        raise ValueError("row must contain 6 columns")
    line = "\t".join(require_text(cell, name) for cell, name in zip(row, COLUMNS))
    with path.open("a", encoding="utf-8", newline="") as handle:
        handle.write(line + "\n")


def read_rows(path: Path) -> list[list[str]]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines:
        return []
    if lines[0] != HEADER:
        raise ValueError(f"header mismatch: {path}")
    return [line.split("\t") for line in lines[1:] if line]


def check_rows(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        rows = read_rows(path)
    except ValueError as exc:
        return [str(exc)]
    for index, row in enumerate(rows, start=2):
        if len(row) != len(COLUMNS):
            errors.append(f"line {index}: expected 6 columns, got {len(row)}")
            continue
        try:
            datetime.fromisoformat(row[0].replace("Z", "+00:00"))
        except ValueError:
            errors.append(f"line {index}: ts is not ISO8601: {row[0]!r}")
        for name, cell in zip(COLUMNS, row):
            if not cell.strip():
                errors.append(f"line {index}: {name} is empty")
            if cell.startswith(FORMULA_PREFIXES):
                errors.append(f"line {index}: {name} has an unescaped formula prefix")
    return errors


def cmd_start(args: argparse.Namespace) -> int:
    path = Path(args.path)
    run_id = args.run_id or default_run_id()
    try:
        append_row(
            path,
            [now(), "run", "start", f"begin {run_id}", f"run:{run_id}", "started"],
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"run: {run_id}")
    print(f"log: {path}")
    rows = read_rows(path)
    if rows:
        print("recent:")
        for row in rows[-5:]:
            print("\t".join(row))
    return 0


def cmd_append(args: argparse.Namespace) -> int:
    path = Path(args.path)
    try:
        append_row(
            path,
            [
                now(),
                args.phase,
                args.decision,
                args.why,
                args.evidence,
                args.result,
            ],
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    path = Path(args.path)
    try:
        rows = read_rows(path)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.limit is not None:
        rows = rows[-args.limit :]
    for row in rows:
        print("\t".join(row))
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    errors = check_rows(Path(args.path))
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 2
    print("ok")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Maintain the append-only decision log for agent-team.",
        epilog=(
            "Format: ts\\tphase\\tdecision\\twhy\\tevidence\\tresult\n"
            "Examples:\n"
            "  decision_log.py start --path .audit/login-fix.tsv\n"
            "  decision_log.py append --path .audit/login-fix.tsv \\\n"
            '    --phase design --decision "choose incremental migration" --why "preserve rollback" \\\n'
            '    --evidence "design.md:42" --result chosen\n'
            "  decision_log.py check --path .audit/login-fix.tsv"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--path", default=str(DEFAULT_PATH), help="log path")
    sub = parser.add_subparsers(dest="command", required=True)

    start = sub.add_parser(
        "start", parents=[common], help="start a run and write the start row"
    )
    start.add_argument("--run-id", help="run identifier; generated automatically by default")
    start.set_defaults(func=cmd_start)

    append = sub.add_parser(
        "append", parents=[common], help="append a decision or checkpoint"
    )
    append.add_argument("--phase", required=True, help="work phase")
    append.add_argument("--decision", required=True, help="what was done")
    append.add_argument("--why", required=True, help="why")
    append.add_argument("--evidence", required=True, help="evidence pointer")
    append.add_argument("--result", default="ok", help="result; defaults to ok")
    append.set_defaults(func=cmd_append)

    list_cmd = sub.add_parser("list", parents=[common], help="list log rows")
    list_cmd.add_argument("--limit", type=int, help="show only the last N rows")
    list_cmd.set_defaults(func=cmd_list)

    check = sub.add_parser("check", parents=[common], help="validate header, column count, and fields")
    check.set_defaults(func=cmd_check)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())