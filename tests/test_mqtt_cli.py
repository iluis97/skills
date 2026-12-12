import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "skills/zh-CN/tools/mqtt/scripts/mqtt.py"

spec = importlib.util.spec_from_file_location("mqtt_skill", SCRIPT)
mqtt_skill = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mqtt_skill)


def connection_args(**overrides):
    values = {
        "env": None,
        "host": "broker.local",
        "port": None,
        "username": None,
        "tls": None,
        "ca_file": None,
        "client_id": None,
        "keepalive": None,
        "source": None,
        "target": None,
        "source_env": None,
        "dest_env": None,
        "topic": None,
        "qos": None,
        "dest_topic": None,
        "source_qos": None,
        "dest_qos": None,
        "dest_retain": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class MqttParserTests(unittest.TestCase):
    def parse(self, *argv):
        return mqtt_skill.parser().parse_args(list(argv))

    def test_publish_allows_direct_broker(self) -> None:
        args = self.parse("publish", "--host", "broker.local", "--topic", "a/b", "--message", "hi")
        self.assertEqual(args.env, None)
        self.assertEqual(args.host, "broker.local")
        self.assertEqual(args.topic, "a/b")

    def test_subscribe_accepts_repeated_topics_and_jsonl(self) -> None:
        args = self.parse("subscribe", "--env", "test", "--topic", "a/+", "--topic", "b/#", "--format", "jsonl")
        self.assertEqual(args.topic, ["a/+", "b/#"])
        self.assertEqual(args.format, "jsonl")
        self.assertIsNone(args.qos)

    def test_subscribe_accepts_named_source(self) -> None:
        args = self.parse("subscribe", "--source", "prod-sensors", "--count", "3")
        self.assertEqual(args.source, "prod-sensors")
        self.assertIsNone(args.topic)
        self.assertIsNone(args.qos)

    def test_relay_defaults_to_jsonl(self) -> None:
        args = self.parse(
            "relay",
            "--source-host", "source.local",
            "--topic", "sensors/#",
            "--dest-host", "dest.local",
        )
        self.assertEqual(args.format, "jsonl")
        self.assertEqual(args.topic, ["sensors/#"])
        self.assertEqual(args.source_host, "source.local")
        self.assertEqual(args.dest_host, "dest.local")

    def test_relay_accepts_named_source_and_target(self) -> None:
        args = self.parse("relay", "--source", "prod-sensors", "--target", "test-sink")
        self.assertEqual(args.source, "prod-sensors")
        self.assertEqual(args.target, "test-sink")
        self.assertIsNone(args.topic)


class MqttConnectionTests(unittest.TestCase):
    def test_direct_connection(self) -> None:
        connection = mqtt_skill.connection_from_args({}, connection_args())
        self.assertEqual(connection.host, "broker.local")
        self.assertEqual(connection.port, 1883)
        self.assertFalse(connection.tls_enabled)

    def test_environment_connection_reads_password(self) -> None:
        config = {
            "environments": {
                "test": {
                    "broker": {
                        "host": "env.local",
                        "port": 1884,
                        "username": "user",
                        "password": "secret",
                    }
                }
            },
            "recipients": {},
        }
        args = connection_args(env="test", host=None, port=None)
        connection = mqtt_skill.connection_from_args(config, args)
        self.assertEqual(connection.host, "env.local")
        self.assertEqual(connection.port, 1884)
        self.assertEqual(connection.username, "user")
        self.assertEqual(connection.password, "secret")

    def test_password_env_is_rejected(self) -> None:
        config = {
            "environments": {
                "test": {
                    "broker": {
                        "host": "env.local",
                        "username": "user",
                        "password_env": "MQTT_TEST_PASSWORD",
                    }
                }
            },
            "recipients": {},
        }
        args = connection_args(env="test", host=None)
        with self.assertRaises(mqtt_skill.ConfigError):
            mqtt_skill.connection_from_args(config, args)

    def test_missing_host_fails(self) -> None:
        with self.assertRaises(mqtt_skill.ConfigError):
            mqtt_skill.connection_from_args({}, connection_args(host=None))

    def test_environments_use_independent_passwords(self) -> None:
        config = {
            "environments": {
                "test": {
                    "broker": {
                        "host": "test.local",
                        "username": "test-user",
                        "password": "test-secret",
                    }
                },
                "prod": {
                    "broker": {
                        "host": "prod.local",
                        "username": "prod-user",
                        "password": "prod-secret",
                    }
                },
            },
            "recipients": {},
        }
        test_connection = mqtt_skill.connection_from_args(
            config, connection_args(env="test", host=None)
        )
        prod_connection = mqtt_skill.connection_from_args(
            config, connection_args(env="prod", host=None)
        )
        self.assertEqual(test_connection.password, "test-secret")
        self.assertEqual(prod_connection.password, "prod-secret")

    def test_ca_file_implies_tls(self) -> None:
        connection = mqtt_skill.connection_from_args({}, connection_args(ca_file="/tmp/ca.pem"))
        self.assertTrue(connection.tls_enabled)

    def test_no_tls_with_ca_file_fails(self) -> None:
        with self.assertRaises(mqtt_skill.ConfigError):
            mqtt_skill.connection_from_args(
                {}, connection_args(ca_file="/tmp/ca.pem", tls=False)
            )


class MqttConfigTests(unittest.TestCase):
    def config(self):
        return {
            "environments": {
                "prod": {"broker": {"host": "prod.local"}},
                "test": {"broker": {"host": "test.local"}},
            },
            "recipients": {},
            "sources": {
                "prod-sensors": {
                    "environment": "prod",
                    "topics": ["sensors/#"],
                    "qos": 1,
                }
            },
            "targets": {
                "test-sink": {
                    "environment": "test",
                    "topic": "sink/messages",
                    "qos": 0,
                    "retain": False,
                }
            },
        }

    def test_named_source_and_target_resolution(self) -> None:
        args = connection_args(source="prod-sensors", target="test-sink")
        source_env, topics, qos = mqtt_skill.relay_source(self.config(), args)
        self.assertEqual(source_env, "prod")
        self.assertEqual(topics, ["sensors/#"])
        self.assertEqual(qos, 1)
        target_env, topic, target_qos, retain = mqtt_skill.relay_target(self.config(), args)
        self.assertEqual(target_env, "test")
        self.assertEqual(topic, "sink/messages")
        self.assertEqual(target_qos, 0)
        self.assertFalse(retain)

    def test_subscribe_reuses_named_source(self) -> None:
        args = connection_args(source="prod-sensors")
        source_env, topics, qos = mqtt_skill.subscribe_source(self.config(), args)
        self.assertEqual(source_env, "prod")
        self.assertEqual(topics, ["sensors/#"])
        self.assertEqual(qos, 1)

    def test_subscribe_cli_topic_and_qos_override_named_source(self) -> None:
        args = connection_args(source="prod-sensors", topic=["override/#"], qos=2)
        _, topics, qos = mqtt_skill.subscribe_source(self.config(), args)
        self.assertEqual(topics, ["override/#"])
        self.assertEqual(qos, 2)

    def test_subscribe_direct_defaults_to_qos_zero(self) -> None:
        args = connection_args(topic=["a/#"])
        source_env, topics, qos = mqtt_skill.subscribe_source(self.config(), args)
        self.assertIsNone(source_env)
        self.assertEqual(topics, ["a/#"])
        self.assertEqual(qos, 0)

    def test_cli_source_topic_overrides_named_source(self) -> None:
        args = connection_args(
            source="prod-sensors",
            topic=["override/#"],
            source_qos=2,
        )
        _, topics, qos = mqtt_skill.relay_source(self.config(), args)
        self.assertEqual(topics, ["override/#"])
        self.assertEqual(qos, 2)

    def test_target_without_topic_preserves_source_topic(self) -> None:
        config = self.config()
        config["targets"]["passthrough"] = {"environment": "test"}
        args = connection_args(target="passthrough")
        _, topic, qos, retain = mqtt_skill.relay_target(config, args)
        self.assertIsNone(topic)
        self.assertIsNone(qos)
        self.assertIsNone(retain)

    def test_update_source_and_target(self) -> None:
        config = self.config()
        mqtt_skill.update_source(
            config,
            SimpleNamespace(name="new-source", environment="prod", topic=["a/#"], qos=2),
        )
        self.assertEqual(config["sources"]["new-source"]["qos"], 2)
        mqtt_skill.update_target(
            config,
            SimpleNamespace(name="new-target", environment="test", topic=None, qos=None, retain=True),
        )
        self.assertEqual(config["targets"]["new-target"]["retain"], True)

    def test_update_source_requires_topic(self) -> None:
        with self.assertRaises(mqtt_skill.ConfigError):
            mqtt_skill.update_source(
                self.config(),
                SimpleNamespace(name="bad", environment="prod", topic=None, qos=None),
            )

    def test_update_target_rejects_unknown_environment(self) -> None:
        with self.assertRaises(mqtt_skill.ConfigError):
            mqtt_skill.update_target(
                self.config(),
                SimpleNamespace(name="bad", environment="missing", topic="a", qos=None, retain=None),
            )


class MqttTopicTests(unittest.TestCase):
    def test_publish_topic_rejects_wildcards(self) -> None:
        for topic in ("a/+", "a/#", "a\x00b", ""):
            with self.subTest(topic=topic):
                with self.assertRaises(mqtt_skill.ConfigError):
                    mqtt_skill.validate_publish_topic(topic)

    def test_subscribe_filter_accepts_wildcards(self) -> None:
        for topic in ("a/+/b", "a/#", "#", "+"):
            mqtt_skill.validate_subscribe_filter(topic)

    def test_subscribe_filter_rejects_bad_placement(self) -> None:
        for topic in ("a/#/b", "a+", "", "a\x00b"):
            with self.subTest(topic=topic):
                with self.assertRaises(mqtt_skill.ConfigError):
                    mqtt_skill.validate_subscribe_filter(topic)

    def test_topic_matching(self) -> None:
        self.assertTrue(mqtt_skill.topic_matches("a/#", "a/b"))
        self.assertTrue(mqtt_skill.topic_matches("a/+", "a/b"))
        self.assertFalse(mqtt_skill.topic_matches("a/+", "a"))
        self.assertFalse(mqtt_skill.topic_matches("a/b", "a/c"))


class MqttFormattingTests(unittest.TestCase):
    def test_received_text(self) -> None:
        line = mqtt_skill.format_received("a/b", b"hello", 1, False, "text")
        self.assertIn("topic=a/b", line)
        self.assertIn("encoding=utf-8", line)
        self.assertTrue(line.endswith("hello"))

    def test_received_jsonl(self) -> None:
        line = mqtt_skill.format_received("a/b", b"hello", 1, True, "jsonl")
        data = json.loads(line)
        self.assertEqual(data["topic"], "a/b")
        self.assertEqual(data["qos"], 1)
        self.assertTrue(data["retain"])
        self.assertEqual(data["payload"], "hello")
        self.assertEqual(data["encoding"], "utf-8")

    def test_received_binary_uses_base64(self) -> None:
        line = mqtt_skill.format_received("a/b", b"\x00\xff", 0, False, "jsonl")
        data = json.loads(line)
        self.assertEqual(data["encoding"], "base64")
        self.assertEqual(data["payload"], "AP8=")

    def test_relay_jsonl_metadata_only_by_default(self) -> None:
        line = mqtt_skill.format_relay_event(
            {"event": "forwarded", "source_topic": "a", "dest_topic": "b", "qos": 1, "retain": False, "bytes": 3},
            "jsonl",
        )
        data = json.loads(line)
        self.assertEqual(data["event"], "forwarded")
        self.assertNotIn("payload", data)

    def test_relay_jsonl_can_log_payload(self) -> None:
        line = mqtt_skill.format_relay_event(
            {"event": "forwarded", "source_topic": "a", "dest_topic": "b", "bytes": 2, "payload": b"\xff\x00"},
            "jsonl",
            True,
        )
        data = json.loads(line)
        self.assertEqual(data["encoding"], "base64")
        self.assertEqual(data["payload"], "/wA=")


class MqttHelpTests(unittest.TestCase):
    def test_help_works_without_optional_dependencies(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--help"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("relay", result.stdout)


if __name__ == "__main__":
    unittest.main()