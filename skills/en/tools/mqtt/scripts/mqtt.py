#!/usr/bin/env python3
"""Manage MQTT environments, subscribe, publish, and forward messages between Brokers."""

import argparse
import base64
import json
import os
import queue
import ssl
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

def agent_data_root() -> Path:
    return Path(os.environ.get("AGENT_DATA_HOME", "~/agent-data")).expanduser()


def default_config_path() -> Path:
    return agent_data_root() / "config" / "mqtt" / "config.yaml"


def default_log_path() -> Path:
    return agent_data_root() / "logs" / "mqtt"


QUEUE_SIZE = 1000


class ConfigError(Exception):
    pass


@dataclass
class Connection:
    label: str
    host: str
    port: int
    username: Optional[str] = None
    password: Optional[str] = None
    tls_enabled: bool = False
    ca_file: Optional[str] = None
    client_id: Optional[str] = None
    keepalive: int = 30


def require_yaml():
    try:
        import yaml
    except ImportError as exc:
        raise ConfigError("PyYAML is missing; install the skill package's scripts/requirements.txt") from exc
    return yaml


def require_paho():
    try:
        import paho.mqtt.client as mqtt
    except ImportError as exc:
        raise ConfigError("paho-mqtt is missing; install the skill package's scripts/requirements.txt") from exc
    return mqtt


def load_config(path):
    # A missing file is allowed for the initial configuration; direct mode does not require a config file and does not force PyYAML installation.
    if not path.exists():
        return {"version": 1, "environments": {}, "recipients": {}, "sources": {}, "targets": {}}
    yaml = require_yaml()
    with path.open("r", encoding="utf-8") as stream:
        try:
            config = yaml.safe_load(stream)
        except yaml.YAMLError as exc:
            raise ConfigError(f"Invalid YAML in configuration file: {exc}") from exc
    if not isinstance(config, dict) or config.get("version") != 1:
        raise ConfigError("The configuration file must be a YAML object with version 1")
    for key in ("environments", "recipients", "sources", "targets"):
        if key not in config:
            config[key] = {}
        if not isinstance(config[key], dict):
            raise ConfigError(f"{key} must be a mapping")
    return config


def save_config(path, config):
    yaml = require_yaml()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write a temporary file in the same directory first, then replace the target, to avoid corrupting the original configuration if the write fails.
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temp_path = Path(stream.name)
            yaml.safe_dump(config, stream, allow_unicode=True, sort_keys=False)
        os.replace(temp_path, path)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def write_log(path, args, status):
    if path is None:
        return
    path = Path(path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
        "skill": "mqtt",
        "action": args.action,
        "command": getattr(args, "command", None),
        "status": status,
    }
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(entry, ensure_ascii=False) + "\n")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def mapping(value, label):
    if not isinstance(value, dict):
        raise ConfigError(f"{label} must be a mapping")
    return value


def entry(config, section, name):
    value = config[section].get(name)
    if value is None:
        raise ConfigError(f"{section} configuration not found: {name}")
    return mapping(value, name)


