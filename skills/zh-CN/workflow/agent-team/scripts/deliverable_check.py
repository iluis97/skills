#!/usr/bin/env python3
"""Run deterministic delivery checks before a Builder reports completion.

Checks, in order, for every --files entry:
  1. the path exists and is a non-empty regular file;
  2. when --git is given, git must see the file as modified or untracked,
     which proves the change actually landed on disk;
  3. the content contains no unfinished placeholder markers
     (TODO, FIXME, XXX, 占位, 待补, 待完善, 未实现) unless a marker is
     whitelisted via --allow-marker.

Binary files (NUL byte in the first 8 KiB) skip the marker scan.

Exit codes: 0 pass, 2 check failures or bad input.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

DEFAULT_MARKERS = ("TODO", "FIXME", "XXX", "占位", "待补", "待完善", "未实现")
SCAN_LIMIT = 8192


def resolve(path: str, base: Path) -> Path:
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = base / candidate
    return candidate


def git_changed(repo: Path, file: Path) -> bool | None:
    """Return whether git sees the file as changed; None when git fails."""
    try:
        completed = subprocess.run(
            ["git", "-C", str(repo), "status", "--porcelain", "--", str(file)],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    return bool(completed.stdout.strip())


def scan_markers(file: Path, markers: tuple[str, ...]) -> tuple[list[str], bool]:
    """Return (failure lines, skipped)."""
    raw = file.read_bytes()
    if b"\x00" in raw[:SCAN_LIMIT]:
        return [], True
    hits: list[str] = []
    for number, line in enumerate(
        raw.decode("utf-8", errors="replace").splitlines(), start=1
    ):
        for marker in markers:
            if marker in line:
                hits.append(f"第 {number} 行含占位符标记 {marker}")
    return hits, False


def check(
    files: list[str],
    repo: Path | None,
    markers: tuple[str, ...],
    allow: set[str],
    allow_unchanged: bool,
) -> list[str]:
    failures: list[str] = []
    base = repo if repo is not None else Path.cwd()
    for entry in files:
        file = resolve(entry, base)
        label = str(file)
        if not file.exists():
            failures.append(f"{label}: 文件不存在")
            continue
        if not file.is_file():
            failures.append(f"{label}: 不是常规文件")
            continue
        if file.stat().st_size == 0:
            failures.append(f"{label}: 文件为空")
            continue
        if repo is not None and not allow_unchanged:
            changed = git_changed(repo, file)
            if changed is None:
                failures.append(f"{label}: 无法读取 git 状态")
            elif not changed:
                failures.append(f"{label}: git 中无变更（可能未落盘或被还原）")
        if not markers:
            continue
        hits, skipped = scan_markers(file, markers)
        if skipped:
            print(f"note {label}: 二进制文件，跳过占位符扫描")
            continue
        hits = [
            hit
            for hit in hits
            if not any(marker in hit for marker in allow)
        ]
        failures.extend(f"{label}: {hit}" for hit in hits)
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="交卷前的确定性机检：文件存在非空、git 变更落盘、无未完成占位符。",
        epilog=(
            "示例：\n"
            "  deliverable_check.py check --files src/config.py docs/api.md --git .\n"
            "  deliverable_check.py check --files report.md --allow-marker TODO\n"
            "退出码：0 通过，2 存在失败项。输出可直接附在回报中作为证据。"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    check_parser = sub.add_parser("check", help="检查交付文件")
    check_parser.add_argument(
        "--files", nargs="+", required=True, help="交付文件路径（相对 --git 目录或当前目录）"
    )
    check_parser.add_argument(
        "--git", help="git 仓库目录；给出时要求每个文件在 git 中有变更"
    )
    check_parser.add_argument(
        "--allow-marker",
        action="append",
        default=[],
        help="豁免的占位符标记，可重复（如文件本身合法包含 TODO）",
    )
    check_parser.add_argument(
        "--markers",
        help="逗号分隔的占位符标记，替换默认列表",
    )
    check_parser.add_argument(
        "--allow-unchanged",
        action="store_true",
        help="豁免 git 变更检查（如交付的是内容未变的通知文件）",
    )
    args = parser.parse_args(argv)

    markers = DEFAULT_MARKERS
    if args.markers:
        markers = tuple(m.strip() for m in args.markers.split(",") if m.strip())
    allow = set(args.allow_marker)

    repo = Path(args.git).resolve() if args.git else None
    failures = check(args.files, repo, markers, allow, args.allow_unchanged)
    if failures:
        for failure in failures:
            print(f"FAIL {failure}")
        print(f"deliverable_check: FAIL（{len(failures)} 项）")
        return 2
    print("deliverable_check: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
