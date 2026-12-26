import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / "skills" / "zh-CN" / "workflow" / "agent-session" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from backends import hc, herdr, plain, rex, util  # noqa: E402
from backends.base import LaunchError, SessionRequest, delivery_from_sent  # noqa: E402


def make_request(**overrides):
    values = {
        "agent": "pi",
        "agent_argv": ("pi",),
        "task": "hello",
        "cwd": "/tmp/repo",
        "name": "pi-1",
        "resume": False,
        "focus": False,
        "options": {},
        "env": {},
    }
    values.update(overrides)
    return SessionRequest(**values)


class HerdrCommandTests(unittest.TestCase):
    def test_default_creates_new_space(self) -> None:
        args = herdr.build_herdr_launch(
            "herdr-app", ["pi"], "task", "/tmp/repo", "pi-1", None, False
        )
        self.assertEqual(args[:3], ["herdr-app", "do", "space.new"])
        self.assertNotIn("--space", args)
        self.assertEqual(args[args.index("--focus") + 1], "false")
        self.assertEqual(json.loads(args[args.index("--argv") + 1]), ["pi"])
        self.assertEqual(args[args.index("--task") + 1], "task")

    def test_explicit_space_reuses_existing(self) -> None:
        args = herdr.build_herdr_launch(
            "herdr-app", ["pi"], None, "/tmp/repo", "pi-1", "sp1", True
        )
        self.assertEqual(args[:3], ["herdr-app", "do", "tab.new"])
        self.assertEqual(args[args.index("--space") + 1], "sp1")
        self.assertEqual(args[args.index("--focus") + 1], "true")
        self.assertNotIn("--task", args)


