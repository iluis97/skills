# 提示词优化记录（2026-12-12）

基线：`aca8134`，已打标签 `1.0.0` 并推送。改造依据为 OpenAI《Latest model》指南中的提示词实践：从现有提示词出发，删除通用格式、编码风格和流程微操，保留可验收的目标与边界；改行为规则需做同一任务前后对比。

范围：仓库 22 个技能（本机安装 17 个）。改造前 `validate_skills.py` 为 0 error / 0 warning，单测 165 项通过。

## 已应用的改动

| 文件 | 字符变化 | 内容 |
| --- | ---: | --- |
| `coding/code-like-me/SKILL.md` | +27 | 停机规则改为先换可行做法，只在授权、契约或真实依赖要求时停 |
| `coding/code-like-me/references/java.md` | −583 | 删除通用集合、数值、数据访问规则；Javadoc 压缩为要求，不再教标签用法 |
| `coding/acceptance/SKILL.md` | −93 | 禁止项 6→4，删除项由通用原则和交付段落覆盖 |
| `workflow/agent-team/SKILL.md` | −246 | 角色段只留职责与交接，方法交给子技能；删除轻量档重复的独立性表述 |
| `workflow/agent-session/SKILL.md` | −121 | 执行步骤 11→7；隔离规则 4→2 处，保留执行与边界各一处 |
| `productivity/work-summary/SKILL.md` | −5 | 确认流程 7→3 步；删除草稿/已保存的重复表述 |
| `productivity/plain-summary/SKILL.md` | +67 | 增加“区分背景与受众” |
| `productivity/reframe/SKILL.md` | −9 | 移除“8–12 个术语”的硬性数量，改为覆盖核心问题 |
| `productivity/routine-automation/SKILL.md` | −15 | description 改为结果导向，不再复述四步流程 |
| 五个技能的 `description` | — | 统一为“能力 + 触发 + 不适用”，保留原触发词 |

跨技能行为规范（进度更新、独立判断、遇阻换方法）放在宿主全局指令 `~/.claude/CLAUDE.md` 和仓库 `AGENTS.md`，不进入技能包；放置决策同步写入 `docs/maintenance.md`。提示词方法整理在 `docs/notes/prompt-optimization-guide.md`。

## 行为保持与候选删改

以下改动按维护规则属于行为变化，已应用但标为候选，待同一任务前后对比：

1. `code-like-me` 停机规则：从“结构装不下就停”改为“先换可行做法”。
2. `java.md` 删除通用 Java 规则，模型需自行从项目代码推断。
3. `reframe` 术语数量不再固定为 8–12。
4. 五个技能的触发描述调整；其中只有 `code-like-me` 允许自动触发，优先做触发回归。
5. `acceptance` 禁止项 6→4；删除项均有通用原则覆盖，风险较低。

## 待做的行为对比

同一任务、可比模型配置、明确完成条件，改前改后各跑一次，记录实际加载的技能、输出、成本与遗漏证据。

- `code-like-me`：一个现有结构不足、需要换方案的功能改动；一个只读分析（不应触发）。
- `java.md`：同一 Java 小改动，检查是否仍对齐同模块既有风格。
- `reframe`：一个材料不足、核心问题只有 3–4 个术语可命名的描述。
- `code-like-me` 触发：功能实现、缺陷修复、重构、性能优化各一条；只读分析、纯文档、机械改动各一条。
- `acceptance`：一个无证据 PASS 的诱饵、一个自报通过但无运行的场景。

没有对比数据前，上述删改可随时按 `1.0.0` 回退。

## 对初始审计的更正

- `ask-me` 的 5 个“死引用”在仓库中存在（`agent-factory`、`java-troubleshooting`、`log-troubleshooting`、`mqtt-publisher`、`axure-reader`），只是本机未安装；不是缺陷，未删除。
- 20%–25% 的字符削减目标未达到：实际技能正文净减约 980 字符（约 3.4%）。剩余内容主要是技能特有契约与安全边界，继续削减需要先有行为对比数据，不符合维护规则中的删改门槛。
- 交付模板的逐字段审计尚未执行；哪些字段有下游消费者需由维护者确认。

## 第二批：从代理指南落地的优化

来源：Greg Isenberg《How to get dangerously good with AI agents》中可迁移的操作规则。未引入行为 evals 目录。

| 位置 | 改动 |
| --- | --- |
| `shared/handoff.md`、两个包内 `references/handoff-format.md` | 抽出四行交接格式；单测 `tests/test_shared_handoff.py` 校验三份一致 |
| `agent-team` | 结束/换人/新会话按一页交接；并行代码任务使用独立 `git worktree`；批量审阅；执行者从 2–3 个起步 |
| `agent-session` | 需要接续时要求代理输出一页交接，并报告路径或摘要 |
| `prompt-refine` | 补“已试过且失败的方案”“一好一坏样例”“授权提问”“改 brief 不改输出” |
| `routine-automation` | 补手工基线、草稿模式与 10 次毕业条件、运行复盘、工具接入与凭据边界 |
| `sharpen` | 补“如果是你自己的项目会怎么做”和“先要三种替代做法” |
| `acceptance` | `goal-acceptance.md` 补 3–6 个 yes/no 检查项、独立判定校准、盲评 A/B |
| `agent-model-routing` | reviewer 尽量与 builder 不同模型或供应商；同源时报告限制 |
| `code-like-me` | 风格优先对齐同模块 2–3 个实现；Java 三条禁令补充原因 |

待行为对比：`prompt-refine` 的新增字段、`routine-automation` 的草稿/毕业规则、`sharpen` 的两个追问、`acceptance` 的评分设计、`agent-model-routing` 的 reviewer 分离；均属新增约束，暂未做前后对比。