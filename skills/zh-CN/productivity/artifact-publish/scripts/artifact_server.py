#!/usr/bin/env python3
"""校验并发布自包含 HTML 产物，在局域网提供静态访问。"""

from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional
from urllib.parse import quote, unquote, urlsplit

DEFAULT_PORT = 8787
PORT_ATTEMPTS = 11
MAX_HTML_BYTES = 16 * 1024 * 1024
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
HEALTH_PATH = "/__health"
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
CSS_URL_RE = re.compile(
    r"url\(\s*(?P<quote>['\"]?)(?P<url>.*?)(?P=quote)\s*\)",
    re.IGNORECASE | re.DOTALL,
)
CSS_IMPORT_RE = re.compile(r"@import\b", re.IGNORECASE)
SCRIPT_NETWORK_RE = re.compile(
    r"\bfetch\s*\(|\bXMLHttpRequest\b|\bWebSocket\b|\bEventSource\b|"
    r"\bsendBeacon\b|import\s*\(\s*['\"]https?://",
    re.IGNORECASE,
)
ATTR_RE = re.compile(
    r"""([^\s"'<>/=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?"""
)
TOKEN_RE = re.compile(
    r"(<script\b[^>]*>.*?</script\s*>|<style\b[^>]*>.*?</style\s*>|<!--.*?-->|<[^>]+>)",
    re.IGNORECASE | re.DOTALL,
)
SCRIPT_BLOCK_RE = re.compile(r"^(<script\b[^>]*>)(.*?)(</script\s*>)$", re.IGNORECASE | re.DOTALL)
STYLE_BLOCK_RE = re.compile(r"^(<style\b[^>]*>)(.*?)(</style\s*>)$", re.IGNORECASE | re.DOTALL)
LOCAL_SCHEME_RE = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)")
CSS_IMPORT_PATH_RE = re.compile(
    r"@import\s+(?:url\(\s*)?(?P<q>['\"]?)(?P<url>[^'\")\s;]+)(?P=q)\s*\)?(?P<media>[^;]*);",
    re.IGNORECASE,
)
MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
}
URL_ATTRS = {
    "img": ("src", "srcset"),
    "source": ("src", "srcset"),
    "video": ("src", "poster"),
    "audio": ("src",),
}


def agent_data_root() -> Path:
    return Path(os.environ.get("AGENT_DATA_HOME", "~/agent-data")).expanduser()


def default_data_dir() -> Path:
    configured = os.environ.get("ARTIFACT_PUBLISH_DATA_DIR")
    if configured:
        return Path(configured).expanduser()
    return agent_data_root() / "data" / "artifact-publish"


def artifacts_root(data_dir: Path) -> Path:
    return Path(data_dir).expanduser().resolve() / "artifacts"


def state_file() -> Path:
    return agent_data_root() / "state" / "artifact-publish" / "server.json"


def server_log_file() -> Path:
    return agent_data_root() / "logs" / "artifact-publish" / "server.log"


@dataclass
class Validation:
    errors: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    title: str = ""

    def fail(self, message: str) -> None:
        if message not in self.errors:
            self.errors.append(message)


def is_data_uri(value: str) -> bool:
    return value.strip().lower().startswith("data:")


def is_internal_ref(value: str) -> bool:
    value = value.strip()
    return not value or value.startswith("#")


