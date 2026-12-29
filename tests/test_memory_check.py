from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]


def load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


mem = load("mem", "scripts/mem.py")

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
            errors, warnings = mem.check(root)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

    def test_missing_index_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "demo-fact.md").write_text(VALID_MEMORY, encoding="utf-8")
            errors, _ = mem.check(root)
            self.assertTrue(any("MEMORY.md" in message for message in errors))

    def test_type_out_of_range_fails(self) -> None:
        body = VALID_MEMORY.replace("type: project", "type: diary")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "demo-fact.md").write_text(body, encoding="utf-8")
            (root / "MEMORY.md").write_text(INDEX_LINE, encoding="utf-8")
            errors, _ = mem.check(root)
            self.assertTrue(any("metadata.type" in message for message in errors))

    def test_project_memory_requires_why_and_how_to_apply(self) -> None:
        body = VALID_MEMORY.replace(
            "\n**Why:** 未来可能影响决策。\n**How to apply:** 当前约束吻合时使用。\n", "\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "demo-fact.md").write_text(body, encoding="utf-8")
            (root / "MEMORY.md").write_text(INDEX_LINE, encoding="utf-8")
            errors, _ = mem.check(root)
            self.assertTrue(any("Why" in message for message in errors))
            self.assertTrue(any("How to apply" in message for message in errors))

    def test_name_mismatch_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "other-name.md").write_text(VALID_MEMORY, encoding="utf-8")
            (root / "MEMORY.md").write_text(
                "- [演示](other-name.md) — 钩子\n", encoding="utf-8"
            )
            errors, _ = mem.check(root)
            self.assertTrue(any("文件名不一致" in message for message in errors))

    def test_index_desync_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_valid(root)
            (root / "second.md").write_text(
                VALID_MEMORY.replace("demo-fact", "second"), encoding="utf-8"
            )
            errors, _ = mem.check(root)
            self.assertTrue(any("缺少对应指针行" in message for message in errors))

    def test_duplicate_index_pointer_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_valid(root)
            (root / "MEMORY.md").write_text(INDEX_LINE * 2, encoding="utf-8")
            errors, _ = mem.check(root)
            self.assertTrue(any("重复指针" in message for message in errors))

    def test_wikilink_missing_is_warning_only(self) -> None:
        body = VALID_MEMORY + "\n关联 [[absent-one]]。\n"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "demo-fact.md").write_text(body, encoding="utf-8")
            (root / "MEMORY.md").write_text(INDEX_LINE, encoding="utf-8")
            errors, warnings = mem.check(root)
            self.assertEqual(errors, [])
            self.assertTrue(any("absent-one" in message for message in warnings))

    def test_empty_directory_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "MEMORY.md").write_text("", encoding="utf-8")
            errors, warnings = mem.check(root)
            self.assertEqual(errors, [])
            self.assertEqual(warnings, [])

    def test_index_over_line_limit_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_valid(root)
            (root / "MEMORY.md").write_text(INDEX_LINE * 201, encoding="utf-8")
            errors, _ = mem.check(root)
            self.assertTrue(any("超过 200 行加载上限" in message for message in errors))

    def test_index_over_byte_limit_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_valid(root)
            long_title = "甲" * 9000
            index = f"- [{long_title}](demo-fact.md) — 钩子\n"
            (root / "MEMORY.md").write_text(index, encoding="utf-8")
            errors, _ = mem.check(root)
            self.assertTrue(any("超过 25600 字节加载上限" in message for message in errors))

    def test_missing_directory_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            code = mem.main(["check", str(Path(tmp) / "absent")])
        self.assertEqual(code, 1)


class MemoryCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.cwd = self.home / "repo"
        self.cwd.mkdir()
        self.env = patch.dict(os.environ, {"AGENT_DATA_HOME": str(self.home / "agent-data")})
        self.env.start()

    def tearDown(self) -> None:
        self.env.stop()
        self.tmp.cleanup()

    def run_mem(self, *args: str, stdin: str | None = None) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            if stdin is not None:
                with patch.object(sys, "stdin", io.StringIO(stdin)):
                    code = mem.main(list(args))
            else:
                code = mem.main(list(args))
        return code, out.getvalue()

    def test_save_updates_index_and_check_passes(self) -> None:
        body = "偏好最小充分实现。\n"
        code, output = self.run_mem(
            "save",
            "--scope", "shared",
            "--type", "user",
            "--name", "minimal-change",
            "--desc", "偏好最小充分实现",
            "--cwd", str(self.cwd),
            stdin=body,
        )
        self.assertEqual(code, 0, output)
        shared = self.home / "agent-data" / "data" / "memory" / "shared"
        self.assertIn("minimal-change.md", (shared / "MEMORY.md").read_text(encoding="utf-8"))
        code, output = self.run_mem("check", "--all")
        self.assertEqual(code, 0, output)

    def test_save_rejects_invalid_feedback_and_rolls_back(self) -> None:
        code, output = self.run_mem(
            "save",
            "--scope", "project",
            "--type", "feedback",
            "--name", "bad-feedback",
            "--desc", "缺少 Why 和 How",
            "--body", "只有正文。",
            "--cwd", str(self.cwd),
        )
        self.assertEqual(code, 1)
        self.assertIn("Why", output)
        project = mem.project_dir(self.cwd)
        self.assertFalse((project / "bad-feedback.md").exists())
        self.assertFalse((project / "MEMORY.md").exists())

    def test_recall_prints_marker_with_shared_and_project_indexes(self) -> None:
        self.assertEqual(
            self.run_mem("recall", "--cwd", str(self.cwd))[0], 0
        )
        self.assertEqual(self.run_mem("recall", "--cwd", str(self.cwd))[1], "")
        self.run_mem(
            "save",
            "--scope", "shared",
            "--type", "user",
            "--name", "prefers-small-diffs",
            "--desc", "偏好小改动",
            "--body", "偏好小改动。",
            "--cwd", str(self.cwd),
        )
        self.run_mem(
            "save",
            "--scope", "project",
            "--type", "reference",
            "--name", "design-doc",
            "--desc", "设计文档位置",
            "--body", "见内部链接。",
            "--cwd", str(self.cwd),
        )
        code, output = self.run_mem("recall", "--cwd", str(self.cwd))
        self.assertEqual(code, 0)
        self.assertTrue(output.startswith("[mem-recall]"))
        self.assertIn("prefers-small-diffs.md", output)
        self.assertIn("design-doc.md", output)

    def test_read_and_rm_round_trip(self) -> None:
        self.run_mem(
            "save",
            "--scope", "project",
            "--type", "project",
            "--name", "deadline",
            "--desc", "交付期限",
            "--body", "事实。\n\n**Why:** 影响排期。\n**How to apply:** 排期时核对。",
            "--cwd", str(self.cwd),
        )
        code, output = self.run_mem("read", "deadline", "--cwd", str(self.cwd))
        self.assertEqual(code, 0)
        self.assertIn("交付期限", output)
        code, output = self.run_mem("rm", "deadline", "--scope", "project", "--cwd", str(self.cwd))
        self.assertEqual(code, 0, output)
        project = mem.project_dir(self.cwd)
        self.assertFalse((project / "deadline.md").exists())
        self.assertNotIn("deadline.md", (project / "MEMORY.md").read_text(encoding="utf-8"))

    def test_project_key_encodes_absolute_path(self) -> None:
        self.assertEqual(
            mem.encode_project(Path("/Users/luis/demo")), "-Users-luis-demo"
        )


if __name__ == "__main__":
    unittest.main()
