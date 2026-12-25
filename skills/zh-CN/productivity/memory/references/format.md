# 记忆文件与索引格式

## 记忆文件

路径 `<记忆目录>/<name>.md`，UTF-8，一个文件一个事实。frontmatter 结构：

```text
---
name: kebab-case-slug（与文件名一致）
description: 一句话摘要；召回时凭它判断相关性，需脱离正文自足
metadata:
  type: user | feedback | project | reference
---
```

- 正文可用 `[[slug]]` 关联其他记忆；指向尚不存在的 slug 表示待写条目，保留即可。
- 写入前把相对日期换算为绝对日期。

## 类型判定

| type | 存什么 | 例子 |
|---|---|---|
| user | 用户是谁：角色、偏好、长期背景 | 偏好最小充分实现 |
| feedback | 用户纠正过的工作方式，含原因和应用方式 | 改行为规则要做前后对比 |
| project | 仓库和 git 历史查不到的项目背景、目标、约定 | 模型文件位置、配置名、下载坑 |
| reference | 外部资源指针：URL、看板、工单、文档 | 设计稿地址、需求单号 |

- `feedback` 和 `project` 的正文在事实之后给出 `**Why:**` 与 `**How to apply:**` 两行，说明原因与应用方式。
- 同一主题拆成多条时按事实边界拆，不按会话轮次拆。

## MEMORY.md 索引

- 每条记忆一行：`- [标题](name.md) — 一句话钩子`。
- 每个记忆文件恰有一行对应指针；指针行不复制正文内容。
- MEMORY.md 缺失时先建索引再写入；删除记忆时同步删行。

## memory_check 判级

运行 SKILL.md 校验节给出的 memory_check 命令，输出分两级：

- `ERROR`：frontmatter 缺字段或无法解析、type 越界、name 与文件名不一致、重复 name、索引与文件不同步；交付前须清零。
- `WARN`：`[[slug]]` 暂无对应文件（待写标记）、description 超长；可保留，交付时说明。
