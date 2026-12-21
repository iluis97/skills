# 校验流程

核心交互实现后先校验再发布；修复视觉或脚本问题后重跑受影响项和 `verify.py`。分三层：静态/打包检查、通用浏览器走查、业务分支断言。

## 1. 静态与打包检查

```bash
# 在技能目录下执行；也可以写脚本绝对路径
python3 scripts/artifact_server.py build <html-or-source-dir> -o <bundled.html>
```

- `build` 会内联本地 `<link rel="stylesheet">`、`<script src>`、CSS `@import`/`url()` 与本地图片字体，再检查 `<title>`、viewport、外部资源、网络请求、大小和编码。
- 源目录需包含 `index.html`；本地脚本放在 `</body>` 前，或使用 `defer`（打包器会移到末尾）；不使用带相对 `import` 的模块脚本。
- 若环境有 `node`，可额外检查独立 JS 语法：`node --check app.js`；`verify.py` 会对打包后的内联脚本执行同样检查。

## 2. 通用真实浏览器走查

`scripts/verify.py` 需要带 Playwright 的 Python 环境。先确认当前解释器可用：

```bash
python3 -c "import playwright; print('ok')"
# 若失败，换一个已安装 Playwright 的 Python，例如 python3.14
python3.14 scripts/verify.py <html-or-source-dir> --slug <slug>
```

脚本自动完成：

- 打包并通过本地临时 HTTP 服务加载（验证 CSP 与资源是否真的自包含）。
- 在桌面 `1440×1000`、手机 `390×844` 与窄屏 `320×700` 下检查首屏是否有内容、页面是否横向溢出，并输出首屏/整页截图到 `$AGENT_DATA_HOME/work/artifact-publish/verify/<slug>/`。
- 检查可访问性基础项：`html lang`、重复 `id`、图片 `alt`、交互控件可访问名称、`aria-hidden` 区域内的可聚焦元素、可见对话框的 `aria-modal`/名称、`aria-live` 区域数量。
- 在桌面端按 Tab 检查焦点顺序和可见焦点指示。
- 对可见按钮（跳过下载/导出/打印/删除类）逐个冒烟点击，中途用 Esc 关闭抽屉；如果点击打开模态对话框，检查焦点进入对话框、Esc 能关闭且焦点回到触发元素；同时检查运行时错误、`console.error`、失败请求、外部请求、页面跳转和交互后横向溢出。
- 退出码：`0` 通过，`1` 有失败，`2` 静态通过但浏览器校验未完成（未安装 Playwright 或浏览器启动失败）。退出码 `2` 时不得声称已完成浏览器走查。

常用参数：`--screenshots-dir <dir>` 指定截图位置，`--max-clicks 30` 调整按钮走查数量。按钮很多时通用脚本只覆盖前一批；关键路径仍要写业务断言。

## 3. 业务分支断言

通用脚本不知道业务对错。按页面特点在 `$AGENT_DATA_HOME/work/artifact-publish/verify/<slug>/check_<name>.py` 写一个 Playwright 脚本，直接打开 `build` 产物或 `verify.py` 的本地地址，断言真实语义：

- **看板**：默认 KPI 数值、各筛选组合结果、指标/维度切换、分类与明细联动、键盘 Tooltip；桌面首屏截图确认主图、KPI 和筛选不被过大标题挤走，卡片行没有因拉伸产生大块空白。
- **估算器**：调用页面导出的纯函数与独立公式对比（设置合理容差），覆盖预设、极端值、非法输入、失焦回填、重置和输入同步。
- **架构图**：逐场景断言步骤数、每步唯一当前节点、精确的关联边集合、无相关分支被点亮；播放自动推进/暂停、上一步下一步边界、重置清理、所有节点详情非空、Esc 关闭；窄屏降级视图仍能切换场景和查看详情。
- **流程图/决策导览**：枚举所有根到叶路线，断言每条路线的最终结论、路径节点数与进度 `100`；断言唯一当前节点和精确关联边集合；后退清除恢复节点选择、重置回到开始；键盘捷径/Enter/模式 tab 方向键可用；引导↔全景切换保留已走路径高亮；全景全部节点可打开、详情字段完整、Esc 关闭后焦点恢复；`aria-live` 更新（含重复文案）；手机当前节点在固定操作栏上方可见、窄屏 320px 可操作且无横向溢出。
- **解释器**：滑块边界映射、预设值、自动演示开关、文案与图形同步。

