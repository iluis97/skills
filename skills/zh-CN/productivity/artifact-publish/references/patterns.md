# 交互页面模式

制作看板、估算器、解释器、架构图或决策流程时按需取用。以下按场景类型整理可复用的数据、交互与视觉结构，不绑定具体题目；实现时按内容替换数据、字段和文案，只复用结构与验证方法。

## 通用结构

- **单一数据源**：把业务数据、场景步骤、文案和阈值集中成常量；桌面视图、手机视图、详情面板、摘要数字都从同一份数据或纯函数派生。
- **计算与渲染分离**：估算、汇总、图例比例、路径生成写成无 DOM 依赖的纯函数，便于在浏览器中直接断言结果；渲染函数只读取状态并更新 DOM/属性。
- **状态最小化**：只保存用户选择、当前步骤、过滤器等少量状态；派生集合（相关节点、可见数据、KPI）每次重新计算，避免多处状态不同步。
- **HTML 转义**：任何通过模板字符串拼接的动态文本先经过转义函数，尤其是标题、路径标签、用户输入和详情内容。
- **局部更新**：图表或 SVG 结构一次渲染后，交互时切换类名、属性或路径 `d`，不要每次重建整张图而丢失焦点和动画状态。
- **布局组织**：复杂页面按 `$AGENT_DATA_HOME/work/artifact-publish/<slug>/` 拆成 `index.html`、`styles.css`、`app.js` 和可选本地素材；用 `artifact_server.py build` 检查打包结果，最终产物仍是单个自包含 HTML。

## 正文内微交互

- 当正文只有一个局部操作时，将控件和结果放在对应段落旁。只保存用户能改变的状态，金额等结果即时派生。用 `<output>` 播报结果，更新输出时保留按钮焦点。

例如，义卖进度以售出数量为状态。将片段放进 HTML 正文，脚本放在按钮和输出节点之后。

```html
<section aria-labelledby="bake-sale-title">
  <h2 id="bake-sale-title">Bake sale</h2>
  <output id="bake-sale-total"></output>
  <button id="sell-cookie" type="button">Sell a cookie</button>
</section>
<script>
  // Start with 10 cookies sold at two dollars each.
  let cookiesSold = 10;
  const pricePerCookie = 2;
  const total = document.getElementById("bake-sale-total");
  const sellCookie = document.getElementById("sell-cookie");

  /** Update the displayed amount from the current cookie count. */
  function renderTotal() {
    total.value = `$${cookiesSold * pricePerCookie} raised`;
  }

  sellCookie.addEventListener("click", () => {
    cookiesSold += 1;
    renderTotal();
  });
  renderTotal();
</script>
```

- 验证初始为 `$20 raised`，第一次点击后为 `$22 raised`，累计点击三次后为 `$26 raised`。用键盘重复主操作，确认焦点留在按钮。

## 可访问性基座

- 每个页面有 `<html lang="zh-CN">`、唯一 `<title>`、主标题和合理的 `h1/h2/h3` 层级。
- 交互使用原生 `button`、`a`、`input`（必要时 SVG `<g role="button" tabindex="0">` 并处理 Enter/Space）；图标按钮加 `aria-label`，装饰元素加 `aria-hidden="true"`。
- 选中/切换状态用 `aria-pressed`、`aria-current` 或 `role="tab"` + `aria-selected`；动态数字或步骤说明放入 `aria-live="polite"` 区域。重复文案先清空再延迟写入（可用 `ArtifactKit.announce`），否则读屏不会再次播报。
- 多个 tab/模式分段控件支持 `←/→/Home/End` 切换；当前面板之外的区域用 `hidden` 移出可访问树和 Tab 顺序。
- 可见焦点样式必须存在；弹窗/抽屉（包括原生 `<dialog>` 和手机底部 sheet）有可访问名称、打开后焦点移入、Tab 焦点循环、Esc 和背景点击关闭、关闭后恢复原焦点。可复制本包 `assets/artifact-kit.js` 的 `createDialog` 与 `assets/artifact-kit.css` 后按主题改色。
- 状态切换后把焦点移动到下一步主操作（`preventScroll`），并让当前节点/选中项滚动到视野内；有固定底部操作栏时给滚动容器或当前项留出底部空间，不能遮住当前节点和焦点控件。
- 尊重 `prefers-reduced-motion`：停止自动演示、数字滚动、平滑滚动和位移动画，直接呈现最终状态。
- 图表不只靠颜色区分：同时用线型、图例、文字标签或形状；演示/样例数据在页面脚注或顶部明确标注。

