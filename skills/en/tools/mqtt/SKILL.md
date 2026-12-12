---
name: mqtt
description: Manage MQTT environments, subscribe to any topic, publish messages, and forward between two Brokers using named source/target; supports text and binary payloads.
disable-model-invocation: true
---

# MQTT

Use this package's `scripts/mqtt.py` to manage YAML configuration and perform publishing, subscribing, and forwarding between Brokers. The default configuration is at `$AGENT_DATA_HOME/config/mqtt/config.yaml` (default `~/agent-data`); you can copy the [example configuration](assets/config.example.yaml) and modify it. When the user specifies another path, all commands use `--config`. When an audit trail is needed, use `--log-file` to write JSONL; nothing is written by default, and `$AGENT_DATA_HOME/logs/mqtt/` is recommended. Python 3.9 or newer is required; see `scripts/requirements.txt` for dependency installation. If dependencies are missing, tell the user the install command; do not pretend the command succeeded.

## Applicability

- Applies: Managing MQTT environments; publishing to any Broker/topic; subscribing to any topic filter and outputting messages; forwarding between two Brokers using named source/target.
- Does not apply: Setting up or modifying Brokers, persisting messages, guaranteeing end-to-end delivery, or implementing business protocol conversion; these are outside this skill's scope.

## Configuration

- Use `config set-env` for environments, `config set-recipient` for recipients, `config set-source` for subscription sources (shared by subscribe/relay), and `config set-target` for relay targets; view them with `config list` or `config show`. See the [command reference](references/commands.md) for parameters and examples.
- `source` is a subscription configuration shared by `subscribe` and `relay` (environment + subscription filter list + QoS); `target` is "environment + publish topic + QoS/retain". When target has no topic, it keeps the source topic; when it has no QoS/retain, it follows the source message. source and target only reference existing environments and do not duplicate Broker parameters.
- Update only the fields the user specifies; preserve other records and fields. Adding an environment requires a Broker address; adding a source requires an environment and filters; adding a target requires an environment.
- Passwords are written to the configuration's `broker.password`. Keep the configuration file outside the repository and restrict permissions (directory `700`, file `600`); do not commit or share configurations containing real passwords; when sharing, provide only the example template and let the other party fill in their own password. Do not echo passwords in commands or replies; hide passwords when viewing configuration.
- When information is insufficient, ask only for the missing necessary items; do not guess the Broker, topic, or message. The recipient IP is recorded information; actual routing is through MQTT topics.

## Publishing

- When the user specifies a recipient nickname, use its environment and topic; environment, Broker, port, topic, QoS, and retain can also be explicitly overridden. When giving `--host` and `--topic` directly, `--env` is not required.
- Use `--message` to send UTF-8 text, or `--file` to send the file bytes as-is; do not rewrite the message. When executing, show the actual target, topic, QoS, retain, and byte count; do not splice untrusted content into shell code.
- QoS 0 only means the client finished sending; QoS 1/2 success means the Broker acknowledged the publish, and neither means the subscriber has received or processed it. Failures or timeouts must not be reported as success.

## Subscribing

- Use `--source NAME` to reuse a saved environment, topic filters, and QoS without repeating connection and topic parameters each time; `--topic` and `--qos` can override temporarily. You can also connect directly with `--env` or `--host`, and specify one or more filters with `--topic`; `+` and `#` are allowed.
- `--count` or `--duration` controls exit.
- The default is `--format text`, with two lines per message; `--format jsonl` outputs one JSON per line with the fields time/topic/qos/retain/bytes/encoding/payload. Binary payloads use base64 without losing bytes.
- Messages go to stdout, while connection status and statistics go to stderr for easy pipeline processing. Ctrl-C exits normally and prints the number of messages received.

## Forwarding

- Reference configuration with `--source NAME` and `--target NAME`; you can also connect directly with parameters such as `--source-host`, `--topic`, and `--dest-host`.
- A single relay handles only one source→target route. For multiple sources, multiple targets, or complex topologies, start multiple relay processes separately and do not build a routing table in the configuration.
- After receiving a message from the source, the relay publishes it to the target in order; by default it keeps the source topic, QoS, and retain, which can be overridden with `--dest-topic`, `--dest-qos`, and `--dest-retain`.
- The default is `--format jsonl`, with one line per forwarded record; payloads are included only with `--log-payload`. When the source and target point to the same Broker/topic, the relay refuses by default; add `--allow-loop` after confirming there is no loop.
- Forwarding is best-effort: target publish failures are logged and counted, with no retry and no guarantee of end-to-end delivery; when the queue is full, messages are dropped and logged.

## Delivery

```text
Conclusion: sent / received / forwarded / incomplete
Target: environment or source/target, Broker, topic, QoS, retain
Evidence: script exit code, received/forwarded/failed/dropped counts, JSONL events
Unconfirmed: timeouts, subscriber not confirmed, target publish failure or drops
```