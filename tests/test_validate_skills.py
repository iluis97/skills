from __future__ import annotations

import sys
import tempfile
import unittest
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import validate_skills as v  # noqa: E402


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def add_skill(
    root: Path,
    name: str = "foo",
    category: str = "productivity",
    lang: str = "zh-CN",
    manual: bool = False,
    with_reference: bool = False,
    description: str | None = None,
) -> Path:
    package = root / "skills" / lang / category / name
    if description is None:
        description = (
            "用于测试场景并报告结果。"
            if lang == "zh-CN"
            else "Use for test scenarios and report the results."
        )
    if with_reference:
        reference_section = (
            "## 参考\n\n- 核对测试输入时读取[补充资料](references/notes.md)。\n\n"
            if lang == "zh-CN"
            else "## References\n\n- Read the [supporting notes](references/notes.md) when checking test inputs.\n\n"
        )
    else:
        reference_section = ""
    frontmatter = f"---\nname: {name}\ndescription: {description}\n"
    if manual:
        frontmatter += "disable-model-invocation: true\n"
    frontmatter += "---\n"
    if lang == "zh-CN":
        body = (
            f"{frontmatter}\n"
            "## 适用\n\n- 测试场景。\n\n"
            f"## 约束\n\n- 按步骤执行。\n\n"
            f"{reference_section}"
            "## 交付\n\n- 说明结果。\n"
        )
    else:
        body = (
            f"{frontmatter}\n"
            "## Applicability\n\n- Test scenarios.\n\n"
            f"## Constraints\n\n- Follow the steps.\n\n"
            f"{reference_section}"
            "## Delivery\n\n- Report the result.\n"
        )
    write(package / "SKILL.md", body)
    policy = "\npolicy:\n  allow_implicit_invocation: false\n" if manual else ""
    write(
        package / "agents" / "openai.yaml",
        f'interface:\n  display_name: "{name}"\n  short_description: "测试技能"\n{policy}',
    )
    if with_reference:
        write(package / "references" / "notes.md", "# 补充资料\n")
    readme = root / "README.md"
    existing = readme.read_text(encoding="utf-8") if readme.exists() else "# 测试仓库\n\n"
    if "| 分类 | 技能 |" not in existing:
        existing += "| 分类 | 技能 | 用途 | 调用 |\n| --- | --- | --- | --- |\n"
    invocation = "手动" if manual else "自动"
    row = f"| {category} | `{name}` | 测试技能 | {invocation} |\n"
    if row not in existing:
        existing += row
    write(readme, existing)
    return package


def errors(root: Path) -> list[str]:
    return [issue.message for issue in v.validate_repo(root) if issue.level == "error"]


class ValidatorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.package = add_skill(self.root)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_valid_repo_passes(self) -> None:
        self.assertEqual(errors(self.root), [])

    def test_skill_with_reference_passes(self) -> None:
        add_skill(self.root, with_reference=True)
        self.assertEqual(errors(self.root), [])

    def test_empty_reference_section_fails(self) -> None:
        skill = self.package / "SKILL.md"
        body = skill.read_text(encoding="utf-8")
        for placeholder in ("", "无", "无。"):
            with self.subTest(placeholder=placeholder):
                write(skill, body.replace("## 交付", f"## 参考\n\n{placeholder}\n\n## 交付"))
                self.assertTrue(
                    any(issue.code == "section-references-empty" for issue in v.validate_repo(self.root))
                )

    def test_sections_must_be_ordered_without_references(self) -> None:
        skill = self.package / "SKILL.md"
        body = skill.read_text(encoding="utf-8")
        body = body.replace("## 约束\n\n- 按步骤执行。\n\n", "")
        write(skill, body + "\n## 约束\n\n- 按步骤执行。\n")
        self.assertTrue(any(issue.code == "section-order" for issue in v.validate_repo(self.root)))

    def test_english_skill_passes(self) -> None:
        root = Path(self.tmp.name) / "english"
        add_skill(root, name="english", lang="en")
        self.assertEqual(errors(root), [])

    def test_english_skill_requires_english_sections(self) -> None:
        root = Path(self.tmp.name) / "english-sections"
        package = add_skill(root, name="english", lang="en")
        skill = package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8").replace("## Delivery", "## 交付"))
        self.assertTrue(any("缺少章节" in issue for issue in errors(root)))

    def test_english_skill_rejects_applicability_labels(self) -> None:
        root = Path(self.tmp.name) / "english-applies"
        package = add_skill(root, name="english", lang="en")
        skill = package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8").replace("- Test scenarios.", "- Applies: test scenarios."))
        self.assertTrue(any(issue.code == "section-applicability-label" for issue in v.validate_repo(root)))

    def test_auto_skill_omits_policy_fields(self) -> None:
        root = Path(self.tmp.name) / "auto"
        add_skill(root, name="auto", manual=False)
        self.assertEqual(errors(root), [])

    def test_auto_skill_must_not_set_policy(self) -> None:
        root = Path(self.tmp.name) / "auto-policy"
        package = add_skill(root, name="auto-policy", manual=False)
        write(
            package / "agents" / "openai.yaml",
            'interface:\n  display_name: "x"\n  short_description: "y"\n'
            "policy:\n  allow_implicit_invocation: true\n",
        )
        self.assertTrue(any("policy-auto" in issue or "自动技能" in issue for issue in errors(root)))

    def test_manual_skill_requires_policy_false(self) -> None:
        package = add_skill(
            self.root, name="agent-session", category="workflow", manual=True
        )
        write(
            package / "agents" / "openai.yaml",
            'interface:\n  display_name: "agent-session"\n  short_description: "测试技能"\n',
        )
        self.assertTrue(any("手动技能" in issue for issue in errors(self.root)))

    def test_name_must_match_directory(self) -> None:
        skill = self.package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8").replace("name: foo", "name: bar", 1))
        self.assertTrue(any("不一致" in issue for issue in errors(self.root)))

    def test_package_root_rejects_extra_files(self) -> None:
        write(self.package / "notes.md", "extra")
        self.assertTrue(any("包根目录" in issue for issue in errors(self.root)))

    def test_broken_internal_link_fails(self) -> None:
        skill = self.package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8").replace("## 交付", "[缺失](references/nope.md)\n\n## 交付"))
        self.assertTrue(any("不存在" in issue for issue in errors(self.root)))

    def test_orphan_reference_fails(self) -> None:
        write(self.package / "references" / "orphan.md", "# orphan")
        self.assertTrue(any("references/" in issue for issue in errors(self.root)))

    def test_link_must_not_escape_package(self) -> None:
        skill = self.package / "SKILL.md"
        write(
            skill,
            skill.read_text(encoding="utf-8").replace(
                "## 交付", "[越界](../../../../README.md)\n\n## 交付"
            ),
        )
        self.assertTrue(any("越出技能包" in issue for issue in errors(self.root)))

    def test_missing_root_index_fails(self) -> None:
        write(self.root / "README.md", "# empty\n")
        self.assertTrue(any("索引缺少" in issue for issue in errors(self.root)))

    def test_description_must_not_repeat_in_body(self) -> None:
        description = "用于重复测试并报告结果。"
        root = Path(self.tmp.name) / "repeat"
        package = add_skill(root, name="repeat", description=description)
        skill = package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8").replace("- 按步骤执行。", f"- 按步骤执行。{description}"))
        self.assertTrue(any("description" in issue for issue in errors(root)))

    def test_required_sections(self) -> None:
        skill = self.package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8").replace("## 交付", "## 结果"))
        self.assertTrue(any("缺少章节" in issue for issue in errors(self.root)))

    def test_duplicate_name_in_same_language(self) -> None:
        add_skill(self.root, name="foo", category="coding")
        self.assertTrue(any("重复" in issue for issue in errors(self.root)))

    def test_bilingual_file_sets_must_match(self) -> None:
        root = Path(self.tmp.name) / "bilingual"
        add_skill(root, name="same", lang="zh-CN")
        en = add_skill(root, name="same", lang="en")
        write(en / "references" / "extra.md", "# extra")
        write(
            en / "SKILL.md",
            (en / "SKILL.md")
            .read_text(encoding="utf-8")
            .replace("## 交付", "[extra](references/extra.md)\n\n## 交付"),
        )
        self.assertTrue(any("文件集" in issue for issue in errors(root)))

    def test_bilingual_ignores_generated_bytecode(self) -> None:
        root = Path(self.tmp.name) / "bilingual-cache"
        add_skill(root, name="same", lang="zh-CN")
        add_skill(root, name="same", lang="en")
        write(
            root / "skills/zh-CN/productivity/same/scripts/__pycache__/module.cpython-312.pyc",
            "bytecode",
        )
        self.assertEqual(errors(root), [])

    def test_skill_guide_must_list_every_skill(self) -> None:
        root = Path(self.tmp.name) / "guide"
        add_skill(root, name="foo")
        guide = add_skill(root, name="pick-skill", category="workflow", manual=True)
        table = (
            "| 分类 | 技能 | 适合的任务 |\n"
            "| --- | --- | --- |\n"
            "| productivity | `foo` | 测试 |\n"
            "| workflow | `pick-skill` | 导航 |"
        )
        write(
            guide / "SKILL.md",
            (guide / "SKILL.md").read_text(encoding="utf-8").replace("- 按步骤执行。", table),
        )
        self.assertEqual(errors(root), [])
        write(
            guide / "SKILL.md",
            (guide / "SKILL.md")
            .read_text(encoding="utf-8")
            .replace("| productivity | `foo` | 测试 |\n", ""),
        )
        self.assertTrue(any("pick-skill" in issue or "技能总览" in issue for issue in errors(root)))

    def test_english_skill_guide_must_list_every_skill(self) -> None:
        root = Path(self.tmp.name) / "english-guide"
        add_skill(root, name="foo", lang="en")
        guide = add_skill(root, name="pick-skill", category="workflow", lang="en", manual=True)
        table = (
            "| Category | Skill | Best for |\n"
            "| --- | --- | --- |\n"
            "| productivity | `foo` | Testing |\n"
            "| workflow | `pick-skill` | Navigation |"
        )
        write(
            guide / "SKILL.md",
            (guide / "SKILL.md").read_text(encoding="utf-8").replace("- Follow the steps.", table),
        )
        self.assertEqual(errors(root), [])
        write(
            guide / "SKILL.md",
            (guide / "SKILL.md")
            .read_text(encoding="utf-8")
            .replace("| productivity | `foo` | Testing |\n", ""),
        )
        self.assertTrue(any("pick-skill" in issue or "技能总览" in issue for issue in errors(root)))

    def test_empty_directory_fails(self) -> None:
        (self.package / "assets").mkdir()
        self.assertTrue(any("空目录" in issue for issue in errors(self.root)))

    def test_untracked_ds_store_is_ignored_but_tracked_is_not(self) -> None:
        write(self.root / ".DS_Store", "noise")
        self.assertEqual(errors(self.root), [])
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "add", ".DS_Store"], cwd=self.root, check=True)
        self.assertTrue(any("DS_Store" in issue for issue in errors(self.root)))

    def test_private_key_is_rejected(self) -> None:
        header = "-----BEGIN " + "PRIVATE KEY-----"
        write(self.package / "references/secret.md", f"{header}\nabc\n")
        self.assertTrue(any("密钥" in issue for issue in errors(self.root)))

    def test_root_agents_size_is_bounded(self) -> None:
        write(self.root / "AGENTS.md", "x" * 2001)
        self.assertTrue(any("根指示" in issue for issue in errors(self.root)))

    def test_docs_broken_link_fails(self) -> None:
        docs = self.root / "docs/notes/link-check.md"
        write(docs, "# link\n\n[缺失](../../nope.md)\n")
        self.assertTrue(any("不存在" in issue for issue in errors(self.root)))

    def test_docs_broken_anchor_fails(self) -> None:
        docs = self.root / "docs/notes/link-check.md"
        write(docs, "# link\n\n[安装](../../README.md#不存在)\n")
        self.assertTrue(any("锚点" in issue for issue in errors(self.root)))

    def test_unknown_frontmatter_key_fails(self) -> None:
        skill = self.package / "SKILL.md"
        write(
            skill,
            skill.read_text(encoding="utf-8").replace(
                "name: foo",
                "name: foo\nunknown-key: value",
                1,
            ),
        )
        self.assertTrue(any("frontmatter" in issue for issue in errors(self.root)))

    def test_required_section_needs_applicability(self) -> None:
        skill = self.package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8").replace("- 测试场景。", ""))
        self.assertTrue(any(issue.code == "section-applicable" for issue in v.validate_repo(self.root)))

    def test_delivery_needs_structure(self) -> None:
        skill = self.package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8").replace("## 交付\n\n- 说明结果。", "## 交付\n\n说明结果。"))
        self.assertTrue(any("列表或代码块" in issue for issue in errors(self.root)))

    def test_inline_package_path_must_exist(self) -> None:
        skill = self.package / "SKILL.md"
        write(
            skill,
            skill.read_text(encoding="utf-8").replace(
                "- 按步骤执行。", "- 按步骤执行，运行 `scripts/missing.py`。"
            ),
        )
        self.assertTrue(any("包内路径" in issue for issue in errors(self.root)))

    def test_invoked_script_must_exist(self) -> None:
        skill = self.package / "SKILL.md"
        write(
            skill,
            skill.read_text(encoding="utf-8").replace(
                "- 按步骤执行。", "- 按步骤执行：\n\n```bash\npython3 scripts/missing.py --check\n```"
            ),
        )
        self.assertTrue(any(issue.code == "script-ref-missing" for issue in v.validate_repo(self.root)))

    def test_skill_script_must_compile(self) -> None:
        write(self.package / "scripts" / "broken.py", "def broken(:\n    pass\n")
        self.assertTrue(any(issue.code == "script-compile" for issue in v.validate_repo(self.root)))

    def test_referenced_script_passes(self) -> None:
        write(self.package / "scripts" / "ok.py", "print('ok')\n")
        skill = self.package / "SKILL.md"
        write(
            skill,
            skill.read_text(encoding="utf-8").replace(
                "- 按步骤执行。", "- 按步骤执行：`python3.12 scripts/ok.py`。"
            ),
        )
        self.assertEqual(errors(self.root), [])

    def test_skill_line_limit(self) -> None:
        skill = self.package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8") + "\n" + "x\n" * 900)
        self.assertTrue(any("超过 800" in issue for issue in errors(self.root)))

    def test_invalid_json_fails(self) -> None:
        write(self.package / "assets" / "bad.json", "{")
        self.assertTrue(any("JSON" in issue for issue in errors(self.root)))

    def test_orphan_docs_fails(self) -> None:
        write(self.root / "docs/productivity/ghost/README.md", "# ghost\n")
        self.assertTrue(any("docs 目录没有对应技能" in issue for issue in errors(self.root)))

    def test_index_invocation_must_match_frontmatter(self) -> None:
        readme = self.root / "README.md"
        write(
            readme,
            readme.read_text(encoding="utf-8").replace(
                "| productivity | `foo` | 测试技能 | 自动 |",
                "| productivity | `foo` | 测试技能 | 手动 |",
            ),
        )
        self.assertTrue(any("调用方式" in issue for issue in errors(self.root)))

    def test_agent_session_definition_rejects_provider_names(self) -> None:
        root = Path(self.tmp.name) / "agent-session"
        package = add_skill(
            root, name="agent-session", category="workflow", manual=True
        )
        skill = package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8") + "\nherdr\n")
        self.assertTrue(any("具体后端名称" in issue for issue in errors(root)))

    def test_emphasis_word_fails(self) -> None:
        skill = self.package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8").replace("## 交付", "IMPORTANT：先备份。\n\n## 交付"))
        self.assertTrue(any(issue.code == "emphasis-word" for issue in v.validate_repo(self.root)))

    def test_quoted_emphasis_example_is_allowed(self) -> None:
        skill = self.package / "SKILL.md"
        write(
            skill,
            skill.read_text(encoding="utf-8").replace(
                "## 交付", "删除空话，例如“务必再仔细检查”。\n\n## 交付"
            ),
        )
        self.assertFalse(any(issue.code == "emphasis-word" for issue in v.validate_repo(self.root)))

    def test_forced_reasoning_fails(self) -> None:
        skill = self.package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8").replace("## 交付", "请先逐步推理再回答。\n\n## 交付"))
        self.assertTrue(any(issue.code == "forced-reasoning" for issue in v.validate_repo(self.root)))

    def test_manual_skill_must_stay_manual(self) -> None:
        root = Path(self.tmp.name) / "manual-entry"
        add_skill(root, name="agent-session", category="workflow", manual=False)
        self.assertTrue(any(issue.code == "manual-entry" for issue in v.validate_repo(root)))

    def test_auto_skills_may_coexist(self) -> None:
        root = Path(self.tmp.name) / "auto-only"
        add_skill(root, name="code-like-me", category="coding", manual=False)
        add_skill(root, name="extra", category="productivity", manual=False)
        self.assertEqual(errors(root), [])

    def test_non_listed_skill_cannot_be_manual(self) -> None:
        root = Path(self.tmp.name) / "manual-not-listed"
        add_skill(root, name="code-like-me", category="coding", manual=False)
        add_skill(root, name="extra", category="productivity", manual=True)
        self.assertTrue(any(issue.code == "auto-entry" for issue in v.validate_repo(root)))

    def test_auto_skill_needs_trigger_in_description(self) -> None:
        root = Path(self.tmp.name) / "trigger-missing"
        add_skill(root, name="extra", description="只说明做什么。", manual=False)
        self.assertTrue(
            any(issue.code == "trigger-description" for issue in v.validate_repo(root))
        )

    def test_skill_rejects_exclusion_in_description(self) -> None:
        root = Path(self.tmp.name) / "description-exclusion"
        add_skill(root, name="extra", description="用于测试场景，不用于其他场景。", manual=False)
        self.assertTrue(
            any(issue.code == "description-exclusion" for issue in v.validate_repo(root))
        )

    def test_skill_must_not_route_back_to_pick_skill(self) -> None:
        skill = self.package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8").replace("- 按步骤执行。", "使用 `pick-skill`。"))
        self.assertTrue(any(issue.code == "router-cycle" for issue in v.validate_repo(self.root)))

    def test_skill_must_not_route_to_itself(self) -> None:
        skill = self.package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8").replace("- 按步骤执行。", "→ `foo`"))
        self.assertTrue(any(issue.code == "router-cycle" for issue in v.validate_repo(self.root)))

    def test_skill_must_not_route_back_to_factory(self) -> None:
        skill = self.package / "SKILL.md"
        write(skill, skill.read_text(encoding="utf-8").replace("- 按步骤执行。", "交给 `agent-factory`。"))
        self.assertTrue(
            any(issue.code == "orchestrator-cycle" for issue in v.validate_repo(self.root))
        )

    def test_mutual_handoff_cycle_fails(self) -> None:
        root = Path(self.tmp.name) / "handoff-cycle"
        alpha = add_skill(root, name="alpha")
        beta = add_skill(root, name="beta")
        write(
            alpha / "SKILL.md",
            (alpha / "SKILL.md").read_text(encoding="utf-8").replace("- 按步骤执行。", "使用 `beta`。"),
        )
        write(
            beta / "SKILL.md",
            (beta / "SKILL.md").read_text(encoding="utf-8").replace("- 按步骤执行。", "使用 `alpha`。"),
        )
        self.assertTrue(any(issue.code == "handoff-cycle" for issue in v.validate_repo(root)))

    def test_english_mutual_handoff_cycle_fails(self) -> None:
        root = Path(self.tmp.name) / "handoff-cycle-en"
        alpha = add_skill(root, name="alpha", lang="en")
        beta = add_skill(root, name="beta", lang="en")
        write(
            alpha / "SKILL.md",
            (alpha / "SKILL.md").read_text(encoding="utf-8").replace("- Follow the steps.", "Use `beta`."),
        )
        write(
            beta / "SKILL.md",
            (beta / "SKILL.md").read_text(encoding="utf-8").replace("- Follow the steps.", "Use `alpha`."),
        )
        self.assertTrue(any(issue.code == "handoff-cycle" for issue in v.validate_repo(root)))

    def test_root_readme_must_not_repeat_rule_sections(self) -> None:
        readme = self.root / "README.md"
        write(readme, readme.read_text(encoding="utf-8") + "\n## 交付\n\n- 规则。\n")
        self.assertTrue(
            any(issue.code == "readme-duplicate-rules" for issue in v.validate_repo(self.root))
        )

    def test_legacy_runtime_path_fails(self) -> None:
        docs = self.root / "docs/notes/runtime-path.md"
        write(docs, "# runtime\n\n数据在 `~/agent-data/skills/foo/`。\n")
        self.assertTrue(
            any(issue.code == "runtime-path" for issue in v.validate_repo(self.root))
        )


if __name__ == "__main__":
    unittest.main()
