# 角色模型路由资料

本文件补充配置格式、内置默认和宿主映射；执行入口与输出要求见 [SKILL.md](../SKILL.md)。内置默认见 [assets/roles.json](../assets/roles.json)，可复制 [assets/roles.example.json](../assets/roles.example.json) 作为项目配置起点。分档配置示例演示如何为项目指定模型并按复杂度分配思考强度，示例默认不生效。

## 配置位置与格式

- 项目级配置：`<项目根>/.agent-team/roles.json`，只影响当前项目，可只写需要覆盖的字段；不读取全局角色配置，需要跨项目默认时把公共字段复制到各项目配置。内置默认升级技能时会被覆盖，不直接编辑；配置文件不存在时正常使用内置默认，不报错。
- 只使用标准 JSON，不支持注释。顶层字段：

| 字段 | 说明 |
| --- | --- |
| `version` | 当前为 `1`；缺失按 `1` 处理，大于 `1` 时报告并使用内置默认。 |
| `roles` | 角色默认值，键为 `leader`、`designer`、`builder`、`reviewer`。 |
| `complexity` | 按 `small` / `medium` / `large` 覆盖角色值。 |

角色对象只有 `model`（字符串或 `inherit`，具体模型名由宿主校验）和 `reasoning_effort`（`inherit`、`low`、`medium`、`high`、`xhigh`、`max`）两个字段。示例：

```json
{
  "version": 1,
  "roles": {
    "designer": { "model": "opus", "reasoning_effort": "high" },
    "builder": { "model": "sonnet", "reasoning_effort": "medium" },
    "reviewer": { "model": "opus", "reasoning_effort": "high" }
  },
  "complexity": {
    "large": {
      "designer": { "reasoning_effort": "xhigh" },
      "builder": { "reasoning_effort": "high" },
      "reviewer": { "reasoning_effort": "xhigh" }
    }
  }
}
```

项目配置不设 `hosts` 或 `defaults` 段；同一项目跨宿主使用且模型名不同时，在派发时按宿主替换或在对话中显式指定，不把多套宿主模型名塞回配置；示例模型名按 Claude Code 写，Codex 换成该宿主支持的名称或写 `inherit`。

## 内置默认与复杂度

内置配置不设复杂度覆盖。下表为未指定用户或项目覆盖时的解析结果。

| 复杂度 | Leader | Designer | Builder | Reviewer |
| --- | --- | --- | --- | --- |
| small | inherit | inherit | inherit | inherit |
| medium | inherit | inherit | inherit | inherit |
| large | inherit | inherit | inherit | inherit |

复杂度判断：`small` 目标明确、范围局部、无关键取舍、低风险；`medium` 涉及多模块联动或需方案取舍；`large` 跨系统、高风险或高不确定性。用户已指定复杂度时严格采用，不因“看起来改动很小”静默降级；现场事实与指定明显冲突时先说明事实和影响，由用户确认是否调整。

## 宿主映射

### Claude Code

| 项目 | 规则 |
| --- | --- |
| 调用参数 `model` | 只接受 `sonnet`、`opus`、`haiku`、`fable` 四个别名；不接受完整模型 ID，也不接受 `inherit`；省略参数表示继承。 |
| agent 定义 `model` | `.claude/agents/<role>.md` 的 frontmatter 支持别名、完整模型 ID 和 `inherit`。 |
| 思考强度 | 字段和调用参数都是 `effort`，支持 `low`、`medium`、`high`、`xhigh`、`max`；不要写 `reasoning_effort` 或 `thinking`。 |
| 继承 | agent 定义写 `model: inherit` / `effort: inherit`；调用参数只能省略。 |
| 覆盖与回退 | `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` 会忽略 agent 定义和调用参数的模型；`fork` 忽略 model/effort；允许列表可能触发宿主回退。 |

### Codex CLI

| 项目 | 规则 |
| --- | --- |
| agent 定义 | `~/.codex/agents/*.toml` 或 `.codex/agents/*.toml`；字段包括 `model`、`model_reasoning_effort`。 |
| 继承 | 省略字段，不使用 `inherit` 关键字。 |
| 思考强度 | `model_reasoning_effort`，常用 `low`、`medium`、`high`、`xhigh`。 |
| 版本差异 | per-spawn 传 model/effort 的支持随版本变化；稳定面是 per-agent TOML；派发前核对宿主能力。 |

其他宿主支持 per-role model/effort 时按对应参数应用并核对 schema；只支持全局模型或档位时报告“仅全局生效”，不声称按角色生效；完全不支持时保留默认继承，显式覆盖无法执行时报告限制，其他独立工作可继续。

## 失败与报告

- 配置无效：报告具体路径和键，受影响角色暂停派发，其他独立工作可继续。
- 环境变量覆盖：报告“配置未生效”，例如 `CLAUDE_CODE_EFFORT_LEVEL` 或 `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1`。
- 完整模型 ID 无法按调用参数应用：查找 agent 定义，没有定义时报告，不自动创建文件。
- 角色兼任：同一执行者的角色配置冲突时报告具体差异，由 Leader 在授权内协调，不能推断继承值高于或低于显式档位。
- 宿主确认：文件存在或配置可读不等于宿主已按路由执行。