## 1. 交互式解释器（概念、原理、过程演示）

- **结构**：顶部核心问题与结论文案 → 主图（SVG 轨迹/几何） → 控件（滑块、预设按钮、播放）→ 解释段落与假设脚注。
- **对数滑块**：跨数量级参数（15 分钟到 24 小时）用 `position → min * (max/min)^(t)` 映射，滑块回显同步用反函数；显示值保留可读单位。
- **图形生成**：固定种子随机（`seededRandom`）生成散点、粒子或采样点，避免每次刷新变化；轨迹/轮廓用 SVG 弧线或路径，几何退化（接近整圆、零长度、自交）时拆段或钳制参数。
- **叙事随状态变化**：用阈值把数值映射成 2–3 句解释文案，文案变化时同步 `aria-live`；预设按钮覆盖常见值，自动演示可用 `requestAnimationFrame` 或定时器，减少动态效果时关闭。
- **验证点**：滑块到数值映射、边界值（最短/最长）、预设切换、自动播放暂停、文案与图形同步、手机端不横向溢出。

## 2. 数据看板

- **结构**：紧凑标题与时间范围 → KPI 卡片行 → 筛选/指标切换 → 主趋势图（SVG 折线/面积）→ 分布图/明细 → 洞察与口径说明。范围/筛选区不要做成过高的大卡片；标题、KPI 和主图应尽量在首屏内同时可见。
- **图表**：按下表选图。点选热区优先用原生按钮，支持鼠标与键盘；筛选使当前点失效时，回退到峰值或首个有效点。
- **交互**：两三个高频互斥选项能在窄屏同排时，用分段按钮显示全部选项与当前状态。选项较多或标签较长时，用原生下拉，统一边框、箭头和焦点样式，保留原生键盘操作。筛选从同一状态更新；图、表、摘要共享筛选结果，重置恢复默认值。
- **数字与动画**：KPI 变化用 rAF 缓动并取消上一次动画；数字用 `font-variant-numeric: tabular-nums`，字号/字重建立清晰层级；`prefers-reduced-motion` 时直接写终值。
- **信息密度与留白**：卡片高度随内容匹配，网格用 `align-items: start` 或让内部内容填满行高，避免一行里矮卡片被拉高产生大块空白。主图、明细和洞察之间保持稳定间距，不靠装饰填洞。
- **明细可行动**：占比列表同时给占比和派生金额/数量；环形图中心或顶部用一句短徽章/结论替代重复副标题；时段/排行用强调色标峰值并给出汇总或看点；洞察用独立 callout/胶囊呈现，而不是普通虚线段落。
- **焦点卡质感**：KPI 或选中日详情卡可用低饱和底色、细边框、装饰环、天气图标块和分隔指标形成视觉焦点；hover/按压有轻微反馈，但装饰不能遮挡或压过数值。
- **验证点**：默认 KPI、各筛选组合的结果、指标切换、键盘 Tooltip、方向键切换 tab、窄屏布局（含 320px）、无 console 错误；桌面 1440×1000 截图检查首屏密度、卡片高度平衡、大块空白与视觉焦点。

### 按分析目的选图

| 分析任务 | 图表 | 直接标注与验收 |
| --- | --- | --- |
| 看连续日期的走势与转折 | 折线，X 轴按实际日期间隔排点 | 标注有判断价值的峰值、低谷或转折。缺失日期留断点；确需跨缺口连线时用虚线并说明。其他观测值放入点选详情和表格。 |
| 比较周度、同期、品类或时段 | 零基线柱形或横条，使用共同刻度 | 标注重点值、单位及覆盖范围。覆盖天数不同时优先比较日均，明细保留合计与天数；缺失标「无明细」，反推值标「约」。 |
| 看构成比例 | 两组用分段条，少数类别的整体构成可用环图，排序比较用横条 | 图例给类别和占比，金额存在时同时给金额。以全期总额为分母时，筛选单一类别仍保留原占比和排名；条长和标签使用同一分母。 |

### 分析面板与控件示例

以下片段展示通用结构。由调用方传入已格式化的摘要、占比标签和同口径的分子、分母。实际看板用同一选择状态更新主图、数据表与说明。用语义变量复用面板底色、分隔线、选中态和焦点色，项目已有设计变量时映射到项目变量。

