import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "skills/zh-CN/operations/ops-ssh/scripts/validate_hosts.py"
spec = importlib.util.spec_from_file_location("ops_ssh_hosts", SCRIPT)
ops_ssh_hosts = importlib.util.module_from_spec(spec)
sys.modules["ops_ssh_hosts"] = ops_ssh_hosts
spec.loader.exec_module(ops_ssh_hosts)

VALID_CONFIG = {
    "version": 1,
    "hosts": {
        "dev-01": {
            "host": "192.0.2.10",
            "user": "deploy",
            "port": 22,
            "identity_file": "~/.ssh/id_ed25519",
        }
    },
}


class OpsSSHHostsTests(unittest.TestCase):
    def test_valid_config_passes(self) -> None:
        self.assertEqual(ops_ssh_hosts.validate_config(VALID_CONFIG), [])

    def test_rejects_case_insensitive_duplicate_nicknames(self) -> None:
        config = {"version": 1, "hosts": {"Dev": {}, "dev": {}}}
        errors = ops_ssh_hosts.validate_config(config)
        self.assertTrue(any("仅大小写不同" in error for error in errors))

    def test_rejects_ip_nickname_and_invalid_port(self) -> None:
        config = {"version": 1, "hosts": {"192.0.2.1": {"host": "host", "user": "u", "port": 65536}}}
        errors = ops_ssh_hosts.validate_config(config)
        self.assertTrue(any("昵称不能是 IP" in error for error in errors))
        self.assertTrue(any("port" in error for error in errors))

    def test_rejects_host_with_port_or_url(self) -> None:
        for host in ("ssh://example.com", "example.com:22", "example.com/path", "host..example"):
            with self.subTest(host=host):
                config = {"version": 1, "hosts": {"demo": {"host": host, "user": "deploy"}}}
                self.assertTrue(any("host" in error for error in ops_ssh_hosts.validate_config(config)))

    def test_accepts_unicode_domain_username(self) -> None:
        config = {"version": 1, "hosts": {"demo": {"host": "example.com", "user": "域用户名"}}}
        self.assertEqual(ops_ssh_hosts.validate_config(config), [])

    def test_accepts_domain_qualified_username(self) -> None:
        config = {"version": 1, "hosts": {"demo": {"host": "example.com", "user": "DOMAIN\\alice"}}}
        self.assertEqual(ops_ssh_hosts.validate_config(config), [])

    def test_rejects_username_shell_or_target_delimiters(self) -> None:
        for user in ("alice;id", "alice@other-host", "alice/other"):
            with self.subTest(user=user):
                config = {"version": 1, "hosts": {"demo": {"host": "example.com", "user": user}}}
                self.assertTrue(any(".user" in error for error in ops_ssh_hosts.validate_config(config)))

    def test_accepts_idna_hostname(self) -> None:
        config = {"version": 1, "hosts": {"demo": {"host": "例子.测试", "user": "deploy"}}}
        self.assertEqual(ops_ssh_hosts.validate_config(config), [])

    def test_rejects_non_integer_port(self) -> None:
        config = {"version": 1, "hosts": {"demo": {"host": "example.com", "user": "user", "port": True}}}
        self.assertTrue(any("port" in error for error in ops_ssh_hosts.validate_config(config)))

    @unittest.skipUnless(os.name == "posix", "POSIX 文件权限")
    def test_checks_config_directory_and_file_permissions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp) / "ops-ssh"
            config_dir.mkdir()
            path = config_dir / "config.yaml"
            path.write_text("version: 1\n", encoding="utf-8")
            config_dir.chmod(0o700)
            path.chmod(0o600)
            self.assertEqual(ops_ssh_hosts.check_permissions(path), [])
            config_dir.chmod(0o755)
            path.chmod(0o644)
            errors = ops_ssh_hosts.check_permissions(path)
            self.assertEqual(len(errors), 2)


if __name__ == "__main__":
    unittest.main()
