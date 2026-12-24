#!/usr/bin/env python3
"""Validate the skill repository's structure, metadata, links, indexes, and contracts.

The rules encoded here used to live as prose in the repository's maintenance
docs.  Keeping them executable makes drift visible in CI instead of relying on
a reader to notice it.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import unquote

LANGUAGES = {"en", "zh-CN"}
CATEGORIES = {
    "coding",
    "workflow",
    "git",
    "operations",
    "productivity",
    "tools",
}
SUBDIRS = {"references", "agents", "scripts", "assets"}
NON_SKILL_DOCS = {"_archive", "audit", "notes"}
ALLOWED_FRONTMATTER_KEYS = {"name", "description", "disable-model-invocation"}
# Only the code-* skills may be invoked automatically from their description.
# Every other skill stays manual and requires an explicit user invocation or
# confirmation.
MANUAL_SKILLS = {
    "agent-factory",
    "agent-session",
    "agent-team",
    "artifact-publish",
    "axure-read",
    "code-mentor",
    "gets-me",
    "git-workflow",
    "handoff",
    "model-routing",
    "mqtt",
    "only-plan",
    "ops-diagnose",
    "ops-ssh",
    "pick-skill",
    "release-readiness",
    "work-log",
}
ROUTER_SKILL = "pick-skill"
ORCHESTRATOR_ENTRY = "agent-factory"
AUTO_TRIGGER_MARKERS = {
    "zh-CN": ("用于",),
    "en": ("Use ",),
}
DESCRIPTION_EXCLUSION_MARKERS = {
    "zh-CN": ("不用于", "不适用"),
    "en": ("not for", "Not for", "Do not use"),
}
PACKAGE_PATH_PREFIXES = ("scripts/", "references/", "assets/", "agents/")
SCRIPT_INVOCATION_RE = re.compile(
    r"(?<![\w./-])(?:python3?(?:\.\d+)?|python|node|bash|sh)\s+"
    r"((?:\./)?(?:scripts|references|assets)/[\w./-]+\.(?:py|sh|mjs|js))(?=$|[\s\"'`])"
)
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$", re.MULTILINE)
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE_RE = re.compile(r"(?ms)^[ \t]*(`{3,}|~{3,})[^\n]*\n.*?^[ \t]*\1[^\n]*(?:\n|$)")
INLINE_CODE_RE = re.compile(r"`([^`\n]*)`")
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
SECTION_NAMES = {
    "zh-CN": ("适用", "约束", "参考", "交付"),
    "en": ("Applicability", "Constraints", "References", "Delivery"),
}
APPLICABILITY_MARKERS = {
    "zh-CN": (r"适用[:：]", r"不适用[:：]"),
    "en": (r"Applies[:：]", r"Does not apply[:：]"),
}
GUIDE_HEADERS = {
    "zh-CN": {"分类", "技能", "适合的任务"},
    "en": {"Category", "Skill", "Best for"},
}
EXECUTION_HEADINGS = {
    heading for headings in SECTION_NAMES.values() for heading in headings
}
PROVIDER_NAMES = re.compile(r"\b(herdr|rex|hc|plain)\b", re.IGNORECASE)
GENERATED_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache"}
GENERATED_SUFFIXES = {".pyc", ".pyo"}
# Temporary relaxed limits; tighten after the skill split settles.
MAX_SKILL_LINES = 800
MAX_SKILL_BYTES = 20000
SKILL_WARN_BYTES = 15000
MAX_DESCRIPTION_CHARS = 1024
AGENT_NAMES = re.compile(r"\b(pi|codex|claude|opencode|gemini|aider)\b", re.IGNORECASE)
QUOTED_RE = re.compile(r"“[^”]*”|「[^」]*」|『[^』]*』|\"[^\"\n]*\"")
EMPHASIS_PATTERNS = (
    re.compile(r"\b(?:IMPORTANT|MUST|CRITICAL)\b"),
    re.compile(r"务必|极其重要"),
)
FORCED_REASONING_RE = re.compile(
    r"逐步推理|逐步思考|输出思考过程|展示推理过程|先思考再回答|必须先推理|必须委派|务必委派|强制委派"
)
IMPLEMENTATION_MARKERS = (
    "HC_TERMINAL_ID",
    "REX_BLOCK",
    "herdr-app",
    "rex run",
    "hc attach",
    "hc run",
)
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"(?i)\bpassword\s*[:=]\s*[\"'][^\"'\s${}<>]{6,}[\"']"),
)
LEGACY_PATH_PATTERNS = (
    re.compile(r"agent-data[/\\]skills(?:[/\\]|$)"),
    re.compile(r"(?:~[/\\])?\.factory(?:[/\\]|$)"),
)
HANDOFF_VERB_RE = re.compile(
    r"(?:使用|用|调用|交给|转入|进入|改用|选择|"
    r"use|invoke|call|hand off to|hand to|enter|choose)"
    r"\s*`([a-z0-9-]+)`",
    re.IGNORECASE,
)
# Lines that describe a boundary, a user-decided handoff, or a mode name are
# not automatic edges. Keep this list narrow and explicit.
HANDOFF_EXCLUDE_MARKERS = (
    "不适用",
    "Does not apply",
    "由请求方",
    "由执行方",
    "由用户",
    "提示用户",
    "本技能不",
    "does not",
    "not for",
    "模式",
    "mode",
    "the requester",
    "the user explicitly",
    "prompt the user",
)


@dataclass(frozen=True)
class Issue:
    level: str
    code: str
    path: str
    message: str

    def format(self) -> str:
        return f"{self.level.upper():7} {self.code:24} {self.path}: {self.message}"


@dataclass
class Skill:
    lang: str
    category: str
    name: str
    package: Path
    skill_md: Path
    text: str
    body: str
    frontmatter: dict[str, str]


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    try:
        end = lines.index("---", 1)
    except ValueError:
        return {}, text
    data: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        data[key.strip()] = value
    return data, "\n".join(lines[end + 1 :])


def parse_openai_yaml(text: str) -> dict[str, dict[str, str]]:
    data: dict[str, dict[str, str]] = {}
    section: str | None = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            key, sep, value = line.partition(":")
            if not sep:
                continue
            section = key.strip()
            data.setdefault(section, {})
            if value.strip():
                data[section][""] = value.strip()
            continue
        if section is None:
            continue
        key, sep, value = line.strip().partition(":")
        if sep:
            data[section][key.strip()] = value.strip().strip("'\"")
    return data


def iter_links(text: str) -> Iterable[str]:
    for match in LINK_RE.finditer(text):
        target = match.group(1).strip()
        if target.startswith("<") and target.endswith(">"):
            target = target[1:-1]
        yield target


def heading_slugs(text: str) -> set[str]:
    slugs: set[str] = set()
    occurrences: dict[str, int] = {}
    for _, title in HEADING_RE.findall(text):
        title = re.sub(r"`([^`]*)`", r"\1", title)
        title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title)
        title = re.sub(r"[*_~]", "", title).strip().lower()
        title = re.sub(r"[^\w\u4e00-\u9fff\s-]", "", title)
        slug = re.sub(r"\s+", "-", title).strip("-")
        if not slug:
            continue
        count = occurrences.get(slug, 0)
        occurrences[slug] = count + 1
        slugs.add(slug if count == 0 else f"{slug}-{count}")
    return slugs


def strip_fenced_code(text: str) -> str:
    return FENCE_RE.sub("", text)


def strip_markdown_code(text: str) -> str:
    return INLINE_CODE_RE.sub("", strip_fenced_code(text))


def section_body(body: str, title: str) -> str:
    pattern = re.compile(
        rf"^##\s+(?:\d+\.\s*)?{re.escape(title)}\s*$(.*?)(?=^##\s+|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(body)
    return match.group(1) if match else ""


def split_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if not stripped.startswith("|"):
        return []
    return [cell.strip() for cell in stripped.strip("|").split("|")]


def parse_table(text: str, required_headers: set[str]) -> list[list[str]] | None:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        header = split_table_row(line)
        if not required_headers.issubset(header):
            continue
        rows: list[list[str]] = []
        for row in lines[index + 1 :]:
            cells = split_table_row(row)
            if not cells:
                break
            if all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
                continue
            rows.append(cells)
        return rows
    return None


def iter_repo_files(root: Path, suffix: str) -> Iterable[Path]:
    for path in sorted(root.rglob(f"*{suffix}")):
        if ".git" in path.parts or not path.is_file():
            continue
        yield path


def is_within(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def discover_skills(root: Path, issues: list[Issue]) -> list[Skill]:
    skills_root = root / "skills"
    skills: list[Skill] = []
    if not skills_root.is_dir():
        issues.append(Issue("error", "missing-skills-dir", "skills", "skills/ 不存在"))
        return skills

    for skill_md in sorted(skills_root.glob("**/SKILL.md")):
        relative = skill_md.relative_to(skills_root)
        parts = relative.parts
        if "_archive" in parts:
            continue
        if len(parts) != 4:
            issues.append(
                Issue(
                    "error",
                    "skill-path",
                    str(skill_md),
                    "技能入口必须是 skills/<语言>/<分类>/<技能名>/SKILL.md",
                )
            )
            continue
        lang, category, name, _ = parts
        text = skill_md.read_text(encoding="utf-8")
        frontmatter, body = parse_frontmatter(text)
        skills.append(
            Skill(
                lang=lang,
                category=category,
                name=name,
                package=skill_md.parent,
                skill_md=skill_md,
                text=text,
                body=body,
                frontmatter=frontmatter,
            )
        )
    return skills


def check_skill_identity(skill: Skill, issues: list[Issue]) -> None:
    path = str(skill.skill_md)
    if skill.lang not in LANGUAGES:
        issues.append(Issue("error", "language", path, f"未知语言目录 {skill.lang!r}"))
    if skill.category not in CATEGORIES:
        issues.append(Issue("error", "category", path, f"未知分类 {skill.category!r}"))
    if not NAME_RE.match(skill.name):
        issues.append(Issue("error", "name-format", path, f"目录名 {skill.name!r} 不是 kebab-case"))
    declared = skill.frontmatter.get("name", "")
    if not declared:
        issues.append(Issue("error", "frontmatter-name", path, "缺少 frontmatter name"))
    elif declared != skill.name:
        issues.append(
            Issue("error", "name-mismatch", path, f"name={declared!r} 与目录名 {skill.name!r} 不一致")
        )
    description = skill.frontmatter.get("description", "")
    if not description:
        issues.append(Issue("error", "description", path, "缺少 frontmatter description"))
    elif len(description) > MAX_DESCRIPTION_CHARS:
        issues.append(
            Issue(
                "error",
                "description-length",
                path,
                f"description 超过 {MAX_DESCRIPTION_CHARS} 字符",
            )
        )
    elif description in skill.body:
        issues.append(Issue("error", "description-repeat", path, "正文重复了 frontmatter description"))
    exclusions = DESCRIPTION_EXCLUSION_MARKERS.get(skill.lang, DESCRIPTION_EXCLUSION_MARKERS["zh-CN"])
    if any(marker in description for marker in exclusions):
        issues.append(Issue("error", "description-exclusion", path, "description 应说明正向场景；操作边界写入约束"))
    for key in sorted(skill.frontmatter):
        if key not in ALLOWED_FRONTMATTER_KEYS:
            issues.append(Issue("error", "frontmatter-key", path, f"未知 frontmatter 字段 {key!r}"))


def check_package_layout(skill: Skill, issues: list[Issue]) -> None:
    path = str(skill.skill_md)
    for entry in sorted(skill.package.iterdir()):
        if entry.is_file() and entry.name != "SKILL.md":
            issues.append(Issue("error", "package-root", str(entry), "包根目录只能有 SKILL.md"))
        if entry.is_dir() and entry.name not in SUBDIRS:
            issues.append(Issue("error", "package-dir", str(entry), f"未允许的子目录 {entry.name!r}"))
    for directory in [skill.package, *skill.package.rglob("*")]:
        if directory.is_dir() and not any(directory.iterdir()):
            issues.append(Issue("error", "empty-dir", str(directory), "空目录"))
    for nested in skill.package.rglob("AGENTS.md"):
        issues.append(Issue("error", "nested-agents", str(nested), "技能包内不得放 AGENTS.md"))

    if re.search(r"^#\s+\S", skill.body, re.MULTILINE):
        issues.append(Issue("error", "h1-heading", path, "正文不得设置一级标题"))

    sections = SECTION_NAMES.get(skill.lang, SECTION_NAMES["zh-CN"])
    applicability_section, constraints_section, reference_section, delivery_section = sections
    required_sections = (applicability_section, constraints_section, delivery_section)
    headings = [match.group(2).strip() for match in HEADING_RE.finditer(skill.body) if len(match.group(1)) == 2]
    for section in required_sections:
        pattern = re.compile(rf"^##\s+(?:\d+\.\s*)?{re.escape(section)}\s*$", re.MULTILINE)
        if not pattern.search(skill.body):
            issues.append(Issue("error", "section", path, f"缺少章节 ## {section}"))

    applicable = section_body(skill.body, applicability_section)
    markers = APPLICABILITY_MARKERS.get(skill.lang, APPLICABILITY_MARKERS["zh-CN"])
    if not applicable.strip():
        issues.append(Issue("error", "section-applicable", path, f"## {applicability_section} 缺少适用场景"))
    if re.search(rf"(?m)^[ \t]*(?:(?:[-*+]|\d+[.)])[ \t]+)?(?:{'|'.join(markers)})", applicable):
        issues.append(Issue("error", "section-applicability-label", path, "直接描述适用场景；边界写入约束"))

    if reference_section in headings:
        references = section_body(skill.body, reference_section).strip()
        if references.rstrip(".。 ").casefold() in {"", "无", "none"}:
            issues.append(Issue("error", "section-references-empty", path, f"无资料时省略 ## {reference_section}"))

    delivery = section_body(skill.body, delivery_section)
    if not delivery.strip():
        issues.append(Issue("error", "section-delivery-empty", path, "## 交付 内容为空"))
    elif "```" not in delivery and not re.search(r"(?m)^\s*[-*]\s+\S", delivery):
        issues.append(Issue("error", "section-delivery-structure", path, "## 交付 需要列表或代码块"))

    expected_sections = sections if reference_section in headings else required_sections
    if set(headings) == set(expected_sections) and len(headings) == len(expected_sections) and tuple(headings) != expected_sections:
        issues.append(Issue("error", "section-order", path, f"二级章节须依次为{'、'.join(expected_sections)}"))
    duplicates = sorted({heading for heading in headings if headings.count(heading) > 1})
    for heading in duplicates:
        issues.append(Issue("error", "duplicate-section", path, f"重复的二级标题 ## {heading}"))
    for heading in sorted(set(headings) - {re.sub(r"^\d+\.\s*", "", s) for s in sections}):
        issues.append(Issue("error", "unexpected-section", path, f"未允许的二级章节 ## {heading}"))

    line_count = len(skill.text.splitlines())
    if line_count > MAX_SKILL_LINES:
        issues.append(
            Issue(
                "error",
                "skill-too-many-lines",
                path,
                f"{line_count} 行，超过 {MAX_SKILL_LINES}",
            )
        )

    check_package_paths(skill, issues)

    byte_size = len(skill.text.encode("utf-8"))
    if byte_size > MAX_SKILL_BYTES:
        issues.append(
            Issue(
                "error",
                "skill-too-large",
                path,
                f"{byte_size} 字节，超过 {MAX_SKILL_BYTES}",
            )
        )
    elif byte_size > SKILL_WARN_BYTES:
        issues.append(
            Issue(
                "warning",
                "skill-large",
                path,
                f"{byte_size} 字节，建议拆分 references/（当前上限 {MAX_SKILL_BYTES}）",
            )
        )


def check_package_paths(skill: Skill, issues: list[Issue]) -> None:
    path = str(skill.skill_md)
    text = strip_fenced_code(skill.text)
    for raw in INLINE_CODE_RE.findall(text):
        candidate = raw.strip()
        while candidate.startswith("./"):
            candidate = candidate[2:]
        candidate = candidate.partition("#")[0]
        if not candidate.startswith(PACKAGE_PATH_PREFIXES):
            continue
        if any(char in candidate for char in "<>*?[]{}$~%:") or " " in candidate:
            continue
        if not (skill.package / candidate).exists():
            issues.append(Issue("error", "package-path", path, f"包内路径不存在: {raw}"))


def check_script_refs(skill: Skill, issues: list[Issue]) -> None:
    seen: set[tuple[str, str]] = set()
    for md in sorted(skill.package.rglob("*.md")):
        if any(part in GENERATED_DIRS for part in md.parts):
            continue
        text = md.read_text(encoding="utf-8")
        for match in SCRIPT_INVOCATION_RE.finditer(text):
            raw = match.group(1)
            candidate = raw[2:] if raw.startswith("./") else raw
            if not (skill.package / candidate).is_file():
                key = (str(md), raw)
                if key in seen:
                    continue
                seen.add(key)
                issues.append(
                    Issue("error", "script-ref-missing", str(md), f"调用的脚本不存在: {raw}")
                )


def check_skill_scripts(skill: Skill, issues: list[Issue]) -> None:
    scripts_dir = skill.package / "scripts"
    if not scripts_dir.is_dir():
        return
    for script in sorted(scripts_dir.rglob("*.py")):
        if any(part in GENERATED_DIRS for part in script.parts):
            continue
        relative = script.relative_to(skill.package)
        try:
            compile(script.read_text(encoding="utf-8"), str(relative), "exec")
        except (SyntaxError, ValueError, UnicodeDecodeError) as exc:
            issues.append(
                Issue("error", "script-compile", str(script), f"{relative} 无法编译: {exc}")
            )


def check_invocation(skill: Skill, issues: list[Issue]) -> None:
    path = str(skill.skill_md)
    manual = skill.frontmatter.get("disable-model-invocation")
    if manual is not None and manual != "true":
        issues.append(Issue("error", "manual-value", path, "disable-model-invocation 只能为 true"))

    yaml_path = skill.package / "agents" / "openai.yaml"
    if not yaml_path.is_file():
        issues.append(Issue("error", "missing-metadata", str(yaml_path), "缺少 agents/openai.yaml"))
        return
    data = parse_openai_yaml(yaml_path.read_text(encoding="utf-8"))
    interface = data.get("interface", {})
    for key in ("display_name", "short_description"):
        if not interface.get(key):
            issues.append(Issue("error", "metadata-field", str(yaml_path), f"缺少 interface.{key}"))
    if len(interface.get("short_description", "")) > 100:
        issues.append(Issue("error", "metadata-length", str(yaml_path), "short_description 超过 100 字符"))

    policy = data.get("policy", {})
    allow_implicit = policy.get("allow_implicit_invocation")
    is_manual = manual == "true"
    if is_manual:
        if allow_implicit != "false":
            issues.append(
                Issue("error", "policy-manual", str(yaml_path), "手动技能必须设置 allow_implicit_invocation: false")
            )
    else:
        if allow_implicit is not None:
            issues.append(
                Issue("error", "policy-auto", str(yaml_path), "自动技能不得显式设置 allow_implicit_invocation")
            )
        if "policy" in data and not policy:
            issues.append(Issue("error", "empty-policy", str(yaml_path), "空的 policy 段必须删除"))


def check_links(skill: Skill, issues: list[Issue]) -> None:
    path = str(skill.skill_md)
    linked: set[Path] = set()
    for target in iter_links(strip_markdown_code(skill.text)):
        if target.startswith("#") or target.startswith("//") or SCHEME_RE.match(target):
            continue
        target, _, anchor = target.partition("#")
        target = unquote(target)
        if not target:
            continue
        resolved = (skill.skill_md.parent / target).resolve()
        if not is_within(resolved, skill.package):
            issues.append(
                Issue("error", "link-escape", path, f"链接越出技能包: {target}")
            )
            continue
        if not resolved.exists():
            issues.append(Issue("error", "link-missing", path, f"链接目标不存在: {target}"))
            continue
        linked.add(resolved)
        if anchor and resolved.suffix == ".md":
            slugs = heading_slugs(resolved.read_text(encoding="utf-8"))
            if anchor not in slugs:
                issues.append(Issue("error", "link-anchor", path, f"锚点不存在: {target}#{anchor}"))

    for reference in sorted((skill.package / "references").glob("**/*.md")):
        if reference.resolve() not in linked:
            issues.append(
                Issue(
                    "error",
                    "orphan-reference",
                    str(reference),
                    "references/ 文件没有被 SKILL.md 链接并说明读取条件",
                )
            )
        for target in iter_links(strip_markdown_code(reference.read_text(encoding="utf-8"))):
            if target.startswith("#") or target.startswith("//") or SCHEME_RE.match(target):
                continue
            target = unquote(target.partition("#")[0])
            if not target:
                continue
            resolved = (reference.parent / target).resolve()
            if is_within(resolved, skill.package / "references") and resolved.suffix == ".md":
                issues.append(
                    Issue("error", "nested-reference", str(reference), f"参考资料不得嵌套引用: {target}")
                )


def check_skill_table(
    path: Path,
    text: str,
    skills: list[Skill],
    label: str,
    issues: list[Issue],
    require_invocation: bool,
    language: str = "zh-CN",
) -> None:
    if require_invocation:
        headers = {"分类", "技能", "用途", "调用"}
    else:
        headers = GUIDE_HEADERS.get(language, GUIDE_HEADERS["zh-CN"])
    rows = parse_table(text, headers)
    if rows is None:
        issues.append(Issue("error", "index-table", str(path), f"{label}缺少技能表"))
        return

    expected = {(skill.category, skill.name) for skill in skills}
    seen: set[tuple[str, str]] = set()
    expected_columns = 4 if require_invocation else 3
    for cells in rows:
        if len(cells) < expected_columns:
            issues.append(Issue("error", "index-row", str(path), f"{label}表格列数不足: {cells}"))
            continue
        category = cells[0].strip().strip("*`")
        name_match = re.search(r"`([^`]+)`", cells[1])
        name = name_match.group(1) if name_match else cells[1].strip().strip("*`")
        key = (category, name)
        if key in seen:
            issues.append(Issue("error", "index-duplicate", str(path), f"{label}重复技能 {category}/{name}"))
            continue
        seen.add(key)
        variants = [skill for skill in skills if skill.category == category and skill.name == name]
        if not variants:
            issues.append(Issue("error", "index-unknown", str(path), f"{label}包含未知技能 {category}/{name}"))
            continue
        if not require_invocation:
            continue

        invocation = cells[3].strip().strip("*`")
        expected_invocations = {
            "手动" if skill.frontmatter.get("disable-model-invocation") == "true" else "自动"
            for skill in variants
        }
        if len(expected_invocations) > 1:
            issues.append(Issue("error", "index-invocation", str(path), f"{name} 的双语调用策略不一致"))
        elif invocation not in expected_invocations:
            expected_value = next(iter(expected_invocations))
            issues.append(
                Issue(
                    "error",
                    "index-invocation",
                    str(path),
                    f"{name} 调用方式应为 {expected_value}，实际 {invocation!r}",
                )
            )

    for category, name in sorted(expected - seen):
        issues.append(Issue("error", "index-missing", str(path), f"{label}缺少技能 {category}/{name}"))


def check_indexes(root: Path, skills: list[Skill], issues: list[Issue]) -> None:
    agents = root / "AGENTS.md"
    if agents.is_file() and len(agents.read_text(encoding="utf-8").encode("utf-8")) > 2000:
        issues.append(
            Issue(
                "error",
                "root-agents-large",
                "AGENTS.md",
                "根指示超过 2000 字节；新增规则前先做消融或移入验证器",
            )
        )
    readme = root / "README.md"
    if not readme.is_file():
        issues.append(Issue("error", "missing-readme", "README.md", "缺少根目录 README.md"))
        return
    text = readme.read_text(encoding="utf-8")
    for _, title in HEADING_RE.findall(text):
        clean = re.sub(r"^\d+\.\s*", "", title).strip()
        if clean in EXECUTION_HEADINGS:
            issues.append(
                Issue(
                    "error",
                    "readme-duplicate-rules",
                    "README.md",
                    f"索引重复执行章节 {clean!r}；规则只在 SKILL.md 维护",
                )
            )
    links = {unquote(t.partition("#")[0]) for t in iter_links(text)}
    for link in links:
        if "_archive/" in link:
            issues.append(Issue("error", "archive-index", "README.md", f"索引链接到归档内容: {link}"))

    check_skill_table(readme, text, skills, "索引", issues, require_invocation=True)

    for language in sorted(LANGUAGES):
        guide = root / "skills" / language / "workflow" / "pick-skill" / "SKILL.md"
        if guide.is_file():
            check_skill_table(
                guide,
                guide.read_text(encoding="utf-8"),
                skills,
                "技能总览",
                issues,
                require_invocation=False,
                language=language,
            )


def check_auto_entry(skills: list[Skill], issues: list[Issue]) -> None:
    for skill in skills:
        manual = skill.frontmatter.get("disable-model-invocation") == "true"
        if skill.name in MANUAL_SKILLS:
            if not manual:
                issues.append(
                    Issue(
                        "error",
                        "manual-entry",
                        str(skill.skill_md),
                        f"{skill.name} 有外部副作用或需要显式授权，必须设置 disable-model-invocation: true",
                    )
                )
            continue
        if manual:
            issues.append(
                Issue(
                    "error",
                    "auto-entry",
                    str(skill.skill_md),
                    f"{skill.name} 不在手动技能名单，必须允许自动触发",
                )
            )
            continue
        description = skill.frontmatter.get("description", "")
        triggers = AUTO_TRIGGER_MARKERS.get(skill.lang, AUTO_TRIGGER_MARKERS["zh-CN"])
        if not any(marker in description for marker in triggers):
            issues.append(
                Issue(
                    "error",
                    "trigger-description",
                    str(skill.skill_md),
                    "自动技能 description 必须说明触发条件（用于 / Use）",
                )
            )


def find_handoff_cycles(edges: dict[str, set[str]]) -> list[tuple[str, ...]]:
    state: dict[str, int] = {}
    stack: list[str] = []
    cycles: set[tuple[str, ...]] = set()

    def visit(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for target in sorted(edges.get(node, ())):
            if state.get(target, 0) == 1:
                start = stack.index(target)
                cycles.add(tuple(stack[start:] + [target]))
            elif state.get(target, 0) == 0:
                visit(target)
        stack.pop()
        state[node] = 2

    for node in sorted(edges):
        if state.get(node, 0) == 0:
            visit(node)

    canonical: set[tuple[str, ...]] = set()
    for cycle in cycles:
        body = cycle[:-1]
        start = body.index(min(body))
        canonical.add(tuple(body[start:] + body[:start] + (body[start],)))
    return sorted(canonical)


def check_handoff_cycles(skills: list[Skill], issues: list[Issue]) -> None:
    """Reject the loops the routing model must never contain."""
    names = {skill.name for skill in skills}
    edges: dict[str, set[str]] = {}
    for skill in skills:
        path = str(skill.skill_md)
        if skill.name != ROUTER_SKILL and ROUTER_SKILL in skill.body:
            issues.append(
                Issue(
                    "error",
                    "router-cycle",
                    path,
                    f"技能不得反向调用或推荐 {ROUTER_SKILL}；路由只允许从入口单向进入",
                )
            )
        if skill.name not in {ROUTER_SKILL, ORCHESTRATOR_ENTRY} and ORCHESTRATOR_ENTRY in skill.body:
            issues.append(
                Issue(
                    "error",
                    "orchestrator-cycle",
                    path,
                    f"技能不得回调编排入口 {ORCHESTRATOR_ENTRY}；编排只允许由用户从入口显式发起",
                )
            )
        if re.search(rf"(?:→|->)\s*`?{re.escape(skill.name)}`?", skill.body):
            issues.append(
                Issue("error", "router-cycle", path, "技能不得路由到自身")
            )
        for line in skill.body.splitlines():
            lowered = line.lower()
            if any(marker.lower() in lowered for marker in HANDOFF_EXCLUDE_MARKERS):
                continue
            for target in HANDOFF_VERB_RE.findall(line):
                if target in names and target != skill.name:
                    edges.setdefault(skill.name, set()).add(target)

    for cycle in find_handoff_cycles(edges):
        issues.append(
            Issue(
                "error",
                "handoff-cycle",
                "skills",
                f"技能交接形成循环: {' → '.join(cycle)}；自动交接不得成环，返工应由请求方根据新证据显式发起",
            )
        )


def check_docs_tree(root: Path, skills: list[Skill], issues: list[Issue]) -> None:
    expected = {(skill.category, skill.name) for skill in skills}
    docs_root = root / "docs"
    if not docs_root.is_dir():
        return
    for category_dir in sorted(path for path in docs_root.iterdir() if path.is_dir()):
        if category_dir.name in NON_SKILL_DOCS:
            continue
        if category_dir.name not in CATEGORIES:
            issues.append(
                Issue(
                    "error",
                    "orphan-docs",
                    str(category_dir),
                    f"docs 目录使用未知分类: {category_dir.name}",
                )
            )
            continue
        for name_dir in sorted(path for path in category_dir.iterdir() if path.is_dir()):
            if (category_dir.name, name_dir.name) in expected:
                continue
            target = name_dir / "README.md"
            issues.append(
                Issue(
                    "error",
                    "orphan-docs",
                    str(target if target.exists() else name_dir),
                    f"docs 目录没有对应技能: {category_dir.name}/{name_dir.name}",
                )
            )


def check_markdown_links(root: Path, skills: list[Skill], issues: list[Issue]) -> None:
    already_checked = {skill.skill_md.resolve() for skill in skills}
    for path in iter_repo_files(root, ".md"):
        if path.resolve() in already_checked:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for target in iter_links(strip_markdown_code(text)):
            if target.startswith("#") or target.startswith("//") or SCHEME_RE.match(target):
                continue
            target, _, anchor = target.partition("#")
            target = unquote(target)
            if not target:
                continue
            resolved = (path.parent / target).resolve()
            if not is_within(resolved, root):
                issues.append(Issue("error", "md-link-escape", str(path), f"链接越出仓库: {target}"))
                continue
            if not resolved.exists():
                issues.append(Issue("error", "md-link-missing", str(path), f"链接目标不存在: {target}"))
                continue
            if anchor and resolved.suffix == ".md":
                try:
                    slugs = heading_slugs(resolved.read_text(encoding="utf-8"))
                except UnicodeDecodeError:
                    continue
                if anchor not in slugs:
                    issues.append(Issue("error", "md-link-anchor", str(path), f"锚点不存在: {target}#{anchor}"))


def check_json_files(root: Path, issues: list[Issue]) -> None:
    for path in iter_repo_files(root, ".json"):
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except UnicodeDecodeError:
            continue
        except json.JSONDecodeError as exc:
            issues.append(
                Issue(
                    "error",
                    "json-invalid",
                    str(path),
                    f"JSON 解析失败: {exc.msg}（第 {exc.lineno} 行）",
                )
            )


def check_definition_separation(root: Path, skills: list[Skill], issues: list[Issue]) -> None:
    for skill in skills:
        if skill.name != "agent-session":
            continue
        paths = [skill.skill_md, skill.package / "agents" / "openai.yaml"]
        references = skill.package / "references"
        if references.is_dir():
            paths.extend(sorted(references.rglob("*.md")))
        for path in paths:
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            provider = PROVIDER_NAMES.search(text)
            agent = AGENT_NAMES.search(text)
            if provider:
                issues.append(
                    Issue("error", "definition-separation", str(path), f"定义文件出现具体后端名称: {provider.group(0)}")
                )
            if agent:
                issues.append(
                    Issue("error", "definition-separation", str(path), f"定义文件出现具体代理名称: {agent.group(0)}")
                )
            for marker in IMPLEMENTATION_MARKERS:
                if marker in text:
                    issues.append(
                        Issue("error", "definition-separation", str(path), f"定义文件出现实现细节: {marker}")
                    )
                    break

    index_paths = [
        root / "README.md",
        root / "docs/maintenance.md",
        *(
            root / "skills" / language / "workflow" / "pick-skill" / "SKILL.md"
            for language in sorted(LANGUAGES)
        ),
    ]
    for path in index_paths:
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if "agent-session" not in line:
                continue
            provider = PROVIDER_NAMES.search(line)
            agent = AGENT_NAMES.search(line)
            if provider:
                issues.append(Issue("error", "index-separation", str(path), f"索引出现具体后端名称: {line.strip()}"))
            if agent:
                issues.append(Issue("error", "index-separation", str(path), f"索引出现具体代理名称: {line.strip()}"))


def check_wording(skill: Skill, issues: list[Issue]) -> None:
    paths = [skill.skill_md]
    references = skill.package / "references"
    if references.is_dir():
        paths.extend(sorted(references.rglob("*.md")))
    for path in paths:
        prose = QUOTED_RE.sub("", strip_markdown_code(path.read_text(encoding="utf-8")))
        for pattern in EMPHASIS_PATTERNS:
            match = pattern.search(prose)
            if match:
                issues.append(
                    Issue(
                        "error",
                        "emphasis-word",
                        str(path),
                        f"使用强制词 {match.group(0)!r}；改为说明适用条件",
                    )
                )
                break
        match = FORCED_REASONING_RE.search(prose)
        if match:
            issues.append(
                Issue(
                    "error",
                    "forced-reasoning",
                    str(path),
                    f"强制推理或委派 {match.group(0)!r}；角色和推理按需使用",
                )
            )


def check_runtime_paths(root: Path, issues: list[Issue]) -> None:
    paths = list(iter_repo_files(root, ".md"))
    for path in sorted((root / "skills").rglob("*")):
        if path.is_file() and path.suffix in {".py", ".mjs", ".js", ".sh", ".yaml", ".yml"}:
            paths.append(path)
    seen: set[Path] = set()
    for path in paths:
        if "_archive" in path.parts or "audit" in path.parts:
            continue
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            match = next(
                (pattern.search(line) for pattern in LEGACY_PATH_PATTERNS if pattern.search(line)),
                None,
            )
            if match:
                issues.append(
                    Issue(
                        "error",
                        "runtime-path",
                        str(path),
                        f"第 {number} 行数据路径不符合约定 {match.group(0)!r}；使用 $AGENT_DATA_HOME/<用途>/<skill>/",
                    )
                )


def check_uniqueness(skills: list[Skill], issues: list[Issue]) -> None:
    seen: dict[tuple[str, str], Skill] = {}
    for skill in skills:
        key = (skill.lang, skill.name)
        if key in seen:
            issues.append(
                Issue(
                    "error",
                    "duplicate-name",
                    str(skill.skill_md),
                    f"同一语言内技能名重复: {skill.name!r}",
                )
            )
        else:
            seen[key] = skill
    categories: dict[str, set[str]] = {}
    for skill in skills:
        categories.setdefault(skill.name, set()).add(skill.category)
    for name, found in categories.items():
        if len(found) > 1:
            issues.append(
                Issue("error", "bilingual-category", name, f"不同语言包分类不一致: {sorted(found)}")
            )


def package_file_set(package: Path) -> set[str]:
    """Relative package files, excluding generated build and cache artifacts."""
    files: set[str] = set()
    for path in package.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(package)
        if any(part in GENERATED_DIRS for part in relative.parts):
            continue
        if path.suffix in GENERATED_SUFFIXES:
            continue
        files.add(relative.as_posix())
    return files


def check_bilingual(skills: list[Skill], issues: list[Issue]) -> None:
    by_name: dict[str, list[Skill]] = {}
    for skill in skills:
        by_name.setdefault(skill.name, []).append(skill)
    for name, variants in by_name.items():
        if len({v.lang for v in variants}) < 2:
            continue
        baseline = variants[0]
        baseline_files = package_file_set(baseline.package)
        for variant in variants[1:]:
            files = package_file_set(variant.package)
            if files != baseline_files:
                issues.append(
                    Issue(
                        "error",
                        "bilingual-files",
                        name,
                        f"{baseline.lang} 与 {variant.lang} 文件集不一致",
                    )
                )
            if set(variant.frontmatter) != set(baseline.frontmatter):
                issues.append(
                    Issue("error", "bilingual-frontmatter", name, "frontmatter 字段不一致")
                )


def check_tracked_hygiene(root: Path, issues: list[Issue]) -> None:
    tracked: set[Path] | None = None
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            capture_output=True,
            check=True,
        )
        tracked = {
            (root / name.decode("utf-8")).resolve()
            for name in result.stdout.split(b"\0")
            if name
        }
    except (OSError, subprocess.CalledProcessError):
        tracked = None

    candidates = tracked if tracked is not None else set(root.rglob("*"))
    if tracked is not None:
        for ds_store in sorted(tracked):
            if ds_store.name == ".DS_Store":
                issues.append(Issue("error", "ds-store", str(ds_store), "不得提交 .DS_Store"))

    suffixes = {".md", ".yaml", ".yml", ".json", ".py", ".mjs", ".js", ".sh", ".txt", ".toml"}
    for path in sorted(candidates):
        if not path.is_file() or ".git" in path.parts or path.suffix not in suffixes:
            continue
        if path.stat().st_size > 1_000_000:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                issues.append(Issue("error", "secret", str(path), f"疑似密钥: {pattern.pattern}"))
                break


def validate_repo(root: Path) -> list[Issue]:
    issues: list[Issue] = []
    skills = discover_skills(root, issues)
    for skill in skills:
        check_skill_identity(skill, issues)
        check_package_layout(skill, issues)
        check_invocation(skill, issues)
        check_links(skill, issues)
        check_script_refs(skill, issues)
        check_skill_scripts(skill, issues)
        check_wording(skill, issues)
    check_uniqueness(skills, issues)
    check_bilingual(skills, issues)
    check_auto_entry(skills, issues)
    check_handoff_cycles(skills, issues)
    check_docs_tree(root, skills, issues)
    check_indexes(root, skills, issues)
    check_definition_separation(root, skills, issues)
    check_markdown_links(root, skills, issues)
    check_runtime_paths(root, issues)
    check_json_files(root, issues)
    check_tracked_hygiene(root, issues)
    return issues


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=".", help="仓库根目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--strict", action="store_true", help="把 warning 也视为失败")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    issues = validate_repo(root)
    errors = [issue for issue in issues if issue.level == "error"]
    warnings = [issue for issue in issues if issue.level == "warning"]

    if args.json:
        print(
            json.dumps(
                {
                    "root": str(root),
                    "errors": len(errors),
                    "warnings": len(warnings),
                    "issues": [issue.__dict__ for issue in issues],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for issue in issues:
            print(issue.format())
        print(f"\n{len(errors)} error(s), {len(warnings)} warning(s)")

    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