```html
<section class="analysis-panel" aria-labelledby="example-heading">
  <h3 id="example-heading">销售结构</h3>
  <div class="segments" role="group" aria-label="摘要指标">
    <button type="button" data-metric="revenue" aria-pressed="true">营收</button>
    <button type="button" data-metric="orders" aria-pressed="false">订单</button>
  </div>
  <label class="select-field">
    <span>筛选范围</span>
    <span class="select-shell"><select data-scope></select></span>
  </label>
  <output id="example-summary" aria-live="polite"></output>
  <p data-share-label></p>
  <div class="share-track" aria-hidden="true"><span></span></div>
</section>
<style>
  .analysis-panel {
    --surface: #fffdf8;
    --ink: #29241e;
    --line: #e4dacb;
    --accent: #244538;
    --focus: #a04d32;
    padding: 1rem;
    border: 1px solid var(--line);
    border-radius: 12px;
    background: var(--surface);
    color: var(--ink);
    font-variant-numeric: tabular-nums;
  }
  .analysis-panel .segments { display: inline-flex; gap: 4px; padding: 4px; background: var(--line); border-radius: 10px; }
  .analysis-panel button { padding: .35rem .65rem; min-height: 36px; border: 0; border-radius: 7px; background: transparent; font: inherit; color: inherit; }
  .analysis-panel button[aria-pressed="true"] { background: var(--accent); color: white; }
  .analysis-panel .select-field { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; margin-top: .5rem; }
  .analysis-panel .select-shell { position: relative; display: inline-flex; max-width: 100%; min-width: 0; }
  .analysis-panel .select-shell::after {
    content: ""; position: absolute; inset-inline-end: .85rem; top: calc(50% - .3rem);
    width: .45rem; height: .45rem; border: solid var(--accent); border-width: 0 2px 2px 0;
    transform: rotate(45deg); pointer-events: none;
  }
  .analysis-panel select {
    appearance: none; min-width: 0; max-width: 100%; min-height: 36px;
    padding: .35rem 2rem .35rem .65rem; border: 1px solid var(--line);
    border-radius: 8px; background: var(--surface); color: var(--ink); font: inherit;
  }
  .analysis-panel select:hover:enabled { border-color: var(--accent); cursor: pointer; }
  @media (forced-colors: active) {
    .analysis-panel select { appearance: auto; padding-inline-end: .65rem; }
    .analysis-panel .select-shell::after { display: none; }
  }
  .analysis-panel select:focus-visible,
  .analysis-panel button:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
  .analysis-panel output { display: block; margin-top: .5rem; }
  .analysis-panel .share-track { height: 7px; border-radius: 7px; background: var(--line); }
  .analysis-panel .share-track span { display: block; height: 100%; border-radius: inherit; background: var(--accent); }
</style>
<script>
  /** 挂载摘要筛选。占比分母为报告的完整统计范围，零分母时隐藏条形。 */
  function mountAnalysisPanel(panel, { summaries, shareLabel, part, total, scopes, onScopeChange }) {
    const buttons = panel.querySelectorAll('[data-metric]');
    const track = panel.querySelector('.share-track');
    // 选项顺序由调用方决定，首项是初始范围。
    const scope = panel.querySelector('[data-scope]');
    scope.replaceChildren(...scopes.map(({ value, label }) => new Option(label, value)));
    scope.disabled = scopes.length === 0;
    scope.addEventListener('change', () => onScopeChange(scope.value));
    panel.querySelector('[data-share-label]').textContent = shareLabel;
    track.hidden = total <= 0;
    if (!track.hidden) track.firstElementChild.style.width = part / total * 100 + '%';

    /** 切换摘要指标并保留按钮焦点。 */
    function selectMetric(metric) {
      buttons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.metric === metric)));
      panel.querySelector('output').value = summaries[metric];
    }

    buttons.forEach(button => button.addEventListener('click', () => selectMetric(button.dataset.metric)));
    selectMetric('revenue');
  }
</script>
```

下拉选项由调用方传入，范围变化通过回调更新统一筛选状态。验证窄屏长标签、键盘选中与可见焦点，以及强制颜色模式下原生箭头可见。

趋势图与表格配套时，日度表列出日期、观测值和缺失状态；周度表列出区间、覆盖天数、实录合计和样本日均。表格用可见标题、行标题及右对齐的数值列。

## 3. 参数估算器 / 计算器

