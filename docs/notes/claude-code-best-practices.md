# Claude Code 最佳实践（仓库配置、校验与测试）

来源：
- @ClaudeDevs 推文（2026-12-17）与 Lydia Hallie《Rethinking Claude Code best practices》（2026-12-16）：https://claude.dev/blog/rethinking-claude-code-best-practices/
- Addy Osmani《Testing for coding agents》（X Article，2026-12-18）：https://x.com/addyosmani/status/2133821323004760171

用途：维护宿主指令、仓库校验、测试策略与自动化配置时参考。Lydia Hallie 的文章说明模型能力提升和会话变长后，最佳实践如何从“写提示词”转向“配置环境”，并按 Steering、Approving、Checking、Orchestrating 四部分给出做法；Addy Osmani 的文章说明如何为编码代理设计可自行运行的验证与测试。本文只是参考，不要求执行技能时额外加载。

## 要点

- **Steering（指令）**：CLAUDE.md/AGENTS.md 只保留代码中看不到的外部事实、约定与命令；删除目录介绍、全大写强制词、通用步骤和工具能检查的格式要求；保留的规则说明原因；无法违反的硬规则改成 deny rule、hook 或 CI 检查。
- **Approving（审批）**：auto mode 用分类器审查命令，旧的 allow 规则会绕过分类器，需要清理；对不可逆操作、密钥读取和检查文件加 deny rule；用沙箱限制命令运行时的文件、网络和凭据访问；长时间无人值守任务使用隔离的云环境。
- **Checking（校验）**：先用验收测试定义“完成”并在改代码前审查；用 `verify` skill 真实运行项目；用 Stop hook 和 `scripts/check.sh` 强制通过检查；用 CI、CODEOWNERS 和分支保护守住检查文件；PR 先由独立上下文的 Claude 审查，`REVIEW.md` 要求证据并限制 Nit 数量。
- **Orchestrating（编排）**：由一个协调会话拆分任务并启动子会话；云线程不读取仓库 `.claude/settings.json` 的 deny 规则和 hooks，需要靠 CI 和项目指令兜底。

## 测试与验证（Testing for coding agents）

- **验证循环**：给编码代理可自行运行的检查，让它看到失败并修正；没有检查时它会在看起来正确时停下，难以并行委派多条改动。
- **检查质量**：单步运行、无需人工步骤、明确通过或失败、失败信息指出期望与实际、结果确定、足够快；优先启用类型检查、lint 和构建。
- **测试类型**：单元测试用具体输入与期望输出，先确认测试会失败，代理同时写实现和测试时避免同向误解；集成测试尽量使用真实依赖；端到端测试按关键流程约定“不改测试，让实现满足测试”，使用种子数据、稳定选择器与条件等待；属性测试覆盖不变量、边界、幂等与往返；TLA+ 只用于高风险并发或分布式协议。
- **测试治理**：偶发失败按缺陷处理，不靠重跑视为通过；用 CI 与 `CODEOWNERS` 保护测试和校验脚本，并把团队中未写下的规则转成测试用例。

## 与本仓库的关系

- 本仓库已采用：`scripts/check.sh`、CI（`.github/workflows/validate.yml`）、`CODEOWNERS` 与 `REVIEW.md`；`.claude/` 本地配置（deny 规则、Stop hook、verify skill）已移除，沙箱与云环境不启用。
- 测试与校验：`scripts/check.sh` 是单命令、确定且快速的全量入口，`tests/` 与 `scripts/` 由 CI 和 `CODEOWNERS` 保护；技能内的测试约束见 `code-like-me`。当前仓库规模不需要引入 e2e、属性测试或 TLA+ 流程。
- 技能写法与治理仍以[技能契约](../contract.md)和[维护与治理](../maintenance.md)为准；改行为规则按维护文档 §5 做同一任务前后对比。

## 相关经验原则

- 提示词与技能精简：从现有内容出发，删除模型已能稳定完成的笼统指令；改动是假设，需用相同任务的前后对比验证，删减优先。
- 工作组织：写明目标、边界、完成条件和原因；允许换方法并报告阻塞；模型升级后重测旧规则，保留权限、密钥、不可逆操作与用户授权等安全边界；扩大产出时同步建设验证能力，并把实验与长期承诺分开。
- 相关来源：[Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/)、[Addy Osmani](https://x.com/addyosmani/status/2128026328871952420)。