class HerdrProviderTests(unittest.TestCase):
    def test_default_creates_new_space_and_delivers(self) -> None:
        request = make_request()
        with patch.object(
            herdr.shutil, "which", side_effect=lambda name: f"/bin/{name}"
        ), patch.object(
            herdr,
            "run_process",
            return_value=json.dumps({"space": "sp1", "tab": "tb1", "terminal": "t99"}),
        ) as run, patch.object(
            herdr,
            "confirm_hc_task",
            return_value=(True, {"status": {"state": "working"}}, "hello"),
        ):
            result = herdr.HerdrProvider().open(request, False)
        command = run.call_args.args[0]
        self.assertEqual(command[1:3], ["do", "space.new"])
        self.assertNotIn("--space", command)
        self.assertEqual(result.placement, "new")
        self.assertEqual(result.session, "space sp1, tab tb1, terminal t99")
        self.assertEqual(result.delivery, "delivered")
        self.assertEqual(result.status, "working")
        self.assertEqual(result.state, "working")
        self.assertIn("wait t99", result.wait)
        self.assertIn("get t99", result.poll)
        self.assertEqual(result.enter, "/bin/herdr-app do tab.select --id tb1")
        self.assertEqual(result.details["terminal"], "t99")

    def test_explicit_space_reuses_existing(self) -> None:
        request = make_request(options={"space": "sp1"})
        with patch.object(
            herdr.shutil, "which", side_effect=lambda name: f"/bin/{name}"
        ), patch.object(
            herdr,
            "run_process",
            return_value=json.dumps({"space": "sp1", "tab": "tb1", "terminal": "t99"}),
        ) as run, patch.object(
            herdr,
            "confirm_hc_task",
            return_value=(True, {"status": {"state": "working"}}, "hello"),
        ):
            result = herdr.HerdrProvider().open(request, False)
        command = run.call_args.args[0]
        self.assertEqual(command[1:3], ["do", "tab.new"])
        self.assertEqual(command[command.index("--space") + 1], "sp1")
        self.assertEqual(result.placement, "existing")
        self.assertEqual(result.state, "working")
        self.assertIn("wait t99", result.wait)
        self.assertIn("get t99", result.poll)
        self.assertEqual(result.enter, "/bin/herdr-app do tab.select --id tb1")

    def test_unexpected_space_fails(self) -> None:
        request = make_request(options={"space": "sp1"})
        with patch.object(
            herdr.shutil, "which", side_effect=lambda name: f"/bin/{name}"
        ), patch.object(
            herdr,
            "run_process",
            return_value=json.dumps({"space": "sp2", "tab": "tb1", "terminal": "t99"}),
        ):
            with self.assertRaises(LaunchError) as caught:
                herdr.HerdrProvider().open(request, False)
        self.assertIn("意外的 space", str(caught.exception))

    def test_new_space_failure_does_not_fall_back(self) -> None:
        with patch.object(
            herdr.shutil, "which", side_effect=lambda name: f"/bin/{name}"
        ), patch.object(
            herdr, "run_process", side_effect=LaunchError("boom")
        ) as run:
            with self.assertRaises(LaunchError):
                herdr.HerdrProvider().open(make_request(), False)
        self.assertEqual(run.call_args.args[0][1:3], ["do", "space.new"])

    def test_failed_delivery_keeps_screen_tail(self) -> None:
        request = make_request()
        with patch.object(
            herdr.shutil, "which", side_effect=lambda name: f"/bin/{name}"
        ), patch.object(
            herdr,
            "run_process",
            return_value=json.dumps({"space": "sp1", "tab": "tb1", "terminal": "t99"}),
        ), patch.object(
            herdr, "confirm_hc_task", return_value=(False, {}, "trust prompt")
        ):
            result = herdr.HerdrProvider().open(request, False)
        self.assertEqual(result.placement, "new")
        self.assertEqual(result.delivery, "failed")
        self.assertIn("trust prompt", result.screen_tail)

    def test_dry_run_does_not_execute(self) -> None:
        request = make_request()
        with patch.object(herdr.shutil, "which", return_value=None), patch.object(
            herdr, "run_process"
        ) as run:
            result = herdr.HerdrProvider().open(request, True)
        run.assert_not_called()
        self.assertEqual(result.command[:3], ["herdr-app", "do", "space.new"])
        self.assertEqual(result.placement, "new")
        self.assertIsNone(result.state)
        self.assertIsNone(result.wait)
        self.assertIsNone(result.poll)
        self.assertTrue(result.details["dry_run"])

    def test_missing_components_fail_before_launch(self) -> None:
        with patch.object(herdr.shutil, "which", return_value=None), patch.object(
            herdr, "run_process"
        ) as run:
            with self.assertRaises(LaunchError):
                herdr.HerdrProvider().open(make_request(), False)
        run.assert_not_called()

    def test_explicit_bin_wins_over_path(self) -> None:
        request = make_request(
            options={"space": "sp1", "bin": "/opt/herdr-app", "hc_bin": "/opt/hc"}
        )
        with patch.object(
            herdr.shutil, "which", side_effect=lambda name: f"/bin/{name}"
        ), patch.object(
            herdr,
            "run_process",
            return_value=json.dumps({"space": "sp1", "tab": "tb1", "terminal": "t99"}),
        ) as run, patch.object(
            herdr, "confirm_hc_task", return_value=(True, {}, "hello")
        ):
            herdr.HerdrProvider().open(request, False)
        self.assertEqual(run.call_args.args[0][0], "/opt/herdr-app")