def redact(value):
    # Manually edited configurations may contain plaintext credentials, which must not be echoed when viewing either.
    if isinstance(value, dict):
        return {key: ("***" if str(key).lower() in ("password", "token", "secret") else redact(item)) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def update_environment(config, args):
    env = mapping(config["environments"].setdefault(args.name, {}), args.name)
    broker = mapping(env.setdefault("broker", {}), "broker")
    defaults = mapping(env.setdefault("defaults", {}), "defaults")
    tls = mapping(broker.setdefault("tls", {}), "tls")
    for key in ("host", "port", "username"):
        value = getattr(args, key)
        if value is not None:
            broker[key] = value
    for key in ("qos", "retain", "topic"):
        value = getattr(args, key)
        if value is not None:
            defaults[key] = value
    if args.tls is not None:
        tls["enabled"] = args.tls
    if args.ca_file is not None:
        tls["ca_file"] = args.ca_file
    if not broker.get("host"):
        raise ConfigError("Adding an environment requires --host")
    broker.setdefault("port", 1883)
    tls.setdefault("enabled", False)


def update_recipient(config, args):
    recipient = mapping(config["recipients"].setdefault(args.name, {}), args.name)
    for key in ("environment", "topic", "ip"):
        value = getattr(args, key)
        if value is not None:
            recipient[key] = value
    if not recipient.get("environment") or not recipient.get("topic"):
        raise ConfigError("Adding a recipient requires --environment and --topic")
    entry(config, "environments", recipient["environment"])


def update_source(config, args):
    source = mapping(config["sources"].setdefault(args.name, {}), args.name)
    if args.environment is not None:
        source["environment"] = args.environment
    if args.topic:
        source["topics"] = list(args.topic)
        source.pop("topic", None)
    if args.qos is not None:
        source["qos"] = args.qos
    # Compatible with the legacy single topic form.
    if "topics" not in source and source.get("topic"):
        source["topics"] = [source.pop("topic")]
    if not source.get("environment") or not source.get("topics"):
        raise ConfigError("Adding a source requires --environment and at least one --topic")
    entry(config, "environments", source["environment"])
    for topic in source["topics"]:
        validate_subscribe_filter(topic)
    qos = source.setdefault("qos", 0)
    if type(qos) is not int or qos not in (0, 1, 2):
        raise ConfigError("source QoS must be 0, 1, or 2")


def update_target(config, args):
    target = mapping(config["targets"].setdefault(args.name, {}), args.name)
    for key in ("environment", "topic", "qos"):
        value = getattr(args, key)
        if value is not None:
            target[key] = value
    if args.retain is not None:
        target["retain"] = args.retain
    if not target.get("environment"):
        raise ConfigError("Adding a target requires --environment")
    entry(config, "environments", target["environment"])
    if target.get("topic") is not None:
        validate_publish_topic(target["topic"])
    qos = target.get("qos")
    if qos is not None and (type(qos) is not int or qos not in (0, 1, 2)):
        raise ConfigError("target QoS must be 0, 1, or 2")
    if "retain" in target and type(target["retain"]) is not bool:
        raise ConfigError("target retain must be a boolean")


def add_connection_args(parser, prefix="", env_help="Use a saved environment"):
    dash = prefix.replace("_", "-")
    parser.add_argument(f"--{dash}env", dest=f"{prefix}env", help=env_help)
    parser.add_argument(f"--{dash}host", dest=f"{prefix}host", help="Broker address; when given, an environment is not required")
    parser.add_argument(f"--{dash}port", dest=f"{prefix}port", type=int, help="Broker port, default 1883")
    parser.add_argument(f"--{dash}username", dest=f"{prefix}username")
    parser.add_argument(f"--{dash}tls", dest=f"{prefix}tls", action=argparse.BooleanOptionalAction, default=None)
    parser.add_argument(f"--{dash}ca-file", dest=f"{prefix}ca_file")
    parser.add_argument(f"--{dash}client-id", dest=f"{prefix}client_id")
    parser.add_argument(f"--{dash}keepalive", dest=f"{prefix}keepalive", type=int, help="Default 30 seconds")


def connection_from_args(config, args, prefix="", env_name=None):
    dash = prefix.replace("_", "-")
    if env_name is None:
        env_name = getattr(args, f"{prefix}env")
    host = getattr(args, f"{prefix}host")
    port = getattr(args, f"{prefix}port")
    username = getattr(args, f"{prefix}username")
    tls_flag = getattr(args, f"{prefix}tls")
    ca_file = getattr(args, f"{prefix}ca_file")
    client_id = getattr(args, f"{prefix}client_id")
    keepalive = getattr(args, f"{prefix}keepalive")
    password = None

    if env_name:
        env = entry(config, "environments", env_name)
        broker = mapping(env.get("broker"), "broker")
        if "password_env" in broker:
            raise ConfigError("Configuration no longer supports password_env; write the password to broker.password instead")
        host = host if host is not None else broker.get("host")
        port = port if port is not None else broker.get("port", 1883)
        username = username if username is not None else broker.get("username")
        password = broker.get("password")
        tls = mapping(broker.get("tls", {}), "tls")
        tls_enabled = tls_flag if tls_flag is not None else tls.get("enabled", False)
        ca_file = ca_file if ca_file is not None else tls.get("ca_file")
        client_id = client_id if client_id is not None else broker.get("client_id")
        keepalive = keepalive if keepalive is not None else broker.get("keepalive", 30)
        label = f"environment={env_name}"
    else:
        if not host:
            raise ConfigError(f"Please specify --{dash}env or --{dash}host")
        port = 1883 if port is None else port
        keepalive = 30 if keepalive is None else keepalive
        tls_enabled = bool(tls_flag)
        label = f"direct={host}"

    if ca_file and tls_flag is False:
        raise ConfigError(f"When specifying a CA certificate, --no-{dash}tls cannot be used")
    if ca_file and tls_flag is None and not tls_enabled:
        tls_enabled = True
    if not isinstance(host, str) or not host.strip():
        raise ConfigError("Broker address cannot be empty")
    if type(port) is not int or not 1 <= port <= 65535:
        raise ConfigError("Port must be an integer from 1 to 65535")
    if type(tls_enabled) is not bool:
        raise ConfigError("TLS switch must be a boolean")
    if type(keepalive) is not int or keepalive <= 0:
        raise ConfigError("keepalive must be a positive integer")
    if username is not None and not isinstance(username, str):
        raise ConfigError("Username must be a string")
    if client_id is not None and not isinstance(client_id, str):
        raise ConfigError("client id must be a string")
    if password is not None and not isinstance(password, str):
        raise ConfigError("Password must be a string")
    if password is not None and not username:
        raise ConfigError("Username must be configured when using a password")
    return Connection(
        label=label,
        host=host.strip(),
        port=port,
        username=username,
        password=password,
        tls_enabled=tls_enabled,
        ca_file=ca_file,
        client_id=client_id,
        keepalive=keepalive,
    )


def validate_publish_topic(topic):
    if not isinstance(topic, str) or not topic or "+" in topic or "#" in topic or "\x00" in topic:
        raise ConfigError("Publish topic cannot be empty and cannot contain wildcards or null characters")


def validate_subscribe_filter(topic):
    if not isinstance(topic, str) or not topic or "\x00" in topic:
        raise ConfigError("Subscribe topic cannot be empty")
    levels = topic.split("/")
    for index, level in enumerate(levels):
        if "#" in level:
            if level != "#" or index != len(levels) - 1:
                raise ConfigError(f"Invalid subscription filter: {topic}")
        if "+" in level and level != "+":
            raise ConfigError(f"Invalid subscription filter: {topic}")


def topic_matches(topic_filter, topic):
    """Determine whether a topic matches a filter; used for relay loop checks."""
    filter_parts = topic_filter.split("/")
    topic_parts = topic.split("/")
    for index, part in enumerate(filter_parts):
        if part == "#":
            return True
        if index >= len(topic_parts):
            return False
        if part != "+" and part != topic_parts[index]:
            return False
    return len(filter_parts) == len(topic_parts)


def now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def encode_payload(payload):
    try:
        return payload.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return base64.b64encode(payload).decode("ascii"), "base64"


def format_received(topic, payload, qos, retain, fmt):
    text, encoding = encode_payload(payload)
    if fmt == "jsonl":
        return json.dumps(
            {
                "time": now_iso(),
                "topic": topic,
                "qos": qos,
                "retain": retain,
                "bytes": len(payload),
                "encoding": encoding,
                "payload": text,
            },
            ensure_ascii=False,
        )
    return (
        f"{now_iso()} topic={topic} qos={qos} retain={str(retain).lower()} "
        f"bytes={len(payload)} encoding={encoding}\n{text}"
    )


def format_relay_event(event, fmt, log_payload=False):
    data = {"time": now_iso()}
    data.update({key: value for key, value in event.items() if key != "payload"})
    if log_payload and "payload" in event:
        text, encoding = encode_payload(event["payload"])
        data["encoding"] = encoding
        data["payload"] = text
    if fmt == "jsonl":
        return json.dumps(data, ensure_ascii=False)
    parts = [f"time={data['time']}"]
    for key in ("event", "source_topic", "dest_topic", "qos", "retain", "bytes", "error", "encoding"):
        if key in data:
            parts.append(f"{key}={data[key]}")
    if "payload" in data:
        parts.append(f"payload={json.dumps(data['payload'], ensure_ascii=False)}")
    return " ".join(parts)


def create_client(mqtt, connection):
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=connection.client_id or "",
        protocol=mqtt.MQTTv311,
    )
    if connection.username:
        client.username_pw_set(connection.username, connection.password)
    if connection.tls_enabled:
        client.tls_set(ca_certs=connection.ca_file, cert_reqs=ssl.CERT_REQUIRED)
    return client


