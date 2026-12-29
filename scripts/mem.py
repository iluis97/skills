#!/usr/bin/env python3
"""Cross-harness memory store CLI.

Memory lives in plain Markdown under ``$AGENT_DATA_HOME/data/memory`` so any
coding harness that can run a shell command shares the same store:

    mem recall [--cwd PATH]          print the [mem-recall] index block
    mem read <slug> [--cwd PATH]     print one memory file
    mem save --scope ... --type ...  write a memory and update MEMORY.md
    mem rm <slug> [--cwd PATH]       delete a memory and its index pointer
    mem check [DIR] [--all]          lint files and index consistency

ERROR findings exit non-zero; WARN findings are report-only.
"""
from __future__ import annotations

import argparse
import os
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
CONTEXT_MARKER = "[mem-recall]"


def agent_data_home() -> Path:
    return Path(os.environ.get("AGENT_DATA_HOME") or "~/agent-data").expanduser()


def memory_root() -> Path:
    return agent_data_home() / "data" / "memory"


def encode_project(path: Path) -> str:
    absolute = str(path.expanduser().resolve())
    return absolute.replace("\\", "-").replace("/", "-").replace(":", "-")


def project_dir(cwd: Path) -> Path:
    return memory_root() / "projects" / encode_project(cwd)


def scope_dir(scope: str, cwd: Path) -> Path:
    return memory_root() / "shared" if scope == "shared" else project_dir(cwd)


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


def _index_line(title: str, name: str, description: str) -> str:
    return f"- [{title}]({name}.md) — {description}\n"


def _replace_index_line(memory_dir: Path, name: str, line: str | None) -> None:
    """Set or remove the pointer line for ``name`` in MEMORY.md."""
    index_path = memory_dir / "MEMORY.md"
    text = index_path.read_text(encoding="utf-8") if index_path.is_file() else ""
    target = f"{name}.md"
    lines = text.splitlines()
    replaced = False
    result: list[str] = []
    for existing in lines:
        match = INDEX_LINE_RE.match(existing)
        if match and match.group(1) == target:
            if line is not None and not replaced:
                result.append(line.rstrip("\n"))
                replaced = True
            continue
        result.append(existing)
    if line is not None and not replaced:
        result.append(line.rstrip("\n"))
    content = "\n".join(result)
    if content:
        content += "\n"
    index_path.write_text(content, encoding="utf-8")


def _restore(backups: dict[Path, bytes | None]) -> None:
    for path, data in backups.items():
        if data is None:
            if path.exists():
                path.unlink()
        else:
            path.write_bytes(data)


def save_memory(
    *,
    scope: str,
    mtype: str,
    name: str,
    description: str,
    body: str,
    cwd: Path,
    title: str | None = None,
) -> tuple[int, list[str], list[str]]:
    errors: list[str] = []
    if not NAME_RE.match(name):
        errors.append(f"name 不是 kebab-case: {name!r}")
    if not description.strip():
        errors.append("缺少 description")
    if mtype not in MEMORY_TYPES:
        errors.append(f"未知 type: {mtype!r}（允许 {'/'.join(sorted(MEMORY_TYPES))}）")
    if errors:
        return 1, errors, []

    memory_dir = scope_dir(scope, cwd)
    memory_dir.mkdir(parents=True, exist_ok=True)
    target = memory_dir / f"{name}.md"
    index_path = memory_dir / "MEMORY.md"
    backups = {
        target: target.read_bytes() if target.is_file() else None,
        index_path: index_path.read_bytes() if index_path.is_file() else None,
    }
    text = (
        "---\n"
        f"name: {name}\n"
        f"description: {description.strip()}\n"
        "metadata:\n"
        f"  type: {mtype}\n"
        "---\n\n"
        f"{body.strip()}\n"
    )
    target.write_text(text, encoding="utf-8")
    _replace_index_line(
        memory_dir,
        name,
        _index_line(title or name, name, description.strip()),
    )
    check_errors, warnings = check(memory_dir)
    if check_errors:
        _restore(backups)
        return 1, check_errors, warnings
    return 0, [], warnings


def cmd_recall(args: argparse.Namespace) -> int:
    sections: list[str] = []
    for label, directory in (
        ("shared", memory_root() / "shared"),
        ("project", project_dir(args.cwd)),
    ):
        index = directory / "MEMORY.md"
        if not index.is_file():
            continue
        content = index.read_text(encoding="utf-8").strip()
        if content:
            sections.append(f"## {label}\n{content}")
    if sections:
        print(CONTEXT_MARKER)
        print("\n\n".join(sections))
    return 0


def _locate(slug: str, scope: str | None, cwd: Path) -> tuple[str, Path] | None:
    scopes = [scope] if scope else ["project", "shared"]
    for item in scopes:
        path = scope_dir(item, cwd) / f"{slug}.md"
        if path.is_file():
            return item, path
    return None


