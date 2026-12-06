#!/usr/bin/env python3
"""管理 MQTT 环境和接收方，并向指定主题发布消息。"""

import argparse
import os
import ssl
import sys
import tempfile
import threading
from pathlib import Path

try:
    import yaml
except ImportError:
    print("错误：缺少 PyYAML，请安装技能包 scripts/requirements.txt", file=sys.stderr)
    sys.exit(1)

DEFAULT_CONFIG = Path.home() / "agent-data" / "skills" / "mqtt-publisher" / "config.yaml"


class ConfigError(Exception):
    pass


def load_config(path):
    # 首次配置允许文件不存在，发送或查询仍会检查所需记录。
    if not path.exists():
        return {"version": 1, "environments": {}, "recipients": {}}
    with path.open("r", encoding="utf-8") as stream:
        config = yaml.safe_load(stream)
    if not isinstance(config, dict) or config.get("version") != 1:
        raise ConfigError("配置文件必须是 version 为 1 的 YAML 对象")
    for key in ("environments", "recipients"):
        if key not in config:
            config[key] = {}
        if not isinstance(config[key], dict):
            raise ConfigError(f"{key} 必须是映射")
    return config


def save_config(path, config):
    path.parent.mkdir(parents=True, exist_ok=True)
    # 先写入同目录临时文件，再替换目标，避免写入失败损坏原配置。
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temp_path = Path(stream.name)
            yaml.safe_dump(config, stream, allow_unicode=True, sort_keys=False)
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def mapping(value, label):
    if not isinstance(value, dict):
        raise ConfigError(f"{label} 必须是映射")
    return value


def entry(config, section, name):
    value = config[section].get(name)
    if value is None:
        raise ConfigError(f"找不到{section}配置：{name}")
    return mapping(value, name)


def redact(value):
    # 手工编辑的配置可能包含明文凭据，查看时也不能回显。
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
    for key in ("host", "port", "username", "password_env"):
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
        raise ConfigError("新增环境必须指定 --host")
    broker.setdefault("port", 1883)
    tls.setdefault("enabled", False)


def update_recipient(config, args):
    recipient = mapping(config["recipients"].setdefault(args.name, {}), args.name)
    for key in ("environment", "topic", "ip"):
        value = getattr(args, key)
        if value is not None:
            recipient[key] = value
    if not recipient.get("environment") or not recipient.get("topic"):
        raise ConfigError("新增接收方必须指定 --environment 和 --topic")
    entry(config, "environments", recipient["environment"])


def resolve_publish(config, args):
    recipient = entry(config, "recipients", args.recipient) if args.recipient else {}
    env_name = args.env or recipient.get("environment")
    if not env_name:
        raise ConfigError("请指定 --env 或 --recipient")
    env = entry(config, "environments", env_name)
    broker = mapping(env.get("broker"), "broker")
    defaults = mapping(env.get("defaults", {}), "defaults")
    tls = mapping(broker.get("tls", {}), "tls")
    host = args.host or broker.get("host")
    topic = args.topic or recipient.get("topic") or defaults.get("topic")
    if not isinstance(host, str) or not host.strip():
        raise ConfigError("Broker 地址不能为空")
    if not isinstance(topic, str) or not topic or "+" in topic or "#" in topic or "\x00" in topic:
        raise ConfigError("发布主题不能为空，且不能包含通配符或空字符")
    port = args.port if args.port is not None else broker.get("port", 1883)
    qos = args.qos if args.qos is not None else defaults.get("qos", 0)
    retain = args.retain if args.retain is not None else defaults.get("retain", False)
    if type(port) is not int or not 1 <= port <= 65535:
        raise ConfigError("端口必须是 1 到 65535 的整数")
    if type(qos) is not int or qos not in (0, 1, 2):
        raise ConfigError("QoS 必须是 0、1 或 2")
    if type(retain) is not bool or type(tls.get("enabled", False)) is not bool:
        raise ConfigError("retain 和 tls.enabled 必须是布尔值")
    if tls.get("ca_file") and not tls.get("enabled", False):
        raise ConfigError("配置 CA 证书时必须启用 TLS")
    return env_name, broker, tls, host, port, topic, qos, retain