class ArtifactHTMLParser(HTMLParser):
    """收集页面标题、viewport 和可能触发外部加载的元素。"""

    def __init__(self, result: Validation) -> None:
        super().__init__(convert_charrefs=True)
        self.result = result
        self.title_parts: list[str] = []
        self.has_viewport = False
        self.has_html_lang = False
        self._in_title = False
        self._in_style = False
        self._in_script = False
        self._style_parts: list[str] = []
        self._script_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        tag = tag.lower()
        attr_map = {name.lower(): (value or "") for name, value in attrs}
        if tag == "base":
            self.result.fail("不允许使用 <base> 标签")
        if tag == "html" and attr_map.get("lang", "").strip():
            self.has_html_lang = True
        if tag == "title":
            self._in_title = True
            self.title_parts = []
        if tag == "style":
            self._in_style = True
            self._style_parts = []
        if tag == "script":
            self._in_script = True
            self._script_parts = []

        if tag == "meta":
            if attr_map.get("name", "").strip().lower() == "viewport":
                self.has_viewport = True
            if attr_map.get("http-equiv", "").strip().lower() == "refresh":
                content = attr_map.get("content", "")
                match = re.search(r"url\s*=\s*(\S+)", content, re.IGNORECASE)
                if match and not is_data_uri(match.group(1)):
                    self.result.fail("禁止通过 meta refresh 跳转到外部地址")

        for name, value in attr_map.items():
            if not value.strip():
                continue
            if name == "src":
                if not is_data_uri(value):
                    self.result.fail(f"<{tag}> 的 src 引用了外部资源：{value[:80]}")
            elif name == "srcset":
                for candidate in value.split(","):
                    url = candidate.strip().split(" ", 1)[0]
                    if url and not is_data_uri(url):
                        self.result.fail(f"<{tag}> 的 srcset 引用了外部资源：{url[:80]}")
                        break
            elif name in ("poster", "background"):
                if not is_data_uri(value):
                    self.result.fail(f"<{tag}> 的 {name} 引用了外部资源：{value[:80]}")
            elif name == "data" and tag == "object":
                if not is_data_uri(value):
                    self.result.fail(f"<object> 的 data 引用了外部资源：{value[:80]}")
            elif name == "href":
                if tag == "link" and not is_data_uri(value):
                    self.result.fail(f"<link> 的 href 引用了外部资源：{value[:80]}")
                elif tag in ("image", "use", "feimage") and not (
                    is_internal_ref(value) or is_data_uri(value)
                ):
                    self.result.fail(f"<{tag}> 的 href 引用了外部资源：{value[:80]}")
            elif name == "xlink:href":
                if tag in ("image", "use", "feimage") and not (
                    is_internal_ref(value) or is_data_uri(value)
                ):
                    self.result.fail(f"<{tag}> 的 xlink:href 引用了外部资源：{value[:80]}")
            elif name == "style":
                self._scan_css(value)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
        elif tag == "style":
            self._in_style = False
            self._scan_css("".join(self._style_parts))
            self._style_parts = []
        elif tag == "script":
            self._in_script = False
            self._scan_script("".join(self._script_parts))
            self._script_parts = []

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        if self._in_style:
            self._style_parts.append(data)
        if self._in_script:
            self._script_parts.append(data)

    def _scan_css(self, css: str) -> None:
        if CSS_IMPORT_RE.search(css):
            self.result.fail("样式禁止使用 @import，请内联全部样式")
        for match in CSS_URL_RE.finditer(css):
            url = match.group("url").strip()
            if is_internal_ref(url) or is_data_uri(url):
                continue
            self.result.fail(f"样式中引用了外部资源：{url[:80]}")

    def _scan_script(self, script: str) -> None:
        match = SCRIPT_NETWORK_RE.search(script)
        if match:
            self.result.fail(
                "脚本禁止网络请求（fetch/XMLHttpRequest/WebSocket/EventSource/sendBeacon），页面须自包含"
            )


def validate_html(text: str) -> Validation:
    result = Validation()
    parser = ArtifactHTMLParser(result)
    try:
        parser.feed(text)
        parser.close()
    except Exception as exc:  # noqa: BLE001 - HTMLParser 极少抛出，保底报告
        result.fail(f"HTML 解析失败：{exc}")
        return result
    title = re.sub(r"\s+", " ", "".join(parser.title_parts)).strip()
    result.title = html.unescape(title)
    if not result.title:
        result.fail("页面缺少非空 <title>")
    if not parser.has_viewport:
        result.fail("页面缺少 viewport meta（适配手机与桌面宽度）")
    if not parser.has_html_lang:
        result.fail("页面缺少非空 <html lang>")
    if not result.errors:
        result.checks = [
            "UTF-8 编码",
            "HTML 可解析",
            "含非空 <title>",
            "含 viewport meta",
            "含非空 <html lang>",
            "无外部资源引用",
            "无网络请求调用",
        ]
    return result


def validate_file(path: Path) -> tuple[Validation, Optional[str]]:
    result = Validation()
    if not path.is_file():
        result.fail(f"HTML 文件不存在：{path}")
        return result, None
    data = path.read_bytes()
    if not data:
        result.fail("HTML 文件为空")
        return result, None
    size_kib = (len(data) + 1023) // 1024
    if len(data) > MAX_HTML_BYTES:
        result.fail(f"文件大小 {size_kib} KiB 超过上限 {MAX_HTML_BYTES // 1024} KiB")
        return result, None
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        result.fail("文件不是有效的 UTF-8 文本")
        return result, None
    if "\ufffd" in text:
        result.fail("文件包含 U+FFFD 替换字符，请检查编码")
        return result, None
    parsed = validate_html(text)
    size_check = f"大小 {size_kib} KiB ≤ {MAX_HTML_BYTES // 1024} KiB"
    if parsed.errors:
        parsed.checks = ["UTF-8 编码", size_check]
        return parsed, None
    parsed.checks.append(size_check)
    return parsed, text


