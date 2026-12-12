#!/usr/bin/env python3
"""Compare git patch-ids to decide whether an acceptance verdict still fits.

A verdict is tied to a patch, not only to a branch name. After a rebase or a
retarget, compare the verified revision with the new head. Equal patch-ids mean
the patch is unchanged; they do not replace checks for a moved base or changed
configuration.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys


class GitError(RuntimeError):
    pass


def run_git(args: list[str], cwd: str, stdin: bytes | None = None) -> bytes:
    completed = subprocess.run(
        ["git", *args],
        cwd=cwd,
        input=stdin,
        capture_output=True,
    )
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).decode(
            "utf-8", errors="replace"
        )
        raise GitError(f"git {' '.join(args)} 失败：{detail.strip()[:500]}")
    return completed.stdout


def patch_id(revision: str, cwd: str = ".") -> str:
    if ".." in revision:
        diff = run_git(["diff", "--no-ext-diff", revision], cwd)
    else:
        diff = run_git(["show", "--format=", "--no-ext-diff", revision], cwd)
    if not diff.strip():
        raise GitError(f"{revision} 没有可比较的差异")
    output = run_git(["patch-id", "--stable"], cwd, stdin=diff)
    fields = output.decode("utf-8", errors="replace").split()
    if not fields:
        raise GitError(f"{revision} 无法计算 patch-id")
    return fields[0]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="比较已验收 revision 与当前 head 的 git patch-id。",
        epilog=(
            "示例：\n"
            "  patch_id.py compare --verified abc123 --head HEAD\n"
            "  patch_id.py compare --verified main..abc123 --head main..HEAD --json\n"
            "相同返回 0，不同返回 1，参数或 git 错误返回 2。"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    compare = sub.add_parser("compare", help="比较两个 revision 的 patch-id")
    compare.add_argument("--verified", required=True, help="已验收的 revision")
    compare.add_argument("--head", required=True, help="当前候选 revision")
    compare.add_argument("--repo", default=".", help="git 仓库路径")
    compare.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    try:
        verified_id = patch_id(args.verified, args.repo)
        head_id = patch_id(args.head, args.repo)
    except GitError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2

    same = verified_id == head_id
    if args.json:
        print(
            json.dumps(
                {
                    "same": same,
                    "verified": verified_id,
                    "head": head_id,
                },
                ensure_ascii=False,
            )
        )
    elif same:
        print(f"same {verified_id}")
    else:
        print(f"different {verified_id} {head_id}")
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())