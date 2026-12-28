#!/usr/bin/env python3
"""Validate a versioned acceptance verdict and optional expected identifiers."""
from __future__ import annotations

import argparse
import baseline
import json
import re
import sys
from pathlib import Path

VERDICTS = ("PASS", "ISSUES", "BLOCKED")
OBJECTS = ("design", "code")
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


def validate(data: object, *, spec_version: str | None = None, revision: str | None = None) -> list[str]:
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

    version = text_field(data, "spec_version")
    if not re.fullmatch(r"V[1-9][0-9]*", version or ""):
        errors.append("spec_version 必须为 V1 起的版本号")
    elif spec_version is not None and version != spec_version:
        errors.append("spec_version 与当前基线不符")
    for name, pattern in (("design_version", r"D[1-9][0-9]*"),
                          ("spec_sha256", r"[a-f0-9]{64}"),
                          ("design_sha256", r"[a-f0-9]{64}")):
        if not re.fullmatch(pattern, text_field(data, name) or ""):
            errors.append(f"{name} 缺失或格式错误")
    snapshot = text_field(data, "revision")
    if not snapshot or (revision is not None and snapshot != revision):
        errors.append("revision 缺失或与指定快照不符")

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

    issues = data.get("issues", [])
    if not isinstance(issues, list):
        errors.append("issues 必须是对象数组")
        issues = []
    seen = set()
    for index, issue in enumerate(issues, start=1):
        if not isinstance(issue, dict):
            errors.append(f"issues[{index}] 必须是对象")
            continue
        for key in ("id", "anchor", "actual", "expected", "evidence"):
            if not text_field(issue, key):
                errors.append(f"issues[{index}].{key} 必须是非空字符串")
        issue_id = text_field(issue, "id")
        if issue_id in seen:
            errors.append(f"issues[{index}].id 重复")
        seen.add(issue_id)
    if verdict == "ISSUES" and not issues:
        errors.append("ISSUES 至少需要一条 issues")
    if string_list(data, "suggestions") is None:
        errors.append("suggestions 必须是非空字符串数组")

    gaps = string_list(data, "gaps")
    if gaps is None:
        errors.append("gaps 必须是非空字符串数组")
        gaps = []
    if verdict == "BLOCKED" and not gaps:
        errors.append("BLOCKED 至少需要一条 gaps")

    if gaps and verdict != "BLOCKED":
        errors.append("关键 gaps 必须使用 BLOCKED")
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
        epilog="必填版本 spec_version、revision。ISSUES 每项含 id、anchor、actual、expected、evidence。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="校验文件或 stdin")
    check.add_argument("--file", required=True, help="JSON 文件路径；- 表示 stdin")
    check.add_argument("--spec-version", help="预期需求版本，如 V1")
    check.add_argument("--task", required=True, type=Path, help="已冻结的共享任务目录")
    check.add_argument("--revision", required=True, help="预期快照标识")
    check.add_argument("--object", required=True, choices=OBJECTS)
    check.add_argument("--merge", action="store_true", help="只接受代码 PASS")
    args = parser.parse_args(argv)

    try:
        data = load(args.file)
        expected = baseline.check(args.task)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"错误：无法读取 verdict 或基线：{exc}", file=sys.stderr)
        return 2
    errors = validate(data, spec_version=args.spec_version, revision=args.revision)
    if isinstance(data, dict):
        for name in ("spec_version", "design_version", "spec_sha256", "design_sha256"):
            if data.get(name) != expected[name]:
                errors.append(f"{name} 与冻结记录不符")
        if data.get("object") != args.object:
            errors.append("被审对象类型不符")
        if args.object == "design" and args.revision != expected["design_sha256"]:
            errors.append("设计 revision 必须为冻结设计摘要")
        if args.merge and (args.object != "code" or data.get("verdict") != "PASS"):
            errors.append("合并要求 code PASS")
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        return 2
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())