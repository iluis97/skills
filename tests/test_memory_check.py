import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


memory_check = load(
    "memory_check", "skills/zh-CN/productivity/memory/scripts/memory_check.py"
)

VALID_MEMORY = """---
name: demo-fact
description: 一个可跨会话使用的演示事实
metadata:
  type: project
---

正文事实。

**Why:** 未来可能影响决策。
**How to apply:** 当前约束吻合时使用。
"""

INDEX_LINE = "- [演示](demo-fact.md) — 钩子\n"


class MemoryCheckTests(unittest.TestCase):
    def write_valid(self, root: Path) -> None:
        (root / "demo-fact.md").write_text(VALID_MEMORY, encoding="utf-8")
        (root / "MEMORY.md").write_text(INDEX_LINE, encoding="utf-8")

    def test_valid_directory_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_valid(root)
            errors, warnings = memory_check.check(root)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

    def test_missing_index_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "demo-fact.md").write_text(VALID_MEMORY, encoding="utf-8")
            errors, _ = memory_check.check(root)
            self.assertTrue(any("MEMORY.md" in message for message in errors))

    def test_type_out_of_range_fails(self) -> None:
        body = VALID_MEMORY.replace("type: project", "type: diary")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "demo-fact.md").write_text(body, encoding="utf-8")
            (root / "MEMORY.md").write_text(INDEX_LINE, encoding="utf-8")
            errors, _ = memory_check.check(root)
            self.assertTrue(any("metadata.type" in message for message in errors))

    def test_project_memory_requires_why_and_how_to_apply(self) -> None:
        body = VALID_MEMORY.replace(
            "\n**Why:** 未来可能影响决策。\n**How to apply:** 当前约束吻合时使用。\n", "\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "demo-fact.md").write_text(body, encoding="utf-8")
            (root / "MEMORY.md").write_text(INDEX_LINE, encoding="utf-8")
            errors, _ = memory_check.check(root)
            self.assertTrue(any("Why" in message for message in errors))
            self.assertTrue(any("How to apply" in message for message in errors))

    def test_name_mismatch_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "other-name.md").write_text(VALID_MEMORY, encoding="utf-8")
            (root / "MEMORY.md").write_text(
                "- [演示](other-name.md) — 钩子\n", encoding="utf-8"
            )
            errors, _ = memory_check.check(root)
            self.assertTrue(any("文件名不一致" in message for message in errors))

    def test_index_desync_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_valid(root)
            (root / "second.md").write_text(
                VALID_MEMORY.replace("demo-fact", "second"), encoding="utf-8"
            )
            errors, _ = memory_check.check(root)
            self.assertTrue(any("缺少对应指针行" in message for message in errors))

    def test_duplicate_index_pointer_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_valid(root)
            (root / "MEMORY.md").write_text(INDEX_LINE * 2, encoding="utf-8")
            errors, _ = memory_check.check(root)
            self.assertTrue(any("重复指针" in message for message in errors))

    def test_wikilink_missing_is_warning_only(self) -> None:
        body = VALID_MEMORY + "\n关联 [[absent-one]]。\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "demo-fact.md").write_text(body, encoding="utf-8")
            (root / "MEMORY.md").write_text(INDEX_LINE, encoding="utf-8")
            errors, warnings = memory_check.check(root)
            self.assertEqual(errors, [])
            self.assertTrue(any("absent-one" in message for message in warnings))

    def test_empty_directory_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "MEMORY.md").write_text("", encoding="utf-8")
            errors, warnings = memory_check.check(root)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

    def test_index_over_line_limit_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_valid(root)
            (root / "MEMORY.md").write_text(INDEX_LINE * 201, encoding="utf-8")
            errors, _ = memory_check.check(root)
            self.assertTrue(any("超过 200 行加载上限" in message for message in errors))

    def test_index_over_byte_limit_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_valid(root)
            long_title = "甲" * 9000
            index = f"- [{long_title}](demo-fact.md) — 钩子\n"
            (root / "MEMORY.md").write_text(index, encoding="utf-8")
            errors, _ = memory_check.check(root)
            self.assertTrue(any("超过 25600 字节加载上限" in message for message in errors))

    def test_missing_directory_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code = memory_check.main([str(Path(tmp) / "absent")])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
