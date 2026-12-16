# SSH 命令参考

用于构造连接、执行和公钥安装命令。POSIX 示例适用于 sh、bash、zsh、WSL 和 Git Bash；PowerShell 使用对应示例，Windows cmd 下优先改用 PowerShell。

以下示例使用 OpenSSH。把占位符替换为经过校验的实际 IP、已确认用户名和端口；端口默认 `22`，用户名没有默认值。

## 连接与执行

POSIX shell：

```sh
server_ip='<server-ip>'
ssh_user='<confirmed-user>'
ssh_port=22
ssh -T -n -p "$ssh_port" -o "HostName=$server_ip" -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 -o StrictHostKeyChecking=accept-new -o RemoteCommand=none -o PermitLocalCommand=no -o ClearAllForwardings=yes "${ssh_user}@${server_ip}" "<remote-command>"
ssh_exit_code=$?
```

PowerShell：

```powershell
$serverIp = '<server-ip>'
$sshUser = '<confirmed-user>'
$sshPort = 22
ssh -T -n -p $sshPort -o "HostName=$serverIp" -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 -o StrictHostKeyChecking=accept-new -o RemoteCommand=none -o PermitLocalCommand=no -o ClearAllForwardings=yes "${sshUser}@${serverIp}" "<remote-command>"
$sshExitCode = $LASTEXITCODE
```

将 `<remote-command>` 替换为已授权的操作；仅连接时使用以下最小检查：

| 远端 Shell | 最小连接检查命令 |
|---|---|
| POSIX shell | `printf 'SSH_OK\n' && hostname && whoami` |
| Windows cmd | `echo SSH_OK && hostname && whoami` |
| Windows PowerShell | `Write-Output 'SSH_OK'; hostname; whoami` |

网络、主机密钥或认证错误属于连接失败；已执行远程命令但返回非零状态时，按操作失败或该命令的约定解释。

用户指定密钥时加 `-i` 和按当前 Shell 路径语法引用的密钥路径。不假设 Windows 路径可直接用于 WSL，也不假设 POSIX 路径可直接用于 PowerShell。命令中使用经过校验的字面量参数，不把不可信文本拼接成 Shell 代码。

## JavaScript 调用

通过 JavaScript 调用执行工具时，用 `String.raw` 保留命令中的反斜杠；模板内的反引号和 `${...}` 仍需按 JavaScript 语法处理。
执行前检查命令字符串是否符合执行工具、本地 Shell 和远端 Shell 的语法要求。

```javascript
await tools.exec_command({
  cmd: String.raw`ssh -T -n -p 22 -o HostName=<server-ip> -o BatchMode=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 -o StrictHostKeyChecking=accept-new -o RemoteCommand=none -o PermitLocalCommand=no -o ClearAllForwardings=yes <user>@<server-ip> 'printf "SSH_OK\n" && hostname && whoami'`
});
```

## 一条命令安装公钥

以下模板由用户在自己的终端执行，适用于 POSIX 远程账号。把占位符替换为实际值，必要时调整公钥路径；安装命令不添加 `-n`，SSH 需要从标准输入读取公钥。

POSIX shell，存在 `ssh-copy-id` 时：

```sh
ssh-copy-id -i "$HOME/.ssh/id_ed25519.pub" -p <port> -o HostName=<server-ip> <user>@<server-ip>
```

没有 `ssh-copy-id` 时：

```sh
ssh -T -p <port> -o HostName=<server-ip> <user>@<server-ip> "mkdir -p ~/.ssh && chmod 700 ~/.ssh && printf '\n' >> ~/.ssh/authorized_keys && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys" < "$HOME/.ssh/id_ed25519.pub"
```

PowerShell：

```powershell
Get-Content "$env:USERPROFILE\.ssh\id_ed25519.pub" | ssh -T -p <port> -o HostName=<server-ip> <user>@<server-ip> "mkdir -p ~/.ssh && chmod 700 ~/.ssh && printf '\n' >> ~/.ssh/authorized_keys && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
```

远端追加前先写入换行，确保原文件即使没有末尾换行，也能保持公钥行边界。保留现有条目；这些追加命令不去重。使用 `ssh-copy-id` 时，也需注意已安装且带限制的公钥，不使用强制选项追加无限制副本。

`ssh-keygen` 用于交互式创建密钥对；`Get-Content`、`type` 或 `cat` 只读取已有公钥。已有密钥优先复用，不读取私钥。
