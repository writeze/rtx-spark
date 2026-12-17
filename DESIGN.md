---
version: "1.0"
name: "rtx-spark-design-system"
description: "RTX Spark 低打扰毛玻璃组件与跨端控制界面规范：半透明液态玻璃基调、银铝硬件标识、SF Pro + PingFang SC 字体层级、以 4 px 为基准的格式塔间距与同心圆角体系。"

colors:
  # Brand & Accent（仅保留 1 个主强调色，克制使用）
  primary: "#5AC8FA"
  primary-hover: "#7DD3FC"
  primary-active: "#0A84FF"
  on-primary: "#0B1220"

  # Glass & Hardware Surfaces（从底到顶的半透明毛玻璃层级）
  glass-base: "rgba(255, 255, 255, 0.12)"
  glass-tint-neutral: "rgba(30, 41, 59, 0.18)"
  glass-tint-warning: "rgba(69, 42, 20, 0.24)"
  glass-nested-slot: "rgba(11, 15, 24, 0.26)"
  glass-pill: "rgba(255, 255, 255, 0.14)"
  surface-drawer: "#141923"

  # Borders & Specular Rims（1 px 细边与顶部高光描边）
  rim-top: "rgba(255, 255, 255, 0.46)"
  rim-mid: "rgba(255, 255, 255, 0.16)"
  rim-nested: "rgba(255, 255, 255, 0.18)"
  hairline: "rgba(255, 255, 255, 0.12)"

  # Text（毛玻璃深色环境下的四级文字不透明度）
  ink: "rgba(255, 255, 255, 0.94)"
  body: "rgba(255, 255, 255, 0.84)"
  muted: "rgba(255, 255, 255, 0.62)"
  disabled: "rgba(255, 255, 255, 0.36)"

  # Semantic（仅绑定真实设备与任务状态，不作装饰）
  idle: "rgba(255, 255, 255, 0.80)"
  running: "#5AC8FA"
  running-bg: "rgba(90, 200, 250, 0.20)"
  warning: "#FBBF24"
  warning-bg: "rgba(251, 191, 36, 0.20)"
  error: "#F87171"
  error-bg: "rgba(248, 113, 113, 0.18)"

typography:
  hero-metric:
    fontFamily: '"SF Pro Rounded", "SF Pro Display", Inter, sans-serif'
    fontSize: 44px
    fontWeight: 300
    lineHeight: 1.08
    letterSpacing: -0.02em
    fontVariantNumeric: tabular-nums
  metric-md:
    fontFamily: '"SF Pro Rounded", "SF Pro Display", Inter, sans-serif'
    fontSize: 20px
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: -0.01em
    fontVariantNumeric: tabular-nums
  card-title:
    fontFamily: '"SF Pro Text", "PingFang SC", "Hiragino Sans GB", "Noto Sans SC", sans-serif'
    fontSize: 16px
    fontWeight: 600
    lineHeight: 1.25
    letterSpacing: 0
  body-sm:
    fontFamily: '"SF Pro Text", "PingFang SC", "Hiragino Sans GB", "Noto Sans SC", sans-serif'
    fontSize: 14px
    fontWeight: 500
    lineHeight: 1.45
    letterSpacing: 0
  caption:
    fontFamily: '"SF Pro Text", "PingFang SC", "Hiragino Sans GB", "Noto Sans SC", sans-serif'
    fontSize: 12px
    fontWeight: 400
    lineHeight: 1.4
    letterSpacing: 0
  micro-label:
    fontFamily: '"SF Pro Text", "PingFang SC", "Hiragino Sans GB", "Noto Sans SC", sans-serif'
    fontSize: 11px
    fontWeight: 500
    lineHeight: 1.3
    letterSpacing: 0
  mono:
    fontFamily: '"SF Mono", "JetBrains Mono", ui-monospace, monospace'
    fontSize: 12px
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: 0

# 全局 4 px 基准间距体系（所有尺寸、边距、间距必须为 4 的倍数）
spacing:
  space-1: 4px    # 原子紧耦合：数值+单位、图标+紧邻文字、进度分段间隔、分段控件外框内边距
  space-2: 8px    # 同组内部：行间间距、放行请求卡片内边距、普通控件内间距
  space-3: 12px   # 同层并列：卡片之间间距、输入槽左右内边距、顶栏与内容区间隔
  space-4: 16px   # 容器内边距：卡片内边距、独立逻辑块间距
  space-5: 20px   # 外框内边距与并排卡片间隙：小组件/控制台外框 padding（配 32 px 外圆角）
  space-6: 24px   # 弹窗/详情页大区块分隔、波形条高度
  space-7: 28px   # 紧凑控件与分段按钮高度
  space-8: 32px   # 主按钮高度、独立页面或画布外层留白
  space-10: 40px  # 对话输入框高度