脚本骨架：

```python
from pathlib import Path
from playwright.sync_api import sync_playwright

url = (Path("<bundled.html>")).resolve().as_uri()

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    page.goto(url, wait_until="load")
    page.wait_for_timeout(200)

    # 断言默认状态、交互分支、边界与重置
    page.locator("<selector>").click()
    assert page.locator("<state-selector>").inner_text() == "预期值"

    # 手机视口：桌面内容隐藏、手机内容可见、无横向溢出
    mobile = browser.new_page(viewport={"width": 390, "height": 844})
    mobile.goto(url, wait_until="load")
    assert mobile.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")

    assert not errors, errors
    browser.close()
```

期望值独立写在测试里，不要从页面状态反推。断言失败先判断是实现错误还是测试假设错误，只修改受影响范围后重跑。

## 4. 人工/视觉走查要点

- **首屏与密度**：标题、核心图/结论、主要操作是否在一屏内可理解；有无遮挡、截断、空白或字体回退。重点检查是否有超大标题/范围卡把主图推到折叠线下、卡片被同排拉伸产生大块空白、同一层级卡片高度和标题样式不一致。
- **视觉完成度**：KPI/焦点卡是否有清晰数字层级和适度质感（底色、边框、分隔指标、图标块），但装饰不压过数据；占比/排行是否同时给出占比与派生值，峰值/结论/洞察是否有明确视觉焦点而不是普通段落。
- **减法与标注**：删除不影响理解的装饰，保留分组、选中态和交互边界；检查标题、副标题、卡片标题、图表标签是否重复表达同一信息；关键点是否直接标注，数字是否使用等宽数字，单位、上下标、刻度和图例是否准确并与正文、数据源一致。
- **图表几何**：检查连线箭头方向与终点、刻度间距、对数轴/断轴标识、多序列颜色与图例映射、小多图对齐；数据表用原生 HTML 表格，不用静态图片代替图表或交互。
- **桌面与手机**：检查 1440、1024、768、390、320 宽度；手机端交互控件可点、图表标签不重叠、抽屉/底部 sheet 不超出视口、固定底栏不遮挡当前节点或焦点控件。
- **分支完整**：点击每个 tab/场景、上一个/下一个、播放/暂停、重置、每个可点节点或数据点；确认空状态、错误提示、最末步骤和非法输入都有明确表现。
- **键盘**：只用 Tab/Enter/Space/方向键/Esc 能否完成主流程；焦点可见；状态切换后焦点落在下一步主操作；弹窗/原生 `<dialog>` 内焦点不逃逸，关闭后回到触发元素。
- **读屏提示**：主要区域有标题；图标按钮有名称；状态变化由 `aria-live` 播报，重复文案也重新播报；`aria-pressed`/`aria-current` 与视觉状态一致；引导模式 SVG/隐藏区域不残留可聚焦元素。
- **减少动态效果**：模拟 `prefers-reduced-motion: reduce` 时页面仍可读可操作，不自动播放动画。
- **控制台**：无 `pageerror`、无资源加载失败、无外部请求。

## 5. 修复循环与交付记录

1. 修正问题后重跑 `verify.py`，必要时重跑对应业务断言；不要只重跑一个断言而忽略页面级错误。功能通过后再打开最终截图做一遍减法与标注检查，删掉无功能装饰并修正标注细节，然后重跑受影响检查。
2. 再执行 `artifact_server.py publish <source> --slug <slug>`，确认打包静态校验通过并得到地址。
3. 交付时只写实际执行的检查与结果；Playwright 缺失、浏览器未启动、某个断言未写或未跑完时明确标为未验证，不用“应该没问题”替代。