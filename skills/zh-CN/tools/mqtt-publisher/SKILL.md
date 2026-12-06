---
name: mqtt-publisher
description: 使用自然语言管理 MQTT 环境和接收方配置，并向指定主题发送消息。
disable-model-invocation: true
---

# MQTT 消息发送

使用本包的 `scripts/mqtt_publish.py` 管理 YAML 配置和发布消息。默认配置位于 `~/agent-data/skills/mqtt-publisher/config.yaml`；用户指定其他路径时，所有命令使用 `--config`。Python 需要 3.9 或更新版本；依赖安装见 `scripts/requirements.txt`。缺依赖时告知安装命令，不假装发送成功。

## 适用与不适用

- 适用：管理 MQTT 环境与接收方配置，向指定主题发布文本或文件消息。
- 不适用：搭建或修改 Broker、实现订阅端、保证端到端送达；这些不在本技能范围内。

## 配置

- 根据用户提供的信息用 `config set-env` 新增或更新环境，用 `config set-recipient` 新增或更新接收方，用 `config list` 或 `config show` 查看。参数与示例见 [命令说明](references/commands.md)。只更新用户指定的字段，保留其他记录和字段；新增环境需要 Broker 地址，新增接收方需要已存在的环境与主题。
- 默认请用户自行设置密码环境变量，配置中保存变量名称；用户明确要求直接保存时，将密码写入 YAML 的 `broker.password`。不要在命令或回复中回显密码；查看配置时隐藏密码。
- 信息不足时只询问缺失的必要项；不推测 Broker、接收方、主题或消息。接收方 IP 是记录信息，实际通过 MQTT 主题路由。用户要求按设备 IP 定向发送时，必须知道设备订阅的主题或业务协议，不能推断 IP 会自动完成路由。

## 发送

- 用户指定接收方昵称时使用其环境和主题；也可按用户要求显式覆盖环境、Broker 地址、端口、主题、QoS 和 retain。直接给出环境时，主题可来自参数或该环境的默认主题。使用 `--message` 发送 UTF-8 文本，或 `--file` 原样发送文件字节；不改写消息。
- 用户明确要求发送即执行，无需额外确认。执行时脚本展示实际环境、接收方、Broker、主题、QoS、retain 和消息字节数；不要将不可信内容拼接成 shell 代码。
- 根据脚本退出状态报告结果。QoS 0 只表示客户端完成发送；QoS 1/2 成功表示 Broker 确认发布，均不代表订阅方已收到或处理。失败或超时不得报告为成功；超时可能已经发送，提醒用户确认后再重试。

## 交付

```text
结论：已发送 / 未发送 / 未确认
目标：环境、接收方、Broker、主题、QoS、retain
证据：脚本退出码与必要输出
未确认：超时、订阅方未确认或待重试
```
