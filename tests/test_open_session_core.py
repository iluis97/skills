import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "skills" / "zh-CN" / "workflow" / "agent-session" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import backends  # noqa: E402
import open_session as core  # noqa: E402
from backends.base import LaunchError, SessionResult  # noqa: E402


class FakeProvider:
    name = "fake"
    capabilities = frozenset({"visible"})
    options = {"flag": "测试选项"}
    reuse_option = None

    def __init__(self, name="fake", priority=50, delivery="delivered", error=None):
        self.name = name
        self.priority = priority
        self.delivery = delivery
        self.error = error
        self.calls = []

    def detect(self, env, which):
        return self.priority

    def open(self, request, dry_run):
        self.calls.append((request, dry_run))
        if self.error:
            raise self.error
        return SessionResult(
            provider=self.name,
            session=request.name,
            delivery=None if dry_run else self.delivery,
            placement=None if dry_run else "new",
            details={"dry_run": dry_run},
        )


def run_cli(argv):
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = core.main(argv)
    return code, stdout.getvalue(), stderr.getvalue()


class SelectionTests(unittest.TestCase):
    def test_auto_prefers_highest_priority(self) -> None:
        low = FakeProvider("low", priority=1)
        high = FakeProvider("high", priority=9)
        with patch.object(backends, "PROVIDERS", (low, high)):
            selected = backends.select_provider("auto", {}, lambda _: None)
        self.assertEqual(selected.name, "high")

    def test_auto_ties_by_registration_order(self) -> None:
        first = FakeProvider("first", priority=5)
        second = FakeProvider("second", priority=5)
        with patch.object(backends, "PROVIDERS", (first, second)):
            selected = backends.select_provider("auto", {}, lambda _: None)
        self.assertEqual(selected.name, "first")

    def test_explicit_selection_ignores_priority(self) -> None:
        low = FakeProvider("low", priority=1)
        high = FakeProvider("high", priority=9)
        with patch.object(backends, "PROVIDERS", (low, high)):
            selected = backends.select_provider("low", {}, lambda _: None)
        self.assertEqual(selected.name, "low")

    def test_unknown_backend_raises(self) -> None:
        with patch.object(backends, "PROVIDERS", (FakeProvider(),)):
            with self.assertRaises(LaunchError):
                backends.select_provider("missing", {}, lambda _: None)


class AgentTests(unittest.TestCase):
    def test_new_commands(self) -> None:
        self.assertEqual(core.agent_argv("pi"), ["pi"])
        self.assertEqual(core.agent_argv("codex"), ["codex"])
        self.assertEqual(core.agent_argv("claude"), ["claude"])

    def test_resume_commands(self) -> None:
        self.assertEqual(core.agent_argv("pi", resume=True), ["pi", "--continue"])
        self.assertEqual(
            core.agent_argv("codex", resume=True), ["codex", "resume", "--last"]
        )
        self.assertEqual(core.agent_argv("claude", resume=True), ["claude", "--continue"])

    def test_unknown_agent_defaults_to_its_name(self) -> None:
        self.assertEqual(core.agent_argv("other"), ["other"])

    def test_explicit_new_argv_overrides_defaults(self) -> None:
        self.assertEqual(
            core.agent_argv("other", new_argv=["other", "run"]),
            ["other", "run"],
        )

    def test_explicit_resume_argv_overrides_unknown_agent(self) -> None:
        self.assertEqual(
            core.agent_argv("other", resume=True, resume_argv=["other", "--resume"]),
            ["other", "--resume"],
        )

    def test_unknown_agent_resume_requires_explicit_argv(self) -> None:
        with self.assertRaises(ValueError) as caught:
            core.agent_argv("other", resume=True)
        self.assertIn("--resume-argv", str(caught.exception))


class NameTests(unittest.TestCase):
    def test_sanitize_name(self) -> None:
        self.assertEqual(core.sanitize_name(" Pi / Hello! "), "pi-hello")

    def test_sanitize_name_length(self) -> None:
        self.assertEqual(len(core.sanitize_name("a" * 50)), 32)

    def test_sanitize_name_empty_fallback(self) -> None:
        self.assertEqual(core.sanitize_name("!!!"), "agent-session")

    def test_default_name(self) -> None:
        now = datetime(2026, 12, 12, 13, 5, 7)
        self.assertEqual(
            core.default_name("pi", now, "a1b2"), "pi-1212-130507-a1b2"
        )

    def test_default_name_is_unique_without_suffix(self) -> None:
        now = datetime(2026, 12, 12, 13, 5, 7)
        self.assertNotEqual(core.default_name("pi", now), core.default_name("pi", now))

    def test_default_name_keeps_suffix_for_long_agent(self) -> None:
        now = datetime(2026, 12, 12, 13, 5, 7)
        name = core.default_name("a" * 50, now, "a1b2")
        self.assertEqual(len(name), 32)
        self.assertTrue(name.endswith("-a1b2"))


class OutputTests(unittest.TestCase):
    def test_new_placement(self) -> None:
        result = SessionResult(provider="fake", session="s1", placement="new")
        self.assertIn("隔离：新建", core.format_result(result))

    def test_existing_placement(self) -> None:
        result = SessionResult(provider="fake", session="s1", placement="existing")
        self.assertIn("隔离：复用现有", core.format_result(result))

    def test_state_wait_poll(self) -> None:
        result = SessionResult(
            provider="fake",
            state="working",
            wait="hc wait t1 --json",
            poll="hc get t1 --json",
        )
        text = core.format_result(result)
        self.assertIn("状态：working", text)
        self.assertIn("等待：hc wait t1 --json", text)
        self.assertIn("轮询：hc get t1 --json", text)


