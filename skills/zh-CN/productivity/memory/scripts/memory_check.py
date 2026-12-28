#!/usr/bin/env python3
"""Lint a memory directory for file contract and index consistency.

Usage:
    python3 scripts/memory_check.py <memory_dir>

ERROR findings exit non-zero and must be fixed before delivery; WARN
findings are report-only (pending-write [[links]], long descriptions).
The session-loaded MEMORY.md index must stay within 200 lines and 25 KiB.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

MEMORY_TYPES = {"user", "feedback", "project", "reference"}
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
INDEX_LINE_RE = re.compile(r"^\s*[-*]\s+\[[^\]]+\]\(([^()\s]+\.md)\)")
WIKILINK_RE = re.compile(r"\[\[([^\[\]]+)\]\]")
MAX_DESCRIPTION_CHARS = 200
MAX_INDEX_LINES = 200
MAX_INDEX_BYTES = 25 * 1024


def parse_frontmatter(text: str) -> tuple[dict[str, str], str | None]:
    """Parse the YAML subset used by memory files into a flat dict."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, "缺少 frontmatter（文件须以 --- 开头）"
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, "frontmatter 未闭合"
    fields: dict[str, str] = {}
    section = ""
    for line in lines[1:end]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = re.match(r"^([A-Za-z][\w-]*):\s*(.*)$", stripped)
        if not match:
            return fields, f"frontmatter 行无法解析: {stripped!r}"
        key, value = match.group(1), match.group(2).strip().strip("\"'")
        indent = line[: len(line) - len(line.lstrip())]
        if indent:
            if section and key == "type":
                fields[f"{section}.{key}"] = value
            else:
                return fields, f"frontmatter 缩进行缺少上级键或不受支持: {stripped!r}"
        elif value:
            fields[key] = value
            section = ""
        else:
            section = key
    return fields, None


def check(memory_dir: Path) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for one memory directory."""
    if not memory_dir.is_dir():
        return [f"记忆目录不存在: {memory_dir}"], []

    errors: list[str] = []
    warnings: list[str] = []
    if not (memory_dir / "MEMORY.md").is_file():
        errors.append("缺少 MEMORY.md 索引")

    memory_files = sorted(p for p in memory_dir.glob("*.md") if p.name != "MEMORY.md")
    seen_names: dict[str, str] = {}
    linked: dict[str, int] = {}

    for path in memory_files:
        label = path.name
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"{label}: 不是 UTF-8 文本")
            continue
        fields, reason = parse_frontmatter(text)
        if reason:
            errors.append(f"{label}: {reason}")
        name = fields.get("name", "")
        if not name:
            errors.append(f"{label}: 缺少 name")
        elif not NAME_RE.match(name):
            errors.append(f"{label}: name 不是 kebab-case: {name!r}")
        elif name != path.stem:
            errors.append(f"{label}: name={name!r} 与文件名不一致")
        if name in seen_names:
            errors.append(f"{label}: name 与 {seen_names[name]} 重复")
        else:
            seen_names[name] = label
        description = fields.get("description", "")
        if not description:
            errors.append(f"{label}: 缺少 description")
        elif len(description) > MAX_DESCRIPTION_CHARS:
            warnings.append(
                f"{label}: description 超过 {MAX_DESCRIPTION_CHARS} 字符，影响召回相关性判断"
            )
        mtype = fields.get("metadata.type", "")
        if not mtype:
            errors.append(f"{label}: 缺少 metadata.type")
        elif mtype not in MEMORY_TYPES:
            allowed = "/".join(sorted(MEMORY_TYPES))
            errors.append(f"{label}: metadata.type 越界: {mtype!r}（允许 {allowed}）")
        elif mtype in {"feedback", "project"}:
            why = re.search(r"(?m)^\*\*Why:\*\*\s*(\S.*)$", text)
            how = re.search(r"(?m)^\*\*How to apply:\*\*\s*(\S.*)$", text)
            if not why:
                errors.append(f"{label}: {mtype} 记忆缺少非空 **Why:** 行")
            if not how:
                errors.append(f"{label}: {mtype} 记忆缺少非空 **How to apply:** 行")
            if why and how and why.start() >= how.start():
                errors.append(f"{label}: **Why:** 必须位于 **How to apply:** 之前")
        for target in WIKILINK_RE.findall(text):
            target = target.strip()
            if not (memory_dir / f"{target}.md").is_file():
                warnings.append(f"{label}: [[{target}]] 暂无对应文件（待写标记）")

    index_path = memory_dir / "MEMORY.md"
    if index_path.is_file():
        index_bytes = index_path.read_bytes()
        index_text = index_bytes.decode("utf-8")
        index_lines = index_text.splitlines()
        if len(index_lines) > MAX_INDEX_LINES:
            errors.append(
                f"MEMORY.md: {len(index_lines)} 行，超过 {MAX_INDEX_LINES} 行加载上限"
            )
        if len(index_bytes) > MAX_INDEX_BYTES:
            errors.append(
                f"MEMORY.md: {len(index_bytes)} 字节，超过 {MAX_INDEX_BYTES} 字节加载上限"
            )
        for number, line in enumerate(index_lines, 1):
            if not line.strip():
                continue
            match = INDEX_LINE_RE.match(line)
            if not match:
                errors.append(f"MEMORY.md:{number}: 不是指针行（格式 - [标题](name.md) — 钩子）")
                continue
            target = match.group(1)
            if "/" in target or "\\" in target:
                errors.append(f"MEMORY.md:{number}: 指针指向目录外文件: {target}")
                continue
            linked[target] = linked.get(target, 0) + 1
            if linked[target] > 1:
                errors.append(f"MEMORY.md:{number}: 重复指针: {target}")
            if not (memory_dir / target).is_file():
                errors.append(f"MEMORY.md:{number}: 指向不存在的文件: {target}")

    for path in memory_files:
        if linked.get(path.name, 0) == 0:
            errors.append(f"{path.name}: MEMORY.md 缺少对应指针行")

    return errors, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验记忆目录的文件契约与索引一致性")
    parser.add_argument(
        "memory_dir",
        type=Path,
        help="记忆目录（$AGENT_DATA_HOME/data/memory/shared 或 projects/<项目路径编码>）",
    )
    args = parser.parse_args(argv)
    errors, warnings = check(args.memory_dir)
    for message in errors:
        print(f"ERROR {message}")
    for message in warnings:
        print(f"WARN {message}")
    print(f"{len(errors)} 个错误，{len(warnings)} 个提示")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
