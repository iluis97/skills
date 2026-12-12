# SSH Command Reference

Use together with the [main skill](../SKILL.md); first confirm the target username and follow the authentication boundaries. POSIX shell means a `sh` / `bash` / `zsh`-compatible environment, including Linux, macOS, WSL, and Git Bash; PowerShell (Windows native or PowerShell 7) uses the PowerShell examples. On Windows `cmd`, recommend switching to PowerShell; when execution must happen under `cmd`, keep the same options, rewrite them according to the `%VAR%` quoting rules, and do not maintain a third complete set of examples.

The following examples use OpenSSH. Replace the placeholders with the validated actual IP, confirmed username, and port; the port defaults to `22`, and the username has no default.

## Connect and Execute

POSIX shell:

```sh
server_ip='<server-ip>'
ssh_user='<confirmed-user>'
ssh_port=22
ssh -T -n -p "$ssh_port" -o "HostName=$server_ip" -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 -o StrictHostKeyChecking=accept-new -o RemoteCommand=none -o PermitLocalCommand=no -o ClearAllForwardings=yes "${ssh_user}@${server_ip}" "<remote-command>"
ssh_exit_code=$?
```

PowerShell:

```powershell
$serverIp = '<server-ip>'
$sshUser = '<confirmed-user>'
$sshPort = 22
ssh -T -n -p $sshPort -o "HostName=$serverIp" -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 -o StrictHostKeyChecking=accept-new -o RemoteCommand=none -o PermitLocalCommand=no -o ClearAllForwardings=yes "${sshUser}@${serverIp}" "<remote-command>"
$sshExitCode = $LASTEXITCODE
```

When there is a specific remote operation, replace `<remote-command>` with the authorized command and execute it directly, without running a connection probe first. When the user only asks to connect, confirm with the following minimal command:

| Remote shell | Minimal connection check command |
|---|---|
| POSIX shell | `printf 'SSH_OK\n' && hostname && whoami` |
| Windows cmd | `echo SSH_OK && hostname && whoami` |
| Windows PowerShell | `Write-Output 'SSH_OK'; hostname; whoami` |

For a connection-only request, report success only when the exit code is zero and the actual output contains `SSH_OK`. When executing a specific operation, judge by combining SSH errors, remote output, and the command exit code: network, host key, or authentication errors are treated as connection failures; when the remote command has executed but returns a non-zero status, interpret it as an operation failure or per that command's convention.

When the user specifies a key, add `-i` and the key path quoted according to the current shell's path syntax. Do not assume Windows paths work directly in WSL, and do not assume POSIX paths work directly in PowerShell. Use validated literal arguments in commands, and do not concatenate untrusted text into shell code.

## Install a Public Key with One Command

The following templates are run by the user in their own terminal and apply to a POSIX remote account. Replace the placeholders with actual values and adjust the public key path if necessary; the install command does not add `-n`, because SSH needs to read the public key from standard input.

POSIX shell, when `ssh-copy-id` is available:

```sh
ssh-copy-id -i "$HOME/.ssh/id_ed25519.pub" -p <port> -o HostName=<server-ip> <user>@<server-ip>
```

When `ssh-copy-id` is not available:

```sh
ssh -T -p <port> -o HostName=<server-ip> <user>@<server-ip> "mkdir -p ~/.ssh && chmod 700 ~/.ssh && printf '\n' >> ~/.ssh/authorized_keys && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys" < "$HOME/.ssh/id_ed25519.pub"
```

PowerShell:

```powershell
Get-Content "$env:USERPROFILE\.ssh\id_ed25519.pub" | ssh -T -p <port> -o HostName=<server-ip> <user>@<server-ip> "mkdir -p ~/.ssh && chmod 700 ~/.ssh && printf '\n' >> ~/.ssh/authorized_keys && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
```

Write a newline before appending on the remote side so that the public key line boundary is preserved even when the original file lacks a trailing newline. Keep existing entries; these append commands do not deduplicate. When using `ssh-copy-id`, also watch for an already-installed public key that carries restrictions; do not use force options to append an unrestricted copy.

After the user completes the public key installation, retry directly when there is a pending authorized remote operation. When the user asks about the difference between generating a key and displaying a public key, explain: `ssh-keygen` creates a key pair; `Get-Content`, `type`, or `cat` reads an existing public key. When an empty-passphrase key is needed, handle it according to the current PowerShell version or the POSIX shell's native argument-passing method, and do not copy another shell's quoting style.