def connect_and_wait(mqtt, client, connection, timeout, on_connect=None):
    connected = threading.Event()
    results = []

    def handler(client, userdata, flags, reason_code, properties):
        results.append(reason_code)
        try:
            if on_connect is not None:
                on_connect(client, userdata, flags, reason_code, properties)
        finally:
            connected.set()

    client.on_connect = handler
    client.connect(connection.host, connection.port, keepalive=connection.keepalive)
    client.loop_start()
    if not connected.wait(timeout):
        client.loop_stop()
        raise ConfigError(f"Timed out waiting for Broker connection confirmation ({connection.label})")
    if results[0].is_failure:
        client.loop_stop()
        raise ConfigError(f"Broker refused connection ({connection.label}): {results[0]}")


def publish_target(config, args):
    recipient = entry(config, "recipients", args.recipient) if args.recipient else {}
    env_name = args.env or recipient.get("environment")
    topic = args.topic or recipient.get("topic")
    qos = args.qos
    retain = args.retain
    if env_name:
        env = entry(config, "environments", env_name)
        defaults = mapping(env.get("defaults", {}), "defaults")
        topic = topic or defaults.get("topic")
        if qos is None:
            qos = defaults.get("qos", 0)
        if retain is None:
            retain = defaults.get("retain", False)
    else:
        if qos is None:
            qos = 0
        if retain is None:
            retain = False
    if not topic:
        raise ConfigError("Please specify --topic or --recipient")
    validate_publish_topic(topic)
    if type(qos) is not int or qos not in (0, 1, 2):
        raise ConfigError("QoS must be 0, 1, or 2")
    if type(retain) is not bool:
        raise ConfigError("retain must be a boolean")
    return env_name, topic, qos, retain