@dataclass
class BundleContext:
    root: Path
    result: Validation
    inlined: list[str] = field(default_factory=list)

    def record(self, label: str) -> None:
        if label not in self.inlined:
            self.inlined.append(label)


def _parse_attrs(attr_text: str) -> list[tuple[str, Optional[str]]]:
    attrs: list[tuple[str, Optional[str]]] = []
    for match in ATTR_RE.finditer(attr_text):
        name = match.group(1)
        value = match.group(2)
        if value is None:
            value = match.group(3)
        if value is None:
            value = match.group(4)
        attrs.append((name, value))
    return attrs


def _attrs_text(attrs: list[tuple[str, Optional[str]]], *, skip: set[str] | None = None) -> str:
    parts: list[str] = []
    for name, value in attrs:
        if skip and name.lower() in skip:
            continue
        if value is None:
            parts.append(name)
        else:
            parts.append(f'{name}="{html.escape(value, quote=True)}"')
    return (" " + " ".join(parts)) if parts else ""


def _attr_value(attrs: list[tuple[str, Optional[str]]], name: str) -> Optional[str]:
    for key, value in attrs:
        if key.lower() == name.lower():
            return value
    return None


def _set_attr(attrs: list[tuple[str, Optional[str]]], name: str, value: str) -> None:
    for index, (key, _) in enumerate(attrs):
        if key.lower() == name.lower():
            attrs[index] = (key, value)
            return
    attrs.append((name, value))


def _is_external_or_inline_ref(value: str) -> bool:
    stripped = value.strip()
    return not stripped or stripped.startswith("#") or bool(LOCAL_SCHEME_RE.match(stripped))


def _resolve_local_ref(
    value: str, base_dir: Path, root: Path
) -> tuple[Optional[Path], Optional[str]]:
    stripped = value.strip()
    if _is_external_or_inline_ref(stripped):
        return None, None
    try:
        parsed = urlsplit(stripped)
    except ValueError:
        return None, f"无法解析本地资源地址：{stripped[:80]}"
    raw_path = unquote(parsed.path)
    if not raw_path:
        return None, None
    candidate = (root / raw_path.lstrip("/")) if raw_path.startswith("/") else (base_dir / raw_path)
    candidate = candidate.resolve()
    try:
        relative = candidate.relative_to(root)
    except ValueError:
        return None, f"引用了源目录之外的本地资源：{stripped[:80]}"
    if not candidate.is_file():
        return None, f"本地资源不存在：{stripped[:80]}"
    return candidate, None


def _data_uri(path: Path) -> str:
    mime = MIME_TYPES.get(path.suffix.lower())
    if not mime:
        guessed, _ = mimetypes.guess_type(path.name)
        mime = guessed or "application/octet-stream"
    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{payload}"


def _read_text(path: Path, ctx: BundleContext) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        ctx.result.fail(f"本地资源不是 UTF-8 文本：{path.name}")
    except OSError as exc:
        ctx.result.fail(f"读取本地资源失败：{path.name}（{exc}）")
    return None


def _process_css(
    css: str,
    base_dir: Path,
    ctx: BundleContext,
    stack: tuple[Path, ...] = (),
    *,
    allow_import: bool = True,
) -> str:
    if allow_import:
        def replace_import(match: re.Match) -> str:
            value = match.group("url").strip()
            if _is_external_or_inline_ref(value):
                if value.startswith(("http:", "https:", "//")):
                    ctx.result.fail(f"本地打包不支持远程 @import：{value[:80]}")
                    return ""
                return match.group(0)
            path, error = _resolve_local_ref(value, base_dir, ctx.root)
            if error:
                ctx.result.fail(error)
                return ""
            if path is None:
                return match.group(0)
            if path in stack:
                ctx.result.fail(f"检测到循环 @import：{path.name}")
                return ""
            imported = _read_text(path, ctx)
            if imported is None:
                return ""
            ctx.record(str(path.relative_to(ctx.root)))
            processed = _process_css(imported, path.parent, ctx, (*stack, path))
            media = match.group("media").strip()
            if media:
                return f"@media {media} {{\n{processed}\n}}"
            return processed

        css = CSS_IMPORT_PATH_RE.sub(replace_import, css)

    def replace_url(match: re.Match) -> str:
        quote_char = match.group("quote") or ""
        value = match.group("url").strip()
        if _is_external_or_inline_ref(value):
            if value.startswith(("http:", "https:", "//")):
                ctx.result.fail(f"样式中引用了外部资源：{value[:80]}")
            return match.group(0)
        path, error = _resolve_local_ref(value, base_dir, ctx.root)
        if error:
            ctx.result.fail(error)
            return match.group(0)
        if path is None:
            return match.group(0)
        ctx.record(str(path.relative_to(ctx.root)))
        return f"url({quote_char}{_data_uri(path)}{quote_char})"

    return CSS_URL_RE.sub(replace_url, css)


