<img src="assets/icons/AppIcon-1024.png" width="96" alt="RTX Spark icon">

# RTX Spark

[English](README.md) · 中文

RTX Spark 让你在 Mac 和手机上查看一台不接显示器的 Windows RTX 工作站：看状态、派任务、看桌面。

![RTX Spark 中文界面](assets/screenshots/rtx-spark-v2-zh.png)

## 能做什么

### 看状态

- 查看工作站是否在线，以及当前连接方式支持哪些操作。
- 查看 GPU 功耗、温度、利用率和显存用量。
- 查看近期功耗波形和峰值。
- 按需测试模型首字延迟，查看失败原因。

### 派任务

- 提交前查看任务计划、执行通道和限制。
- 在授权目录中查找素材，补充搜索条件或取消任务。
- 预览或下载搜索结果。目录别名也受授权范围限制。
- 在允许执行命令时查看命令输出和退出码。
- 在 Windows 本机发起双烤，查看负载是否升高。

### 看桌面

- 检查用户会话、锁屏状态、DPI 和可用显示区域。
- 在 Windows 用户会话中截屏，查看最新画面。
- 根据最新画面点击。画面过期或显示布局变化时，需要重新截屏。

## 做不到什么（以及原因）

- 直接通过 SSH 执行命令没有交互式用户桌面，不能截屏或点击。当前双烤也只支持 Windows 本机服务。通过 SSH 隧道访问已登录用户启动的服务，可以使用该服务具备的能力。
- 锁屏或没有可用显示区域时看不到桌面。自检不会创建虚拟显示器。
- 普通权限的服务无法点击管理员窗口。点击前无法确认权限时也会拒绝。
- 只读监控密钥不能派发命令。演示模式不会实际执行命令。

## 实验功能

三层模型编排、云端路由、实时画面、输入文字和工具启动默认收起。在设置中打开「实验功能」可查看相关选项。输入文字目前仍由服务端禁用。打开开关不会提升系统权限。

## 快速开始

使用 Python 3.9 或以上版本。在仓库根目录执行命令。

**在 Mac 上试用演示模式**

```sh
python3 daemon/spark_daemon.py --demo
```

打开 `http://127.0.0.1:7860`。演示结束后按 Ctrl+C 停止。

**在 Windows 上安装**

登录要查看桌面的 Windows 用户，在 PowerShell 中运行：

```powershell
.\scripts\install_windows_rtx.ps1 -RegisterStartup
```

默认只监听 `127.0.0.1:7860`。登录计划任务使用普通权限。完整 token 位于 `%USERPROFILE%\.rtx-spark\token.txt`，请在 Windows 上私下查看。

**从 Mac 通过 SSH 隧道连接**

Windows 需已启用 SSH 并允许端口转发。将下方地址换成自己的账号和主机，保持终端打开。

```sh
ssh -N -L 127.0.0.1:17860:127.0.0.1:7860 user@windows-host
```

在浏览器或 Mac 应用中连接 `http://127.0.0.1:17860`，填写完整 token。要构建 Mac 应用，在另一个终端运行 `bash scripts/build_macos_app.sh`，然后打开 `dist/RTX Spark.app`。

**从手机访问局域网**

仅在可信网络中使用。Windows 运行 `.\scripts\install_windows_rtx.ps1 -RegisterStartup -Lan`。手机连接同一局域网，打开安装输出中的工作站地址，填写完整 token。若防火墙规则创建失败，需由管理员处理。从 Mac 部署时可用 `bash scripts/deploy_to_rtx.sh --lan user@windows-host`，省略 `--lan` 则只监听本机。

## 安全

- Windows 安装默认开启 `--allow-exec`。持有 token 的人可以用服务账号的权限执行任意 PowerShell 命令，也能在权限允许时点击桌面。只需监控时加 `-NoExec`。直接运行 Python 时默认关闭命令执行。
- 服务控制默认关闭。`-SystemControl` 开启服务控制接口，实际操作需要管理员权限。`-NoSystemControl` 保留兼容旧命令。关闭服务接口不会限制已授权的任意命令。
- 非回环监听必须设置 token。`-Lan` 监听 `0.0.0.0`，尝试仅允许本地子网通过防火墙。HTTP 明文传输，勿将端口暴露到公网。
- 部署 JSON 默认只显示 token 前四位，不能用于登录。旧版 Swift 客户端需手动填写完整值。兼容选项 `-EmitToken` 会输出明文，详见 docs/README.md。
- SSH 监控使用只读密钥 `--ssh-key`，执行使用独立密钥 `--ssh-exec-key`。不要给只读密钥增加执行权限。

## 验证状态

| 项目 | Mac 自动测试 | 仍需 Windows 真机验证 |
| --- | --- | --- |
| 状态、任务、认证和目录权限 | 本机 HTTP 与临时目录测试 | 实际账号权限、安装和防火墙 |
| GPU、Ollama、双烤 | 模拟负载、超时和温度保护 | 驱动、模型和真实负载 |
| SSH | 假 SSH 进程测试参数、返回值和隧道 | 实际密钥、网络与转发 |
| 桌面 | 模拟会话、截屏、坐标与点击权限 | 多屏、锁屏、权限和点击位置 |

在 Windows 运行 `python daemon/spark_daemon.py --doctor`。它检查本次启动参数，不启动 HTTP。✓ 表示通过，✗ 表示失败，○ 表示跳过或未确认。无失败项返回 0，有失败项返回 3。加 `--demo` 可离线检查。完整检查范围见 docs/README.md。

## API

以下路径均以 `/v1` 开头。设置 token 后，请求使用 `Authorization: Bearer <token>`。静态页面、图标和 manifest 无需认证。

| GET | POST |
| --- | --- |
| `/health`, `/summary`, `/events` (SSE) | — |
| `/plan?prompt=…` | `/plan` |
| `/tasks`, `/tasks/{id}/results` | `/tasks`, `/tasks/{id}/refine`, `/tasks/{id}/cancel` |
| `/access/requests` | `/access/request`, `/access/{id}/decide`, `/access/policy` |
| `/virtual-desktop`, `/virtual-desktop/frame`, `/screenshots/{filename}` | `/virtual-desktop/prepare`, `/virtual-desktop/screenshot`, `/virtual-desktop/input` |
| `/inference`, `/inventory` | `/inference/probe`, `/inference/select-model`, `/inference/config` |
| `/models/self-check`, `/models/pull` | `/models/self-check`, `/models/pull`, `/models/pull/cancel` |
| `/models/architecture` | `/models/architecture/apply`, `/models/architecture/test`, `/models/role` |
| `/tools` | `/tools/launch`, `/tools/stop` |
| `/memory` | `/memory/alias`, `/memory/clear` |
| `/media/preview?path=…`, `/media/download?path=…` | — |

更新记录：[CHANGELOG.md](CHANGELOG.md)

许可：[MIT](LICENSE)
