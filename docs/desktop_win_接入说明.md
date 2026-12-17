# Windows 桌面模块接入说明

本批仅提供独立模块和离线测试。现有 HTTP、Swift 和部署流程均未改动。下表行号沿用 06 方案，合并 Neon 分支后请按功能重新定位。D 指 daemon/spark_daemon.py，S 指 macos/RTXSparkApp.swift。

## 接口约定

- 后台用 `probe_desktop()`，不截屏。只有显示区域可用时仍为 `unverified`，`ok=False`。主动检查用 `probe_desktop(verify_capture=True)`，实际取得非全黑 PNG 后才返回 `verified`。成功时 `report["frame"]` 返回最新的 `DesktopFrame`。「检查桌面」后可直接显示并点击该帧，无需再次截屏。
- `checks` 各项含 `status` 和 `message_zh`。只把 `pass` 当通过，`unknown` 表示未确认。显示器存在只说明 `display_ready`，能否查看请检查 `capture_ready is True`。目标窗口未定时 `input_ready=None`。全黑返回 `blank_frame`，不据此判断锁屏。
- `capture_frame(max_width=None, image_format="png")` 返回 DesktopFrame。只接受 PNG，宽度上限为正整数。缩小后 `bounds` 仍为原始物理像素范围。无效选项抛 ValueError，桌面失败抛 DesktopError，读取 `code` 和异常文本。禁止用演示图替代失败结果。
- 图片和元数据必须一起更新。建议响应头使用 `X-Frame-Id`、`X-Captured-At`（UTC）、`X-Session-Id`、`X-Geometry-Id`，并设置 `Cache-Control: no-store`。这些头尚未接入。
- HTTP 层检查 Token、allow_exec 和单独的桌面操作权限后，将客户端随请求提交的 frame_id 作为 `expected_frame_id` 显式传入 `inject_input(payload, expected_frame_id=...)`。禁止由服务端自行填入最新编号。payload 只接受 click、double_click、right_click 和数字 x、y。拒绝显示器之间的空白。文字、快捷键、滚动和唤醒均未开放。
- 当前默认仅保留本进程最近一帧的元数据，有效期从开始截取算起，默认 10 秒，可调用 `set_frame_ttl(seconds)` 设置为有限正数。每帧只允许操作一次，发送前消耗编号。新截图会替换前一帧，多客户端会相互影响。发送失败也要刷新，禁止自动重试。编号不保证窗口内容未变化，权限检查与发送之间仍可能切换前台窗口。
- `events_requested` 和 `events_sent` 只统计原批次。部分发送且最后为按下时尝试补发松开，单列 `release_sent`。完整发送只显示「点击事件已发送」，`target_effect_verified=False`。若操作已抛出异常，恢复 DPI 失败时保留原异常。操作正常结束但恢复失败时报告 `dpi_unavailable`。

## daemon 接入

| 原代码位置 | 接入方式 |
|---|---|
| `D:203-219` | 补充 `capture_ready`、`input_ready`、`checks` 等初始字段 |
| `D:1272-1329` | 改为调用 `probe_desktop()`，保留独立的 ToDesk 等状态 |
| `D:3297-3317` | 调用 `probe_desktop(verify_capture=True)` |
| `D:3330-3443` | 保留演示和平台分支，真实截屏调用 `capture_frame()` |
| `D:3444-3477` | 保留截图登记和事件通知 |
| `D:3480-3573` | 复用 `capture_frame(max_width=...)` |
| `D:3575-3598` | 保留权限、动作和演示检查 |
| `D:3600-3708` | 替换为 `inject_input()` |
| `D:5116-5148` | 使用真实状态和实际耗时 |
| `D:5664` | 继续返回兼容的 `virtual_desktop` 数据 |
| `D:5805-5814` | 支持真实图片类型及画面编号 |
| `D:6016-6029` | 保留现有路由，统一错误返回 |

由 Neon 维护能力表。D:3285-3287 去掉 ToDesk 审批直接写入 display_ready 的逻辑，审批、服务、连接分别报告。summary 只读最近检测结果和时间。图像统一使用 image/png 与 .png，去掉 JPEG 质量参数。

## Swift 接入

接入批次要求 Mac 端桌面标签可见时每 3 秒自动刷新一帧，标签隐藏时停止刷新。

| Swift 行号 | 建议 |
|---|---|
| `S:194-200` 附近 | 增加可选的桌面检测字段 |
| `S:1017-1079` | 请求失败后标记画面过期 |
| `S:1082-1102` | 输入附带画面编号，区分已发送和已完成 |
| `S:1508-1525` | 删除离线状态下的虚假就绪提示 |
| `S:2570-2575` | 修改顶部状态判断 |
| `S:2900-2905` | 同步修改另一处状态判断 |
| `S:3601-3612` | 显示真实自检结果 |
| `S:3641-3664` | 修复图片裁切和坐标换算 |
| `S:3732-3735` | 没有画面时不要直接断定原因是锁屏 |

使用 .fit 显示完整图片。按图片和容器宽高比计算居中后的图片矩形，忽略矩形外点击。坐标减去矩形原点再除以实际显示宽高，点击标记也用同一矩形。失败、过期或切换会话时禁用点击并提示刷新。需兼容旧服务缺少元数据的情况，缺少编号时只允许查看。

## 部署清单

以下四处均需把 daemon/desktop_win.py 与 spark_daemon.py 一起交付，安装后放在同一目录。若合并后主程序导入 capabilities.py，也要同步纳入统一清单。测试和本文档不属于运行时依赖。

| 文件 | 行号 | 当前行为 |
|---|---:|---|
| `scripts/build_macos_app.sh` | 29 | 单独复制 `spark_daemon.py` |
| `macos/RTXSparkApp.swift` | 1683-1687 | 固定部署文件清单 |
| `scripts/deploy_to_rtx.sh` | 25 | 固定上传文件清单 |
| `scripts/install_windows_rtx.ps1` | 26、45 | 单独复制 `spark_daemon.py` |

接入批次取消两个跳过标记并实现断言，分别验证 ToDesk 审批不会改变显示就绪状态、构建资源与两条部署路径及最终安装目录均包含新增模块。检查 Windows 上从安装目录启动时能导入模块。

## Windows 真机验收

| 场景 | 验证目标 |
|---|---|
| Windows ARM64 | ctypes 结构、指针和 API 调用是否正确 |
| 计划任务登录启动 | 是否实际进入目标交互会话 |
| SSH 部署后的回退启动 | 是否出现监控正常但桌面不可用 |
| 无显示器启动 | 是否存在有效显示区域 |
| HDMI 欺骗器 | 是否能获取真实画面 |
| 虚拟显示驱动 | 分辨率与实际获取画面是否一致 |
| 125%、150% 缩放 | 截图和点击是否对应 |
| 混合 DPI 多显示器 | 各显示器边缘点击是否准确 |
| Windows 锁屏 | 是否正确停止截屏和输入 |
| RDP 连接、断开、重连 | 会话和显示状态是否正确更新 |
| 管理员窗口 | 是否正确识别输入限制 |
| UAC 安全桌面 | 是否明确拒绝操作 |
| 长时间连续截图 | GDI 句柄、内存和 CPU 是否持续增长 |

还需在 x64 上复核同一套 ABI。核对 WTSInfoEx 的锁定标志、Default 输入桌面与线程桌面、负原点和竖屏截图方向、绝对坐标边界、双击识别、输入受限时的返回值。测量截取、PNG 缩放编码和传输总耗时，再决定是否调整 10 秒时限。离线 mock 不能证明真实点击生效。
