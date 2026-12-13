from __future__ import annotations

import sys
import unittest
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_skills as v  # noqa: E402


def load_skills() -> list[tuple[str, str, dict[str, str], str]]:
    skills: list[tuple[str, str, dict[str, str], str]] = []
    for path in sorted((ROOT / "skills").glob("*/**/SKILL.md")):
        relative = path.relative_to(ROOT / "skills").parts
        lang, name = relative[0], relative[-2]
        frontmatter, body = v.parse_frontmatter(path.read_text(encoding="utf-8"))
        skills.append((lang, name, frontmatter, body))
    return skills


class RoutingTests(unittest.TestCase):
    def test_manual_partition_matches_metadata(self) -> None:
        for lang, name, frontmatter, _ in load_skills():
            with self.subTest(lang=lang, skill=name):
                manual = frontmatter.get("disable-model-invocation") == "true"
                self.assertEqual(manual, name in v.MANUAL_SKILLS)
                if manual:
                    yaml_path = (
                        ROOT
                        / "skills"
                        / lang
                        / self._category(name)
                        / name
                        / "agents"
                        / "openai.yaml"
                    )
                    self.assertIn(
                        "allow_implicit_invocation: false",
                        yaml_path.read_text(encoding="utf-8"),
                    )

    def test_auto_descriptions_have_trigger_and_exclusion(self) -> None:
        triggers = v.AUTO_TRIGGER_MARKERS
        exclusions = v.AUTO_EXCLUSION_MARKERS
        for lang, name, frontmatter, _ in load_skills():
            if name in v.MANUAL_SKILLS:
                continue
            description = frontmatter.get("description", "")
            with self.subTest(lang=lang, skill=name):
                self.assertTrue(
                    any(marker in description for marker in triggers[lang]),
                    f"{name} 缺少触发条件",
                )
                self.assertTrue(
                    any(marker in description for marker in exclusions[lang]),
                    f"{name} 缺少不适用边界",
                )

    def test_pick_skill_mentions_every_skill(self) -> None:
        for lang in sorted({skill_lang for skill_lang, _, _, _ in load_skills()}):
            guide = (
                ROOT
                / "skills"
                / lang
                / "workflow"
                / "pick-skill"
                / "SKILL.md"
            ).read_text(encoding="utf-8")
            for skill_lang, name, _, _ in load_skills():
                if skill_lang != lang:
                    continue
                with self.subTest(lang=lang, skill=name):
                    self.assertIn(f"`{name}`", guide)

    def test_representative_chinese_triggers(self) -> None:
        cases = {
            "code-bugfix": ("缺陷", "修复"),
            "code-audit": ("代码", "审查"),
            "code-refactor": ("重构", "结构"),
            "release-readiness": ("发布", "回滚"),
            "code-perf": ("性能", "优化"),
            "code-like-me": ("功能", "行为"),
            "requirement-brief": ("规格", "需求"),
            "task-breakdown": ("任务", "拆解"),
            "design": ("技术方案", "方案"),
            "acceptance": ("验收", "判定"),
            "gets-me": ("对齐", "范围"),
            "prompt-refine": ("提示词", "改写"),
            "ops-diagnose": ("服务", "排查"),
            "work-log": ("工作", "记录"),
        }
        descriptions = {
            name: frontmatter.get("description", "")
            for lang, name, frontmatter, _ in load_skills()
            if lang == "zh-CN"
        }
        for name, keywords in cases.items():
            with self.subTest(skill=name):
                self.assertIn(name, descriptions)
                self.assertTrue(
                    any(keyword in descriptions[name] for keyword in keywords),
                    f"{name} description 缺少代表性触发词 {keywords}",
                )

    def test_no_reverse_route_to_router(self) -> None:
        for lang, name, _, body in load_skills():
            if name == v.ROUTER_SKILL:
                continue
            with self.subTest(lang=lang, skill=name):
                self.assertNotIn(v.ROUTER_SKILL, body)

    def test_no_self_route(self) -> None:
        pattern = re.compile(r"(?:→|->)\s*`?([a-z0-9-]+)`?")
        for lang, name, _, body in load_skills():
            with self.subTest(lang=lang, skill=name):
                self.assertNotIn(name, pattern.findall(body))

    def test_no_reverse_route_to_factory(self) -> None:
        for lang, name, _, body in load_skills():
            if name in {v.ROUTER_SKILL, v.ORCHESTRATOR_ENTRY}:
                continue
            with self.subTest(lang=lang, skill=name):
                self.assertNotIn(v.ORCHESTRATOR_ENTRY, body)

    @staticmethod
    def _category(name: str) -> str:
        for path in (ROOT / "skills").glob(f"*/**/{name}/SKILL.md"):
            return path.parent.parent.name
        raise AssertionError(f"unknown skill {name}")


if __name__ == "__main__":
    unittest.main()