# 同心圆角层级（满足 R_outer = R_inner + padding，全部 4 px 倍数，Swift 端全部使用 style: .continuous）
rounded:
  bar: 4px          # Radius.bar（12 - 8）：放行请求卡片内的按钮（内边距 8）、波形柱、进度段
  button: 8px       # Radius.button（12 - 4）：分段控件选中块（外框内边距 4）、普通按钮、输入框内发送按钮（内边距 4）
  nested-slot: 12px # Radius.nestedSlot（32 - 20）：卡片、输入框、截图、横幅、分段控件外框、放行请求卡片
  drawer: 32px      # Radius.drawer：控制台外框（内边距 20）
  widget: 32px      # Radius.widget：1:1 与 2:1 小组件外框（内边距 20）
  pill: 9999px      # 完整圆：状态圆点、单选框、开关（不参与同心计算；单屏胶囊最多 1 个）

shadows:
  elev-widget: "0 0 0 1px rgba(255,255,255,0.22), 0 4px 12px rgba(0,0,0,0.16), 0 16px 32px rgba(0,0,0,0.24)"
  elev-drawer: "0 0 0 1px rgba(255,255,255,0.14), 0 8px 20px rgba(0,0,0,0.24), 0 24px 48px rgba(0,0,0,0.34)"

components:
  widget-small:
    width: 200px
    height: 200px
    padding: "{spacing.space-5}"
    rounded: "{rounded.widget}"
    backgroundColor: "{colors.glass-base}"
    shadow: "{shadows.elev-widget}"
  widget-medium:
    width: 420px   # 200 * 2 + 20，与两张小卡严格网格对齐
    height: 200px
    padding: "{spacing.space-5}"
    rounded: "{rounded.widget}"
    backgroundColor: "{colors.glass-base}"
    shadow: "{shadows.elev-widget}"
  command-input-slot:
    height: 36px
    paddingX: "{spacing.space-3}"
    paddingY: "{spacing.space-2}"
    gap: "{spacing.space-2}"
    rounded: "{rounded.nested-slot}"
    backgroundColor: "{colors.glass-nested-slot}"
    border: "1px solid {colors.rim-nested}"
  status-pill:
    height: 20px
    paddingX: "{spacing.space-2}"
    rounded: "{rounded.pill}"
    typography: "{typography.micro-label}"
---

## Overview

RTX Spark 界面面向常驻桌面与未来手机小组件，采用低打扰的半透明毛玻璃表面，配合银铝实机硬件图标。默认只呈现当前状态、核心进度和必要待办，不通过高饱和色块或频繁弹窗争夺注意力。

整个排版严格遵循 **4 px 基准网格** 和 **格式塔原则**：用间距大小直接表达逻辑亲疏，用同心圆角稳定嵌套边界，减少不必要的分割线和装饰框。

## 间距与圆角（32 / 12 / 8 / 4 同心层级）

所有间距、内边距、控件高度必须为 **4 px 的倍数**（使用 `Space` 常量：4 / 8 / 12 / 16 / 20 / 24 / 28 / 32 / 40），例外仅限 1 px 分隔线/描边与字号本身（11 / 13 / 15）。

所有圆角必须引用 `Radius` 常量并启用连续曲率（`style: .continuous`），严格按 `R_外 = R_内 + 内边距` 计算：

| 层级 | 圆角 | Swift 常量 | 对应 Token | 用在哪里 |
|---|---|---|---|---|
| 外框 | 32 px | `Radius.widget` / `Radius.drawer` | `{rounded.widget}` / `{rounded.drawer}` | 1:1 / 2:1 小组件、控制台外框（内边距 20） |
| 嵌套槽 | 12 px（32 − 20） | `Radius.nestedSlot` | `{rounded.nested-slot}` | 卡片、输入框、截图、横幅、分段控件外框、放行请求卡片 |
| 分段 / 按钮 | 8 px（12 − 4） | `Radius.button` | `{rounded.button}` | 分段控件选中块（外框内边距 4）、普通按钮、输入框里的发送按钮（内边距 4） |
| 最小 | 4 px（12 − 8） | `Radius.bar` | `{rounded.bar}` | 放行请求卡片里的按钮（卡片内边距 8）、波形柱、进度段 |
| 完整圆 | — | `Circle()` / `Capsule()` | `{rounded.pill}` | 状态圆点、单选、开关，不参与计算 |

### Gestalt Spacing & Nesting Rules

所有间距只引用顶部 `{spacing.*}`，按元素逻辑亲疏赋值：

