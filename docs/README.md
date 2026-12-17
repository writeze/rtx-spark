# 文档索引

当前版本以根目录两份 README、CHANGELOG 和本目录的《desktop_win_接入说明》为准。v0.2、v0.3 任务书保留作背景，旧版 TODO 和路线图已归入 `archive/`。

## 部署结果与 Swift 兼容约定

安装脚本最后一行以 `SPARK_DEPLOY_JSON=` 开头。默认的 `token` 只有前四位和省略号，例如 `a1b2…`。`token_file` 是 Windows 当前用户的绝对路径，通常为 `%USERPROFILE%\.rtx-spark\token.txt`。脚本用 icacls 取消权限继承，仅保留当前用户的访问权限。

Swift 旧版直接使用 `token`，会把预览值当成凭据。适配前请手动填入完整值。适配时通过已认证的部署连接读取远端 `token_file`，不要在 Mac 本地解析该路径，也不要记录文件内容。读取失败时提示用户手动输入。只有明确给 PowerShell 安装脚本传入 `-EmitToken`，JSON 才会包含明文 token。该选项仅用于兼容，勿在共享终端或日志中使用。默认返回的回环 URL 指向 Windows 本机，Mac 客户端应使用隧道的本地端口。

## 自检范围

`--doctor` 检查本次命令行和环境变量，不读取已运行进程的配置。要核对局域网部署，可在 Windows PowerShell 子会话中运行以下命令，结束后关闭该会话。

```powershell
$env:SPARK_TOKEN = [IO.File]::ReadAllText("$env:USERPROFILE\.rtx-spark\token.txt")
python "$env:USERPROFILE\rtx-spark\daemon\spark_daemon.py" --doctor --host 0.0.0.0 --allow-exec
```

默认安装请把地址换成 `127.0.0.1`。自检不会启动 HTTP、安装软件、修改防火墙或发送点击。Windows 截屏仅在内存中验证，JSON 不含图像。GPU 检查针对本机，Ollama 使用 `SPARK_OLLAMA_URL` 或本机 11434 端口。监控通道使用 `--ssh-target`、`--ssh-key` 和约定的只读命令，执行通道使用 `--ssh-exec-target`、`--ssh-exec-key` 和 `--allow-exec`，只输出固定标记。演示模式跳过这些探测。