def _rewrite_url_attr(
    tag: str,
    name: str,
    value: str,
    base_dir: Path,
    ctx: BundleContext,
) -> str:
    if name == "srcset":
        rewritten: list[str] = []
        for candidate in value.split(","):
            piece = candidate.strip()
            if not piece:
                continue
            url, _, descriptor = piece.partition(" ")
            path, error = _resolve_local_ref(url, base_dir, ctx.root)
            if error:
                ctx.result.fail(error)
                rewritten.append(piece)
            elif path is None:
                rewritten.append(piece)
            else:
                ctx.record(str(path.relative_to(ctx.root)))
                suffix = (" " + descriptor) if descriptor.strip() else ""
                rewritten.append(_data_uri(path) + suffix)
        return ", ".join(rewritten)
    path, error = _resolve_local_ref(value, base_dir, ctx.root)
    if error:
        ctx.result.fail(error)
        return value
    if path is None:
        return value
    ctx.record(str(path.relative_to(ctx.root)))
    return _data_uri(path)


def _process_start_tag(token: str, base_dir: Path, ctx: BundleContext) -> str:
    tag_match = re.match(r"<\s*([a-zA-Z][\w:-]*)(.*?)(/?)>$", token, re.DOTALL)
    if not tag_match:
        return token
    tag = tag_match.group(1)
    raw_attrs = tag_match.group(2)
    self_closing = tag_match.group(3)
    attrs = _parse_attrs(raw_attrs)
    tag_lower = tag.lower()

    if tag_lower == "link":
        rel = (_attr_value(attrs, "rel") or "").lower().split()
        href = _attr_value(attrs, "href")
        if href:
            path, error = _resolve_local_ref(href, base_dir, ctx.root)
            if error:
                ctx.result.fail(error)
            elif path is not None:
                ctx.record(str(path.relative_to(ctx.root)))
                if "stylesheet" in rel:
                    css = _read_text(path, ctx)
                    if css is None:
                        return ""
                    processed = _process_css(css, path.parent, ctx, stack=(path,))
                    media = _attr_value(attrs, "media")
                    media_attr = f' media="{html.escape(media, quote=True)}"' if media else ""
                    return f"<style{media_attr}>\n{processed}\n</style>"
                _set_attr(attrs, "href", _data_uri(path))
                return f"<{tag}{_attrs_text(attrs)}{' /' if self_closing else ''}>"
        return token

    changed = False
    for attr_name in URL_ATTRS.get(tag_lower, ()):  # type: ignore[arg-type]
        value = _attr_value(attrs, attr_name)
        if value is None or _is_external_or_inline_ref(value):
            continue
        new_value = _rewrite_url_attr(tag, attr_name, value, base_dir, ctx)
        if new_value != value:
            _set_attr(attrs, attr_name, new_value)
            changed = True
    style_value = _attr_value(attrs, "style")
    if style_value and "url(" in style_value.lower():
        new_style = _process_css(style_value, base_dir, ctx, allow_import=False)
        if new_style != style_value:
            _set_attr(attrs, "style", new_style)
            changed = True
    if not changed:
        return token
    return f"<{tag}{_attrs_text(attrs)}{' /' if self_closing else ''}>"


