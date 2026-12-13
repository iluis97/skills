# 维护与治理

本文是仓库级维护说明，供维护者和贡献者阅读。技能能力地图见根 [README](../README.md)；技能契约见各技能的 `SKILL.md`，检查项见[技能契约](contract.md)。

## 1. 调用模型

当前是 auto-first：默认允许模型按 description 自动选择；只有带外部副作用、不可逆操作或需要显式授权的技能保持手动。

- 自动技能：`acceptance`、`code-audit`、`code-bugfix`、`code-like-me`、`code-perf`、`code-refactor`、`design`、`requirement-brief`、`task-breakdown`、`gets-me`、`pick-skill`、`ops-java`、`ops-log`、`release-readiness`、`axure-read`、`automation-plan`、`plain-summary`、`prompt-deepen`、`prompt-refine`、`prompt-reframe`、`work-summary`。description 必须写清“做什么 + 何时用 + 不用于什么”，由宿主按描述选择。
- 手动技能：`agent-factory`、`agent-session`、`agent-team`、`git-workflow`、`model-routing`、`mqtt`、`ops-ssh`。它们设置 `disable-model-invocation: true` 和 `allow_implicit_invocation: false`；即使用户提到相关动作，也要先取得明确调用或确认。
- 拆分原则：一个入口只覆盖一种可独立触发的活动。`code-like-me` 只负责新功能、行为变更和接受方案后的实现；缺陷、行为不变重构、性能优化分别由 `code-bugfix`、`code-refactor`、`code-perf` 处理。`requirement-brief`、`design`、`task-breakdown` 分别负责做什么、怎么做、怎么拆。
- 冲突处理：用户点名优先；否则最窄活动优先；候选技能的“不适用”命中即排除；跨阶段按 `gets-me → requirement-brief → design → task-breakdown → code-* → code-audit → acceptance` 依赖顺序，只取当前任务需要的环节；仍不确定时用 `pick-skill`，只问一个会改变选择的问题。
- 自动技能可以按决策树或交接顺序进入下一个技能；被调用技能独立加载并满足自身契约，不读取调用方正文代替加载。不得跳过手动技能的显式调用要求，也不把多个技能合并成一次隐式调用。用户显式调用 `agent-team` 后，允许其在任务范围内为 Designer、Builder、Reviewer 分别显式调用 `requirement-brief`/`design`/`task-breakdown`、`code-*`、`acceptance`，无需逐个再次取得用户调用。
- 这项组合授权由 `agent-team` 单向维护。专业技能只声明自身输入、输出和适用边界，不需要了解团队角色、读取调用方技能或依赖其安装。
- 角色必须取得具体技能位置并实际加载完整入口及适用引用；宿主不支持时如实报告。组合规则不能覆盖宿主限制或扩大外部操作授权。
- `agent-session` 保持手动，仅在用户显式调用时把任务交给外部 CLI 代理；其 description 必须保持“做什么 + 何时用”准确。

触发测试由 `tests/test_validate_skills.py` 和 `tests/test_routing.py` 承担：自动技能的 description 必须同时包含触发和不适用标记，`pick-skill` 决策树必须覆盖全部技能，技能表与 frontmatter 的自动/手动必须一致。

### 调用方向与循环

- `pick-skill` 是单向路由入口：只在任务入口使用一次，不把自己列为推荐结果，任何技能不得反向调用或推荐它。`scripts/validate_skills.py` 会拒绝其他技能正文出现 `pick-skill`。
- `agent-factory` 是唯一允许从入口编排 `agent-team` 的技能；其他技能不得回调 `agent-factory`。验证器同时拒绝技能路由到自身，并检查“使用/调用 X”形成的交接图是否成环。
- 主链 `gets-me → requirement-brief → design → task-breakdown → code-* → code-audit → acceptance` 只向前。`acceptance` 的结论交回请求方；上游缺口由请求方决定是否补，不自动回头重跑。
- `agent-team` 和 `agent-factory` 是允许多技能编排的技能：`agent-factory` 必须由用户显式调用；`agent-team` 由用户显式调用，或被 `agent-factory` 在已确认合同内调用。其他技能不回调它们。
- 同一任务中同一技能最多进入一次；交接目标已经执行过时停止并报告，不继续调用。技能正文提到其他技能只用于边界说明，不构成自动调用。
- 检测到反向或重复交接时，保留当前成果和未完成项，说明循环风险，交回请求方；不靠再次调用上游“自愈”。