def publish(config, args):
    mqtt = require_paho()
    env_name, topic, qos, retain = publish_target(config, args)
    connection = connection_from_args(config, args, env_name=env_name)
    payload = args.file.read_bytes() if args.file is not None else args.message.encode("utf-8")
    client = create_client(mqtt, connection)
    print(
        f"Publish target: {connection.label}, recipient={args.recipient or 'not specified'}, "
        f"Broker={connection.host}:{connection.port}, topic={topic}, QoS={qos}, "
        f"retain={retain}, message={len(payload)} bytes",
        flush=True,
    )
    try:
        connect_and_wait(mqtt, client, connection, args.timeout)
        info = client.publish(topic, payload, qos=qos, retain=retain)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            raise ConfigError(f"Publish failed: {mqtt.error_string(info.rc)}")
        info.wait_for_publish(timeout=args.timeout)
        if not info.is_published():
            raise ConfigError("Publish timed out; the message may have been sent, please confirm before retrying")
        if qos == 0:
            print("Client has sent the message; QoS 0 has no Broker publish acknowledgement.")
        else:
            print("Broker acknowledged the publish; cannot confirm whether the subscriber received or processed it.")
    finally:
        client.disconnect()
        client.loop_stop()


def resolve_source(config, name, env_name=None, topics=None, qos=None):
    item = entry(config, "sources", name) if name else {}
    env_name = env_name or item.get("environment")
    topics = list(topics) if topics else []
    if not topics:
        configured = item.get("topics")
        if isinstance(configured, list):
            topics = list(configured)
        elif item.get("topic"):
            topics = [item["topic"]]
    if not topics:
        raise ConfigError("Please specify --topic or a saved --source")
    for topic in topics:
        validate_subscribe_filter(topic)
    qos = qos if qos is not None else item.get("qos", 0)
    if type(qos) is not int or qos not in (0, 1, 2):
        raise ConfigError("source QoS must be 0, 1, or 2")
    return env_name, topics, qos


def subscribe_source(config, args):
    return resolve_source(config, args.source, args.env, args.topic, args.qos)


