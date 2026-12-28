import importlib.util
import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "skills/zh-CN/productivity/artifact-publish"
SCRIPT = SKILL_ROOT / "scripts/artifact_server.py"
VERIFY_SCRIPT = SKILL_ROOT / "scripts/verify.py"

spec = importlib.util.spec_from_file_location("artifact_server", SCRIPT)
artifact_server = importlib.util.module_from_spec(spec)
sys.modules["artifact_server"] = artifact_server
spec.loader.exec_module(artifact_server)

VALID_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>测试页面</title>
<style>body { font-family: sans-serif; }</style>
</head>
<body>
<h1>Hello</h1>
<img src="data:image/png;base64,iVBORw0KGgo=" alt="">
<script>document.querySelector("h1").textContent = "Hi";</script>
</body>
</html>
"""


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def run_cli(args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


class ArtifactValidationTests(unittest.TestCase):
    def test_valid_html_passes(self) -> None:
        result = artifact_server.validate_html(VALID_HTML)
        self.assertEqual(result.errors, [])
        self.assertEqual(result.title, "测试页面")
        self.assertIn("无外部资源引用", result.checks)

    def test_rejects_external_resources(self) -> None:
        cases = {
            "img": VALID_HTML.replace(
                'src="data:image/png;base64,iVBORw0KGgo="',
                'src="https://example.com/a.png"',
            ),
            "link": VALID_HTML.replace(
                "</head>",
                '<link rel="stylesheet" href="https://example.com/a.css"></head>',
            ),
            "css_url": VALID_HTML.replace(
                "body { font-family: sans-serif; }",
                "body { background: url(https://example.com/bg.png); }",
            ),
            "css_import": VALID_HTML.replace(
                "body { font-family: sans-serif; }",
                '@import url("https://example.com/a.css");',
            ),
            "srcset": VALID_HTML.replace(
                "<h1>Hello</h1>",
                '<h1>Hello</h1><img srcset="https://example.com/a.png 1x" alt="">',
            ),
        }
        for name, html in cases.items():
            with self.subTest(case=name):
                result = artifact_server.validate_html(html)
                self.assertTrue(result.errors, f"{name} 应被拒绝")

    def test_rejects_network_calls(self) -> None:
        for call in (
            'fetch("https://example.com/api");',
            "new XMLHttpRequest();",
            'new WebSocket("ws://example.com");',
            'navigator.sendBeacon("/collect");',
        ):
            html = VALID_HTML.replace(
                'document.querySelector("h1").textContent = "Hi";', call
            )
            with self.subTest(call=call):
                result = artifact_server.validate_html(html)
                self.assertTrue(
                    any("网络请求" in error for error in result.errors), result.errors
                )

    def test_requires_title_and_viewport(self) -> None:
        without_title = VALID_HTML.replace("<title>测试页面</title>", "")
        without_viewport = VALID_HTML.replace(
            '<meta name="viewport" content="width=device-width, initial-scale=1">', ""
        )
        self.assertTrue(
            any("<title>" in error for error in artifact_server.validate_html(without_title).errors)
        )
        self.assertTrue(
            any("viewport" in error for error in artifact_server.validate_html(without_viewport).errors)
        )

    def test_requires_non_empty_html_lang(self) -> None:
        for html in (
            VALID_HTML.replace('<html lang="zh-CN">', "<html>"),
            VALID_HTML.replace('lang="zh-CN"', 'lang="  "'),
        ):
            with self.subTest(html=html[:40]):
                self.assertTrue(
                    any("<html lang>" in error for error in artifact_server.validate_html(html).errors)
                )

    def test_allows_data_and_internal_uris(self) -> None:
        html = VALID_HTML.replace(
            "body { font-family: sans-serif; }",
            "body { background: url(data:image/png;base64,AAA); }",
        )
        result = artifact_server.validate_html(html)
        self.assertEqual(result.errors, [])

    def test_file_encoding_and_size_checks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.html"
            bad.write_bytes(b"<title>x</title>\xff")
            result, _ = artifact_server.validate_file(bad)
            self.assertTrue(any("UTF-8" in error for error in result.errors))
            ok = Path(tmp) / "ok.html"
            ok.write_text(VALID_HTML, encoding="utf-8")
            result, text = artifact_server.validate_file(ok)
            self.assertEqual(result.errors, [])
            self.assertIsNotNone(text)
            self.assertTrue(any("大小" in check for check in result.checks))

    def test_normalize_slug(self) -> None:
        self.assertEqual(
            artifact_server.normalize_slug(None, Path("My Report.html")), "my-report"
        )
        self.assertTrue(
            artifact_server.normalize_slug(None, Path("报告.html")).startswith("artifact-")
        )
        self.assertEqual(
            artifact_server.normalize_slug("deploy-dashboard", Path("x.html")),
            "deploy-dashboard",
        )
        with self.assertRaises(ValueError):
            artifact_server.normalize_slug("../bad", Path("x.html"))


class ArtifactBundleTests(unittest.TestCase):
    def test_bundle_directory_inlines_css_js_assets_and_deferred_script(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "styles.css").write_text(
                '@import "./theme.css";\nbody { background: url("./bg.png"); }',
                encoding="utf-8",
            )
            (root / "theme.css").write_text(":root { --ink: #111; }", encoding="utf-8")
            (root / "app.js").write_text(
                'const end = "</script>"; document.body.dataset.ready = "yes";',
                encoding="utf-8",
            )
            (root / "bg.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            (root / "index.html").write_text(
                VALID_HTML.replace(
                    "<style>body { font-family: sans-serif; }</style>",
                    '<link rel="stylesheet" href="./styles.css">',
                ).replace(
                    '<script>document.querySelector("h1").textContent = "Hi";</script>',
                    '<script defer src="./app.js"></script>',
                ),
                encoding="utf-8",
            )
            result, bundled = artifact_server.bundle_source(root)
            self.assertEqual(result.errors, [])
            self.assertIsNotNone(bundled)
            assert bundled is not None
            self.assertNotIn('rel="stylesheet"', bundled)
            self.assertNotIn("src=\"./app.js\"", bundled)
            self.assertIn("--ink: #111", bundled)
            self.assertIn("data:image/png;base64,", bundled)
            self.assertIn("<\\/script>", bundled)
            self.assertLess(bundled.index("--ink: #111"), bundled.index("</head>"))
            self.assertLess(bundled.index("document.body.dataset.ready"), bundled.index("</body>"))
            self.assertTrue(any("打包内联" in check for check in result.checks))

    def test_bundle_rejects_missing_or_escaping_local_resource(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root / "outside.js"
            outside.write_text("console.log(1);", encoding="utf-8")
            source = root / "site"
            source.mkdir()
            (source / "index.html").write_text(
                VALID_HTML.replace(
                    '<script>document.querySelector("h1").textContent = "Hi";</script>',
                    '<script src="../outside.js"></script>',
                ),
                encoding="utf-8",
            )
            result, bundled = artifact_server.bundle_source(source)
            self.assertIsNone(bundled)
            self.assertTrue(any("源目录之外" in error for error in result.errors), result.errors)

            (source / "index.html").write_text(
                VALID_HTML.replace(
                    "</head>",
                    '<link rel="stylesheet" href="./missing.css"></head>',
                ),
                encoding="utf-8",
            )
            result, bundled = artifact_server.bundle_source(source)
            self.assertIsNone(bundled)
            self.assertTrue(any("不存在" in error for error in result.errors), result.errors)

    def test_bundle_rejects_remote_css_import_and_keeps_remote_script_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "styles.css").write_text(
                '@import url("https://example.com/a.css");', encoding="utf-8"
            )
            (root / "index.html").write_text(
                VALID_HTML.replace(
                    "<style>body { font-family: sans-serif; }</style>",
                    '<link rel="stylesheet" href="./styles.css">',
                ).replace(
                    '<script>document.querySelector("h1").textContent = "Hi";</script>',
                    '<script src="https://example.com/a.js"></script>',
                ),
                encoding="utf-8",
            )
            result, bundled = artifact_server.bundle_source(root)
            self.assertIsNone(bundled)
            self.assertTrue(any("远程 @import" in error for error in result.errors), result.errors)
            self.assertTrue(any("外部资源" in error for error in result.errors), result.errors)


class ArtifactServerCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.env = os.environ.copy()
        self.env["AGENT_DATA_HOME"] = str(self.root / "agent-data")
        self.env.pop("ARTIFACT_PUBLISH_DATA_DIR", None)
        self.port = free_port()

    def tearDown(self) -> None:
        run_cli(["stop"], self.env)
        self.tmp.cleanup()

    def test_help_exits_successfully(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--help"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("publish", result.stdout)

    def test_publish_update_status_stop(self) -> None:
        source = self.root / "report.html"
        source.write_text(VALID_HTML, encoding="utf-8")
        published = run_cli(
            ["publish", str(source), "--slug", "demo", "--port", str(self.port)],
            self.env,
        )
        self.assertEqual(published.returncode, 0, published.stdout + published.stderr)
        payload = json.loads(published.stdout)
        self.assertEqual(payload["status"], "published")
        self.assertEqual(payload["slug"], "demo")
        self.assertEqual(payload["port"], self.port)
        self.assertTrue(Path(payload["file"]).is_file())
        self.assertEqual(payload["local_url"], f"http://127.0.0.1:{self.port}/demo/")

        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(payload["local_url"], timeout=3) as response:
            self.assertIn("Hello", response.read().decode("utf-8"))
            self.assertIn("Content-Security-Policy", response.headers)
            self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")

        updated_html = VALID_HTML.replace("<h1>Hello</h1>", "<h1>Updated</h1>")
        source.write_text(updated_html, encoding="utf-8")
        updated = run_cli(
            ["publish", str(source), "--slug", "demo", "--port", str(self.port)],
            self.env,
        )
        self.assertEqual(updated.returncode, 0, updated.stdout + updated.stderr)
        updated_payload = json.loads(updated.stdout)
        self.assertEqual(updated_payload["status"], "updated")
        self.assertEqual(updated_payload["port"], self.port)
        with opener.open(updated_payload["local_url"], timeout=3) as response:
            self.assertIn("Updated", response.read().decode("utf-8"))

        with opener.open(f"http://127.0.0.1:{self.port}/", timeout=3) as response:
            index = response.read().decode("utf-8")
        self.assertIn("demo", index)
        self.assertIn("测试页面", index)

        status = run_cli(["status"], self.env)
        self.assertEqual(status.returncode, 0, status.stderr)
        status_payload = json.loads(status.stdout)
        self.assertTrue(status_payload["running"])
        self.assertEqual(status_payload["port"], self.port)
        self.assertEqual(status_payload["artifact_count"], 1)
        self.assertEqual(status_payload["artifacts"][0]["slug"], "demo")

        stopped = run_cli(["stop"], self.env)
        self.assertEqual(stopped.returncode, 0, stopped.stderr)
        self.assertTrue(json.loads(stopped.stdout)["stopped"])
        with self.assertRaises(Exception):
            opener.open(payload["local_url"], timeout=1).close()

    def test_build_command_and_directory_publish(self) -> None:
        site = self.root / "site"
        site.mkdir()
        (site / "styles.css").write_text("body { color: #123456; }", encoding="utf-8")
        (site / "app.js").write_text(
            'document.querySelector("h1").textContent = "Bundled";', encoding="utf-8"
        )
        (site / "index.html").write_text(
            VALID_HTML.replace(
                "<style>body { font-family: sans-serif; }</style>",
                '<link rel="stylesheet" href="./styles.css">',
            ).replace(
                '<script>document.querySelector("h1").textContent = "Hi";</script>',
                '<script src="./app.js"></script>',
            ),
            encoding="utf-8",
        )
        out = self.root / "dist" / "index.html"
        built = run_cli(["build", str(site), "-o", str(out)], self.env)
        self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        built_payload = json.loads(built.stdout)
        self.assertEqual(built_payload["status"], "built")
        self.assertTrue(out.is_file())
        bundled = out.read_text(encoding="utf-8")
        self.assertIn("#123456", bundled)
        self.assertIn("Bundled", bundled)
        self.assertNotIn('src="./app.js"', bundled)

        published = run_cli(
            ["publish", str(site), "--slug", "site-demo", "--port", str(self.port)],
            self.env,
        )
        self.assertEqual(published.returncode, 0, published.stdout + published.stderr)
        payload = json.loads(published.stdout)
        self.assertEqual(payload["status"], "published")
        self.assertIn("打包内联 2 个本地资源", payload["checks"])
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(payload["local_url"], timeout=3) as response:
            body = response.read().decode("utf-8")
        self.assertIn("Bundled", body)
        self.assertIn("#123456", body)
        self.assertNotIn('rel="stylesheet"', body)

    def test_verify_help(self) -> None:
        result = subprocess.run(
            [sys.executable, str(VERIFY_SCRIPT), "--help"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("source", result.stdout)

    def test_validation_failure_does_not_start_server(self) -> None:
        bad = self.root / "bad.html"
        bad.write_text(
            VALID_HTML.replace(
                'src="data:image/png;base64,iVBORw0KGgo="',
                'src="https://example.com/a.png"',
            ),
            encoding="utf-8",
        )
        result = run_cli(
            ["publish", str(bad), "--port", str(self.port)],
            self.env,
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "failed")
        self.assertTrue(payload["errors"])
        self.assertFalse((self.root / "agent-data/data/artifact-publish/artifacts/bad/index.html").exists())
        status = run_cli(["status"], self.env)
        self.assertFalse(json.loads(status.stdout)["running"])


if __name__ == "__main__":
    unittest.main()
