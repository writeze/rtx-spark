<p align="center">
  <img src="assets/icons/AppIcon-1024.png" width="128" height="128" alt="RTX Spark 图标" />
</p>

<h1 align="center">RTX Spark</h1>

<p align="center">
  <strong>面向无屏 RTX 工作站的低打扰 Liquid Glass 液态玻璃监管、峰值凸显、ToDesk 放行审批与任务分发工具（macOS 原生组件 + 手机端 PWA）。</strong>
</p>

<p align="center">
  <a href="./README.md">English</a> · <strong>简体中文</strong>
</p>

---

<p align="center">
  <img src="assets/screenshots/rtx-spark-liquid-glass-zh.png" alt="RTX Spark macOS Liquid Glass 中文界面" width="860" />
</p>

## 这个项目是什么、解决什么问题

**RTX Spark** 的目的是把一台**不配显示器、长期独立运行的 RTX 工作站**，变成 Mac 桌面和手机上安静、透明、可控的算力伙伴——**形成清晰的工作进度，最大程度减少注意力分散**。

1. **装上之后首先获得什么：**
   - **macOS 原生 Liquid Glass 液态玻璃组件**（原生调用 macOS 26+ `.glassEffect(.clear)`，严格按 4 px 格式塔间距与 `32 → 12 px` 同心圆角构建）；
   - **RTX 零依赖轻量控制服务**（纯 Python 标准库，一套 HTTP/SSE 接口同时支持 Mac 与手机端 PWA）。
2. **它会如何配合你工作：**
   - **息屏无屏一眼看清状态与占用：** 以 **显存占用、温度与息屏状态（`息屏运行` / `息屏待命` / `需关注`）** 为核心，不再用每秒跳动的功耗表打扰注意力。
   - **自然语言 → 中间 SSH/命令行 → 受控执行：** 输入一句话后先生成透明可审计的中间命令（`POST /v1/plan`），查找素材等本地任务可直接由 **Qwen4 等本地模型查索引和字幕执行，更省磁盘与显存空间**，无需常驻调度大模型。
   - **针对模型本身的基线与调优监测：** 按具体已安装模型（如 `qwen4`）记录每次运行的首字延迟与吞吐均值，支持智能体自动选模或人工在模型清单中指定；数值在均值范围内保持静默，调优见效或性能偏离时清晰提示。
   - **ToDesk 放行审批与虚拟桌面一键截屏：** 有人请求 ToDesk 接入时轻提醒限时放行（或白名单自动放行并通知），随时一键把无屏虚拟桌面截图回传到 Mac 或手机。
3. **隐私与安全原则：** 零遥测、仓库不包含任何个人 SSH 配置或私网 IP；服务仅监听本机/局域网/Tailscale 并支持 Bearer 令牌校验，所有操作均在受限白名单内执行。

### 核心特性一览

- **一体化形变主窗口 + 浅色/深色主题切换：** 单窗口在 `420×200` 2:1 小组件与 `520×640` / 加宽 `660×640` 控制台之间原地展开与收起（锚定左上角不漂移）。默认采用清爽纯净浅白配色，支持一键切换深色夜幕，并支持 `A-/A+` 调节对话字号（13–20 pt）。
- **拖拽式多模型组织架构编排（小模型检索调度 + 主力推理 + 视觉看图）：** 在「模型自检」页支持直接拖拽任意模型卡片到三层架构插槽（① 检索/调度/拉取小模型 → ② 主力推理 → ③ 视觉看图），自动写入 SQLite 持久化并实时计算显存并存余量。内置通过 Ollama / HuggingFace GGUF 一键拉取轻量检索与调度小模型（如**腾讯混元 1.8B / 4B**、`qwen3:4b`），主力层支持 **Qwen4（`llama.cpp` GGUF）** 与 Qwen3，视觉层自动接管看图；在 48 GB 显存下支持小模型（锁定 `num_ctx=4096`，仅占 ~1.5 GB）与主力模型并存不互相驱逐，并内置「全链路跑通测试」与「全部模型统一自检」。
- **多模态看图对话与零显存本地记忆：** 对话框支持系统框选截图、剪贴板 `⌘V` 贴图、本地选图和拖拽图片，自动切换至支持视觉的模型并流式返回结果；SQLite 本地记忆保留最近 120 条对话与自定义目录别名。
- **受控工具启动、无屏双烤与内嵌交互式虚拟桌面：** 支持自然语言启动本机压测/工具（遇到 Windows UAC 弹窗时自动切换内置 88°C 温控无屏双烤），提供 ToDesk 限时放行审批，并在「虚拟屏与操控」页内置画面显示与单击/双击/右键/滚轮/键盘输入操控。
- **峰值凸显与双端协同：** 默认 30 秒低频采样并凸显时间窗高点，零依赖 Python 标准库服务同时驱动 macOS 原生应用与手机端 PWA，遵循 [`DESIGN.md`](./DESIGN.md) 的 4 px 间距规范。

---

## 快速开始

### 1. 启动 RTX 控制服务（Windows RTX 工作站或 Mac 演示模式）

仅使用 Python 3.9+ 标准库，无需安装任何第三方依赖：

