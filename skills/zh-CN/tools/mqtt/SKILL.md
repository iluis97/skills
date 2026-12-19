---
name: mqtt
description: 管理 MQTT 环境，订阅任意主题、发布消息，并按命名 source/target 在两个 Broker 之间转发，支持文本和二进制载荷；用于 MQTT 配置、发布、订阅和转发，不用于搭建或修改 Broker、持久化消息或保证端到端送达。
disable-model-invocation: true
---

## 适用

- 管理 MQTT 环境；向任意 Broker/主题发布；订阅任意主题过滤器并输出消息；按命名 source/target 在两个 Broker 之间转发。

## 约束

- 仅操作 MQTT 客户端和本技能配置；Broker 配置、消息持久化和业务协议转换由独立任务处理。

### 配置与安全

- 使用本包 `scripts/mqtt.py` 管理 YAML 配置，执行发布、订阅和转发。默认配置位于 `$AGENT_DATA_HOME/config/mqtt/config.yaml`（默认 `~/agent-data`），可复制 [示例配置](assets/config.example.yaml) 后修改；用户指定其他路径时所有命令用 `--config`。需要留痕时用 `--log-file` 写 JSONL，默认不写，建议放 `$AGENT_DATA_HOME/logs/mqtt/`。Python 需要 3.9+，依赖见 `scripts/requirements.txt`；缺依赖时告知安装命令，不假装执行成功。
- `source` 是环境 + 订阅过滤器列表 + QoS，`target` 是环境 + 发布主题 + QoS/retain；target 不写主题时保留源主题，不写 QoS/retain 时沿用源消息；source 和 target 只引用已存在环境。只更新用户指定的字段，保留其他记录和字段；新增环境需要 Broker 地址，新增 source 需要环境和过滤器，新增 target 需要环境。
- 密码写入配置 `broker.password`。配置文件放在仓库外，目录权限 `700`、文件权限 `600`，不提交或分享带真实密码的配置，共享时只提供示例模板；不在命令或回复中回显密码，查看配置时隐藏密码。
- 信息不足时只询问缺失必要项，不推测 Broker、主题或消息；接收方 IP 是记录信息，实际通过 MQTT 主题路由。

### 操作语义

- **发布**：指定接收方昵称时使用其环境和主题，也可显式覆盖；`--message` 发送 UTF-8 文本，`--file` 原样发送文件字节。执行时展示实际目标、主题、QoS、retain 和字节数，不把不可信内容拼接成 shell 代码。QoS 0 只表示客户端完成发送，QoS 1/2 成功表示 Broker 确认发布，均不代表订阅方已收到或处理；失败或超时不得报告为成功。
- **订阅**：`--source NAME` 复用已保存配置，`--topic` 和 `--qos` 可临时覆盖；也可用 `--env` 或 `--host` 直连并用 `--topic` 指定一个或多个过滤器（允许 `+` 和 `#`）；`--count` 或 `--duration` 控制退出。默认 `--format text`，`--format jsonl` 每行一个 JSON，二进制载荷用 base64 不丢字节。消息写 stdout，连接状态和统计写 stderr；Ctrl-C 正常退出并打印已接收条数。
- **转发**：一次 relay 只处理一条 source→target 路由，多路由分别启动进程，不在配置里建路由表；默认保留源主题、QoS 和 retain，可用 `--dest-*` 覆盖；源和目标指向同一 Broker/主题时默认拒绝，确认无回环再加 `--allow-loop`。转发尽力而为：目标发布失败会记录并计数，不重试、不保证端到端送达；队列满时丢弃并记录。

## 参考

- 需要配置参数、命令示例、字段说明或详细行为时，读取 [命令说明](references/commands.md)。

## 交付

```text
结论：已发送 / 已接收 / 已转发 / 未完成
目标：环境或 source/target、Broker、主题、QoS、retain
证据：脚本退出码、收到/转发/失败/丢弃计数、JSONL 事件
未确认：超时、订阅方未确认、目标发布失败或丢弃
```