class RexTests(unittest.TestCase):
    def test_new_command(self) -> None:
        args = rex.build_rex_new(
            "/bin/rex", ["pi"], "task", "/tmp/repo", "pi · pi-1"
        )
        self.assertEqual(args[:3], ["/bin/rex", "new", "pi · pi-1"])
        self.assertIn("--interactive", args)
        self.assertIn("--keep-open", args)
        self.assertIn("--json", args)
        self.assertIn("--", args)
        self.assertEqual(args[-1], "task")
        self.assertLess(args.index("--"), args.index("pi"))
        self.assertNotIn("-s", args)

    def test_reuse_command_with_session(self) -> None:
        args = rex.build_rex_launch(
            "/bin/rex", ["pi"], "task", "/tmp/repo", "pi · pi-1", False, "daily"
        )
        self.assertEqual(args[:3], ["/bin/rex", "run", "--keep-open"])
        self.assertEqual(args[args.index("-s") + 1], "daily")
        self.assertIn("--focus=false", args)
        self.assertEqual(args[-1], "task")

    def test_parse_block(self) -> None:
        self.assertEqual(rex.parse_rex_block("block:01a26876-4ab3"), "block:01a26876-4ab3")

    def test_missing_block(self) -> None:
        with self.assertRaises(LaunchError):
            rex.parse_rex_block("no block here")

    def test_confirmation_reads_screen(self) -> None:
        responses = iter(["", "只回复 OK"])
        with patch.object(
            rex, "run_process", side_effect=lambda _: next(responses)
        ), patch.object(rex.time, "sleep", return_value=None):
            sent, _ = rex.confirm_rex_task("/bin/rex", "block:1", "只回复 OK")
        self.assertTrue(sent)

    def test_default_creates_new_session(self) -> None:
        created = {
            "session_id": "session:1",
            "initial_windows": [{"block_ids": ["block:abc"]}],
        }
        request = make_request(options={"bin": "/bin/rex"})
        with patch.object(rex, "resolve_rex_bin", return_value="/bin/rex"), patch.object(
            rex, "run_process", return_value=json.dumps(created)
        ) as run, patch.object(rex, "confirm_rex_task", return_value=(True, "hello")):
            result = rex.RexProvider().open(request, False)
        command = run.call_args.args[0]
        self.assertEqual(command[:2], ["/bin/rex", "new"])
        self.assertNotIn("-s", command)
        self.assertEqual(result.placement, "new")
        self.assertEqual(result.session, "session:1, block:abc")
        self.assertEqual(result.details["block"], "block:abc")
        self.assertEqual(result.delivery, "delivered")
        self.assertEqual(result.state, "unknown")
        self.assertIsNone(result.wait)
        self.assertIn("program_status", result.poll)
        self.assertIn("block:abc", result.poll)
        self.assertEqual(result.enter, "/bin/rex focus -s session:1 block:abc")

    def test_new_session_failure_does_not_fall_back(self) -> None:
        request = make_request(options={"bin": "/bin/rex"})
        with patch.object(rex, "resolve_rex_bin", return_value="/bin/rex"), patch.object(
            rex, "run_process", side_effect=LaunchError("boom")
        ) as run:
            with self.assertRaises(LaunchError):
                rex.RexProvider().open(request, False)
        self.assertEqual(run.call_args.args[0][1], "new")

    def test_new_session_without_block_is_unconfirmed(self) -> None:
        created = {"session_id": "session:1"}
        request = make_request(options={"bin": "/bin/rex"})
        with patch.object(rex, "resolve_rex_bin", return_value="/bin/rex"), patch.object(
            rex, "run_process", return_value=json.dumps(created)
        ), patch.object(rex, "find_block_for_session", return_value=None), patch.object(
            rex, "confirm_rex_task"
        ) as confirm:
            result = rex.RexProvider().open(request, False)
        confirm.assert_not_called()
        self.assertEqual(result.placement, "new")
        self.assertEqual(result.delivery, "unconfirmed")
        self.assertEqual(result.session, "session:1")
        self.assertIsNone(result.poll)

    def test_provider_passes_session_option(self) -> None:
        request = make_request(options={"session": "daily", "bin": "/bin/rex"})
        with patch.object(rex, "resolve_rex_bin", return_value="/bin/rex"), patch.object(
            rex, "run_process", return_value="block:abc"
        ) as run, patch.object(rex, "confirm_rex_task", return_value=(True, "hello")):
            result = rex.RexProvider().open(request, False)
        command = run.call_args.args[0]
        self.assertEqual(command[command.index("-s") + 1], "daily")
        self.assertEqual(result.placement, "existing")
        self.assertEqual(result.session, "block:abc")
        self.assertEqual(result.delivery, "delivered")
        self.assertEqual(result.state, "unknown")
        self.assertIsNone(result.wait)
        self.assertIn("program_status", result.poll)
        self.assertIn("block:abc", result.poll)
        self.assertEqual(result.enter, "/bin/rex focus -s daily block:abc")

    def test_default_with_rex_block_still_creates_new_session(self) -> None:
        created = {
            "session_id": "session:1",
            "initial_windows": [{"block_ids": ["block:abc"]}],
        }
        request = make_request(
            options={"bin": "/bin/rex"}, env={"REX_BLOCK": "block:host"}
        )
        with patch.object(rex, "resolve_rex_bin", return_value="/bin/rex"), patch.object(
            rex, "run_process", return_value=json.dumps(created)
        ) as run, patch.object(rex, "confirm_rex_task", return_value=(True, "hello")):
            result = rex.RexProvider().open(request, False)
        self.assertEqual(run.call_args.args[0][1], "new")
        self.assertNotIn("-s", run.call_args.args[0])
        self.assertEqual(result.placement, "new")

    def test_host_session_resolves_and_reuses_existing_session(self) -> None:
        resolved = {
            "results": [
                {
                    "query": "block:host",
                    "status": "resolved",
                    "target": {
                        "kind": "session",
                        "session_id": "session:host",
                        "label": "main",
                    },
                }
            ]
        }
        responses = iter([json.dumps(resolved), "block:abc"])
        request = make_request(
            options={"host_session": "true", "bin": "/bin/rex"},
            env={"REX_BLOCK": "block:host"},
        )
        with patch.object(rex, "resolve_rex_bin", return_value="/bin/rex"), patch.object(
            rex, "run_process", side_effect=lambda _: next(responses)
        ) as run, patch.object(rex, "confirm_rex_task", return_value=(True, "hello")):
            result = rex.RexProvider().open(request, False)
        calls = [call.args[0] for call in run.call_args_list]
        self.assertEqual(calls[0][:3], ["/bin/rex", "api", "call"])
        self.assertEqual(calls[0][3], "target.resolve")
        self.assertEqual(
            json.loads(calls[0][4]),
            {"kinds": ["session"], "queries": ["block:host"]},
        )
        launch = calls[1]
        self.assertEqual(launch[:2], ["/bin/rex", "run"])
        self.assertEqual(launch[launch.index("-s") + 1], "session:host")
        self.assertEqual(result.placement, "existing")
        self.assertEqual(result.session, "block:abc")
        self.assertEqual(result.details["session"], "session:host")
        self.assertEqual(result.enter, "/bin/rex focus -s session:host block:abc")
        self.assertIn("session:host", result.poll)
        self.assertEqual(result.delivery, "delivered")

    def test_host_session_without_rex_block_fails_without_fallback(self) -> None:
        request = make_request(options={"host_session": "true", "bin": "/bin/rex"})
        with patch.object(rex, "resolve_rex_bin", return_value="/bin/rex"), patch.object(
            rex, "run_process"
        ) as run:
            with self.assertRaises(LaunchError) as caught:
                rex.RexProvider().open(request, False)
        self.assertIn("REX_BLOCK", str(caught.exception))
        run.assert_not_called()

    def test_unresolved_host_session_fails_without_fallback(self) -> None:
        resolved = {
            "results": [
                {"query": "block:host", "status": "not_found", "reason": "gone"}
            ]
        }
        request = make_request(
            options={"host_session": "true", "bin": "/bin/rex"},
            env={"REX_BLOCK": "block:host"},
        )
        with patch.object(rex, "resolve_rex_bin", return_value="/bin/rex"), patch.object(
            rex, "run_process", return_value=json.dumps(resolved)
        ) as run:
            with self.assertRaises(LaunchError) as caught:
                rex.RexProvider().open(request, False)
        self.assertEqual(run.call_count, 1)
        self.assertIn("not_found", str(caught.exception))
        self.assertIn("--option session", str(caught.exception))

    def test_host_session_and_session_option_conflict(self) -> None:
        request = make_request(
            options={"session": "daily", "host_session": "true", "bin": "/bin/rex"},
            env={"REX_BLOCK": "block:host"},
        )
        with patch.object(rex, "resolve_rex_bin", return_value="/bin/rex"), patch.object(
            rex, "run_process"
        ) as run:
            with self.assertRaises(LaunchError) as caught:
                rex.RexProvider().open(request, False)
        self.assertIn("不能同时指定", str(caught.exception))
        run.assert_not_called()

    def test_invalid_host_session_value_fails(self) -> None:
        request = make_request(
            options={"host_session": "maybe", "bin": "/bin/rex"},
            env={"REX_BLOCK": "block:host"},
        )
        with patch.object(rex, "resolve_rex_bin", return_value="/bin/rex"), patch.object(
            rex, "run_process"
        ) as run:
            with self.assertRaises(LaunchError) as caught:
                rex.RexProvider().open(request, False)
        self.assertIn("host_session", str(caught.exception))
        run.assert_not_called()

    def test_host_session_dry_run_resolves_plan_only(self) -> None:
        resolved = {
            "results": [
                {
                    "status": "resolved",
                    "target": {"kind": "session", "session_id": "session:host"},
                }
            ]
        }
        request = make_request(
            options={"host_session": "true", "bin": "/bin/rex"},
            env={"REX_BLOCK": "block:host"},
        )
        with patch.object(rex, "resolve_rex_bin", return_value="/bin/rex"), patch.object(
            rex, "run_process", return_value=json.dumps(resolved)
        ) as run:
            result = rex.RexProvider().open(request, True)
        self.assertEqual(run.call_count, 1)
        self.assertEqual(result.command[:2], ["/bin/rex", "run"])
        self.assertEqual(result.command[result.command.index("-s") + 1], "session:host")
        self.assertEqual(result.placement, "existing")
        self.assertTrue(result.details["dry_run"])

    def test_ambiguous_existing_session_adds_hint(self) -> None:
        request = make_request(options={"session": "daily", "bin": "/bin/rex"})
        with patch.object(rex, "resolve_rex_bin", return_value="/bin/rex"), patch.object(
            rex,
            "run_process",
            side_effect=LaunchError("session target is ambiguous"),
        ):
            with self.assertRaises(LaunchError) as caught:
                rex.RexProvider().open(request, False)
        self.assertIn("--option session", str(caught.exception))

    def test_remote_control_error_adds_hint(self) -> None:
        request = make_request(options={"bin": "/bin/rex"})
        with patch.object(rex, "resolve_rex_bin", return_value="/bin/rex"), patch.object(
            rex,
            "run_process",
            side_effect=LaunchError("Rex.app is not accepting actions"),
        ):
            with self.assertRaises(LaunchError) as caught:
                rex.RexProvider().open(request, False)
        self.assertIn("Remote Control", str(caught.exception))