- **结构**：输入区（滑块 + 数字输入联动）→ 结论摘要（回本年限、年节省、自给率）→ 能量/资金流示意 → 计算明细与假设说明。
- **输入绑定**：range 与 number 双向同步；输入为空、非法或越界时标 `aria-invalid` 且暂不重算，失焦时钳制回边界；修改任意手动参数后清除预设选中态，重置回到默认值。
- **纯函数计算**：`calculate(values)` 返回所有中间量（日间负载、直接消纳、充放电、购电、年节省、回本年限等）；年数为 `Infinity` 时文案明确“无法回本”，不显示 `Infinity`。
- **结论分层**：按阈值生成结论标签/颜色和解释句；把未计入项（衰减、电价变化、维护）写在显眼位置。
- **验证点**：默认值、预设切换、极端边界（零值、空置模块、满量程）、非法输入与失焦回填、重置、滑块/数字框同步；用独立公式在 Playwright 中逐项对比 `calculate` 结果。

## 4. 交互式架构图

- **图数据**：节点表（`id/title/layer/icon/role/desc/duties/deps/metric`）和边表（`id/from/to/type/path/label`）；场景表由步骤组成，每步声明 `nodes/edges/reverseEdges/title/description`。桌面 SVG、手机卡片和详情抽屉共享这份数据。
- **桌面渲染**：SVG 一次渲染节点、边、图例、分区和 marker；按场景计算 `relevant/past/current` 集合，交互时只切换状态类并降低无关元素透明度，不清空重建。节点 `<g role="button" tabindex="0">` 支持点击和 Enter/Space。
- **手机渲染**：`≤980px` 切换为按层分组的卡片和当前路径横向轨道，当前节点自动居中；不要直接把大 SVG 缩到手机宽度。
- **步骤播放**：`createStepPlayer` 管理当前步骤、播放/暂停、上一步/下一步、跳到步骤和页面隐藏时停表；末尾禁用“下一步”，播放结束再次点击从头开始；切换场景/重置会停止播放。
- **详情抽屉**：点击任意节点打开抽屉，展示职责、依赖（按类型标签）、指标和所属场景；场景按钮可跳到该节点首次出现的步骤。使用 `createDialog` 获得焦点圈定与恢复。
- **快捷键**：`←/→` 切换步骤、`空格` 播放暂停、`R` 重置、`Esc` 关闭抽屉；抽屉打开或输入控件聚焦时不抢按键。
- **连线语义**：同步/异步/观测分别用实线、虚线/脉冲、点线区分，并提供文字图例；不要把语义只放在颜色里。
- **验证点**：逐场景断言步骤数、每步唯一当前节点/边、精确的关联边集合（无关场景不得点亮其他分支）、播放自动推进与暂停、重置清理、每个节点详情内容与 Esc 关闭、桌面/手机视图切换、无 console 错误。

## 5. 决策流程图 / 规则导览

- **数据模型**：节点表含 `id/type/label/desc/role/materials/sla/outcome/options/to/坐标/尺寸`，类型固定为 `start/decision/action/end`；边由 `options`/`to` 自动派生，避免节点表和边表两份真相。开始/判断/动作/结束同时用形状和文字图例区分（异形标签、菱形、圆角矩形、胶囊），不只靠颜色。每个非结束节点必须有出路，结束节点必须有结论，并能枚举全部根到叶路线。
- **双模式共享状态**：状态只保存 `mode(guided|overview)`、`trail: [{id, choice}]` 和选中节点；引导模式每次只显示当前判断的选项或“继续”，显示当前节点、进度与已走路径摘要；全景模式展示全图、所有节点可点，并保留已走路径高亮。切换模式不丢 trail，重置回到开始节点和引导模式。
- **前进/后退**：选择时把选项写回当前 trail 项再压入下一节点；后退 `pop()` 并把恢复节点的 `choice` 清空，避免残留上一轮选择。全景模式点选只改变详情/选中，不改路径。
- **动态进度**：对树/无环有向图，`completedEdges = trail.length - 1`，`remainingDepth(current)` 取当前节点到最远叶子的边数（带记忆化），进度为 `completedEdges / (completedEdges + remainingDepth) * 100`；开始为 0、结束为 100。含环流程不要递归求深度，改用当前场景总步数或拓扑进度。用 `role="progressbar"` 和 `aria-valuenow` 暴露数值，不能按固定总步数伪造。
- **路由与桌面/手机布局**：固定坐标配合正交 `edgePath()`（同层直线、折线中点 lane、小圆角以及必要的单独垂直分支），桌面 SVG 一次构建后只切换状态类。`≤860px` 时引导模式改为纵向已走路径 + 固定底部操作 dock，全景模式改为按连接嵌套的树形卡片；不要缩小整张 SVG 到手机宽度。当前节点要能滚动到 dock 上方可见位置。
- **节点详情**：桌面右栏检查器/详情面板，手机用原生 `<dialog>` 底部 sheet；展示负责角色、需要的材料、处理时限、下一步或结论。打开前记录触发节点，Esc/关闭后恢复焦点。
- **键盘与播报**：非输入且无弹窗时可支持数字键选择编号选项/继续、Enter/Space 激活节点、模式 tab 的 `←/→/Home/End`；路径变化后在 `requestAnimationFrame` 中聚焦下一步主操作、滚动当前节点，减少动态效果时用 `auto` 滚动。仅展示图形、缺少可访问文本的模式将 SVG 标记 `aria-hidden="true"`，由摘要和 `aria-live` 承担读屏信息；重复提示先清空再延迟写入。
- **验证点**：表驱动遍历每一条根到叶路线，断言最终结论、路径节点数和 `aria-valuenow="100"`；逐步断言唯一 `is-current` 节点与精确的关联边集合（无关分支不能点亮）；后退清除选择、重置清理、键盘捷径/Enter/模式 tab 方向键均可用；全景模式全部节点可打开且详情字段非空、Esc 关闭并恢复焦点；`aria-live` 在重置、选择、返回后播报对应内容（含重复文案）；手机当前节点位于底部操作栏上方、操作按钮可见、320px 无横向溢出。