def subscribe(config, args):
    mqtt = require_paho()
    env_name, topics, qos = subscribe_source(config, args)
    connection = connection_from_args(config, args, env_name=env_name)
    client = create_client(mqtt, connection)
    stop = threading.Event()
    output_lock = threading.Lock()
    received = [0]

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            return
        client.subscribe([(topic, qos) for topic in topics])
        print(f"Connected {connection.host}:{connection.port}, subscribed to {', '.join(topics)}", file=sys.stderr, flush=True)

    def on_message(client, userdata, msg):
        if stop.is_set():
            return
        with output_lock:
            print(format_received(msg.topic, msg.payload, msg.qos, msg.retain, args.format), flush=True)
        received[0] += 1
        if args.count is not None and received[0] >= args.count:
            stop.set()

    client.on_message = on_message
    try:
        connect_and_wait(mqtt, client, connection, args.timeout, on_connect=on_connect)
        started = time.monotonic()
        while not stop.wait(0.2):
            if args.duration is not None and time.monotonic() - started >= args.duration:
                break
    except KeyboardInterrupt:
        pass
    finally:
        client.disconnect()
        client.loop_stop()
        print(f"Received {received[0]} messages", file=sys.stderr, flush=True)


def relay_source(config, args):
    return resolve_source(config, args.source, args.source_env, args.topic, args.source_qos)


def relay_target(config, args):
    item = entry(config, "targets", args.target) if args.target else {}
    env_name = args.dest_env or item.get("environment")
    topic = args.dest_topic if args.dest_topic is not None else item.get("topic")
    if topic is not None:
        validate_publish_topic(topic)
    qos = args.dest_qos if args.dest_qos is not None else item.get("qos")
    if qos is not None and (type(qos) is not int or qos not in (0, 1, 2)):
        raise ConfigError("target QoS must be 0, 1, or 2")
    retain = args.dest_retain if args.dest_retain is not None else item.get("retain")
    if retain is not None and type(retain) is not bool:
        raise ConfigError("target retain must be a boolean")
    return env_name, topic, qos, retain


def relay(config, args):
    mqtt = require_paho()
    source_env, source_topics, source_qos = relay_source(config, args)
    target_env, target_topic, target_qos, target_retain = relay_target(config, args)
    source = connection_from_args(config, args, prefix="source_", env_name=source_env)
    destination = connection_from_args(config, args, prefix="dest_", env_name=target_env)
    if not args.allow_loop and source.host == destination.host and source.port == destination.port:
        if target_topic is None or any(topic_matches(topic, target_topic) for topic in source_topics):
            raise ConfigError("Source and target point to the same Broker and the same topic; forwarding would create a loop. Add --allow-loop when confirming there is no loop")

    messages = queue.Queue(maxsize=QUEUE_SIZE)
    stop = threading.Event()
    stats = {"received": 0, "forwarded": 0, "failed": 0, "dropped": 0}
    stats_lock = threading.Lock()
    output_lock = threading.Lock()
    worker_started = False

    def increment(key):
        with stats_lock:
            stats[key] += 1
            return stats[key]

    def emit(event):
        with output_lock:
            print(format_relay_event(event, args.format, args.log_payload), flush=True)

    destination_client = create_client(mqtt, destination)
    source_client = create_client(mqtt, source)

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            return
        client.subscribe([(topic, source_qos) for topic in source_topics])
        print(
            f"Connected to source {source.host}:{source.port}, subscribed to {', '.join(source_topics)}",
            file=sys.stderr,
            flush=True,
        )

    def on_message(client, userdata, msg):
        if stop.is_set():
            return
        count = increment("received")
        try:
            messages.put_nowait((msg.topic, msg.payload, msg.qos, msg.retain))
        except queue.Full:
            increment("dropped")
            emit({"event": "dropped", "source_topic": msg.topic, "bytes": len(msg.payload)})
        if args.count is not None and count >= args.count:
            stop.set()

    source_client.on_message = on_message

    def worker():
        while True:
            item = messages.get()
            if item is None:
                messages.task_done()
                break
            source_topic, payload, qos, retain = item
            dest_topic = target_topic or source_topic
            dest_qos = target_qos if target_qos is not None else qos
            dest_retain = target_retain if target_retain is not None else retain
            event = {
                "event": "forwarded",
                "source_topic": source_topic,
                "dest_topic": dest_topic,
                "qos": dest_qos,
                "retain": dest_retain,
                "bytes": len(payload),
            }
            if args.log_payload:
                event["payload"] = payload
            try:
                info = destination_client.publish(dest_topic, payload, qos=dest_qos, retain=dest_retain)
                if info.rc != mqtt.MQTT_ERR_SUCCESS:
                    raise ConfigError(f"Publish failed: {mqtt.error_string(info.rc)}")
                if dest_qos > 0:
                    info.wait_for_publish(timeout=args.timeout)
                    if not info.is_published():
                        raise ConfigError("Publish timed out")
                increment("forwarded")
                emit(event)
            except Exception as exc:
                increment("failed")
                failed = {key: value for key, value in event.items() if key != "payload"}
                failed["event"] = "failed"
                failed["error"] = str(exc)
                emit(failed)
            finally:
                messages.task_done()

    worker_thread = threading.Thread(target=worker, daemon=True)
    try:
        connect_and_wait(mqtt, destination_client, destination, args.timeout)
        connect_and_wait(mqtt, source_client, source, args.timeout, on_connect=on_connect)
        worker_thread.start()
        worker_started = True
        started = time.monotonic()
        while not stop.wait(0.2):
            if args.duration is not None and time.monotonic() - started >= args.duration:
                break
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        try:
            source_client.disconnect()
        except Exception:
            pass
        source_client.loop_stop()
        if worker_started:
            try:
                messages.put(None, timeout=args.timeout)
            except queue.Full:
                pass
            worker_thread.join(timeout=args.timeout)
        try:
            destination_client.disconnect()
        except Exception:
            pass
        destination_client.loop_stop()
        with stats_lock:
            summary = dict(stats)
        print(
            f"Received {summary['received']}, forwarded {summary['forwarded']}, "
            f"failed {summary['failed']}, dropped {summary['dropped']}",
            file=sys.stderr,
            flush=True,
        )