class HcTests(unittest.TestCase):
    def test_command(self) -> None:
        args = hc.build_hc_launch(["pi"], "task", "/tmp/repo", "pi-1")
        self.assertIn("--bg", args)
        self.assertIn("--outlive-parent", args)
        self.assertIn("--no-notify", args)
        self.assertEqual(args[args.index("--name") + 1], "pi-1")
        self.assertEqual(args[-1], "task")

    def test_provider_launch_and_delivery(self) -> None:
        with patch.object(hc.shutil, "which", return_value="/bin/hc"), patch.object(
            hc, "run_process"
        ), patch.object(
            hc,
            "confirm_hc_task",
            return_value=(True, {"status": {"state": "working"}, "address": "t1"}, "hello"),
        ):
            result = hc.HcProvider().open(make_request(), False)
        self.assertEqual(result.session, "pi-1")
        self.assertEqual(result.enter, "/bin/hc attach pi-1")
        self.assertEqual(result.placement, "new")
        self.assertEqual(result.delivery, "delivered")
        self.assertEqual(result.status, "working")
        self.assertEqual(result.state, "working")
        self.assertIn("wait pi-1", result.wait)
        self.assertIn("get pi-1", result.poll)

    def test_name_taken_is_actionable(self) -> None:
        with patch.object(hc.shutil, "which", return_value="/bin/hc"), patch.object(
            hc,
            "run_process",
            side_effect=LaunchError('{"error":{"kind":"name_taken"}}'),
        ):
            with self.assertRaises(LaunchError) as caught:
                hc.HcProvider().open(make_request(), False)
        self.assertIn("已被占用", str(caught.exception))
        self.assertIn("name_taken", str(caught.exception))

    def test_dry_run_does_not_execute(self) -> None:
        with patch.object(hc.shutil, "which", return_value=None), patch.object(
            hc, "run_process"
        ) as run:
            result = hc.HcProvider().open(make_request(), True)
        run.assert_not_called()
        self.assertEqual(result.command[:2], ["hc", "run"])
        self.assertEqual(result.placement, "new")
        self.assertIsNone(result.wait)
        self.assertIsNone(result.poll)


