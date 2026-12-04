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
    manual: bool = True,
    with_reference: bool = False,
    description: str = "用一句话说明这个技能能做什么。",
) -> Path:
    package = root / "skills" / lang / category / name
    reference_line = "\n- 需要时读取[补充资料](references/notes.md)。" if with_reference else ""
    frontmatter = f"---\nname: {name}\ndescription: {description}\n"
    if manual:
        frontmatter += "disable-model-invocation: true\n"
    frontmatter += "---\n"
    body = (
        f"{frontmatter}\n# {name}\n\n"
        "## 适用与不适用\n\n- 适用：测试场景。\n- 不适用：其他场景。\n\n"
        f"## 主体\n\n- 按步骤执行。{reference_line}\n\n"
        "## 交付\n\n- 说明结果。\n"
    )
    write(package / "SKILL.md", body)
    policy = "\npolicy:\n  allow_implicit_invocation: false\n" if manual else ""
    write(
        package / "agents" / "openai.yaml",
        f'interface:\n  display_name: "{name}"\n  short_description: "测试技能"\n{policy}',
    )
    if with_reference:
        write(package / "references" / "notes.md", "# 补充资料\n")
    write(
        root / "docs" / category / name / "README.md",
        f"# {name}\n\n[技能入口](../../../skills/{lang}/{category}/{name}/SKILL.md)\n",
    )
    readme = root / "README.md"
    existing = readme.read_text(encoding="utf-8") if readme.exists() else "# 测试仓库\n\n"
    write(readme, existing + f"- [{name}](docs/{category}/{name}/README.md)\n")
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
        write(
            self.package / "agents" / "openai.yaml",
            'interface:\n  display_name: "foo"\n  short_description: "测试技能"\n',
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

    def test_missing_docs_fails(self) -> None:
        (self.root / "docs/productivity/foo/README.md").unlink()
        self.assertTrue(any("使用说明" in issue for issue in errors(self.root)))

    def test_missing_root_index_fails(self) -> None:
        write(self.root / "README.md", "# empty\n")
        self.assertTrue(any("索引缺少" in issue for issue in errors(self.root)))

    def test_description_must_not_repeat_in_body(self) -> None:
        description = "重复的描述。"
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

    def test_skill_guide_must_list_every_skill(self) -> None:
        root = Path(self.tmp.name) / "guide"
        add_skill(root, name="foo")
        guide = add_skill(root, name="skill-guide", category="workflow")
        write(
            guide / "SKILL.md",
            (guide / "SKILL.md").read_text(encoding="utf-8").replace(
                "- 按步骤执行。", "- 技能总览：`foo`、`skill-guide`。"
            ),
        )
        self.assertEqual(errors(root), [])
        write(
            guide / "SKILL.md",
            (guide / "SKILL.md").read_text(encoding="utf-8").replace("`foo`、", ""),
        )
        self.assertTrue(any("skill-guide" in issue or "技能总览" in issue for issue in errors(root)))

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


if __name__ == "__main__":
    unittest.main()