def _process_html(html_text: str, entry: Path, ctx: BundleContext) -> str:
    pieces: list[str] = []
    deferred: list[str] = []
    last = 0
    for match in TOKEN_RE.finditer(html_text):
        pieces.append(html_text[last:match.start()])
        token = match.group(0)
        last = match.end()
        if token.startswith("<!--"):
            pieces.append(token)
            continue
        script_match = SCRIPT_BLOCK_RE.match(token)
        if script_match:
            open_tag, body, close_tag = script_match.groups()
            attrs = _parse_attrs(re.match(r"<script\b(.*)>$", open_tag, re.DOTALL | re.IGNORECASE).group(1))
            src = _attr_value(attrs, "src")
            if not src:
                pieces.append(token)
                continue
            path, error = _resolve_local_ref(src, entry.parent, ctx.root)
            if error:
                ctx.result.fail(error)
                pieces.append(token)
                continue
            if path is None:
                pieces.append(token)
                continue
            js = _read_text(path, ctx)
            if js is None:
                pieces.append(token)
                continue
            ctx.record(str(path.relative_to(ctx.root)))
            script_type = (_attr_value(attrs, "type") or "").lower()
            if "module" in script_type and re.search(
                r"\b(?:import|export)\b[^;\n]*['\"]\.?\.?/", js
            ):
                ctx.result.fail(
                    f"本地模块脚本 {path.name} 使用了相对 import/export，请先合并为经典脚本"
                )
                pieces.append(token)
                continue
            js = re.sub(r"</script", r"<\\/script", js, flags=re.IGNORECASE)
            is_deferred = any(
                key.lower() in ("defer", "async") for key, _ in attrs
            )
            new_attrs = [
                (key, value)
                for key, value in attrs
                if key.lower() not in ("src", "defer", "async", "integrity", "crossorigin")
            ]
            inline = f"<script{_attrs_text(new_attrs)}>\n{js}\n</script>"
            if is_deferred:
                deferred.append(inline)
            else:
                pieces.append(inline)
            continue
        style_match = STYLE_BLOCK_RE.match(token)
        if style_match:
            open_tag, css, close_tag = style_match.groups()
            processed = _process_css(css, entry.parent, ctx)
            pieces.append(f"{open_tag}{processed}{close_tag}")
            continue
        if token.startswith("<"):
            pieces.append(_process_start_tag(token, entry.parent, ctx))
        else:
            pieces.append(token)
    pieces.append(html_text[last:])
    output = "".join(pieces)
    if deferred:
        block = "\n".join(deferred) + "\n"
        body_close = re.search(r"</body\s*>", output, re.IGNORECASE)
        if body_close:
            output = output[:body_close.start()] + block + output[body_close.start():]
        else:
            output += "\n" + block
    return output


def bundle_source(source: Path) -> tuple[Validation, Optional[str]]:
    """把 HTML 或含 index.html 的目录打包成自包含单文件 HTML。"""
    result = Validation()
    source = Path(source).expanduser().resolve()
    if not source.exists():
        result.fail(f"源文件不存在：{source}")
        return result, None
    if source.is_dir():
        root = source
        entry = source / "index.html"
    else:
        root = source.parent
        entry = source
    if not entry.is_file():
        result.fail(f"源目录缺少 index.html：{source}")
        return result, None
    data = entry.read_bytes()
    if not data:
        result.fail("源 HTML 文件为空")
        return result, None
    try:
        source_text = data.decode("utf-8")
    except UnicodeDecodeError:
        result.fail("源 HTML 文件不是有效的 UTF-8 文本")
        return result, None
    if "\ufffd" in source_text:
        result.fail("源 HTML 文件包含 U+FFFD 替换字符，请检查编码")
        return result, None

    ctx = BundleContext(root=root, result=result)
    bundled = _process_html(source_text, entry, ctx)
    if result.errors:
        parsed = validate_html(bundled)
        for error in parsed.errors:
            result.fail(error)
        if parsed.title:
            result.title = parsed.title
        result.checks = ["源 HTML 可读取"]
        return result, None

    parsed = validate_html(bundled)
    if parsed.errors:
        return parsed, None
    encoded = bundled.encode("utf-8")
    size_kib = (len(encoded) + 1023) // 1024
    if len(encoded) > MAX_HTML_BYTES:
        parsed.fail(f"文件大小 {size_kib} KiB 超过上限 {MAX_HTML_BYTES // 1024} KiB")
        return parsed, None
    inline_label = f"打包内联 {len(ctx.inlined)} 个本地资源"
    parsed.checks = [inline_label, *parsed.checks, f"大小 {size_kib} KiB ≤ {MAX_HTML_BYTES // 1024} KiB"]
    return parsed, bundled