def cmd_read(args: argparse.Namespace) -> int:
    if not NAME_RE.match(args.slug):
        print(f"非法记忆名: {args.slug!r}", file=sys.stderr)
        return 1
    located = _locate(args.slug, args.scope, args.cwd)
    if located is None:
        print(f"未找到记忆: {args.slug}", file=sys.stderr)
        return 1
    print(located[1].read_text(encoding="utf-8"), end="")
    return 0


def cmd_save(args: argparse.Namespace) -> int:
    body = args.body if args.body is not None else sys.stdin.read()
    if not body.strip():
        print("缺少记忆正文（--body 或 stdin）", file=sys.stderr)
        return 1
    code, errors, warnings = save_memory(
        scope=args.scope,
        mtype=args.type,
        name=args.name,
        description=args.desc,
        body=body,
        cwd=args.cwd,
        title=args.title,
    )
    for message in errors:
        print(f"ERROR {message}", file=sys.stderr)
    for message in warnings:
        print(f"WARN {message}", file=sys.stderr)
    if code == 0:
        directory = scope_dir(args.scope, args.cwd)
        print(f"已保存：{directory / (args.name + '.md')}")
    return code


def cmd_rm(args: argparse.Namespace) -> int:
    if not NAME_RE.match(args.slug):
        print(f"非法记忆名: {args.slug!r}", file=sys.stderr)
        return 1
    located = _locate(args.slug, args.scope, args.cwd)
    if located is None:
        print(f"未找到记忆: {args.slug}", file=sys.stderr)
        return 1
    _, path = located
    memory_dir = path.parent
    path.unlink()
    _replace_index_line(memory_dir, args.slug, None)
    errors, warnings = check(memory_dir)
    for message in errors:
        print(f"ERROR {message}", file=sys.stderr)
    for message in warnings:
        print(f"WARN {message}", file=sys.stderr)
    if errors:
        return 1
    print(f"已删除：{path}")
    return 0


def _check_target(directory: Path) -> tuple[int, list[str], list[str]]:
    errors, warnings = check(directory)
    for message in errors:
        print(f"ERROR {message}")
    for message in warnings:
        print(f"WARN {message}")
    print(f"{len(errors)} 个错误，{len(warnings)} 个提示")
    return (1 if errors else 0), errors, warnings


def cmd_check(args: argparse.Namespace) -> int:
    if args.all:
        directories = [memory_root() / "shared"]
        projects = memory_root() / "projects"
        if projects.is_dir():
            directories.extend(sorted(p for p in projects.iterdir() if p.is_dir()))
        existing = [d for d in directories if d.is_dir()]
        if not existing:
            print("0 个错误，0 个提示")
            return 0
        code = 0
        for directory in existing:
            print(f"==> {directory}")
            result, _, _ = _check_target(directory)
            code = code or result
        return code
    if args.dir:
        code, _, _ = _check_target(args.dir)
        return code
    directories = [d for d in (memory_root() / "shared", project_dir(args.cwd)) if d.is_dir()]
    if not directories:
        print("0 个错误，0 个提示")
        return 0
    code = 0
    for directory in directories:
        print(f"==> {directory}")
        result, _, _ = _check_target(directory)
        code = code or result
    return code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="跨宿主记忆库命令行")
    sub = parser.add_subparsers(dest="command", required=True)

    p_recall = sub.add_parser("recall", aliases=["context"], help="输出共享与当前项目记忆索引")
    p_recall.add_argument("--cwd", type=Path, default=Path.cwd())
    p_recall.set_defaults(func=cmd_recall)

    p_read = sub.add_parser("read", help="读取一条记忆正文")
    p_read.add_argument("slug")
    p_read.add_argument("--scope", choices=("shared", "project"), default=None)
    p_read.add_argument("--cwd", type=Path, default=Path.cwd())
    p_read.set_defaults(func=cmd_read)

    p_save = sub.add_parser("save", help="保存或更新一条记忆并同步索引")
    p_save.add_argument("--scope", choices=("shared", "project"), required=True)
    p_save.add_argument("--type", choices=sorted(MEMORY_TYPES), required=True)
    p_save.add_argument("--name", required=True)
    p_save.add_argument("--desc", required=True)
    p_save.add_argument("--title", default=None)
    p_save.add_argument("--body", default=None, help="记忆正文；省略时从 stdin 读取")
    p_save.add_argument("--cwd", type=Path, default=Path.cwd())
    p_save.set_defaults(func=cmd_save)

    p_rm = sub.add_parser("rm", help="删除一条记忆并清理索引")
    p_rm.add_argument("slug")
    p_rm.add_argument("--scope", choices=("shared", "project"), default=None)
    p_rm.add_argument("--cwd", type=Path, default=Path.cwd())
    p_rm.set_defaults(func=cmd_rm)

    p_check = sub.add_parser("check", help="校验记忆目录格式与索引一致性")
    p_check.add_argument("dir", nargs="?", type=Path, default=None)
    p_check.add_argument("--cwd", type=Path, default=Path.cwd())
    p_check.add_argument("--all", action="store_true", help="校验共享目录和全部项目目录")
    p_check.set_defaults(func=cmd_check)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