### 技能调用边界

- `code-like-me`：宿主新增功能、修改现有行为或接受方案后实现时使用；缺陷、重构和性能优化分别用 `code-bugfix`、`code-refactor`、`code-perf`。
- `agent-session`：用户显式调用时，把任务委派给外部 CLI 代理，并在可见或可进入的会话中启动；具体代理命令由调用方给出，具体会话后端由实现层注册和选择，宿主不绑定发起者。
- 显式使用 `agent-session` 委派外部代理时，由它负责启动，不因任务内容是编码而叠加 `code-*`；宿主自己改代码时按活动使用 `code-like-me`、`code-bugfix`、`code-refactor` 或 `code-perf`。
- 用户要求一次性 print/exec 模式、后台静默执行，或只要一条启动命令时，不调用 `agent-session`。
- `agent-session` 的说明变化时，必须跑[技能入口](../skills/zh-CN/workflow/agent-session/SKILL.md)中的边界用例；没有行为对比数据时先保留旧描述。
- `agent-session` 的技能定义文件（`SKILL.md`、`agents/openai.yaml`、`references/`）不得出现具体会话后端名称或具体代理名称；代理预设、后端名称、检测逻辑和命令只允许出现在实现层 `scripts/` 与测试中。新增代理或后端只改实现层，不修改技能契约。`model-routing` 的宿主适配内容可以写明宿主名称，因为它描述路由适配，不绑定会话后端。

### 团队交接与依赖

`agent-team` 的角色映射、技能加载、缺失处理、审查独立性与返工规则以其 `SKILL.md` 为准。完整代码交付需安装 `requirement-brief`、`design`、`task-breakdown`、四个 `code-*` 技能和 `acceptance` 的完整包；只进行局部任务时按实际启用的角色使用。模型路由保持独立，只有显式调用时参与。

设计或实现者的自检不产生独立检查结论。Reviewer 使用 `acceptance` 对对象和证据判定，Leader 核对当前实际成果后汇总；两者均不能代替用户对关键取舍和最终接收的决定。缺少所需独立性或关键证据时，按实际范围交付，不声称整体通过。

## 2. 单一事实来源