```bash
# 本地演示模式（内置峰值波形、找素材任务、ToDesk 待放行与 TTFT 诊断数据）
python3 daemon/spark_daemon.py --demo --host 127.0.0.1 --port 7860

# 方式 A：在 Mac 端通过只读 SSH 监控密钥桥接 RTX（无需改动 Windows 防火墙或升级只读密钥权限）
python3 daemon/spark_daemon.py \
  --host 127.0.0.1 \
  --port 7860 \
  --interval 30 \
  --ssh-target "user@192.168.x.x" \
  --ssh-key "~/.ssh/spark_monitor_key" \
  --ssh-command "spark-monitor"

# 方式 B：直接在 Windows RTX 工作站运行（解锁真实目录素材检索、受控命令执行、模型测速与截屏）
# 从 Mac 终端一键交互式部署（不触碰原有只读监控密钥）：
./scripts/deploy_to_rtx.sh user@192.168.x.x "D:\Media"

# 或在 Windows RTX 本机直接运行安装脚本（自动配置仅局域网防火墙、随机 Token 与开机自启）：
powershell -ExecutionPolicy Bypass -File scripts\install_windows_rtx.ps1 -RegisterStartup -MediaRoots "D:\Media"

# 手动启动参数示例：
python3 daemon/spark_daemon.py \
  --host 100.x.x.x \
  --port 7860 \
  --token "your-secret-token" \
  --interval 30 \
  --allow-exec \
  --allow-system-control \
  --media-root "D:\Media"
```

在 Mac 浏览器打开 `http://127.0.0.1:7860`，或在手机 Safari 打开 `http://100.x.x.x:7860/?token=your-secret-token`（点击“分享 → 添加到主屏幕”即可作为手机端 Liquid Glass 控制入口）。

### 2. 编译并启动 macOS 原生 Liquid Glass 应用

需要 macOS 13 及以上系统与 Xcode 命令行工具（`swiftc`）：

```bash
./scripts/build_macos_app.sh
open "dist/RTX Spark.app"
```

点击顶部菜单栏的 RTX Spark 方格格栅图标（或卡片右上角 `•••`），可随时切换 `1:1 静默小卡`、`2:1 展开卡片`、`详情与放行控制台`、切换 `简体中文 / English`，或配置 RTX 服务地址与访问令牌。

### 3. 运行自动化核实测试

```bash
python3 tests/test_daemon.py
```

---

## 核心接口概览

| 接口 | 说明 |
|---|---|
| `GET /v1/summary` | 桌面与手机小组件单次拉取快照：4 态状态、时间窗峰值、峰值高亮波形、主任务进度、虚拟桌面状态、待放行计数与 TTFT 健康度 |
| `GET /v1/events` | 事件驱动 SSE 推送（仅在出现峰值、任务推进或放行请求时推送） |
| `POST /v1/plan` | 预览三层转换：自然语言 → 中间 SSH/CLI 命令计划与风险等级 |
| `GET /v1/tasks` · `POST /v1/tasks` | 查询或幂等提交任务（附完整 `command_plan` 与三层执行记录） |
| `POST /v1/tasks/{id}/refine` · `cancel` | 追加筛选条件（如只留相机原片）或停止剩余步骤并保留已有结果 |
| `POST /v1/access/request` · `/{id}/decide` | 发起 ToDesk 接入请求（或白名单自动放行）、一键限时放行、拒绝或立即收回 |
| `GET /v1/virtual-desktop` · `/frame` · `POST /input` · `/screenshot` | 查询虚拟屏与远控状态、拉取内嵌实时画面、发送鼠标/滚轮/键盘操控，或一键截屏回传 |
| `GET/POST /v1/models/self-check` · `/pull` · `/architecture` · `/architecture/test` | Ollama + `llama.cpp` 全量模型自检、后台拉取模型（支持 Ollama 与 `hf.co` GGUF）、三层角色分工与全链路跑通测试 |
| `GET /v1/tools` · `POST /v1/tools/launch` · `/stop` | 发现并受控启动本机工具或内置 88°C 温控无屏双烤压测 |
| `GET /v1/media/preview` · `GET /v1/media/download` | 授权目录内文件预览与原片流式取回（严格边界校验） |
| `GET /v1/inference` · `POST /probe` · `GET /v1/inventory` | 显存溢出检测、按需首字延迟/吞吐实测，以及 Ollama + `llama.cpp` 统一模型盘点 |

---

## 安全边界

- 不暴露任意远程 Shell 执行能力，不复用管理员 SSH 密钥。
- 所有 ToDesk 放行均带有自动收回时限与“立即收回”按钮；Windows 系统服务启停需显式开启 `--allow-system-control` 且仅允许白名单动作。
- 建议仅绑定本机、局域网或 Tailscale 私网地址，并在非本机环境启用 `--token`。

## 项目文档

- [`DESIGN.md`](./DESIGN.md) — 4 px 格式塔间距体系、同心圆角规则与 Liquid Glass 视觉规范
- [`docs/RTX工作站监管与任务协作-任务书-v0.3.md`](./docs/RTX工作站监管与任务协作-任务书-v0.3.md) — 完整产品需求与阶段验收任务书

## 开源协议

MIT，见 [`LICENSE`](./LICENSE)。
