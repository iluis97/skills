# MQTT 命令说明

以下命令以本技能包为当前目录，使用 Python 3.9 及以上版本：

```bash
python -m pip install -r scripts/requirements.txt
python scripts/mqtt_publish.py --config mqtt.yaml config set-env 测试环境 --host 192.168.1.20 --port 1883 --username test --password-env MQTT_TEST_PASSWORD --qos 1
python scripts/mqtt_publish.py --config mqtt.yaml config set-recipient 测试设备 --environment 测试环境 --topic devices/test/messages --ip 192.168.1.101
python scripts/mqtt_publish.py --config mqtt.yaml config list
python scripts/mqtt_publish.py --config mqtt.yaml config show recipient 测试设备
python scripts/mqtt_publish.py --config mqtt.yaml publish --recipient 测试设备 --message 'hello'
python scripts/mqtt_publish.py --config mqtt.yaml publish --recipient 测试设备 --file payload.json
python scripts/mqtt_publish.py --config mqtt.yaml publish --env 测试环境 --host 192.168.1.30 --topic devices/test/messages --message 'hello'
```

不指定 `--config` 时使用 `~/agent-data/skills/mqtt-publisher/config.yaml`。`--config` 必须放在子命令之前。使用 `config set-env NAME --tls --ca-file PATH` 启用 TLS 和指定 CA；不指定 CA 时使用系统证书。`--no-tls` 可关闭 TLS，存在 CA 配置时须先从 YAML 删除 `ca_file`。`--retain` 和 `--no-retain` 分别启用和关闭保留消息。发布命令的 `--env`、`--host`、`--port`、`--topic`、`--qos` 和 `--retain`/`--no-retain` 可临时覆盖已保存的值，`--timeout` 控制等待发布完成的秒数，默认 10 秒。

配置可直接编辑，结构如下：

```yaml
version: 1
environments:
  测试环境:
    broker:
      host: 192.168.1.20
      port: 1883
      username: test
      password_env: MQTT_TEST_PASSWORD
      tls:
        enabled: false
    defaults:
      qos: 1
      retain: false
      topic: devices/default/messages  # 可选的默认主题
recipients:
  测试设备:
    environment: 测试环境
    topic: devices/test/messages
    ip: 192.168.1.101  # 仅供记录，不参与路由
```

密码可直接写入 `broker.password`，也可由运行脚本的进程从 `password_env` 指定的环境变量读取；两者同时存在时优先使用 `password`。设置环境变量的语法取决于当前 shell。配置文件被命令更新时会重新序列化，YAML 注释和原有排版不会保留；其他配置字段会保留。MQTT 通过主题路由，接收方须订阅对应主题。TLS 校验证书和主机名；以 IP 连接时，证书也必须包含对应 IP。
