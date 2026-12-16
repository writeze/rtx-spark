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

- **去实时常态化，高峰峰值凸显：** 默认每 30–60 秒低频汇总，像天气卡片的“最高 / 最低”一样只标出时间窗内的**功耗峰值与最高温度**（`峰值 138W · 最高 76°`），波形图弱化平稳基线，仅高亮算力波峰。
- **确定性服务管监管，不常驻本地调度大模型：** 采集、峰值聚合、任务队列、虚拟屏检测和放行审批全部由零依赖 Python 轻量服务承担，不额外占显存。自然语言指令采用**三级兜底解析**：
  1. 确定性规则模板（零模型等待）
  2. 可选云端模型（仅在配置后按需调用）
  3. 无云端模型时由本地 Ollama 大模型按需兜底解析，用完交回控制服务执行
- **三层透明执行链路（自然语言 → 中间 SSH/命令行 → 受控执行）：** 在 2:1 展开卡片或手机端输入自然语言，系统先生成透明可核查的中间 SSH/CLI 命令计划（`POST /v1/plan`），再按白名单受控执行，既免去手动开 SSH，又不做黑盒操作。
- **无屏虚拟桌面一键截屏回传（`POST /v1/virtual-desktop/screenshot`）：** 点一下“一键截屏回传”（或直接输入“截一张桌面图”），把 RTX 虚拟桌面画面直接传回 Mac 或手机预览，不用专门开远程桌面确认界面状态。
- **ToDesk 放行审批与无屏虚拟桌面感知：** 有人请求通过 ToDesk 接入时收到轻提醒，一键放行（默认 30 分钟到期自动收回），或对白名单设备自动放行并通知；同时实时感知无屏虚拟显示器（VDD）与远控占用状态。
- **首字延迟（TTFT）与显存溢出按需诊断：** 默认关闭自动 Token 探测，不浪费显存与算力；被动识别 Ollama 模型是否溢出到系统内存，需要时一键执行 8-token 轻探测获取首字延迟（ms）与吞吐（tok/s）。
- **Mac 与手机同一套接口：** 轻量 HTTP + SSE 服务同时驱动原生 macOS Liquid Glass 应用（`RTX Spark.app`）和手机端 Liquid Glass PWA（Safari 添加到主屏幕，经局域网或 Tailscale 即可在手机操控）。
- **中英双语 & 4 px 格式塔间距体系：** 支持中英即时切换，严格遵循 [`DESIGN.md`](./DESIGN.md) 的 4 px 倍数间距、同心圆角（`28 - 16 = 12 px`）和网格对齐（`184 × 2 + 20 = 388 px`）。

---

## 快速开始

### 1. 启动 RTX 控制服务（Windows RTX 工作站或 Mac 演示模式）

仅使用 Python 3.9+ 标准库，无需安装任何第三方依赖：

```bash
# 本地演示模式（内置峰值波形、找素材任务、ToDesk 待放行与 TTFT 诊断数据）
python3 daemon/spark_daemon.py --demo --host 127.0.0.1 --port 7860

# Windows RTX 工作站正式运行（仅绑定局域网或 Tailscale 地址并启用访问令牌）
python3 daemon/spark_daemon.py \
  --host 100.x.x.x \
  --port 7860 \
  --token "your-secret-token" \
  --interval 30 \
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
| `GET /v1/virtual-desktop` · `POST /prepare` · `POST /screenshot` | 查询虚拟屏与远控状态、按需准备 1080p 虚拟屏，或一键截屏回传 PNG（`/v1/screenshots/{id}.png`） |
| `GET /v1/inference` · `POST /probe` | 被动检测显存溢出 + 可选按需首字延迟（TTFT）与吞吐探测 |
| `GET /v1/inventory` | Windows 与 WSL 下的模型只读盘点 |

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