def validate_network_args(args):
    if args.timeout <= 0:
        raise ConfigError("Timeout must be greater than zero")
    if args.count is not None and args.count <= 0:
        raise ConfigError("--count must be greater than zero")
    if args.duration is not None and args.duration <= 0:
        raise ConfigError("--duration must be greater than zero")


def parser():
    root = argparse.ArgumentParser(description="Manage MQTT configuration, subscribe, publish, and forward messages between Brokers")
    root.add_argument("--config", type=Path, default=default_config_path(), help="Path to the YAML configuration file")
    root.add_argument(
        "--log-file",
        type=Path,
        help="Append a JSONL run log; not written by default, recommended under $AGENT_DATA_HOME/logs/mqtt/",
    )
    actions = root.add_subparsers(dest="action", required=True)

    config = actions.add_parser("config", help="Manage environments, recipients, source (subscription configuration), and target")
    commands = config.add_subparsers(dest="command", required=True)
    env = commands.add_parser("set-env", help="Add or update an environment")
    env.add_argument("name")
    env.add_argument("--host")
    env.add_argument("--port", type=int, choices=range(1, 65536), metavar="PORT")
    env.add_argument("--username")
    env.add_argument("--tls", action=argparse.BooleanOptionalAction, default=None)
    env.add_argument("--ca-file")
    env.add_argument("--topic")
    env.add_argument("--qos", type=int, choices=(0, 1, 2))
    env.add_argument("--retain", action=argparse.BooleanOptionalAction, default=None)
    recipient = commands.add_parser("set-recipient", help="Add or update a recipient")
    recipient.add_argument("name")
    recipient.add_argument("--environment")
    recipient.add_argument("--topic")
    recipient.add_argument("--ip")
    source = commands.add_parser("set-source", help="Add or update a subscription source (shared by subscribe/relay)")
    source.add_argument("name")
    source.add_argument("--environment")
    source.add_argument("--topic", action="append", help="Repeatable; + and # are allowed")
    source.add_argument("--qos", type=int, choices=(0, 1, 2))
    target = commands.add_parser("set-target", help="Add or update a relay target")
    target.add_argument("name")
    target.add_argument("--environment")
    target.add_argument("--topic")
    target.add_argument("--qos", type=int, choices=(0, 1, 2))
    target.add_argument("--retain", action=argparse.BooleanOptionalAction, default=None)
    commands.add_parser("list", help="View all configuration")
    show = commands.add_parser("show", help="View the specified configuration")
    show.add_argument("kind", choices=("env", "recipient", "source", "target"))
    show.add_argument("name")

    send = actions.add_parser("publish", help="Publish a message")
    add_connection_args(send)
    send.add_argument("--recipient")
    send.add_argument("--topic")
    send.add_argument("--qos", type=int, choices=(0, 1, 2))
    send.add_argument("--retain", action=argparse.BooleanOptionalAction, default=None)
    send.add_argument("--timeout", type=float, default=10, help="Seconds to wait for publish acknowledgement, default 10")
    payload = send.add_mutually_exclusive_group(required=True)
    payload.add_argument("--message")
    payload.add_argument("--file", type=Path)

    subscribe_parser = actions.add_parser("subscribe", help="Subscribe and receive messages")
    add_connection_args(subscribe_parser)
    subscribe_parser.add_argument("--source", help="Name of a saved source; reuse its environment and topics")
    subscribe_parser.add_argument("--topic", action="append", help="Repeatable; + and # are allowed; may be omitted when using --source")
    subscribe_parser.add_argument("--qos", type=int, choices=(0, 1, 2), default=None, help="Subscription QoS; default 0 or the source configuration")
    subscribe_parser.add_argument("--count", type=int, help="Exit after receiving the specified number of messages")
    subscribe_parser.add_argument("--duration", type=float, help="Exit after running for the specified number of seconds")
    subscribe_parser.add_argument("--format", choices=("text", "jsonl"), default="text")
    subscribe_parser.add_argument("--timeout", type=float, default=10, help="Seconds to wait for a connection, default 10")

    relay_parser = actions.add_parser("relay", help="Subscribe to one Broker and forward to another Broker")
    add_connection_args(relay_parser, prefix="source_", env_help="Saved environment for the source Broker")
    add_connection_args(relay_parser, prefix="dest_", env_help="Saved environment for the target Broker")
    relay_parser.add_argument("--source", help="Name of a saved source")
    relay_parser.add_argument("--target", help="Name of a saved target")
    relay_parser.add_argument("--topic", action="append", help="Repeatable; + and # are allowed; may be omitted when using --source")
    relay_parser.add_argument("--source-qos", type=int, choices=(0, 1, 2), default=None, help="Default 0 or the source configuration")
    relay_parser.add_argument("--dest-topic", help="Destination topic; by default keeps the source topic or the target configuration")
    relay_parser.add_argument("--dest-qos", type=int, choices=(0, 1, 2), help="Destination QoS; by default follows the source configuration or the source message")
    relay_parser.add_argument("--dest-retain", action=argparse.BooleanOptionalAction, default=None, help="Destination retain; by default follows the source configuration or the source message")
    relay_parser.add_argument("--count", type=int, help="Exit after receiving the specified number of messages")
    relay_parser.add_argument("--duration", type=float, help="Exit after running for the specified number of seconds")
    relay_parser.add_argument("--format", choices=("text", "jsonl"), default="jsonl")
    relay_parser.add_argument("--log-payload", action="store_true", help="Include the payload in forwarded logs")
    relay_parser.add_argument("--allow-loop", action="store_true", help="Allow the source and target to be the same Broker/topic")
    relay_parser.add_argument("--timeout", type=float, default=10, help="Seconds to wait for connections and publishes, default 10")
    return root


