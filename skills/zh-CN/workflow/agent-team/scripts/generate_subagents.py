#!/usr/bin/env python3
"""Generate per-role host subagent files from .agent-team/roles.json."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[5]
SKILL_ROOT = REPO_ROOT / "skills/zh-CN/workflow/agent-team"
DEFAULT_ROLES = SKILL_ROOT / "assets/roles.json"
ROLE_TEMPLATES = SKILL_ROOT / "assets/roles"
HOSTS = ("codex", "claude")
ROLES = ("leader", "designer", "builder", "reviewer")


def parse_role_template(path: Path) -> dict:
    text = path.read_text(encoding="utf-8").strip()
    if not text.startswith("---"):
        raise ValueError(f"{path} 缺少 frontmatter")
    _, frontmatter, body = text.split("---", 2)
    config: dict = {"tools": None}
    for line in frontmatter.splitlines():
        if not line.strip():
            continue
        key, _, value = line.partition(":")
        config[key.strip()] = value.strip()
    config["instructions"] = body.strip().splitlines()
    return config


def load_roles(project: Path, roles_path: Path | None) -> tuple[dict, dict, bool]:
    target = roles_path if roles_path else project / ".agent-team" / "roles.json"
    if target.is_file():
        data = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or "roles" not in data or "model_aliases" not in data:
            raise ValueError(f"{target} 缺少 roles 或 model_aliases 字段")
        return data["roles"], data["model_aliases"], False
    if roles_path:
        raise FileNotFoundError(f"角色配置不存在：{target}")
    data = json.loads(DEFAULT_ROLES.read_text(encoding="utf-8"))
    return data["roles"], data["model_aliases"], True


def resolve_model(alias: str, aliases: dict, host: str, role: str) -> tuple[str | None, str | None]:
    mapping = aliases.get(alias)
    if not isinstance(mapping, dict) or host not in mapping:
        return None, f"roles.json 中角色 {role} 的模型别名 {alias!r} 缺少 {host} 映射"
    return mapping[host], None


def render_codex(role: str, model: str | None, effort: str | None, config: dict) -> str:
    lines = [
        f'name = "{role}"',
        f'description = "{config["description"]}"',
    ]
    if model:
        lines.append(f'model = "{model}"')
    if effort:
        lines.append(f'model_reasoning_effort = "{effort}"')
    lines.append("developer_instructions = \"\"\"")
    lines.extend(config["instructions"])
    lines.append("\"\"\"")
    return "\n".join(lines) + "\n"


def render_claude(role: str, model: str | None, effort: str | None, config: dict) -> str:
    frontmatter = [
        "---",
        f"name: {role}",
        f"description: {config['description']}",
    ]
    if config.get("tools"):
        frontmatter.append(f"tools: {config['tools']}")
    if model:
        frontmatter.append(f"model: {model}")
    if effort:
        frontmatter.append(f"effort: {effort}")
    frontmatter.append("---")
    return "\n".join(frontmatter) + "\n" + "\n".join(config["instructions"]) + "\n"


def target_path(project: Path, host: str, role: str) -> Path:
    if host == "codex":
        return project / ".codex" / "agents" / f"{role}.toml"
    return project / ".claude" / "agents" / f"{role}.md"


def plan_actions(
    project: Path,
    hosts: list[str],
    roles: dict,
    aliases: dict,
    force: bool,
) -> tuple[list[tuple[Path, str, str]], list[str]]:
    actions: list[tuple[Path, str, str]] = []
    conflicts: list[str] = []
    for role in ROLES:
        template_path = ROLE_TEMPLATES / f"{role}.md"
        if not template_path.is_file():
            conflicts.append(f"角色模板缺失：{template_path}")
            continue
        config = parse_role_template(template_path)
        spec = roles.get(role)
        if not isinstance(spec, dict):
            conflicts.append(f"roles.json 缺少角色 {role}")
            continue
        for host in hosts:
            model, error = resolve_model(str(spec.get("model")), aliases, host, role)
            if error:
                conflicts.append(error)
                continue
            effort = spec.get("effort")
            path = target_path(project, host, role)
            content = render_codex(role, model, effort, config) if host == "codex" else render_claude(role, model, effort, config)
            if path.is_file():
                if path.read_text(encoding="utf-8") == content:
                    continue
                if not force:
                    conflicts.append(f"{path} 已存在且内容不一致，未覆盖（--force 可覆盖）")
                    continue
                actions.append((path, content, "overwrite"))
            else:
                actions.append((path, content, "create"))
    return actions, conflicts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd(), help="目标项目根目录")
    parser.add_argument("--host", choices=HOSTS, default=None, help="只处理一个宿主，默认 both")
    parser.add_argument("--roles", type=Path, default=None, help="显式角色配置路径（默认项目根 .agent-team/roles.json）")
    parser.add_argument("--force", action="store_true", help="覆盖内容不一致的已存在文件")
    parser.add_argument("--dry-run", action="store_true", help="只打印计划，不写文件")
    args = parser.parse_args()

    try:
        roles, aliases, roles_created = load_roles(args.project, args.roles)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2

    hosts = [args.host] if args.host else list(HOSTS)
    try:
        actions, conflicts = plan_actions(args.project, hosts, roles, aliases, args.force)
    except (KeyError, TypeError) as exc:
        print(f"错误：角色配置字段不完整：{exc}", file=sys.stderr)
        return 2

    roles_target = args.project / ".agent-team" / "roles.json"
    if roles_created and not args.dry_run:
        roles_target.parent.mkdir(parents=True, exist_ok=True)
        roles_target.write_text(DEFAULT_ROLES.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"已生成默认角色配置：{roles_target}")
    elif roles_created:
        print(f"将生成默认角色配置：{roles_target}")

    for path, content, action in actions:
        if not args.dry_run:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        verb = ("将" if args.dry_run else "") + ("覆盖" if action == "overwrite" else "生成")
        print(f"{verb}：{path}")

    for conflict in conflicts:
        print(f"跳过：{conflict}", file=sys.stderr)
    return 1 if conflicts else 0


if __name__ == "__main__":
    sys.exit(main())
