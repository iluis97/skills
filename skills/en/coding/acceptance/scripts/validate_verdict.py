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
        return ["verdict must be a JSON object"]
    errors: list[str] = []

    verdict = text_field(data, "verdict")
    if verdict not in VERDICTS:
        errors.append(f"verdict must be one of {'/'.join(VERDICTS)}")
    obj = text_field(data, "object")
    if obj not in OBJECTS:
        errors.append(f"object must be one of {'/'.join(OBJECTS)}")
    if not text_field(data, "scope"):
        errors.append("scope must not be empty")

    revision = text_field(data, "revision")
    if obj == "code" and not revision:
        errors.append("code verdict requires a revision (SHA or uncommitted diff range)")

    evidence = data.get("evidence", [])
    if not isinstance(evidence, list):
        errors.append("evidence must be an array")
        evidence = []
    if verdict in ("PASS", "ISSUES") and not evidence:
        errors.append(f"{verdict} requires at least one evidence item")
    for index, item in enumerate(evidence, start=1):
        if not isinstance(item, dict):
            errors.append(f"evidence[{index}] must be an object")
            continue
        kind = text_field(item, "kind")
        ref = text_field(item, "ref")
        if kind not in EVIDENCE_KINDS:
            errors.append(
                f"evidence[{index}].kind must be one of {'/'.join(EVIDENCE_KINDS)}"
            )
        if not ref:
            errors.append(f"evidence[{index}].ref must not be empty")

    issues = string_list(data, "issues")
    if issues is None:
        errors.append("issues must be an array of non-empty strings")
        issues = []
    if verdict == "ISSUES" and not issues:
        errors.append("ISSUES requires at least one issue")

    gaps = string_list(data, "gaps")
    if gaps is None:
        errors.append("gaps must be an array of non-empty strings")
        gaps = []
    if verdict == "BLOCKED" and not gaps:
        errors.append("BLOCKED requires at least one gap")

    if verdict == "PASS" and issues:
        errors.append("PASS must not include issues")
    return errors


def load(path: str) -> object:
    if path == "-":
        return json.load(sys.stdin)
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate an acceptance verdict JSON.",
        epilog=(
            "Fields:\n"
            "  verdict: PASS | ISSUES | BLOCKED\n"
            "  object: goal | design | code\n"
            "  scope: scope of this check\n"
            "  revision: required for code; commit SHA or uncommitted diff range\n"
            "  evidence: [{kind: sha|file|command|artifact|url, ref: ...}]\n"
            "  issues: required for ISSUES; provable problems\n"
            "  gaps: required for BLOCKED; gaps or items that cannot be verified\n"
            "Examples:\n"
            "  validate_verdict.py check --file verdict.json\n"
            "  cat verdict.json | validate_verdict.py check --file -"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="validate a file or stdin")
    check.add_argument("--file", required=True, help="JSON file path; - means stdin")
    args = parser.parse_args(argv)

    try:
        data = load(args.file)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"Error: cannot read verdict: {exc}", file=sys.stderr)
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