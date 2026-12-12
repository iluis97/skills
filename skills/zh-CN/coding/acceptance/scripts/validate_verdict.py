#!/usr/bin/env python3
"""Validate an acceptance verdict before it is used as a merge gate.

Verdict JSON:
    {
      "verdict": "PASS" | "ISSUES" | "BLOCKED",
      "object": "goal" | "design" | "code",
      "scope": "what was checked",
      "revision": "commit SHA or uncommitted range",
      "evidence": [{"kind": "sha|file|command|artifact|url", "ref": "..."}],
      "issues": ["provable defect"],
      "gaps": ["unchecked or unconfirmed item"]
    }

PASS and ISSUES need at least one evidence item. ISSUES also needs at least
one issue. code verdicts need a revision. BLOCKED needs at least one gap.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

VERDICTS = ("PASS", "ISSUES", "BLOCKED")
OBJECTS = ("goal", "design", "code")
EVIDENCE_KINDS = ("sha", "file", "command", "artifact", "url")


def text_field(data: dict, name: str) -> str | None:
    value = data.get(name)
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip()


def string_list(data: dict, name: str) -> list[str] | None:
    value = data.get(name, [])
    if not isinstance(value, list):
        return None
    result: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            return None
        result.append(item.strip())
    return result


def validate(data: object) -> list[str]:
    if not isinstance(data, dict):
        return ["verdict 必须是 JSON 对象"]
    errors: list[str] = []

    verdict = text_field(data, "verdict")
    if verdict not in VERDICTS:
        errors.append(f"verdict 必须是 {'/'.join(VERDICTS)}")
    obj = text_field(data, "object")
    if obj not in OBJECTS:
        errors.append(f"object 必须是 {'/'.join(OBJECTS)}")
    if not text_field(data, "scope"):
        errors.append("scope 不能为空")

    revision = text_field(data, "revision")
    if obj == "code" and not revision:
        errors.append("code verdict 必须给出 revision（SHA 或未提交差异范围）")

    evidence = data.get("evidence", [])
    if not isinstance(evidence, list):
        errors.append("evidence 必须是数组")
        evidence = []
    if verdict in ("PASS", "ISSUES") and not evidence:
        errors.append(f"{verdict} 至少需要一条 evidence")
    for index, item in enumerate(evidence, start=1):
        if not isinstance(item, dict):
            errors.append(f"evidence[{index}] 必须是对象")
            continue
        kind = text_field(item, "kind")
        ref = text_field(item, "ref")
        if kind not in EVIDENCE_KINDS:
            errors.append(
                f"evidence[{index}].kind 必须是 {'/'.join(EVIDENCE_KINDS)}"
            )
        if not ref:
            errors.append(f"evidence[{index}].ref 不能为空")

    issues = string_list(data, "issues")
    if issues is None:
        errors.append("issues 必须是非空字符串数组")
        issues = []
    if verdict == "ISSUES" and not issues:
        errors.append("ISSUES 至少需要一条 issues")

    gaps = string_list(data, "gaps")
    if gaps is None:
        errors.append("gaps 必须是非空字符串数组")
        gaps = []
    if verdict == "BLOCKED" and not gaps:
        errors.append("BLOCKED 至少需要一条 gaps")

    if verdict == "PASS" and issues:
        errors.append("PASS 不应包含 issues")
    return errors


def load(path: str) -> object:
    if path == "-":
        return json.load(sys.stdin)
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="校验 acceptance verdict JSON。",
        epilog=(
            "字段：\n"
            "  verdict: PASS | ISSUES | BLOCKED\n"
            "  object: goal | design | code\n"
            "  scope: 本次检查范围\n"
            "  revision: code 必填，commit SHA 或未提交差异范围\n"
            "  evidence: [{kind: sha|file|command|artifact|url, ref: ...}]\n"
            "  issues: ISSUES 必填，可证实问题\n"
            "  gaps: BLOCKED 必填，缺口或无法复核项\n"
            "示例：\n"
            "  validate_verdict.py check --file verdict.json\n"
            "  cat verdict.json | validate_verdict.py check --file -"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="校验文件或 stdin")
    check.add_argument("--file", required=True, help="JSON 文件路径；- 表示 stdin")
    args = parser.parse_args(argv)

    try:
        data = load(args.file)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"错误：无法读取 verdict：{exc}", file=sys.stderr)
        return 2
    errors = validate(data)
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 2
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())