import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "skills/zh-CN/productivity/work-log/scripts/check_records.py"
spec = importlib.util.spec_from_file_location("work_log_check", SCRIPT)
work_log_check = importlib.util.module_from_spec(spec)
sys.modules["work_log_check"] = work_log_check
spec.loader.exec_module(work_log_check)

VALID_RECORD = """# 工作总结 · 2026-12-28

## 001 · 完成演示

- 项目：示例
- 状态：已完成
- 开始时间：2026-12-28 09:00
- 结束时间：2026-12-28 10:00
- 预估工时：1 小时

### 工作内容

- 完成实现。

### 完成结果

功能通过验证。
"""


class WorkLogCheckTests(unittest.TestCase):
    def test_valid_record_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "2026-12-28.md"
            path.write_text(VALID_RECORD, encoding="utf-8")
            self.assertEqual(work_log_check.check_file(path), [])

    def test_title_date_must_match_filename(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "2026-12-29.md"
            path.write_text(VALID_RECORD, encoding="utf-8")
            errors = work_log_check.check_file(path)
            self.assertTrue(any("标题日期与文件名日期不一致" in error for error in errors))

    def test_required_fields_and_sections_are_checked(self) -> None:
        broken = VALID_RECORD.replace("- 项目：示例\n", "").replace("### 完成结果\n\n功能通过验证。\n", "")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "2026-12-28.md"
            path.write_text(broken, encoding="utf-8")
            errors = work_log_check.check_file(path)
            self.assertTrue(any("项目" in error for error in errors))
            self.assertTrue(any("完成结果" in error for error in errors))

    def test_duplicate_or_out_of_order_ids_fail(self) -> None:
        duplicate = VALID_RECORD + VALID_RECORD.split("# 工作总结 · 2026-12-28\n", 1)[1]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "2026-12-28.md"
            path.write_text(duplicate, encoding="utf-8")
            self.assertTrue(any("严格递增" in error for error in work_log_check.check_file(path)))

    def test_empty_daily_record_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "2026-12-28.md"
            path.write_text("\n", encoding="utf-8")
            self.assertTrue(any("不能为空" in error for error in work_log_check.check_file(path)))


if __name__ == "__main__":
    unittest.main()
