# 角色模型路由资料

本文件补充配置格式、合并规则和宿主映射。执行入口和输出要求见 [SKILL.md](../SKILL.md)；内置默认见 [assets/roles.json](../assets/roles.json)，可复制模板见 [assets/roles.example.json](../assets/roles.example.json)。

## 配置位置

- 项目级：`<项目根>/.agent-team/roles.json`。只影响当前项目，可只写需要覆盖的字段。
- 内置默认：[assets/roles.json](../assets/roles.json)。升级技能时会被覆盖，不直接编辑。

不读取全局角色配置。需要跨项目默认时，把公共字段复制到各项目的 `.agent-team/roles.json`。配置文件不存在时正常使用内置默认，不报错。

## 配置格式

只使用标准 JSON，不支持注释。顶层字段：

| 字段 | 说明 |
| --- | --- |
| `version` | 当前为 `1`；缺失按 `1` 处理，大于 `1` 时报告并使用内置默认。 |
| `roles` | 角色默认值，键为 `leader`、`designer`、`builder`、`reviewer`。 |
| `complexity` | 按 `small` / `medium` / `large` 覆盖角色值。 |

角色对象只有两个字段：

| 字段 | 允许值 |
| --- | --- |
| `model` | 字符串或 `inherit`；具体模型名由宿主校验。 |
| `reasoning_effort` | `inherit`、`low`、`medium`、`high`、`xhigh`、`max`。 |

示例：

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

配置按字段合并，不整段覆盖；只覆盖 `reasoning_effort` 不会丢掉同一角色的 `model`。

项目配置只存通用值。同一项目跨宿主使用且模型名不同时，在派发时按宿主替换，或在对话中显式指定；不把多套宿主模型名塞回配置文件。示例模型名按 Claude Code 写，Codex 请换成该宿主支持的名称或写 `inherit`。

## 合并顺序

每个字段独立查找，先命中者胜：

1. 用户在对话中的明确指定。
2. 项目 `complexity.<level>.<role>.<field>`。
3. 项目 `roles.<role>.<field>`。
4. 内置 `complexity.<level>.<role>.<field>`。
5. 内置 `roles.<role>.<field>`。
6. `inherit`。

省略字段才继续向下回退；写 `inherit` 表示交给宿主继承，不再回退。只有字段在所有配置层都缺失时，才使用 `inherit`。

## 内置默认

模型默认全部 `inherit`；`roles` 是 `medium` 的基础值，`small` 和 `large` 只覆盖思考强度：

| 复杂度 | Leader | Designer | Builder | Reviewer |
| --- | --- | --- | --- | --- |
| `small` | inherit | medium | medium | medium |
| `medium` | inherit | high | medium | high |
| `large` | inherit | xhigh | high | xhigh |

判断类角色（Designer、Reviewer）比执行类角色（Builder）高一档；复杂度上升时整体上调。Leader 通常是主线程，配置可能不适用。

## 复杂度

沿用 `agent-team` 的判断：

| 档位 | 适用场景 |
| --- | --- |
| `small` | 目标明确、范围局部、无关键取舍、低风险。 |
| `medium` | 涉及多文件/多模块联动、需方案取舍或有明确验收标准。 |
| `large` | 跨系统、高风险、高不确定性或需多方并行协作。 |

用户已指定复杂度时严格采用，不因“看起来改动很小”静默降级；现场事实与指定明显冲突时，先说明事实和影响，由用户确认是否调整。

## 宿主映射

### Claude Code

| 项目 | 规则 |
| --- | --- |
| 调用参数 `model` | 只接受 `sonnet`、`opus`、`haiku`、`fable` 四个别名；不接受完整模型 ID，也不接受 `inherit`。省略参数表示继承。 |
| agent 定义 `model` | `.claude/agents/<role>.md` 的 frontmatter 支持别名、完整模型 ID 和 `inherit`。 |
| 思考强度 | 字段和调用参数都是 `effort`，支持 `low`、`medium`、`high`、`xhigh`、`max`。不要写 `reasoning_effort` 或 `thinking`。 |
| 继承 | agent 定义写 `model: inherit` / `effort: inherit`；调用参数只能省略。 |
| 覆盖与回退 | `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` 会忽略 agent 定义和调用参数的模型；`fork` 忽略 model/effort；允许列表可能触发宿主回退。 |

### Codex CLI

| 项目 | 规则 |
| --- | --- |
| agent 定义 | `~/.codex/agents/*.toml` 或 `.codex/agents/*.toml`；字段包括 `model`、`model_reasoning_effort`。 |
| 继承 | 省略字段，不使用 `inherit` 关键字。 |
| 思考强度 | `model_reasoning_effort`，常用 `low`、`medium`、`high`、`xhigh`。 |
| 版本差异 | per-spawn 传 model/effort 的支持随版本变化；稳定面是 per-agent TOML。派发前核对宿主能力。 |

### 其他宿主

- 支持 per-role model/effort 时按对应参数应用，并核对实际 schema。
- 只支持全局模型或全局档位时，报告“仅全局生效”，不声称按角色生效。
- 完全不支持时使用 `inherit`，报告一次，不阻塞其他工作。

## 失败与报告

- **配置不存在**：使用内置默认，正常继续。
- **配置无效**：报告具体路径和键；受影响角色暂停派发，其他独立工作可继续。
- **宿主不支持指定值**：报告具体模型或档位、来源和不支持原因；不静默换模型或降档。
- **环境变量覆盖**：报告“配置未生效”，例如 `CLAUDE_CODE_EFFORT_LEVEL` 或 `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1`。
- **完整模型 ID 无法按调用参数应用**：查找 agent 定义；没有定义时报告，不自动创建文件。
- **角色兼任**：同一执行者兼任多个角色时，按较高思考档位执行；模型冲突时报告并由 Leader 选择。
- **宿主确认**：分别说明计划值、实际提交值和宿主确认值；宿主不返回确认时写“已提交，未确认”。

## 人工核对

1. `assets/roles.json` 和 `assets/roles.example.json` 是合法 JSON，默认表与本文一致。
2. `SKILL.md`、本文和 `assets/` 的相对链接可访问。
3. 合并顺序和 `inherit` 语义没有互相矛盾。
4. Claude Code 与 Codex 的字段名没有混用：Claude Code 用 `effort`，Codex 用 `model_reasoning_effort`。
5. 实际宿主效果在新会话中验证；文件存在或配置可读不等于宿主已按路由执行。