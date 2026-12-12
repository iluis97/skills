import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]


def load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


mqtt = load("mqtt_paths", "skills/zh-CN/tools/mqtt/scripts/mqtt.py")
factory = load("factory_paths", "skills/zh-CN/workflow/agent-factory/scripts/factory.py")

sys.path.insert(0, str(REPO_ROOT / "skills/zh-CN/workflow/agent-session/scripts"))
import open_session  # noqa: E402


class RuntimePathTests(unittest.TestCase):
    def test_mqtt_defaults_follow_agent_data_home(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
            os.environ, {"AGENT_DATA_HOME": tmp}
        ):
            self.assertEqual(
                mqtt.default_config_path(),
                Path(tmp) / "config/mqtt/config.yaml",
            )
            self.assertEqual(mqtt.default_log_path(), Path(tmp) / "logs/mqtt")

    def test_factory_log_event_uses_explicit_log_home(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            args = SimpleNamespace(log_home=tmp)
            factory.log_event(args, "run-1", "plan")
            self.assertIn("plan", (Path(tmp) / "run-1.log").read_text(encoding="utf-8"))

    def test_factory_work_home_stays_under_explicit_home(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            args = SimpleNamespace(home=tmp, work_home=None)
            self.assertEqual(factory.work_home(args), Path(tmp).resolve() / "worktrees")

    def test_session_log_does_not_include_task_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "session.jsonl"
            args = SimpleNamespace(log=False, log_file=str(target))
            result = SimpleNamespace(
                provider="fake",
                session="session-1",
                placement="new",
                state="working",
                status=None,
                delivery="delivered",
                details={"dry_run": False},
            )
            open_session.write_log(args, result, "/repo")
            text = target.read_text(encoding="utf-8")
            self.assertIn("session-1", text)
            self.assertNotIn("任务正文", text)

    def test_session_default_log_follows_agent_data_home(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
            os.environ, {"AGENT_DATA_HOME": tmp}
        ):
            path = open_session.session_log_path(
                SimpleNamespace(log=False, log_file=None)
            )
            self.assertEqual(path.parent, Path(tmp) / "logs/agent-session")


if __name__ == "__main__":
    unittest.main()