class PlainTests(unittest.TestCase):
    def test_command_quotes_values(self) -> None:
        command = plain.build_plain_command(["pi"], "hello world", "/tmp/repo dir")
        self.assertTrue(command.startswith("cd "))
        self.assertIn("hello world", command)
        self.assertIn("pi", command)

    def test_provider_returns_command_only(self) -> None:
        result = plain.PlainProvider().open(make_request(), False)
        self.assertTrue(result.details["command_only"])
        self.assertIsNone(result.placement)
        self.assertIsNone(result.state)
        self.assertIsNone(result.wait)
        self.assertIsNone(result.poll)
        self.assertIn("cd /tmp/repo", result.command)


class UtilityTests(unittest.TestCase):
    def test_json_with_log_prefix(self) -> None:
        value = util.parse_json_output('starting\n{"terminal": "t1"}')
        self.assertEqual(value, {"terminal": "t1"})

    def test_empty_json_fails(self) -> None:
        with self.assertRaises(LaunchError):
            util.parse_json_output("")

    def test_task_fragment_uses_first_line(self) -> None:
        self.assertEqual(util.task_fragment("  只回复 OK\n第二行"), "只回复 OK")

    def test_delivery_mapping(self) -> None:
        self.assertEqual(delivery_from_sent(True), "delivered")
        self.assertEqual(delivery_from_sent(False), "failed")
        self.assertEqual(delivery_from_sent(None), "unconfirmed")

    def test_hc_attach_command(self) -> None:
        self.assertEqual(
            util.hc_attach_command("/bin/hc", "a b"),
            "/bin/hc attach 'a b'",
        )

    def test_hc_wait_command(self) -> None:
        self.assertEqual(
            util.hc_wait_command("/bin/hc", "t1"),
            "/bin/hc wait t1 --json --timeout 180",
        )

    def test_hc_poll_command(self) -> None:
        self.assertEqual(
            util.hc_poll_command("/bin/hc", "t1"),
            "/bin/hc get t1 --json",
        )

    def test_rex_poll_command(self) -> None:
        command = util.rex_poll_command("/bin/rex", "session:1", "block:abc")
        self.assertIn("program_status", command)
        self.assertIn("session:1", command)
        self.assertIn("block:abc", command)

    def test_herdr_focus_command_prefers_tab(self) -> None:
        self.assertEqual(
            util.herdr_focus_command("/bin/herdr-app", "t1", "tb1"),
            "/bin/herdr-app do tab.select --id tb1",
        )
        self.assertEqual(
            util.herdr_focus_command("/bin/herdr-app", "t1"),
            "/bin/herdr-app do agent.focus --terminal t1",
        )

    def test_rex_focus_command(self) -> None:
        self.assertEqual(
            util.rex_focus_command("/bin/rex", "session:1", "block:abc"),
            "/bin/rex focus -s session:1 block:abc",
        )

    def test_hc_reports_false_immediately(self) -> None:
        state = json.dumps({"first_message": {"sent": False}})
        with patch.object(util, "run_process", side_effect=[state, "trust prompt"]):
            sent, _, screen = util.confirm_hc_task("/bin/hc", "t1", "hello")
        self.assertFalse(sent)
        self.assertIn("trust prompt", screen)

    def test_hc_confirms_from_screen(self) -> None:
        state = json.dumps({"turn": 1})
        with patch.object(
            util, "run_process", side_effect=[state, "hello"]
        ), patch.object(util.time, "sleep", return_value=None):
            sent, _, _ = util.confirm_hc_task("/bin/hc", "t1", "hello")
        self.assertTrue(sent)

    def test_hc_unconfirmed_after_timeout(self) -> None:
        state = json.dumps({"turn": 0})
        with patch.object(
            util, "run_process", side_effect=[state, "", state, ""]
        ), patch.object(util.time, "sleep", return_value=None):
            sent, _, _ = util.confirm_hc_task("/bin/hc", "t1", "hello", timeout=0)
        self.assertIsNone(sent)


if __name__ == "__main__":
    unittest.main()