def normalize_slug(raw: Optional[str], source: Path) -> str:
    if raw is not None:
        slug = raw.strip()
        if not SLUG_RE.match(slug):
            raise ValueError(
                "slug 须为 1–64 位小写字母、数字或连字符，且以字母或数字开头"
            )
        return slug
    stem = source.stem.lower()
    if source.name.lower() in ("index.html", "index.htm"):
        stem = source.parent.name.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", stem)
    slug = re.sub(r"-+", "-", slug).strip("-")[:60].strip("-")
    if not slug:
        slug = "artifact-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    return slug


def extract_title(path: Path, fallback: str) -> str:
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as stream:
            head = stream.read(65536)
    except OSError:
        return fallback
    match = TITLE_RE.search(head)
    if not match:
        return fallback
    title = re.sub(r"\s+", " ", html.unescape(match.group(1))).strip()
    return title or fallback


def list_artifacts(root: Path) -> list[dict]:
    items: list[dict] = []
    if not root.is_dir():
        return items
    for entry in root.iterdir():
        if not entry.is_dir():
            continue
        index = entry / "index.html"
        if not index.is_file():
            continue
        try:
            mtime = index.stat().st_mtime
        except OSError:
            continue
        items.append(
            {
                "slug": entry.name,
                "title": extract_title(index, entry.name),
                "updated_at": datetime.fromtimestamp(mtime).astimezone().isoformat(timespec="seconds"),
                "_mtime": mtime,
            }
        )
    items.sort(key=lambda item: item["_mtime"], reverse=True)
    for item in items:
        item.pop("_mtime", None)
    return items


def render_index(root: Path) -> str:
    rows = []
    for item in list_artifacts(root):
        slug = item["slug"]
        rows.append(
            "<li>"
            f'<a href="/{quote(slug)}/">{html.escape(item["title"])}</a>'
            f'<span>{html.escape(item["updated_at"])} · {html.escape(slug)}</span>'
            "</li>"
        )
    body = (
        "<ul>" + "".join(rows) + "</ul>"
        if rows
        else "<p>暂无产物。</p>"
    )
    return """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Artifacts</title>
<style>
body{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;margin:2rem auto;max-width:48rem;padding:0 1rem;color:#1f2937;background:#f8fafc}
h1{font-size:1.25rem}
ul{list-style:none;padding:0}
li{background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:.85rem 1rem;margin:.5rem 0;display:flex;flex-direction:column;gap:.25rem}
a{color:#1a4d8f;font-weight:600;text-decoration:none}
a:hover{text-decoration:underline}
span{color:#64748b;font-size:.85rem}
</style>
</head>
<body>
<h1>Artifacts</h1>
""" + body + """
</body>
</html>
"""


def lan_ipv4_addresses() -> list[str]:
    found: list[str] = []

    def add(ip: str) -> None:
        if not ip or ip.startswith(("127.", "169.254.")) or ip == "0.0.0.0":
            return
        if ip not in found:
            found.append(ip)

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            add(sock.getsockname()[0])
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            add(info[4][0])
    except OSError:
        pass
    return found


def urls_for(port: int, slug: str) -> tuple[list[str], str]:
    path = f"/{quote(slug)}/"
    urls = [f"http://{ip}:{port}{path}" for ip in lan_ipv4_addresses()]
    return urls, f"http://127.0.0.1:{port}{path}"


def bypass_proxy_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def health_check(port: int, timeout: float = 0.5) -> Optional[dict]:
    if not isinstance(port, int) or not (0 < port < 65536):
        return None
    url = f"http://127.0.0.1:{port}{HEALTH_PATH}"
    try:
        with bypass_proxy_opener().open(url, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    if isinstance(payload, dict) and payload.get("ok"):
        return payload
    return None


def pid_alive(pid: int) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def load_state() -> Optional[dict]:
    path = state_file()
    if not path.is_file():
        return None
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return state if isinstance(state, dict) else None


def write_state(state: dict) -> None:
    path = state_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as stream:
        json.dump(state, stream, ensure_ascii=False, indent=2)
        temp_path = Path(stream.name)
    os.replace(temp_path, path)


def clear_state() -> None:
    try:
        state_file().unlink()
    except FileNotFoundError:
        pass


def spawn_server(root: Path, port: int) -> subprocess.Popen:
    log_path = server_log_file()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "_serve",
        "--root",
        str(root),
        "--host",
        "0.0.0.0",
        "--port",
        str(port),
    ]
    kwargs: dict = {}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(
            subprocess, "DETACHED_PROCESS", 0
        )
    else:
        kwargs["start_new_session"] = True
    with log_path.open("ab") as stream:
        return subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=stream,
            stderr=stream,
            **kwargs,
        )