| 格式塔原则 | 逻辑关系 | 对应 Token | 具体落点 |
|---|---|---|---|
| 接近性（最强） | 同一原子数据内部 | `{spacing.space-1}`（4 px） | 数值与单位（`14.2` + `/ 48 GB`）、状态圆点与状态词、波形柱间隙、分段外框/输入框内边距 |
| 接近性（组内） | 同组相邻两行或控件内元素 | `{spacing.space-2}`（8 px） | 行间间距、放行请求卡片内边距、文本按钮左右内边距 |
| 接近性（并列） | 同层并列项之间的区分 | `{spacing.space-3}`（12 px） | 卡片之间间距、输入框左侧内边距、顶栏与内容区间隔 |
| 共同区域（嵌套边界） | 卡片内边距与跨区块分隔 | `{spacing.space-4}`（16 px） | 卡片内边距、主按钮左右内边距 |
| 外部隔离（嵌套法则） | 外框内边距与并排卡片间隙 | `{spacing.space-5}`（20 px） | 小组件与控制台外框 padding（`32 - 20 = 12`）、并排小组件间隙 |
| 区块与控件尺寸 | 大区块与标准控件高度 | `{spacing.space-6}`–`{spacing.space-10}`（24 / 28 / 32 / 40 px） | 波形高度 24、分段选中块 28、主按钮 32、对话输入框 40 |

网格尺寸关系：`widget-medium` 宽度固定为 `420 px`（`200 × 2 + 20`），在桌面和手机屏幕上与两张 `widget-small`（`200 × 200`）严格对齐。

## Colors

- **主强调色**：`{colors.primary}` 只用于运行态进度条、实时状态标签和当前聚焦操作。
- **语义状态色**：`{colors.idle}`（静默白灰）、`{colors.running}`（冷青蓝）、`{colors.warning}`（克制琥珀，仅用于等待确认）、`{colors.error}`（柔和珊瑚红，仅用于离线或失败）。
- **表面层级**：小组件主体使用 `{colors.glass-base}` 叠加极淡环境色 `{colors.glass-tint-neutral}`；2:1 展开卡内部只允许 1 层嵌套暗槽 `{colors.glass-nested-slot}` 承接输入框。

## Typography

- 核心大数字使用 `{typography.hero-metric}`（字重 `300`，等宽数字 `tabular-nums`），避免实时刷新时左右跳动。
- 中文主标题与正文使用系统 `PingFang SC`，字重控制在 `400`–`600`，不使用 `800`/`900` 超粗字重。
- 1:1 小卡严格限制为 3 层字号：`16 px` 标识 → `44 px` 核心数字 → `12–14 px` 状态与底部指标。

## Interactive States & App Surfaces

- **低频汇总与峰值凸显**：不以每秒跳动数字作为常态展示；卡片底部与曲线优先标出时间窗内的**峰值（Peak）**和显著拐点，平稳期保持静默。
- **远控与虚拟桌面可见**：当存在 ToDesk 待放行请求或虚拟桌面被远控占用时，使用 `{colors.warning}` 温和标识并给出明确的一键操作（放行 / 收回），不隐藏外部会话。
- **Hover / Active**：输入框与胶囊按钮仅在边框不透明度或背景填充上做 `150 ms ease-out` 过渡，不放大位移。
- **Focus**：输入框获得焦点时边框切换为 `{colors.primary}`（`1.5 px`），提示回车直接派发。
- **Disabled / Offline**：设备失联时降低实时读数对比至 `{colors.disabled}`，在原位显示最后一次有效采样时间，不用 `0` 代替未知值。
- **Loading / Empty**：无受管任务时切换至 `空闲待命` 静默视图；候选检索中显示已处理步数与真实进度，总量未知时不显示虚假百分比。

## Do's and Don'ts

### Do
- 所有间距、卡片尺寸、圆角必须为 `4 px` 倍数，并直接引用 `{spacing.*}` 与 `{rounded.*}`。
- 始终遵守“组内间距 < 跨组间距 ≤ 容器内边距 < 卡片外间距”的格式塔梯度。
- 嵌套子容器圆角严格按 `R_outer - padding` 计算。

### Don't
- 不使用非 4 倍数的零散间距值（如 `5 px`、`7 px`、`11 px`、`13 px`、`18 px`、`19 px`）。
- 不做秒级跳动的常态实时监控刷屏，用时间窗峰值（最高/当前）和事件拐点代替持续数字抖动。
- 不在 1:1 小卡内部再嵌套二级卡片或横线分割。
- 不绘制桌宠、霓虹外发光或高饱和警示红底。
- 不在卡片上添加 `hover:scale` 缩放动画。
- 不在总量未知时虚构百分比进度条。
- 不硬编码未在 YAML 中声明的颜色值。

## Iteration Guide

1. 任何界面微调前，先核对元素归属的逻辑层级，从 `{spacing.space-1}` 到 `{spacing.space-8}` 选值，再做视觉微调。
2. 新增嵌套容器时，先按 `R_outer - padding` 锁定圆角，再确定内部对齐。
3. 一次只迭代 1 个组件，改动后同时检查 1:1 小卡与 2:1 展开卡的网格对齐。
