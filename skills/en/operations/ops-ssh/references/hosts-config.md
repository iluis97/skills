# Nickname Configuration

This file is read conditionally by [`SKILL.md`](../SKILL.md): when the user provides a nickname, or asks to view, save, modify, or delete nickname configuration.

## File Location

- Linux / macOS: `$AGENT_DATA_HOME/config/ops-ssh/config.yaml` (default `~/agent-data`)
- Windows: `%USERPROFILE%\agent-data\config\ops-ssh\config.yaml`
- WSL / Git Bash: use the same relative path under their respective `$HOME`, independent of the Windows home directory.

The configuration directory should be `700` and the file should be `600` (POSIX). When the file does not exist, treat it as "no saved nicknames" and do not create it automatically.

## Structure

```yaml
version: 1
hosts:
  dev-01:
    host: 192.0.2.10
    user: deploy
    port: 22
    identity_file: ~/.ssh/id_ed25519
```

| Field | Required | Rule |
|---|---|---|
| Nickname (the key under `hosts`) | Yes | `^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$`; must not be an IPv4/IPv6 literal; must not contain `@`, whitespace, `*`, `?`; must not start with `-` |
| `host` | Yes | Non-empty string, an IP or hostname; without protocol, port, or path |
| `user` | Yes | Non-empty string, without `@` or whitespace |
| `port` | No | Integer from 1 to 65535, default 22 |
| `identity_file` | No | Absolute path or starting with `~/`; records the path only, does not read the content |

- `version` must be `1`.
- Nicknames are case-sensitive; on save, reject a duplicate name that differs only in case.
- Keep other entries and unknown fields; ignore unknown fields when reading.

## Reading and Resolution

- When the user gives a nickname, read the configuration and match it; on a hit, extract `host`, `user`, `port`, and the optional `identity_file`. The connection command still uses an explicit `HostName` and `user@host`; do not pass the nickname directly to `ssh`.
- Fields the user explicitly provides in this turn override the nickname configuration; if the explicit `host` differs from the address recorded for the nickname, confirm once first.
- When no nickname matches and the target is a single-segment name without `.`/`:`, briefly ask once whether to connect by hostname or to save the configuration first; an IP or a hostname containing `.`/`:` connects in the original way.
- When the configuration file does not exist or cannot be read, `version` is not `1`, an entry lacks `host`/`user`, or the port is invalid, report the path and reason without guessing or silently ignoring it. When the user also supplies an IP, connecting in the original way is still allowed.
- When reporting the target, state the resolution result, e.g. `Target: dev-01 -> deploy@192.0.2.10:22`.

## Saving, Modifying, and Deleting

- Write the configuration only when the user explicitly requests it; connecting itself does not modify the configuration.
- Before adding, confirm the nickname, `host`, and `user`; when the username is missing, ask once and do not default to `root`; when `port` is not given, use 22.
- When the nickname already exists, show the current target first and then confirm overwrite; update only the fields the user specifies and preserve other entries and fields.
- Before deleting, state the nickname and target to be deleted, and execute only after an explicit request.
- Saving does not verify connectivity; a successful save does not mean the server is reachable.
- When creating the configuration, create the directory and set permissions; when editing, change only the target entry, preserving comments, layout, and other nicknames.
- Do not save passwords, passphrases, tokens, or private key content in the configuration; `identity_file` records only the path.

## sudo Authentication

- Do not save the sudo password, and do not write the password into commands or files.
- When sudo is needed, first use `sudo -n` to check whether passwordless access is available; when a password is needed, ask the user to complete authentication in their own terminal (e.g. `sudo -v`) or configure `NOPASSWD` for the specific command, then retry.
- The skill does not ask for the sudo password through chat and does not embed interactive password prompts into non-interactive commands.

## Relationship with `~/.ssh/config`

- This configuration serves only ops-ssh and neither reads nor writes or modifies `~/.ssh/config`.
- Existing SSH configuration, ssh-agent, and keys are still reused per the main skill's rules; the nickname configuration does not replace the OpenSSH configuration.

## Error Handling

| Situation | Behavior |
|---|---|
| Configuration file does not exist | Report that the nickname is not configured; the user may connect directly with an IP/username, or authorize saving it |
| Invalid YAML or mismatched version | Report the path and the specific problem; do not guess the content |
| Entry missing `host` or `user` | Report that the nickname is incomplete and ask for the missing item; do not default to `root` |
| Invalid port | Report the configuration error; do not automatically change it to 22 |
| Duplicate nickname | Reject or confirm overwrite before saving |
| Address conflicts with the explicitly provided address in this turn | Confirm once, then connect |
| Writing configuration fails | Report the path and error; do not claim it was saved |