def main():
    args = parser().parse_args()
    try:
        config = load_config(args.config)
        if args.action == "publish":
            if args.timeout <= 0:
                raise ConfigError("Timeout must be greater than zero")
            publish(config, args)
        elif args.action == "subscribe":
            validate_network_args(args)
            subscribe(config, args)
        elif args.action == "relay":
            validate_network_args(args)
            relay(config, args)
        elif args.command == "set-env":
            update_environment(config, args)
            save_config(args.config, config)
            print(f"Saved environment: {args.name}")
        elif args.command == "set-recipient":
            update_recipient(config, args)
            save_config(args.config, config)
            print(f"Saved recipient: {args.name}")
        elif args.command == "set-source":
            update_source(config, args)
            save_config(args.config, config)
            print(f"Saved source: {args.name}")
        elif args.command == "set-target":
            update_target(config, args)
            save_config(args.config, config)
            print(f"Saved target: {args.name}")
        elif args.command == "list":
            print(require_yaml().safe_dump(redact(config), allow_unicode=True, sort_keys=False), end="")
        else:
            section = {
                "env": "environments",
                "recipient": "recipients",
                "source": "sources",
                "target": "targets",
            }[args.kind]
            print(
                require_yaml().safe_dump(
                    redact({args.name: entry(config, section, args.name)}),
                    allow_unicode=True,
                    sort_keys=False,
                ),
                end="",
            )
    except KeyboardInterrupt:
        write_log(args.log_file, args, "interrupted")
        return 0
    except Exception as exc:
        write_log(args.log_file, args, "error")
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    write_log(args.log_file, args, "ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())