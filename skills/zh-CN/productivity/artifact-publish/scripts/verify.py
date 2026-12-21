#!/usr/bin/env python3
"""对 Artifact 做静态检查与真实浏览器走查。

先打包校验源文件并检查内联脚本语法，再用 Playwright 在桌面/手机视口检查
首屏、横向溢出、可访问性提示、键盘焦点、按钮交互和运行时错误。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

SCRIPT_DIR = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT_DIR))
import artifact_server  # noqa: E402

DESKTOP = {"name": "desktop", "width": 1440, "height": 1000}
MOBILE = {"name": "mobile", "width": 390, "height": 844}
NARROW = {"name": "narrow", "width": 320, "height": 700}
IGNORE_CLICK_RE = re.compile(
    r"下载|导出|打印|分享|删除|清空|download|export|print|share|delete|clear",
    re.IGNORECASE,
)


@dataclass
class Report:
    source: str
    slug: str
    title: str = ""
    checks: list[str] = field(default_factory=list)
    failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    screenshots: list[str] = field(default_factory=list)
    browser: dict[str, Any] = field(default_factory=dict)

    def check(self, label: str) -> None:
        if label not in self.checks:
            self.checks.append(label)

    def fail(self, message: str) -> None:
        if message not in self.failures:
            self.failures.append(message)

    def warn(self, message: str) -> None:
        if message not in self.warnings:
            self.warnings.append(message)


def check_js_syntax(html_text: str, report: Report) -> None:
    node = shutil.which("node")
    if not node:
        report.warn("未找到 node，跳过内联脚本语法检查（浏览器校验仍会捕获运行时错误）")
        return
    scripts: list[tuple[str, str]] = []
    for index, match in enumerate(re.finditer(r"<script\b([^>]*)>(.*?)</script\s*>", html_text, re.IGNORECASE | re.DOTALL)):
        attrs, body = match.group(1), match.group(2)
        if not body.strip():
            continue
        src_match = re.search(r"\bsrc\s*=", attrs, re.IGNORECASE)
        if src_match:
            continue
        is_module = bool(re.search(r"\btype\s*=\s*['\"]?module", attrs, re.IGNORECASE))
        scripts.append((f"inline-{index + 1}.mjs" if is_module else f"inline-{index + 1}.js", body))
    if not scripts:
        report.check("脚本语法（页面无内联脚本）")
        return
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        failed = False
        for name, body in scripts:
            path = root / name
            path.write_text(body, encoding="utf-8")
            result = subprocess.run(
                [node, "--check", str(path)],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if result.returncode != 0:
                failed = True
                detail = (result.stderr or result.stdout).strip().splitlines()
                message = " | ".join(detail[:3]) or "语法错误"
                report.fail(f"脚本语法检查失败（{name}）：{message}")
        if not failed:
            report.check(f"JS 语法检查（{len(scripts)} 段内联脚本）")


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class LocalServer:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.httpd: Optional[artifact_server.ThreadingHTTPServer] = None
        self.thread: Optional[threading.Thread] = None
        self.port = 0

    def __enter__(self) -> "LocalServer":
        handler = artifact_server.make_handler(self.root)
        handler.log_message = lambda *args, **kwargs: None  # type: ignore[method-assign]
        self.httpd = artifact_server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = int(self.httpd.server_address[1])
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc: object) -> None:
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()


ACCESSIBILITY_JS = r"""
() => {
  const issues = [];
  const brief = (el) => {
    const tag = el.tagName.toLowerCase();
    const id = el.id ? `#${el.id}` : "";
    const cls = typeof el.className === "string" && el.className.trim()
      ? "." + el.className.trim().split(/\s+/).slice(0, 2).join(".")
      : "";
    return `${tag}${id}${cls}`;
  };
  const visible = (el) => {
    if (!(el instanceof Element)) return false;
    if (el.closest("[hidden]")) return false;
    const style = getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden") return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  };
  const nameOf = (el) => {
    const aria = el.getAttribute("aria-label");
    if (aria && aria.trim()) return aria.trim();
    const labelledby = el.getAttribute("aria-labelledby");
    if (labelledby) {
      const text = labelledby.split(/\s+/).map((id) => document.getElementById(id)?.textContent || "").join(" ").trim();
      if (text) return text;
    }
    if (el.getAttribute("title")?.trim()) return el.getAttribute("title").trim();
    if (el.tagName === "IMG" && el.getAttribute("alt")?.trim()) return el.getAttribute("alt").trim();
    if (el.tagName === "INPUT") {
      const id = el.id;
      if (id) {
        const label = document.querySelector(`label[for="${CSS.escape(id)}"]`);
        if (label?.textContent.trim()) return label.textContent.trim();
      }
      const wrapping = el.closest("label");
      if (wrapping?.textContent.trim()) return wrapping.textContent.trim();
      if (el.getAttribute("value")?.trim() && ["button", "submit", "reset"].includes(el.type)) return el.getAttribute("value").trim();
    }
    const text = (el.innerText || el.textContent || "").trim();
    if (text) return text;
    const title = el.querySelector("title");
    if (title?.textContent.trim()) return title.textContent.trim();
    return "";
  };

  const lang = (document.documentElement.getAttribute("lang") || "").trim();
  if (!lang) issues.push("错误：<html> 缺少 lang 属性");

  const ids = new Map();
  for (const el of document.querySelectorAll("[id]")) {
    ids.set(el.id, (ids.get(el.id) || 0) + 1);
  }
  const duplicates = [...ids.entries()].filter(([, count]) => count > 1).map(([id]) => id);
  if (duplicates.length) issues.push(`错误：重复 id：${duplicates.join(", ")}`);

  const missingAlt = [...document.querySelectorAll("img:not([alt])")].map(brief);
  if (missingAlt.length) issues.push(`错误：图片缺少 alt：${missingAlt.slice(0, 5).join(", ")}`);

  const controls = [...document.querySelectorAll(
    "button, a[href], input:not([type=hidden]), select, textarea, [role=button], [role=tab], [tabindex]:not([tabindex='-1'])"
  )].filter(visible);
  const unnamed = controls.filter((el) => !nameOf(el)).map(brief);
  if (unnamed.length) issues.push(`错误：可交互元素缺少可访问名称：${unnamed.slice(0, 8).join(", ")}`);

  const hiddenFocusable = [...document.querySelectorAll('[aria-hidden="true"]')]
    .flatMap((hidden) => [...hidden.querySelectorAll(
      "a[href], button, input, select, textarea, [tabindex]:not([tabindex='-1'])"
    )])
    .filter((el) => visible(el) && !el.disabled && el.tabIndex >= 0)
    .map(brief);
  if (hiddenFocusable.length) issues.push(`错误：aria-hidden 区域内仍有可聚焦元素：${hiddenFocusable.slice(0, 6).join(", ")}`);

  const dialogs = [...document.querySelectorAll("[role='dialog'], dialog")].filter(visible);
  for (const dialog of dialogs) {
    if (dialog.tagName !== "DIALOG" && dialog.getAttribute("aria-modal") !== "true") {
      issues.push(`警告：可见对话框缺少 aria-modal="true"：${brief(dialog)}`);
    }
    if (!nameOf(dialog)) issues.push(`警告：可见对话框缺少可访问名称：${brief(dialog)}`);
  }

  const liveRegions = document.querySelectorAll("[aria-live], [role='status'], [role='alert']").length;
  const headings = [...document.querySelectorAll("h1, h2, h3, [role='heading']")].filter(visible).length;
  return {
    issues,
    controlCount: controls.length,
    liveRegions,
    headings,
    lang,
  };
}
"""

FOCUS_BASELINE_JS = r"""
() => {
  const props = [
    "outlineStyle", "outlineWidth", "boxShadow", "borderColor", "backgroundColor",
    "color", "stroke", "strokeWidth", "fill", "filter", "transform",
  ];
  const baseline = new WeakMap();
  const snap = (el) => {
    const style = getComputedStyle(el);
    return props.map((prop) => `${prop}:${style[prop]}`).join("|");
  };
  for (const el of document.querySelectorAll("*")) baseline.set(el, snap(el));
  window.__verifyFocusBaseline = baseline;
  window.__verifyFocusSnapshot = snap;
}
"""

FOCUS_JS = r"""
() => {
  const el = document.activeElement;
  if (!el || el === document.body || el === document.documentElement) return null;
  const style = getComputedStyle(el);
  const baseline = window.__verifyFocusBaseline;
  const snap = window.__verifyFocusSnapshot;
  let styleChanged = false;
  if (baseline && snap) {
    let node = el;
    for (let depth = 0; depth < 4 && node && node.nodeType === 1; depth += 1, node = node.parentElement) {
      if (baseline.has(node) && baseline.get(node) !== snap(node)) {
        styleChanged = true;
        break;
      }
    }
  }
  const outlineVisible = style.outlineStyle !== "none" && parseFloat(style.outlineWidth || "0") > 0;
  const shadowVisible = style.boxShadow && style.boxShadow !== "none";
  const svgStrokeVisible = el instanceof SVGElement &&
    style.stroke && style.stroke !== "none" && style.stroke !== "rgba(0, 0, 0, 0)" &&
    parseFloat(style.strokeWidth || "0") > 0;
  let focusRuleVisible = false;
  for (const sheet of document.styleSheets) {
    let rules;
    try { rules = sheet.cssRules; } catch (error) { continue; }
    for (const rule of rules) {
      if (!rule.selectorText || !rule.selectorText.includes(":focus-visible")) continue;
      const hasVisualProperty = rule.style && Array.from(rule.style).some(
        (prop) => !prop.startsWith("outline")
      );
      if (!hasVisualProperty) continue;
      for (const part of rule.selectorText.split(",")) {
        if (!part.includes(":focus-visible")) continue;
        const cleaned = part.replace(/::[a-z-]+(?:\([^)]*\))?/gi, "").trim();
        const head = cleaned.split(/\s+/)[0];
        try {
          if ((cleaned && el.matches(cleaned)) || (head && el.matches(head))) {
            focusRuleVisible = true;
          }
        } catch (error) {
          // 忽略浏览器无法解析的选择器
        }
      }
    }
  }
  const label = (
    el.getAttribute("aria-label") ||
    el.getAttribute("title") ||
    (el.innerText || el.textContent || "").trim() ||
    el.querySelector("title")?.textContent?.trim() ||
    el.tagName.toLowerCase()
  ).replace(/\s+/g, " ").slice(0, 40);
  return {
    tag: el.tagName.toLowerCase(),
    label,
    indicator: styleChanged || outlineVisible || shadowVisible || svgStrokeVisible || focusRuleVisible,
    id: el.id || "",
  };
}
"""

OVERFLOW_JS = r"""
() => {
  const doc = document.documentElement;
  const body = document.body;
  const width = window.innerWidth;
  return {
    viewport: width,
    htmlScrollWidth: doc.scrollWidth,
    bodyScrollWidth: body ? body.scrollWidth : 0,
    overflow: Math.max(doc.scrollWidth, body ? body.scrollWidth : 0) > width + 1,
  };
}
"""

SNAPSHOT_JS = r"""
() => {
  const text = (document.body?.innerText || "").trim();
  return {
    title: document.title,
    textLength: text.length,
    bodyChildren: document.body ? document.body.children.length : 0,
    hasHeading: Boolean(document.querySelector("h1, h2, [role='heading']")),
  };
}
"""

DIALOG_STATE_JS = r"""
() => {
  const visible = (el) => {
    if (!(el instanceof Element)) return false;
    if (el.closest("[hidden]")) return false;
    const style = getComputedStyle(el);
    if (style.display === "none" || style.visibility === "hidden") return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
  };
  const active = document.activeElement;
  const trigger = window.__verifyClickTrigger;
  const dialogs = [...document.querySelectorAll("[role='dialog'], dialog")].filter(visible).map((dialog) => {
    let modal = dialog.getAttribute("aria-modal") === "true";
    if (dialog.tagName === "DIALOG") {
      try { modal = modal || dialog.matches(":modal"); } catch (error) {}
    }
    return {
      modal,
      insideFocus: Boolean(active && (active === dialog || dialog.contains(active))),
      tag: dialog.tagName.toLowerCase(),
    };
  });
  return {
    dialogs,
    triggerConnected: Boolean(trigger && trigger.isConnected),
    triggerRestored: Boolean(trigger && active && (active === trigger || trigger.contains(active))),
    activeTag: active ? active.tagName.toLowerCase() : "",
  };
}
"""


def collect_overflow(page: Any, label: str, report: Report) -> None:
    data = page.evaluate(OVERFLOW_JS)
    if data["overflow"]:
        report.fail(
            f"{label} 出现横向溢出：scrollWidth={max(data['htmlScrollWidth'], data['bodyScrollWidth'])} > viewport={data['viewport']}"
        )
    else:
        report.check(f"{label} 无横向溢出")


def audit_accessibility(page: Any, label: str, report: Report) -> dict[str, Any]:
    data = page.evaluate(ACCESSIBILITY_JS)
    for issue in data.get("issues", []):
        if issue.startswith("警告"):
            report.warn(f"{label} {issue}")
        else:
            report.fail(f"{label} {issue}")
    if data.get("controlCount", 0) > 0:
        report.check(f"{label} 可访问名称与 ARIA 基础检查（{data['controlCount']} 个交互元素）")
    else:
        report.warn(f"{label} 未发现可交互元素")
    return data


def check_keyboard_focus(page: Any, report: Report, max_steps: int = 8) -> list[str]:
    page.evaluate("() => { if (document.activeElement instanceof HTMLElement) document.activeElement.blur(); window.scrollTo(0, 0); }")
    order: list[str] = []
    missing_indicator: list[str] = []
    page.evaluate(FOCUS_BASELINE_JS)
    for _ in range(max_steps):
        page.keyboard.press("Tab")
        page.wait_for_timeout(40)
        info = page.evaluate(FOCUS_JS)
        if not info:
            break
        label = f"{info['tag']}:{info['label']}"
        if label in order:
            break
        order.append(label)
        if not info["indicator"]:
            missing_indicator.append(label)
    if order:
        report.check(f"键盘 Tab 焦点顺序（{len(order)} 个焦点）")
    else:
        report.warn("Tab 未聚焦到任何元素，请检查页面是否缺少可交互控件")
    if missing_indicator:
        report.fail(f"键盘焦点缺少可见指示：{', '.join(missing_indicator[:5])}")
    return order


def smoke_click_buttons(
    page: Any,
    url: str,
    report: Report,
    label: str,
    max_clicks: int,
) -> None:
    page.evaluate(
        r"""() => {
          const visible = (el) => {
            if (el.closest("[hidden]")) return false;
            const style = getComputedStyle(el);
            if (style.display === "none" || style.visibility === "hidden") return false;
            const rect = el.getBoundingClientRect();
            return rect.width > 0 && rect.height > 0;
          };
          const buttons = [...document.querySelectorAll("button, [role='button']")].filter(visible);
          buttons.forEach((el, index) => el.setAttribute("data-verify-btn", String(index)));
        }"""
    )
    total = page.locator("[data-verify-btn]").count()
    if total == 0:
        report.warn(f"{label} 未发现按钮，跳过按钮冒烟点击")
        return
    clicked = 0
    skipped = 0
    for index in range(total):
        if clicked >= max_clicks:
            break
        locator = page.locator(f'[data-verify-btn="{index}"]')
        if locator.count() == 0:
            continue
        try:
            text = locator.evaluate(
                "(el) => ((el.getAttribute('aria-label') || '') + ' ' + (el.textContent || ''))"
            )
            if IGNORE_CLICK_RE.search(text) or locator.get_attribute("download") is not None:
                skipped += 1
                continue
            if not locator.is_visible() or not locator.is_enabled():
                skipped += 1
                continue
            locator.evaluate("(el) => { window.__verifyClickTrigger = el; }")
            locator.click(timeout=1500)
            clicked += 1
            page.wait_for_timeout(100)
        except Exception as exc:  # noqa: BLE001 - 交互异常需要汇总报告
            report.fail(f"{label} 点击第 {index + 1} 个按钮失败：{str(exc).splitlines()[0][:160]}")
            continue
        if page.url.split("#", 1)[0] != url.split("#", 1)[0]:
            report.fail(f"{label} 点击按钮后发生了页面跳转：{page.url[:120]}")
            page.goto(url, wait_until="load", timeout=15000)
            break
        # 关闭可能弹出的对话框/抽屉，避免遮挡后续按钮。
        dialog_state = page.evaluate(DIALOG_STATE_JS)
        if dialog_state["dialogs"]:
            modal_dialogs = [dialog for dialog in dialog_state["dialogs"] if dialog["modal"]]
            if modal_dialogs:
                page.wait_for_timeout(180)
                dialog_state = page.evaluate(DIALOG_STATE_JS)
                modal_dialogs = [dialog for dialog in dialog_state["dialogs"] if dialog["modal"]]
                for dialog in modal_dialogs:
                    if not dialog["insideFocus"]:
                        report.fail(
                            f"{label} 打开模态对话框后焦点未移入对话框（当前焦点在 {dialog_state['activeTag'] or '无'}）"
                        )
                        break
            opened_count = len(dialog_state["dialogs"])
            page.keyboard.press("Escape")
            page.wait_for_timeout(300)
            after_close = page.evaluate(DIALOG_STATE_JS)
            if after_close["dialogs"]:
                first = after_close["dialogs"][0]
                report.fail(
                    f"{label} 按 Esc 未关闭可见对话框（{first['tag']}，焦点在 {after_close['activeTag'] or '无'}）"
                )
            else:
                focus_restore_failed = (
                    modal_dialogs
                    and after_close["triggerConnected"]
                    and not after_close["triggerRestored"]
                )
                if focus_restore_failed:
                    report.fail(
                        f"{label} 关闭模态对话框后焦点未回到触发元素（当前焦点在 {after_close['activeTag'] or '无'}）"
                    )
                else:
                    report.check(f"{label} 对话框 Esc 关闭与焦点恢复（{opened_count} 个）")
        if page.url.split("#", 1)[0] != url.split("#", 1)[0]:
            report.fail(f"{label} 交互后页面地址发生变化：{page.url[:120]}")
            page.goto(url, wait_until="load", timeout=15000)
            break
    if clicked:
        report.check(f"{label} 按钮冒烟点击（{clicked} 个，跳过 {skipped} 个）")
    if total > clicked + skipped:
        report.warn(f"{label} 仅走查前 {clicked} 个按钮，剩余 {total - clicked - skipped} 个未点击")


def run_browser(
    browser: Any,
    url: str,
    screenshots_dir: Path,
    report: Report,
    max_clicks: int,
) -> None:
    viewports = [DESKTOP, MOBILE]
    focus_order: list[str] = []
    for viewport in viewports:
        label = viewport["name"]
        context = browser.new_context(
            viewport={"width": viewport["width"], "height": viewport["height"]},
            device_scale_factor=1,
        )
        page = context.new_page()
        console_errors: list[str] = []
        page_errors: list[str] = []
        request_errors: list[str] = []
        external_requests: list[str] = []
        page.on("pageerror", lambda exc: page_errors.append(str(exc)))
        page.on(
            "console",
            lambda message: console_errors.append(message.text)
            if message.type == "error"
            else None,
        )
        page.on("requestfailed", lambda request: request_errors.append(request.url))
        page.on("request", lambda request: external_requests.append(request.url)
                if not request.url.startswith(("http://127.0.0.1", "data:", "blob:", "about:"))
                else None)
        page.on("dialog", lambda dialog: dialog.dismiss())
        try:
            page.goto(url, wait_until="load", timeout=20000)
        except Exception as exc:  # noqa: BLE001
            report.fail(f"{label} 页面加载失败：{str(exc).splitlines()[0][:160]}")
            context.close()
            continue
        page.wait_for_timeout(250)

        snapshot = page.evaluate(SNAPSHOT_JS)
        if not snapshot["title"].strip():
            report.fail(f"{label} 页面标题为空")
        if snapshot["textLength"] < 10 and snapshot["bodyChildren"] == 0:
            report.fail(f"{label} 首屏没有可见内容")
        else:
            report.check(f"{label} 首屏内容可见（文本 {snapshot['textLength']} 字）")
        if not snapshot["hasHeading"]:
            report.warn(f"{label} 页面没有标题性元素（h1/h2/role=heading）")

        collect_overflow(page, label, report)
        access = audit_accessibility(page, label, report)

        if viewport["name"] in ("desktop", "mobile"):
            page.screenshot(path=str(screenshots_dir / f"{label}-first-screen.png"), full_page=False)
            page.screenshot(path=str(screenshots_dir / f"{label}-full.png"), full_page=True)
            report.screenshots.extend(
                [
                    str(screenshots_dir / f"{label}-first-screen.png"),
                    str(screenshots_dir / f"{label}-full.png"),
                ]
            )

        if viewport["name"] == "desktop":
            focus_order = check_keyboard_focus(page, report)

        smoke_click_buttons(page, url, report, label, max_clicks)
        page.wait_for_timeout(150)
        collect_overflow(page, f"{label} 交互后", report)

        if page_errors:
            report.fail(f"{label} 运行时错误：{page_errors[0][:200]}")
        if console_errors:
            report.fail(f"{label} console.error：{console_errors[0][:200]}")
        if request_errors:
            report.fail(f"{label} 请求失败：{request_errors[0][:160]}")
        if external_requests:
            report.fail(f"{label} 发起外部网络请求：{external_requests[0][:160]}")
        if not (page_errors or console_errors or request_errors or external_requests):
            report.check(f"{label} 无运行时错误、console.error 与外部请求")
        if viewport["name"] == "desktop" and access.get("liveRegions", 0) > 0:
            report.check(f"{label} 包含 {access['liveRegions']} 个读屏播报区域")
        context.close()

    # 窄屏只检查首屏布局与横向溢出，避免重复点击。
    narrow_context = browser.new_context(
        viewport={"width": NARROW["width"], "height": NARROW["height"]},
        device_scale_factor=1,
    )
    narrow_page = narrow_context.new_page()
    narrow_errors: list[str] = []
    narrow_page.on("pageerror", lambda exc: narrow_errors.append(str(exc)))
    narrow_page.goto(url, wait_until="load", timeout=20000)
    narrow_page.wait_for_timeout(200)
    collect_overflow(narrow_page, "窄屏 320px", report)
    if narrow_errors:
        report.fail(f"窄屏 320px 运行时错误：{narrow_errors[0][:160]}")
    narrow_context.close()
    report.browser["focus_order"] = focus_order


def parse_args(argv: Optional[list[str]]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="校验 Artifact 源文件并在真实浏览器中走查。")
    parser.add_argument("source", help="HTML 文件或包含 index.html 的源目录")
    parser.add_argument("--slug", help="用于截图目录名，默认取文件名或目录名")
    parser.add_argument(
        "--screenshots-dir",
        help="截图输出目录，默认 $AGENT_DATA_HOME/work/artifact-publish/verify/<slug>",
    )
    parser.add_argument("--max-clicks", type=int, default=30, help="每个视口最多冒烟点击的按钮数")
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    source = Path(args.source).expanduser().resolve()
    slug = artifact_server.normalize_slug(args.slug, source)
    report = Report(source=str(source), slug=slug)

    validation, html_text = artifact_server.bundle_source(source)
    report.title = validation.title
    if validation.errors or html_text is None:
        for error in validation.errors:
            report.fail(error)
        print(json.dumps({"status": "failed", **report.__dict__}, ensure_ascii=False, indent=2))
        return 1
    report.check("打包与静态校验")
    report.checks.extend(validation.checks)
    check_js_syntax(html_text, report)

    screenshots_dir = (
        Path(args.screenshots_dir).expanduser().resolve()
        if args.screenshots_dir
        else artifact_server.agent_data_root()
        / "work"
        / "artifact-publish"
        / "verify"
        / slug
    )
    screenshots_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "index.html").write_text(html_text, encoding="utf-8")
        with LocalServer(root) as server:
            url = f"http://127.0.0.1:{server.port}/index.html"
            try:
                from playwright.sync_api import sync_playwright
            except ImportError:
                report.browser["status"] = "skipped"
                report.browser["reason"] = "当前 Python 未安装 Playwright"
                print(
                    json.dumps(
                        {"status": "incomplete", **report.__dict__},
                        ensure_ascii=False,
                        indent=2,
                    )
                )
                return 2
            try:
                with sync_playwright() as playwright:
                    browser = playwright.chromium.launch(headless=True)
                    try:
                        run_browser(browser, url, screenshots_dir, report, args.max_clicks)
                    finally:
                        browser.close()
                report.browser["status"] = "ran"
            except Exception as exc:  # noqa: BLE001 - 浏览器未安装或启动失败
                report.browser["status"] = "unavailable"
                report.browser["reason"] = str(exc).splitlines()[0][:200]
                report.warn("真实浏览器未能启动，浏览器走查未完成")
                print(
                    json.dumps(
                        {"status": "incomplete", **report.__dict__},
                        ensure_ascii=False,
                        indent=2,
                    )
                )
                return 2

    status = "failed" if report.failures else "passed"
    print(json.dumps({"status": status, **report.__dict__}, ensure_ascii=False, indent=2))
    return 0 if status == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())