## 视觉与排版

- 先定主题变量（背景、表面、文字、主色、语义色、圆角、间距、字体），再写组件；避免在几十处硬编码颜色导致状态不一致。
- 首屏必须直接呈现核心内容或结论，不让装饰挤掉主图；标题、副标题、脚注层级清晰。范围说明和筛选器保持紧凑，不用两行超大标题或多余标签行把图表推离首屏。
- 信息层级先靠字号、字重与留白建立，再叠加底色/边框/点缀；同一层级卡片保持一致的圆角、内边距和标题样式，选中/峰值/结论使用有限的强调色。
- 图表表达：关键节点、端点和数据点直接标注，减少反复对照图例；同一指标只呈现一次，不在标题、图表标签、卡片和表格中重复堆叠。能用对齐小多图时不用双 Y 轴；刻度保持均匀，对数轴或断轴必须标明；数字用 `tabular-nums`，单位、上下标、图例与数据源一致。
- 标题与文案：标题用简洁陈述句，同一信息不在主标题、副标题、卡片标题中反复出现；装饰性英文 kicker、副标题和胶囊标签保持克制，不压过数据层级。
- 减法收尾：功能与交互校验后，删除不影响理解的装饰轮廓、光晕或阴影；保留承担分组、可点击边界、选中态和浮层定位的容器，避免为了“干净”删掉交互提示。
- 卡片高度与内容匹配，网格避免默认拉伸导致矮卡片内部出现大块空白；视觉焦点卡（选中日、结论卡）有一个明确的图形或数字焦点即可，不堆叠无意义装饰。
- 断点至少覆盖桌面（≥1024px）和手机（≤480px）；长标签可换行或省略，表格/代码块在窄屏可横向滚动但页面本身不横向溢出。
- 动效服务于状态变化（描线、脉冲、数字变化、路径描边），控制时长并提供 reduced-motion 降级；按压/选中状态要有即时视觉反馈。

## 常见坑

- 用 `innerHTML` 拼接未转义的用户或数据文本，导致 XSS/破版；所有动态文本走转义函数。
- 桌面和手机分别写死两份数据或文案，产生不一致；必须从同一数据源渲染。
- 弹窗只有 Esc 关闭却没有焦点管理，或关闭后焦点丢失；原生 `<dialog>` 同样要显式恢复触发元素焦点，使用对话框控制器。
- 流程后退/重置不清理旧选择，或进度按固定节点数计算；应从 trail 动态计算并断言所有根到叶路径。
- 固定底部操作栏遮住当前节点或焦点控件；滚动容器未预留底部空间，或切换模式时把焦点留在已隐藏的元素上。
- `aria-live` 直接连续赋值相同文本，读屏不重复播报；先清空再延迟写入。
- 多个 `setInterval`/`setTimeout` 不清除，切换场景后继续推进；播放器统一管理定时器。
- `hidden` 属性被 CSS `display:flex` 覆盖；在样式里保留 `[hidden]{display:none!important}`。
- 卡片被 grid 拉伸产生大面积空白，或首屏大标题/装饰把主图推到折叠线下；截图人工走查必须检查密度与高度平衡。
- 校验只看截图或只看代码；必须用 `verify.py` 和分支断言在真实浏览器里走查，修复后重跑。