- **Agent 规范**：`SKILL.md` + `references/`。规则只在这里维护。
- **索引**：根 `README.md` 的技能表是唯一技能描述入口；`pick-skill` 总览用于选择技能。两者只做导航，不写规则。
- **变更顺序**：先改 `SKILL.md` / `references/`，再同步索引。
- **验证**：结构、契约、调用、索引、链接、JSON 与措辞的可执行检查见 [AGENTS.md 的可执行校验](../AGENTS.md#可执行校验)；语义重复和边界冲突仍靠评审。
- **跨技能行为规范**：进度更新、独立判断、遇阻换方法等跨技能行为放在宿主全局指令（如 `~/.claude/CLAUDE.md`）和仓库 `AGENTS.md`，不写入各技能；技能只保留自身特有的失败模式和交付契约。
- **共享格式**：跨技能复用的格式（如交接）放在 `shared/`，各技能包保留同内容副本，单测校验一致；技能包不链接包外文件。
- **精简**：技能正文给目标、边界、完成标准与适用条件，少写固定步骤；过时规则删除；改动后用同一任务比较质量与成本。

## 3. 术语表

| 术语 | 含义 |
|---|---|
| 验证（verification） | 是否按规格正确实现 |
| 确认（validation） | 是否满足用户需求和目标 |
| 验收（acceptance） | 按验收标准判定是否接受 |
| 自检（self-check） | 实现者执行的检查与结果报告；只陈述事实，不产生验收结论 |
| 审查（review） | 独立于实现者的检查 |
| 复核（re-review） | 修复后的再次检查 |
| 判定权（verdict authority） | 验收结论只由用户或验收环节给出；实现技能不输出通过/不通过 |
| 交付（delivery） | 变更及其影响范围、检查结果、未覆盖项；验收结论由验收环节另行给出 |
| 边界（boundary） | 本次允许改动的范围 |
| 证据（evidence） | 可复核的命令输出、diff、运行结果 |

## 4. 治理

### 技能维护原则

新增或修改技能时按下列目标判断；冲突的旧规则应删除或改写。

- **目标优先**：写清目标、边界、完成条件和原因；只有顺序或完整性影响结果时才固定步骤。
- **量级决定结构**：2x/5x 在现有结构内优化；10x 重新评估计划与结构；100x 通常需要改变产品、架构或协作方式。默认最小充分改动；目标要求数量级变化、现有模型装不下或反复补丁触顶时，才提议结构性重写并取得授权。
- **删过时结构，留必要护栏**：模型或工具能力变化后，删除不再需要的规则、固定角色、窄流程和 booster；权限、密钥、不可逆操作和用户授权等安全边界不删。保留的规则说明适用条件和原因。
- **不强制推理和委派**：不用 IMPORTANT/MUST/CRITICAL、务必、极其重要等词；不强制逐步输出推理或委派子代理；角色是职责，按需启用；使用真实 effort/time/token 限制，不编造预算。强制词和强制推理由 `validate_skills.py` 检查，其余按评审判断。
- **验证最终成果**：按完成条件检查最终成果；不默认审查每次工具调用或中间产物；修复后只复核受影响范围，无新疑点不重复检查。
- **行为评估决定删改**：同一任务、可比配置、明确完成条件，改前改后各跑一次；结构校验和单测不能证明行为更好；没有对比数据时，规则删减先标为候选。

上述原则的来源：[Addy Osmani](https://x.com/addyosmani/status/2128026328871952420)、[Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)。

- **决策记录**：影响多个技能的决策（调用模型、技能拆分、验收模式）记录在本文或 `docs/adr/`。
- **弃用**：直接从仓库删除技能包和对应 `docs/` 说明，并在原索引中说明替代技能；不在仓库内保留归档副本。
- **指标**：入口行数 <800（暂定；拆分稳定后收紧）、技能重叠对数、触发歧义案例、docs/SKILL 重复率、验收 eval 通过率。
- **评审**：新增技能先回答契约；与现有技能重叠时，先改边界或合并，不直接新增。
- **规则生命周期**：规则说明适用条件和所解决的问题；模型或工具能力变化后，以实际任务评估必要性，删除失效或重复的约束。
- **流程投入**：流程深度根据风险、依赖和验证需要确定；仅在顺序或完整性影响结果时固定步骤，探索更高收益方案仍遵守本次目标与授权。
- **效果评估**：调整技能时对比结果质量、完成率和执行成本，不以规则、角色或产出数量衡量改进；结构校验不能替代行为评估。

上述优化的来源、成立条件及在现有技能中的落点，见[Agent 目标与框架经验笔记](notes/agent-ambition-and-harness.md)。该笔记供维护时参考，不作为执行技能时额外加载的规范。

## 5. 行为评估

结构校验和单测只证明技能包完整，不证明规则改变后行为更好。以下改动应做同一任务的前后对比：

- 删除或新增会改变执行行为的规则、场景或验证要求；
- 调整自动触发描述或调用边界；
- 合并、拆分技能或改变交接。

方法：同一任务、可比模型配置和明确完成条件，改前改后各跑一次；记录实际加载的技能、输出、成本与遗漏证据。重大改动可用盲评等方法判断，不要求保留评测记录。只做文档同步、链接修复或错字修正时不需要。

没有对比数据时，规则删减先标为候选，不直接删除。