# agent-team

围绕用户目标组织设计、实现和独立检查。Leader 统筹交接与交付，三个专业角色直接使用对应技能。执行规则见[技能入口](../../../skills/zh-CN/workflow/agent-team/SKILL.md)。

## 角色与技能

| 角色 | 使用的技能 | 主要产出 |
|---|---|---|
| Leader | `agent-team` | 有效目标、组织安排、交接与最终汇总 |
| Designer | [design-plan](../../coding/design-plan/README.md) | 方案、取舍、实施与验证安排 |
| Builder | [code-like-me](../../coding/code-like-me/README.md) | 实际变更与自检证据 |
| Reviewer | [acceptance](../../coding/acceptance/README.md) | 独立检查结论、缺陷与证据 |

角色与技能的单向组合关系以 [SKILL.md](../../../skills/zh-CN/workflow/agent-team/SKILL.md) 为准。

## 安装与使用

完成代码交付时，将 `agent-team` 与三个专业技能的完整包一起安装到宿主技能目录。安装后由宿主发现和定位技能，不依赖仓库分类路径。局部任务只加载实际所需技能；缺少必需包时会说明影响，不自动安装或假装已调用。

```text
$agent-team
为订单查询增加导出功能，保留当前权限范围，完成设计、实现与独立检查。
```

只显式调用团队即可，由 Leader 在当前任务范围内委托角色使用专业技能，无需逐个再次调用。宿主有原生调用能力时使用原生入口，否则在宿主允许时读取指定技能文件。手动入口策略和宿主权限限制继续有效。

```text
$agent-team
先完成订单导出设计方案，本次不进入实现。
```

已有充分方案时复用并核对，不强制重新选型；只要求设计时交付方案后结束。设计讨论默认由主线程统筹、一个 Designer 参与；需要其他角色时由用户明确指定。实际代码变更才使用编码技能，纯文档维护不强套代码验收。

```text
$agent-team
我想同时比较几个订单导出方案。先和我讨论各方案的方向与取舍重点，
定好后分别交给多个 Designer，最后汇总比较。本次只做设计。
```

## 宿主无关的组织方式

执行者数量、模型、串并行和复杂度档位由 [SKILL.md](../../../skills/zh-CN/workflow/agent-team/SKILL.md) 定义，本说明不重复；宿主只按本轮范围和授权安排实际执行者。

可以用 `$agent-team（常规）：……` 指定档位；未指定时依据现场判断。指定档位不被静默降级，档位不等于固定人数。

模型解析另由 [agent-model-routing](../agent-model-routing/README.md) 在显式调用时提供，不因启用团队自动加载。

## 决策日志与合并闸门

中大型、多执行者或跨会话任务，用技能包内的[决策日志](../../../skills/zh-CN/workflow/agent-team/references/decision-log.md)记录决策、依据、证据和结果；小任务可以内联。以下命令在技能包目录内运行；安装后按实际技能路径调用。

```bash
python3 scripts/decision_log.py start --path .audit/order-export.tsv
python3 scripts/decision_log.py append --path .audit/order-export.tsv \
  --phase design --decision "选择增量迁移" --why "保留回滚" \
  --evidence "design.md:42" --result chosen
python3 scripts/decision_log.py check --path .audit/order-export.tsv
```

代码需要合并时，Reviewer 先给独立 verdict，rebase 后用 patch-id 核对，合并后读回目标分支。完整顺序见[合并闸门](../../../skills/zh-CN/workflow/agent-team/references/merge-gate.md)。

```bash
python3 scripts/patch_id.py compare --verified <verified-sha> --head HEAD
```

## 交接与返工

各角色输入、问题归属和复核方式见 [SKILL.md](../../../skills/zh-CN/workflow/agent-team/SKILL.md) 与[交接与返工细则](../../../skills/zh-CN/workflow/agent-team/references/handoffs.md)，本说明不重复。

结束、换人或需要新会话接续时，按一页交接格式输出：决定及原因、完成/剩余、关键文件、试过且失败的方法。并行代码任务使用独立 worktree，非代码任务使用独立目录。

## 常见问题

- **四种角色必须由四个 Agent 承担吗？** 不必。人数和调度由宿主决定，同一执行者可以先设计再实现，但不能独立审查自己编写的对象。
- **只讨论设计也会启动 Builder 和 Reviewer 吗？** 默认只委派一个 Designer；用户明确要求其他角色参与时再安排，复杂度和风险不会自动增加参与者。
- **要多个方案，会直接派多个 Designer 吗？** 主线程先与用户确定要比较的方向，再分别委派；用户已给清楚的方向就直接采用。各方案按相同目标和约束比较。
- **单执行者宿主怎么办？** 可以完成设计、实现与自检；无法提供所需独立检查时如实说明，不能把切换视角称为独立审查。
- **Reviewer 还需要用户单独调用验收技能吗？** 不需要。团队委托会显式指定 `acceptance`，其检查结果返回 Leader，独立调用该技能仍可用。
- **内部通过代表用户满意吗？** 不代表。检查只证明指定对象与标准在证据范围内的情况，产品偏好、关键取舍和最终接收仍由用户决定。
- **缺少技能会退回内置流程吗？** 不会，团队不再维护备用的设计、编码和验收方法；会报告缺失与影响，并继续不依赖它的工作。
- **修改仓库后，已安装副本会同步吗？** 不会。需另行同步完整包，并在新会话验证宿主的实际调用行为。
- **什么时候写决策日志？** 中大型、多执行者、跨会话或无人值守任务写入；小任务可以内联，不记录每个工具调用。
- **rebase 后旧验收还有效吗？** patch-id 相同只说明补丁相同；基线、测试或配置变化仍要重跑受影响检查。patch-id 不同就重新验收。
- **怎么确认合并完成？** 读取目标分支或 PR，确认合并提交包含已验收补丁；排队中、已请求自动合并和 CI 绿色都不算完成。
- **外部会话能给 verdict 吗？** 可以，但只接受通过 `validate_verdict.py` 的 verdict 文件或结构化结果；会话自报不算。

## 验证效果

新会话运行真实任务时，观察三个角色是否实际加载指定技能、是否拿到有效输入，方案与实现问题是否回到对应责任方，以及检查是否具有独立性和真实证据。只读说明、结构校验和角色自报都不能证明运行链路已生效。

维护时只在 `SKILL.md` 调整团队规则，专业方法在对应技能维护。保留宿主无关、手动入口和单向组合关系，不引入宿主专属调度引擎、模型配置或重复执行规范。
