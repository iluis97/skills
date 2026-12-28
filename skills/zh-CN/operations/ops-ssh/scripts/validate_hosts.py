#!/usr/bin/env python3
"""Validate the ops-ssh nickname configuration."""

from __future__ import annotations

import argparse
import ipaddress
import os
import re
import stat
import sys
from pathlib import Path, PureWindowsPath
from typing import Any

NICKNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
HOST_LABEL_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
USER_PART_RE = re.compile(r"^\w[\w.$-]*$")


def default_config_path() -> Path:
    data_home = Path(os.environ.get("AGENT_DATA_HOME", "~/agent-data")).expanduser()
    return data_home / "config" / "ops-ssh" / "config.yaml"


def valid_host(value: object) -> bool:
    if not isinstance(value, str) or not value or any(char.isspace() for char in value):
        return False
    if "://" in value or "/" in value or "@" in value:
        return False
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        pass
    if ":" in value or value.startswith("[") or value.endswith("]"):
        return False
    hostname = value[:-1] if value.endswith(".") else value
    try:
        ascii_hostname = hostname.encode("idna").decode("ascii")
    except UnicodeError:
        return False
    if not ascii_hostname or len(ascii_hostname) > 253:
        return False
    return all(
        len(label) <= 63 and HOST_LABEL_RE.fullmatch(label)
        for label in ascii_hostname.split(".")
    )


def valid_identity_file(value: object) -> bool:
    if not isinstance(value, str) or not value or any(char.isspace() for char in value):
        return False
    if value.startswith("~/"):
        return True
    return Path(value).is_absolute() or PureWindowsPath(value).is_absolute()


def valid_user(value: object) -> bool:
    if not isinstance(value, str) or not value or any(char.isspace() for char in value):
        return False
    parts = value.split("\\")
    return len(parts) <= 2 and all(USER_PART_RE.fullmatch(part) for part in parts)


def validate_config(data: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["配置根节点必须是映射"]
    version = data.get("version")
    if isinstance(version, bool) or version != 1:
        errors.append("version 必须为整数 1")
    hosts = data.get("hosts")
    if not isinstance(hosts, dict):
        return errors + ["hosts 必须是映射"]

    folded_names: dict[str, str] = {}
    for nickname, entry in hosts.items():
        label = f"hosts.{nickname}"
        if not isinstance(nickname, str) or not NICKNAME_RE.fullmatch(nickname):
            errors.append(f"{label}: 昵称格式无效")
        else:
            try:
                ipaddress.ip_address(nickname)
            except ValueError:
                pass
            else:
                errors.append(f"{label}: 昵称不能是 IP 字面量")
            folded = nickname.casefold()
            if folded in folded_names:
                errors.append(f"{label}: 与 {folded_names[folded]} 仅大小写不同")
            else:
                folded_names[folded] = nickname
        if not isinstance(entry, dict):
            errors.append(f"{label}: 配置项必须是映射")
            continue
        if not valid_host(entry.get("host")):
            errors.append(f"{label}.host: 必须是非空 IP 或主机名，不得包含协议、端口或路径")
        if not valid_user(entry.get("user")):
            errors.append(f"{label}.user: 格式无效；支持安全字符用户名或 DOMAIN\\user")
        if "port" in entry:
            port = entry["port"]
            if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
                errors.append(f"{label}.port: 必须是 1–65535 的整数")
        if "identity_file" in entry and not valid_identity_file(entry["identity_file"]):
            errors.append(f"{label}.identity_file: 必须是绝对路径或 ~/ 开头的路径")
    return errors


def check_permissions(path: Path) -> list[str]:
    if os.name == "nt" or not path.exists():
        return []
    errors: list[str] = []
    expected = ((path.parent, 0o700, "配置目录"), (path, 0o600, "配置文件"))
    for target, mode, label in expected:
        actual = stat.S_IMODE(target.stat().st_mode)
        if actual != mode:
            errors.append(f"{target}: {label}权限应为 {mode:04o}，实际为 {actual:04o}")
    return errors


def check_file(path: Path, permissions: bool = True) -> list[str]:
    if not path.is_file():
        return [f"配置文件不存在: {path}"]
    try:
        import yaml
    except ImportError:
        return ["缺少 PyYAML；运行 python3 -m pip install -r scripts/requirements.txt"]
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        return [f"配置文件无法读取或 YAML 无效: {exc}"]
    errors = validate_config(data)
    if permissions:
        errors.extend(check_permissions(path))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=default_config_path())
    parser.add_argument("--skip-permissions", action="store_true", help="跳过 POSIX 权限检查")
    args = parser.parse_args(argv)
    errors = check_file(args.config.expanduser(), permissions=not args.skip_permissions)
    for error in errors:
        print(f"ERROR {error}")
    if errors:
        print(f"{len(errors)} 个错误")
        return 1
    print(f"配置通过: {args.config.expanduser()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
