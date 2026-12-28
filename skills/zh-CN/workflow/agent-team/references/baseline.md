# SPEC 与 Design 双文件基线

## 独立调用（默认）

每个任务用唯一的绝对路径 TASK，通常为项目下的 .agent-team/tasks/<task-id>/。无需工单、仓库初始化、外部 CLI 或其他技能。只读项目用可共享的授权目录，完全不能落盘则报告基线阻塞。所有命令从本技能目录执行。

1. Orchestrator 运行 `python3 scripts/baseline.py init --task "$TASK"`。仅新建，已有任务用 check 接续。填写 spec.md，保留原文和有效约束。单行 source 可引用紧接其后的原文段落。未经确认的推测不写成强制要求。

~~~md
spec_version: V1
source: 用户原文“将提交改为保存，其他行为保持不变”
constraints: 保留提交行为
authority: 本次用户指令

A1 按钮显示“保存”
A2 原点击提交行为不变
~~~

2. 运行 `python3 scripts/baseline.py prepare --task "$TASK"` 获取 V、原始文件 SHA-256 和编号。首次自动填入空白设计模板。仅整理需求时保留待设计文件并交付两份路径，不进入实现或签发 PASS。只读审查记录实际方案、未知项及验证方式。指定一名独立于 Builder 的 Designer 填写 design.md。小任务可精简方案，仍须分人执行。每个编号独占一行，冒号使用半角。

~~~md
design_version: D1
spec_version: V1
spec_sha256: <prepare 返回的完整摘要>
verify: 核对显示文本并触发一次提交

A1 仅替换该按钮的本地文案
A2 沿用原事件绑定
~~~

3. Orchestrator 确认各项决定与验证方式能覆盖要求，运行 `python3 scripts/baseline.py freeze --task "$TASK" --reason "首次按用户指令建立"`。输出 baseline 标识与四个验收字段。把标识和已用/总批次记入 context.md。仅脚本写 current 和 snapshots/，快照以原始字节摘要命名，记录中 previous 链接上一版。首次完整自检后展示候选。
4. 派发实现、跨会话接续、复核与合并前运行 `python3 scripts/baseline.py check --task "$TASK"`，核对结果与派发标识。验收脚本也执行此检查。缺失或不符时暂停受影响操作，按原记录恢复对应快照或走正式变更。不得把漂移直接重新冻结。

## 变更

先 check 保存原 baseline。确认决定权后暂停相关派发，Orchestrator 维护 spec.md，Designer 维护 design.md。改规格后重跑 prepare，由 Designer 将返回的 V 和摘要写回 design.md，更新覆盖关系。V 变化但 D 沿用时增加单行 `reuse: <仍适用的依据>`。按原 freeze 命令附 `--previous <原baseline>` 并在 --reason 写明决定依据。文字变化也需新快照，版本各自保持或递增一级。冻结指针一次替换，未切换前不使用新文件。D 更新、换人或恢复任务均继承本 V 已用预算。

## 可选外部合同

仅调用方显式传入已确认的工单 manifest 时，在 init、prepare、freeze 增加 `--manifest <绝对路径>`。脚本从 manifest 读取 run_id、issue.provider/id、contract.path/version/confirmed_at/sha256，按原始字节核验合同，保留合同正文与“验收清单”下原编号。check 自动核对冻结来源。无需引入外部技能代码。合同缺口报告 BLOCKED(contract_gap)，不得改写本地合同。上游更换合同后，以新 manifest 的 init 在独立暂存目录生成规格，按授权更新首行 V，再将该规格用于正式变更。换 run 本身不重置预算。