class CoreCliTests(unittest.TestCase):
    def test_fake_provider_runs_without_core_changes(self) -> None:
        fake = FakeProvider()
        with tempfile.TemporaryDirectory() as cwd, patch.object(
            backends, "PROVIDERS", (fake,)
        ):
            code, stdout, _ = run_cli(
                [
                    "--agent",
                    "pi",
                    "--task",
                    "hello",
                    "--cwd",
                    cwd,
                    "--backend",
                    fake.name,
                    "--option",
                    "flag=on",
                    "--json",
                ]
            )
        self.assertEqual(code, 0)
        payload = json.loads(stdout)
        self.assertEqual(payload["provider"], "fake")
        self.assertEqual(payload["delivery"], "delivered")
        self.assertEqual(payload["placement"], "new")
        request, dry_run = fake.calls[0]
        self.assertFalse(dry_run)
        self.assertEqual(request.agent_argv, ("pi",))
        self.assertEqual(request.task, "hello")
        self.assertEqual(Path(request.cwd).resolve(), Path(cwd).resolve())
        self.assertEqual(request.options, {"flag": "on"})

    def test_dry_run_is_forwarded(self) -> None:
        fake = FakeProvider()
        with patch.object(backends, "PROVIDERS", (fake,)):
            code, stdout, _ = run_cli(
                ["--agent", "pi", "--task", "hello", "--backend", "fake", "--dry-run", "--json"]
            )
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(stdout)["details"]["dry_run"])
        self.assertTrue(fake.calls[0][1])

    def test_unknown_option_returns_2(self) -> None:
        fake = FakeProvider()
        with patch.object(backends, "PROVIDERS", (fake,)):
            code, _, stderr = run_cli(
                ["--agent", "pi", "--backend", "fake", "--option", "nope=1"]
            )
        self.assertEqual(code, 2)
        self.assertIn("nope", stderr)
        self.assertEqual(fake.calls, [])

    def test_failed_delivery_returns_4(self) -> None:
        fake = FakeProvider(delivery="failed")
        with patch.object(backends, "PROVIDERS", (fake,)):
            code, _, _ = run_cli(["--agent", "pi", "--task", "hello", "--backend", "fake"])
        self.assertEqual(code, 4)

    def test_launch_error_returns_3(self) -> None:
        fake = FakeProvider(error=LaunchError("boom"))
        with patch.object(backends, "PROVIDERS", (fake,)):
            code, _, stderr = run_cli(["--agent", "pi", "--backend", "fake"])
        self.assertEqual(code, 3)
        self.assertIn("boom", stderr)

    def test_list_backends(self) -> None:
        fake = FakeProvider()
        with patch.object(backends, "PROVIDERS", (fake,)):
            code, stdout, _ = run_cli(["--list-backends", "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(stdout)
        self.assertEqual(payload[0]["name"], "fake")
        self.assertEqual(payload[0]["options"], {"flag": "测试选项"})
        self.assertIsNone(payload[0]["reuse_option"])

    def test_list_backends_text(self) -> None:
        fake = FakeProvider()
        with patch.object(backends, "PROVIDERS", (fake,)):
            code, stdout, _ = run_cli(["--list-backends"])
        self.assertEqual(code, 0)
        self.assertIn("fake", stdout)
        self.assertIn("flag（测试选项）", stdout)
        self.assertIn("复用目标：无", stdout)

    def test_custom_agent_and_argv_are_forwarded(self) -> None:
        fake = FakeProvider()
        with patch.object(backends, "PROVIDERS", (fake,)):
            code, _, _ = run_cli(
                [
                    "--agent",
                    "opencode",
                    "--argv",
                    "opencode",
                    "--argv",
                    "run",
                    "--task",
                    "hello",
                    "--backend",
                    "fake",
                ]
            )
        self.assertEqual(code, 0)
        request, _ = fake.calls[0]
        self.assertEqual(request.agent, "opencode")
        self.assertEqual(request.agent_argv, ("opencode", "run"))

    def test_resume_argv_requires_resume(self) -> None:
        fake = FakeProvider()
        with patch.object(backends, "PROVIDERS", (fake,)):
            code, _, stderr = run_cli(
                [
                    "--agent",
                    "other",
                    "--resume-argv",
                    "other",
                    "--backend",
                    "fake",
                ]
            )
        self.assertEqual(code, 2)
        self.assertIn("--resume", stderr)
        self.assertEqual(fake.calls, [])

    def test_unknown_agent_resume_without_argv_returns_2(self) -> None:
        fake = FakeProvider()
        with patch.object(backends, "PROVIDERS", (fake,)):
            code, _, stderr = run_cli(
                ["--agent", "other", "--resume", "--backend", "fake"]
            )
        self.assertEqual(code, 2)
        self.assertIn("--resume-argv", stderr)
        self.assertEqual(fake.calls, [])

    def test_resume_with_plain_argv_returns_2(self) -> None:
        fake = FakeProvider()
        with patch.object(backends, "PROVIDERS", (fake,)):
            code, _, stderr = run_cli(
                ["--agent", "other", "--resume", "--argv", "other", "--backend", "fake"]
            )
        self.assertEqual(code, 2)
        self.assertIn("--resume-argv", stderr)
        self.assertEqual(fake.calls, [])

    def test_agent_is_required_unless_listing(self) -> None:
        with self.assertRaises(SystemExit):
            run_cli([])


if __name__ == "__main__":
    unittest.main()
