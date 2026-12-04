#!/usr/bin/env python3
"""Validate the skill repository's structure, metadata, links, and indexes.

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
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$", re.MULTILINE)
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
REQUIRED_SECTIONS = ("适用与不适用", "交付")
EXECUTION_HEADINGS = {"适用与不适用", "交付"}
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"(?i)\bpassword\s*[:=]\s*[\"'][^\"'\s${}<>]{6,}[\"']"),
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
    for _, title in HEADING_RE.findall(text):
        title = re.sub(r"`([^`]*)`", r"\1", title)
        title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title)
        title = re.sub(r"[*_~]", "", title).strip().lower()
        title = re.sub(r"[^\w\u4e00-\u9fff\s-]", "", title)
        slug = re.sub(r"\s+", "-", title).strip("-")
        if slug:
            slugs.add(slug)
    return slugs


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
    elif len(description) > 400:
        issues.append(Issue("error", "description-length", path, "description 超过 400 字符"))
    elif description in skill.body:
        issues.append(Issue("error", "description-repeat", path, "正文重复了 frontmatter description"))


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

    for section in REQUIRED_SECTIONS:
        pattern = re.compile(rf"^##\s+(?:\d+\.\s*)?{re.escape(section)}\s*$", re.MULTILINE)
        if not pattern.search(skill.body):
            issues.append(Issue("error", "section", path, f"缺少章节 ## {section}"))

    byte_size = len(skill.text.encode("utf-8"))
    if byte_size > 12000:
        issues.append(Issue("error", "skill-too-large", path, f"{byte_size} 字节，超过 12000"))
    elif byte_size > 8000:
        issues.append(Issue("warning", "skill-large", path, f"{byte_size} 字节，建议拆分 references/"))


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
    for target in iter_links(skill.text):
        if target.startswith(("http://", "https://", "mailto:", "#")):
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


def check_docs(skill: Skill, root: Path, issues: list[Issue]) -> None:
    docs_path = root / "docs" / skill.category / skill.name / "README.md"
    if not docs_path.is_file():
        issues.append(Issue("error", "missing-docs", str(docs_path), "缺少使用说明"))
        return
    text = docs_path.read_text(encoding="utf-8")
    targets = {unquote(t.partition("#")[0]) for t in iter_links(text)}
    if not any((docs_path.parent / target).resolve() == skill.skill_md.resolve() for target in targets if target):
        issues.append(Issue("error", "docs-link", str(docs_path), "使用说明没有链接到技能入口"))
    for _, title in HEADING_RE.findall(text):
        clean = re.sub(r"^\d+\.\s*", "", title).strip()
        if clean in EXECUTION_HEADINGS:
            issues.append(
                Issue("error", "docs-duplicate-rules", str(docs_path), f"使用说明重复执行章节 {clean!r}")
            )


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
    links = {unquote(t.partition("#")[0]) for t in iter_links(text)}
    for skill in skills:
        docs_rel = f"docs/{skill.category}/{skill.name}/README.md"
        if docs_rel not in links:
            issues.append(Issue("error", "readme-index", "README.md", f"索引缺少 {docs_rel}"))
        if "_archive/" in docs_rel:
            issues.append(Issue("error", "archive-index", "README.md", "归档技能不得进入索引"))
    for link in links:
        if "_archive/" in link:
            issues.append(Issue("error", "archive-index", "README.md", f"索引链接到归档内容: {link}"))

    guide = root / "skills/zh-CN/workflow/skill-guide/SKILL.md"
    if guide.is_file():
        guide_text = guide.read_text(encoding="utf-8")
        for skill in skills:
            if f"`{skill.name}`" not in guide_text:
                issues.append(
                    Issue("error", "skill-guide-index", str(guide), f"技能总览缺少 `{skill.name}`")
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


def check_bilingual(skills: list[Skill], issues: list[Issue]) -> None:
    by_name: dict[str, list[Skill]] = {}
    for skill in skills:
        by_name.setdefault(skill.name, []).append(skill)
    for name, variants in by_name.items():
        if len({v.lang for v in variants}) < 2:
            continue
        baseline = variants[0]
        baseline_files = {
            p.relative_to(baseline.package).as_posix()
            for p in baseline.package.rglob("*")
            if p.is_file()
        }
        for variant in variants[1:]:
            files = {
                p.relative_to(variant.package).as_posix()
                for p in variant.package.rglob("*")
                if p.is_file()
            }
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
        check_docs(skill, root, issues)
    check_uniqueness(skills, issues)
    check_bilingual(skills, issues)
    check_indexes(root, skills, issues)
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
