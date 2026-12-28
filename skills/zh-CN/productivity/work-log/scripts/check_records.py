#!/usr/bin/env python3
"""Lint saved daily work-log Markdown files."""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

DATE_FILE_RE = re.compile(r"^([0-9]{4}-[0-9]{2}-[0-9]{2})\.md$")
DATE_TITLE_RE = re.compile(r"^# 工作总结 · ([0-9]{4}-[0-9]{2}-[0-9]{2})$")
ENTRY_RE = re.compile(r"^## ([0-9]{3,}) · (\S.*)$", re.MULTILINE)
H1_RE = re.compile(r"^#\s+", re.MULTILINE)
REQUIRED_FIELDS = ("项目", "状态", "开始时间", "结束时间", "预估工时")
REQUIRED_SECTIONS = ("工作内容", "完成结果")


def valid_date(value: str) -> bool:
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def check_file(path: Path) -> list[str]:
    errors: list[str] = []
    match = DATE_FILE_RE.fullmatch(path.name)
    if not match:
        return [f"{path}: 文件名必须为 yyyy-mm-dd.md"]
    file_date = match.group(1)
    if not valid_date(file_date):
        return [f"{path}: 文件名日期无效"]
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"{path}: 文件无法读取: {exc}"]
    except UnicodeDecodeError:
        return [f"{path}: 文件不是 UTF-8"]
    if not text.strip():
        return [f"{path}: 每日记录文件不能为空"]

    first_line = next((line for line in text.splitlines() if line.strip()), "")
    title_match = DATE_TITLE_RE.fullmatch(first_line)
    if not title_match:
        errors.append(f"{path}: 首个非空行必须为 '# 工作总结 · yyyy-mm-dd'")
    elif title_match.group(1) != file_date:
        errors.append(f"{path}: 标题日期与文件名日期不一致")
    if len(H1_RE.findall(text)) != 1:
        errors.append(f"{path}: 只能有一个一级日期标题")

    entries = list(ENTRY_RE.finditer(text))
    if not entries:
        errors.append(f"{path}: 缺少正式工作项（格式 ## NNN · 标题）")
        return errors

    previous_id = 0
    for index, entry in enumerate(entries):
        item_id = int(entry.group(1))
        line_number = text.count("\n", 0, entry.start()) + 1
        if item_id == 0 or item_id <= previous_id:
            errors.append(f"{path}:{line_number}: 编号须为正数且严格递增")
        previous_id = item_id
        end = entries[index + 1].start() if index + 1 < len(entries) else len(text)
        body = text[entry.end() : end]
        for field in REQUIRED_FIELDS:
            field_re = re.compile(rf"(?m)^- {re.escape(field)}：\s*\S.*$")
            if not field_re.search(body):
                errors.append(f"{path}:{line_number}: 工作项 {item_id:03d} 缺少非空字段“{field}”")
        for section in REQUIRED_SECTIONS:
            section_re = re.compile(
                rf"(?ms)^### {re.escape(section)}[ \t]*$\n(.*?)(?=^### |^## |\Z)"
            )
            section_match = section_re.search(body)
            if not section_match or not section_match.group(1).strip():
                errors.append(f"{path}:{line_number}: 工作项 {item_id:03d} 缺少非空章节“{section}”")

    return errors


def check(target: Path) -> list[str]:
    if target.is_file():
        return check_file(target)
    if not target.is_dir():
        return [f"记录路径不存在或不是目录: {target}"]
    errors: list[str] = []
    for path in sorted(target.glob("*.md")):
        errors.extend(check_file(path))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="每日记录 Markdown 文件或记录目录")
    args = parser.parse_args(argv)
    errors = check(args.path)
    for error in errors:
        print(f"ERROR {error}")
    if errors:
        print(f"{len(errors)} 个错误")
        return 1
    print("记录格式通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