def publish(config, args):
    env_name, broker, tls, host, port, topic, qos, retain = resolve_publish(config, args)
    # 显式配置的密码优先；未配置时兼容从环境变量读取的原有方式。
    password = broker.get("password")
    if password is None and broker.get("password_env"):
        password = os.environ.get(broker["password_env"])
        if password is None:
            raise ConfigError(f"密码环境变量未设置：{broker['password_env']}")
    if password is not None and not isinstance(password, str):
        raise ConfigError("密码必须是字符串")
    if password is not None and not broker.get("username"):
        raise ConfigError("使用密码时必须配置用户名")
    payload = args.file.read_bytes() if args.file is not None else args.message.encode("utf-8")
    try:
        import paho.mqtt.client as mqtt
    except ImportError as exc:
        raise ConfigError("缺少 paho-mqtt，请安装技能包 scripts/requirements.txt") from exc

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv311)
    connected = threading.Event()
    connection_result = []

    def on_connect(client, userdata, flags, reason_code, properties):
        # 等待 Broker 的连接结果，避免认证失败时误报 QoS 0 发送成功。
        connection_result.append(reason_code)
        connected.set()

    client.on_connect = on_connect
    if broker.get("username"):
        client.username_pw_set(broker["username"], password)
    if tls.get("enabled", False):
        client.tls_set(ca_certs=tls.get("ca_file"), cert_reqs=ssl.CERT_REQUIRED)
    print(f"发布目标：环境={env_name}，接收方={args.recipient or '未指定'}，Broker={host}:{port}，主题={topic}，QoS={qos}，retain={retain}，消息={len(payload)} 字节", flush=True)
    try:
        client.connect(host, port, keepalive=30)
        client.loop_start()
        if not connected.wait(args.timeout):
            raise ConfigError("等待 Broker 连接确认超时")
        if connection_result[0].is_failure:
            raise ConfigError(f"Broker 拒绝连接：{connection_result[0]}")
        info = client.publish(topic, payload, qos=qos, retain=retain)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            raise ConfigError(f"发布失败：{mqtt.error_string(info.rc)}")
        info.wait_for_publish(timeout=args.timeout)
        if not info.is_published():
            raise ConfigError("发布超时，消息可能已发送，请确认后再重试")
        if qos == 0:
            print("客户端已发送消息；QoS 0 没有 Broker 发布确认。")
        else:
            print("Broker 已确认发布；无法确认订阅方是否收到或处理。")
    finally:
        client.disconnect()
        client.loop_stop()


def parser():
    root = argparse.ArgumentParser(description="管理 MQTT 配置并发布消息")
    root.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="YAML 配置文件路径")
    actions = root.add_subparsers(dest="action", required=True)
    config = actions.add_parser("config", help="管理环境和接收方")
    commands = config.add_subparsers(dest="command", required=True)
    env = commands.add_parser("set-env", help="新增或更新环境")
    env.add_argument("name")
    env.add_argument("--host")
    env.add_argument("--port", type=int, choices=range(1, 65536), metavar="PORT")
    env.add_argument("--username")
    env.add_argument("--password-env")
    env.add_argument("--tls", action=argparse.BooleanOptionalAction, default=None)
    env.add_argument("--ca-file")
    env.add_argument("--topic")
    env.add_argument("--qos", type=int, choices=(0, 1, 2))
    env.add_argument("--retain", action=argparse.BooleanOptionalAction, default=None)
    recipient = commands.add_parser("set-recipient", help="新增或更新接收方")
    recipient.add_argument("name")
    recipient.add_argument("--environment")
    recipient.add_argument("--topic")
    recipient.add_argument("--ip")
    commands.add_parser("list", help="查看所有环境和接收方")
    show = commands.add_parser("show", help="查看指定配置")
    show.add_argument("kind", choices=("env", "recipient"))
    show.add_argument("name")
    send = actions.add_parser("publish", help="发布消息")
    send.add_argument("--recipient")
    send.add_argument("--env")
    send.add_argument("--host")
    send.add_argument("--port", type=int)
    send.add_argument("--topic")
    send.add_argument("--qos", type=int, choices=(0, 1, 2))
    send.add_argument("--retain", action=argparse.BooleanOptionalAction, default=None)
    send.add_argument("--timeout", type=float, default=10, help="发布确认等待秒数，默认 10")
    payload = send.add_mutually_exclusive_group(required=True)
    payload.add_argument("--message")
    payload.add_argument("--file", type=Path)
    return root


def main():
    args = parser().parse_args()
    try:
        config = load_config(args.config)
        if args.action == "publish":
            if args.timeout <= 0:
                raise ConfigError("超时时间必须大于零")
            publish(config, args)
        elif args.command == "set-env":
            update_environment(config, args)
            save_config(args.config, config)
            print(f"已保存环境：{args.name}")
        elif args.command == "set-recipient":
            update_recipient(config, args)
            save_config(args.config, config)
            print(f"已保存接收方：{args.name}")
        elif args.command == "list":
            print(yaml.safe_dump(redact(config), allow_unicode=True, sort_keys=False), end="")
        else:
            section = "environments" if args.kind == "env" else "recipients"
            print(yaml.safe_dump(redact({args.name: entry(config, section, args.name)}), allow_unicode=True, sort_keys=False), end="")
    except (ConfigError, OSError, ValueError, TypeError, RuntimeError, yaml.YAMLError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
