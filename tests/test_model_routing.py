import json
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ASSETS = REPO_ROOT / "skills/zh-CN/workflow/model-routing/assets"
REFERENCE = REPO_ROOT / "skills/zh-CN/workflow/model-routing/references/model-routing.md"
ROUTING_SKILL = REPO_ROOT / "skills/zh-CN/workflow/model-routing/SKILL.md"
AGENT_TEAM_SKILL = REPO_ROOT / "skills/zh-CN/workflow/agent-team/SKILL.md"
ROLES = {"leader", "designer", "builder", "reviewer"}
LEVELS = {"small", "medium", "large"}
EFFORTS = {"inherit", "low", "medium", "high", "xhigh", "max"}
NODE_KEYS = {"model", "reasoning_effort"}
TOP_KEYS = {"version", "roles", "complexity"}


def validate_node(node, path: str) -> list[str]:
    if not isinstance(node, dict):
        return [f"{path} 必须是对象"]
    errors: list[str] = []
    extra = set(node) - NODE_KEYS
    if extra:
        errors.append(f"{path} 包含未知字段 {sorted(extra)}")
    model = node.get("model")
    if model is not None and not isinstance(model, str):
        errors.append(f"{path}.model 必须是字符串")
    effort = node.get("reasoning_effort")
    if effort is not None and effort not in EFFORTS:
        errors.append(f"{path}.reasoning_effort 非法: {effort!r}")
    return errors


def validate_roles(block, path: str) -> list[str]:
    if not isinstance(block, dict):
        return [f"{path} 必须是对象"]
    errors: list[str] = []
    extra = set(block) - ROLES
    if extra:
        errors.append(f"{path} 包含未知角色 {sorted(extra)}")
    for role, node in block.items():
        if role in ROLES:
            errors.extend(validate_node(node, f"{path}.{role}"))
    return errors


def validate_complexity(block, path: str) -> list[str]:
    if not isinstance(block, dict):
        return [f"{path} 必须是对象"]
    errors: list[str] = []
    extra = set(block) - LEVELS
    if extra:
        errors.append(f"{path} 包含未知档位 {sorted(extra)}")
    for level, roles in block.items():
        if level in LEVELS:
            errors.extend(validate_roles(roles, f"{path}.{level}"))
    return errors


def validate_config(data, require_full: bool = True) -> list[str]:
    if not isinstance(data, dict):
        return ["配置必须是对象"]
    errors: list[str] = []
    extra = set(data) - TOP_KEYS
    if extra:
        errors.append(f"未知顶层字段 {sorted(extra)}")
    if require_full:
        missing = {"version", "roles", "complexity"} - set(data)
        if missing:
            errors.append(f"缺少顶层字段 {sorted(missing)}")
    if "version" in data and data["version"] != 1:
        errors.append(f"version 必须为 1，实际 {data['version']!r}")
    if "roles" in data:
        errors.extend(validate_roles(data["roles"], "roles"))
    if "complexity" in data:
        errors.extend(validate_complexity(data["complexity"], "complexity"))
    return errors


def load(name: str) -> dict:
    return json.loads((ASSETS / name).read_text(encoding="utf-8"))


def effective_effort(config: dict, level: str, role: str) -> str:
    override = config.get("complexity", {}).get(level, {}).get(role, {})
    if "reasoning_effort" in override:
        return override["reasoning_effort"]
    value = config.get("roles", {}).get(role, {}).get("reasoning_effort")
    if value is not None:
        return value
    return "inherit"


def reference_table() -> dict[str, dict[str, str]]:
    text = REFERENCE.read_text(encoding="utf-8")
    lines = text.splitlines()
    for index, line in enumerate(lines):
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[:1] == ["复杂度"] and {"Leader", "Designer", "Builder", "Reviewer"}.issubset(cells):
            header = [cell.lower() for cell in cells]
            table: dict[str, dict[str, str]] = {}
            for row in lines[index + 2 :]:
                values = [cell.strip() for cell in row.strip().strip("|").split("|")]
                if len(values) != len(header):
                    break
                level = values[0].strip("`").lower()
                if level not in LEVELS:
                    break
                table[level] = {
                    header[column]: values[column].strip("`").lower()
                    for column in range(1, len(header))
                }
            return table
    raise AssertionError("未找到内置默认路由表")


class ModelRoutingAssetTests(unittest.TestCase):
    def test_roles_json_is_valid(self) -> None:
        self.assertEqual(validate_config(load("roles.json")), [])

    def test_roles_example_is_valid(self) -> None:
        self.assertEqual(validate_config(load("roles.example.json")), [])

    def test_unknown_effort_is_rejected(self) -> None:
        config = load("roles.json")
        config["roles"]["builder"]["reasoning_effort"] = "ultra"
        self.assertTrue(validate_config(config))

    def test_unknown_role_is_rejected(self) -> None:
        config = load("roles.json")
        config["roles"]["operator"] = {"model": "inherit"}
        self.assertTrue(validate_config(config))

    def test_unknown_top_level_key_is_rejected(self) -> None:
        config = load("roles.json")
        config["extra"] = {}
        self.assertTrue(validate_config(config))

    def test_hosts_section_is_rejected(self) -> None:
        config = load("roles.example.json")
        config["hosts"] = {"claude-code": {"roles": {"designer": {"model": "opus"}}}}
        self.assertTrue(validate_config(config))

    def test_reference_table_matches_builtin_assets(self) -> None:
        config = load("roles.json")
        table = reference_table()
        for level in sorted(LEVELS):
            for role in sorted(ROLES):
                with self.subTest(level=level, role=role):
                    self.assertEqual(
                        effective_effort(config, level, role),
                        table[level][role.lower()],
                    )


class ModelRoutingIntegrationTests(unittest.TestCase):
    def test_agent_team_invokes_model_routing(self) -> None:
        team = AGENT_TEAM_SKILL.read_text(encoding="utf-8")
        routing = ROUTING_SKILL.read_text(encoding="utf-8")
        self.assertIn("调用 `model-routing`", team)
        self.assertIn("任务复杂度", team)
        self.assertIn("`agent-team` 在派发角色前调用本技能", routing)
        self.assertIn("无需用户单独显式调用", routing)


if __name__ == "__main__":
    unittest.main()