def terminate_process(pid: int, timeout: float = 3.0) -> None:
    if not pid_alive(pid):
        return
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not pid_alive(pid):
            return
        time.sleep(0.05)
    try:
        os.kill(pid, signal.SIGKILL if hasattr(signal, "SIGKILL") else signal.SIGTERM)
    except OSError:
        pass


def ensure_server(root: Path, start_port: int) -> dict:
    state = load_state()
    if state:
        pid = state.get("pid")
        port = state.get("port")
        health = health_check(port) if isinstance(port, int) else None
        if isinstance(pid, int) and pid_alive(pid) and health and health.get("pid") == pid:
            running_root = Path(str(state.get("root", ""))).expanduser().resolve()
            if running_root != root:
                raise RuntimeError(
                    f"静态服务已用于其它产物目录（pid {pid}，端口 {port}），请先执行 stop"
                )
            return state
        clear_state()

    last_log = ""
    for port in range(start_port, start_port + PORT_ATTEMPTS):
        if not (0 < port < 65536):
            break
        proc = spawn_server(root, port)
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                break
            health = health_check(port, timeout=0.3)
            if health and health.get("pid") == proc.pid:
                state = {
                    "pid": proc.pid,
                    "port": port,
                    "host": "0.0.0.0",
                    "root": str(root),
                    "started_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                }
                write_state(state)
                return state
            time.sleep(0.1)
        if proc.poll() is None:
            terminate_process(proc.pid)
        try:
            last_log = server_log_file().read_text(encoding="utf-8", errors="ignore")[-400:]
        except OSError:
            last_log = ""
    detail = f"：{last_log.strip()}" if last_log.strip() else ""
    raise RuntimeError(
        f"无法在 {start_port}–{start_port + PORT_ATTEMPTS - 1} 端口启动静态服务{detail}"
    )


def print_failed(validation: Validation) -> int:
    print(
        json.dumps(
            {
                "status": "failed",
                "errors": validation.errors,
                "checks": validation.checks,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 1


def cmd_build(args: argparse.Namespace) -> int:
    source = Path(args.source).expanduser().resolve()
    validation, text = bundle_source(source)
    if validation.errors or text is None:
        return print_failed(validation)
    slug = normalize_slug(args.slug, source)
    if args.out:
        target = Path(args.out).expanduser().resolve()
    else:
        target = (
            agent_data_root()
            / "work"
            / "artifact-publish"
            / "build"
            / slug
            / "index.html"
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="wb", dir=target.parent, delete=False) as stream:
        stream.write(text.encode("utf-8"))
        temp_path = Path(stream.name)
    os.replace(temp_path, target)
    print(
        json.dumps(
            {
                "status": "built",
                "slug": slug,
                "title": validation.title,
                "source": str(source),
                "file": str(target),
                "checks": validation.checks,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def cmd_publish(args: argparse.Namespace) -> int:
    source = Path(args.file).expanduser().resolve()
    validation, text = bundle_source(source)
    if validation.errors or text is None:
        return print_failed(validation)
    slug = normalize_slug(args.slug, source)
    root = artifacts_root(Path(args.data_dir) if args.data_dir else default_data_dir())
    target_dir = root / slug
    target = target_dir / "index.html"
    existed = target.is_file()
    target_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="wb", dir=target_dir, delete=False
    ) as stream:
        stream.write(text.encode("utf-8"))
        temp_path = Path(stream.name)
    os.replace(temp_path, target)

    state = ensure_server(root, args.port)
    port = state["port"]
    urls, local_url = urls_for(port, slug)
    print(
        json.dumps(
            {
                "status": "updated" if existed else "published",
                "slug": slug,
                "title": validation.title,
                "file": str(target),
                "urls": urls,
                "local_url": local_url,
                "port": port,
                "pid": state["pid"],
                "checks": validation.checks,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    state = load_state()
    running = False
    if state:
        pid = state.get("pid")
        port = state.get("port")
        health = health_check(port) if isinstance(port, int) else None
        running = bool(
            isinstance(pid, int) and pid_alive(pid) and health and health.get("pid") == pid
        )
    if running:
        root = Path(str(state.get("root", "")))
        port = state["port"]
        pid = state["pid"]
    else:
        root = artifacts_root(Path(args.data_dir) if args.data_dir else default_data_dir())
        port = None
        pid = None
    artifacts = list_artifacts(root)
    payload = {
        "running": running,
        "pid": pid,
        "port": port,
        "root": str(root),
        "artifact_count": len(artifacts),
        "artifacts": [
            {
                **item,
                "url": f"/{quote(item['slug'])}/",
            }
            for item in artifacts
        ],
    }
    if running and port:
        payload["urls"] = [f"http://{ip}:{port}/" for ip in lan_ipv4_addresses()]
        payload["local_url"] = f"http://127.0.0.1:{port}/"
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def cmd_stop(args: argparse.Namespace) -> int:
    state = load_state()
    stopped = False
    pid = None
    port = None
    if state:
        pid = state.get("pid")
        port = state.get("port")
        health = health_check(port) if isinstance(port, int) else None
        if isinstance(pid, int) and health and health.get("pid") == pid:
            terminate_process(pid)
            stopped = True
        clear_state()
    print(
        json.dumps(
            {
                "status": "stopped" if stopped else "not_running",
                "stopped": stopped,
                "pid": pid,
                "port": port,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def make_handler(root: Path) -> type[SimpleHTTPRequestHandler]:
    class Handler(SimpleHTTPRequestHandler):
        index_root = root

        def __init__(self, *args, **kwargs) -> None:
            super().__init__(*args, directory=str(root), **kwargs)

        extensions_map = {
            **SimpleHTTPRequestHandler.extensions_map,
            ".html": "text/html; charset=utf-8",
            ".htm": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".svg": "image/svg+xml",
        }

        def do_GET(self) -> None:  # noqa: N802 - 标准库方法名
            path = urlsplit(self.path).path
            if path == HEALTH_PATH:
                payload = json.dumps({"ok": True, "pid": os.getpid()}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            if path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            if path in ("", "/"):
                body = render_index(self.index_root).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            super().do_GET()

        def end_headers(self) -> None:
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; img-src data: blob:; media-src data: blob:; "
                "style-src 'unsafe-inline'; script-src 'unsafe-inline'; font-src data:; "
                "connect-src 'none'; base-uri 'none'; form-action 'none'; frame-src 'none'",
            )
            self.send_header("X-Content-Type-Options", "nosniff")
            super().end_headers()

        def log_message(self, format: str, *args) -> None:  # noqa: A002
            sys.stderr.write(
                "%s - %s\n" % (self.log_date_time_string(), format % args)
            )

    return Handler


def cmd_serve(args: argparse.Namespace) -> int:
    root = Path(args.root).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    handler = make_handler(root)
    server = ThreadingHTTPServer((args.host, args.port), handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="校验自包含 HTML 产物并在局域网提供静态访问。"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="把 HTML 或源目录打包成自包含单文件 HTML")
    build.add_argument("source", help="HTML 文件或包含 index.html 的源目录")
    build.add_argument("--slug", help="产物标识，默认取文件名或目录名")
    build.add_argument("-o", "--out", help="输出文件路径，默认写入 work 目录")

    publish = sub.add_parser("publish", help="校验并发布 HTML 文件或源目录")
    publish.add_argument("file", help="待发布的 HTML 文件或包含 index.html 的源目录")
    publish.add_argument("--slug", help="产物标识（kebab-case），默认取文件名")
    publish.add_argument(
        "--data-dir",
        help="产物数据目录，默认 $AGENT_DATA_HOME/data/artifact-publish",
    )
    publish.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"静态服务起始端口，默认 {DEFAULT_PORT}，冲突时顺延",
    )

    status = sub.add_parser("status", help="查看静态服务状态与产物列表")
    status.add_argument(
        "--data-dir",
        help="服务未运行时用于列出产物的数据目录",
    )

    sub.add_parser("stop", help="停止后台静态服务")

    serve = sub.add_parser("_serve", help=argparse.SUPPRESS)
    serve.add_argument("--root", required=True)
    serve.add_argument("--host", default="0.0.0.0")
    serve.add_argument("--port", type=int, required=True)
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "build":
            return cmd_build(args)
        if args.command == "publish":
            return cmd_publish(args)
        if args.command == "status":
            return cmd_status(args)
        if args.command == "stop":
            return cmd_stop(args)
        if args.command == "_serve":
            return cmd_serve(args)
    except (RuntimeError, ValueError, OSError) as exc:
        print(
            json.dumps(
                {"status": "failed", "errors": [str(exc)]},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
