import SwiftUI
import AppKit
import Darwin
import UniformTypeIdentifiers

// MARK: - DESIGN.md 4px Gestalt Token System
enum Space {
    static let s1: CGFloat = 4   // atomic pair
    static let s2: CGFloat = 8   // intra-group / row gap
    static let s3: CGFloat = 12  // sibling / card gap / input paddingX
    static let s4: CGFloat = 16  // card padding / cross-block
    static let s5: CGFloat = 20  // outer panel padding / inter-card gap
    static let s6: CGFloat = 24  // drawer section gap
    static let s7: CGFloat = 28  // compact control height
    static let s8: CGFloat = 32  // primary button height / large margin
    static let s10: CGFloat = 40 // composer input height
}

enum Radius {
    static let bar: CGFloat = 4          // 12 - 8: request card inner button, wave bars, progress segments
    static let segment: CGFloat = 4      // alias of bar
    static let button: CGFloat = 8       // 12 - 4: segmented active block, regular buttons, send button
    static let chip: CGFloat = 8         // alias of button
    static let nestedSlot: CGFloat = 12  // 32 - 20: cards, input bar, screenshot, banner, segmented outer, request card
    static let drawer: CGFloat = 32      // console outer frame
    static let widget: CGFloat = 32      // widget outer frame
}

extension Color {
    init(hex: UInt32, alpha: Double = 1.0) {
        self.init(
            red: Double((hex >> 16) & 0xFF) / 255.0,
            green: Double((hex >> 8) & 0xFF) / 255.0,
            blue: Double(hex & 0xFF) / 255.0,
            opacity: alpha
        )
    }
}

enum AppTheme: String, CaseIterable {
    case light, dark
}

enum ConnectionMode: String, CaseIterable {
    case direct
    case sshTunnel
}

enum SparkDisplayState {
    case running
    case standby
    case attention
    case offline

    func label(_ l: L10n) -> String {
        switch self {
        case .running: return l.t("运行中", "Running")
        case .standby: return l.t("待命", "Standby")
        case .attention: return l.t("需处理", "Attention")
        case .offline: return l.t("离线", "Offline")
        }
    }

    func dotColor(_ c: SparkColors) -> Color {
        switch self {
        case .running: return c.primary
        case .standby: return c.disabled
        case .attention: return c.warning
        case .offline: return c.disabled
        }
    }
}

struct SparkColors {
    let isDark: Bool
    // System Blue only for primary actions & running state; Orange only for attention; Red only for failure & temp alert.
    var primary: Color { Color(hex: 0x0A84FF) }
    var primaryBright: Color { isDark ? Color(hex: 0x409CFF) : Color(hex: 0x0A84FF) }
    var accentFg: Color { Color.white }
    var warning: Color { Color(hex: 0xFF9F0A) }
    var warningBadgeFill: Color { isDark ? Color(hex: 0xFF9F0A).opacity(0.20) : Color(hex: 0xFF9F0A).opacity(0.14) }
    var warningBadgeFg: Color { isDark ? Color(hex: 0xFFD60A) : Color(hex: 0x9A5700) }
    var error: Color { Color(hex: 0xFF453A) }
    var success: Color { isDark ? Color(hex: 0x30D158) : Color(hex: 0x248A3D) }
    var ink: Color { isDark ? Color.white.opacity(0.95) : Color(hex: 0x1D1D1F) }
    var body: Color { isDark ? Color.white.opacity(0.86) : Color(hex: 0x1D1D1F).opacity(0.88) }
    var muted: Color { isDark ? Color.white.opacity(0.62) : Color(hex: 0x6E6E73) }
    var disabled: Color { isDark ? Color.white.opacity(0.42) : Color(hex: 0xA1A1A6) }
    var cardFill: Color { isDark ? Color.white.opacity(0.06) : Color.black.opacity(0.04) }
    var line: Color { isDark ? Color.white.opacity(0.12) : Color.black.opacity(0.08) }
    var slotFill: Color { isDark ? Color.white.opacity(0.05) : Color.black.opacity(0.03) }
    var slotBorder: Color { isDark ? Color.white.opacity(0.12) : Color.black.opacity(0.08) }
    var subCardFill: Color { isDark ? Color.white.opacity(0.06) : Color.black.opacity(0.04) }
    var subCardBorder: Color { isDark ? Color.white.opacity(0.12) : Color.black.opacity(0.08) }
    var pillFill: Color { isDark ? Color.white.opacity(0.10) : Color.black.opacity(0.06) }
    var pillSubtleFill: Color { isDark ? Color.white.opacity(0.08) : Color.black.opacity(0.04) }
    var tabActiveFill: Color { isDark ? Color.white.opacity(0.18) : Color.white }
    var tabInactiveFill: Color { Color.clear }
    var userBubbleFill: Color { Color(hex: 0x0A84FF) }
    var userBubbleBorder: Color { Color.clear }
    var userBubbleText: Color { Color.white }
    var assistantBubbleFill: Color { Color.clear }
    var assistantBubbleBorder: Color { Color.clear }
    var composerFill: Color { isDark ? Color.white.opacity(0.08) : Color.white.opacity(0.76) }
    var composerBorder: Color { isDark ? Color.white.opacity(0.14) : Color.black.opacity(0.10) }
    var codeFill: Color { isDark ? Color.white.opacity(0.06) : Color.black.opacity(0.04) }
    var barTrack: Color { isDark ? Color.white.opacity(0.14) : Color.black.opacity(0.08) }
    var barIdle: Color { Color(hex: 0x0A84FF).opacity(isDark ? 0.28 : 0.22) }
    var glyphIdle: Color { isDark ? Color.white.opacity(0.72) : Color(hex: 0x6E6E73) }
    var shimmerPeak: Color { Color(hex: 0x0A84FF) }
}

enum Palette {
    static let primary = Color(hex: 0x0A84FF)
    static let primaryBright = Color(hex: 0x409CFF)
    static let warning = Color(hex: 0xFF9F0A)
    static let error = Color(hex: 0xFF453A)
    static let ink = Color.white.opacity(0.95)
    static let body = Color.white.opacity(0.86)
    static let muted = Color.white.opacity(0.62)
    static let disabled = Color.white.opacity(0.42)
}

// MARK: - Bilingual Localization (ZH / EN)
enum AppLang: String, CaseIterable {
    case zh, en

    static func defaultFromSystem() -> AppLang {
        let code = Locale.preferredLanguages.first ?? "en"
        return code.lowercased().hasPrefix("zh") ? .zh : .en
    }
}

struct L10n {
    let lang: AppLang
    func t(_ zh: String, _ en: String) -> String { lang == .zh ? zh : en }
}

// MARK: - Data Models matching /v1/summary & /v1/inventory
struct WaveformPoint: Decodable, Hashable {
    let hhmm: String
    let power_w: Double?
    let is_peak: Bool
}

struct CurrentSample: Decodable {
    let hhmm: String?
    let power_w: Double?
    let temp_c: Double?
    let gpu_util: Double?
    let vram_used_gb: Double?
    let vram_total_gb: Double?
    let is_peak: Bool?
}

struct PeakSummary: Decodable {
    let power_w: Double?
    let power_at: String?
    let temp_c: Double?
    let temp_at: String?
    let vram_used_gb: Double?
    let threshold_w: Double?
    let is_peak_active: Bool?
}

struct TaskResultItem: Decodable, Identifiable {
    let id: String
    let filename: String
    let path: String
    let timecode: String
    let confidence: Double?
    let is_camera_original: Bool?
    let match_reason_zh: String
    let match_reason_en: String
}

struct CommandExecution: Decodable {
    let status: String?
    let exit_code: Int?
    let duration_ms: Int?
    let artifact_url: String?
    let output: String?
}

struct CapabilityItem: Decodable {
    let available: Bool?
    let via: String?
    let reason_zh: String?
    let reason_en: String?
}

struct DesktopCheckItem: Decodable {
    let status: String?
    let message_zh: String?
    let message_en: String?
}

struct ToDeskServiceResult: Decodable {
    let ok: Bool?
    let applied: Bool?
    let returncode: Int?
    let error: String?
    let message_zh: String?
    let message_en: String?
}

struct CommandPlan: Decodable {
    let natural_language: String
    let parser_tier: String
    let intermediate_command: String
    let risk_level: String
    let channel: String?
    let execution: CommandExecution?
}

struct ManagedTask: Decodable, Identifiable {
    let id: String
    let type: String?
    let title_zh: String
    let title_en: String
    let status: String
    let parser_tier: String
    let command_plan: CommandPlan?
    let step_index: Int
    let step_total: Int
    let step_label_zh: String
    let step_label_en: String
    let reply: String?
    let reply_partial: String?
    let reply_model: String?
    let results: [TaskResultItem]?
}

struct AccessRequestItem: Decodable, Identifiable {
    let id: String
    let tool: String
    let requester: String
    let requester_en: String
    let reason_zh: String
    let reason_en: String
    let status: String
    let ttl_minutes: Int
    let expires_at: String?
    let auto_approved: Bool?
    let service_applied: Bool?
    let service_message_zh: String?
    let service_message_en: String?
}

struct DesktopScreenshotMeta: Decodable {
    let id: String
    let url: String
    let resolution: String?
    let captured_at: String?
    let frame_id: String?
    let source: String?
}

struct VirtualDesktopInfo: Decodable {
    let ok: Bool?
    let status: String?
    let error: String?
    let message_zh: String?
    let message_en: String?
    let display_ready: Bool?
    let capture_ready: Bool?
    let input_ready: Bool?
    let checks: [String: DesktopCheckItem]?
    let frame_id: String?
    let captured_at: String?
    let session_id: Int?
    let geometry_id: String?
    let driver: String?
    let resolution: String?
    let session_state: String?
    let session_locked: Bool?
    let todesk_standby: Bool?
    let todesk_service_result: ToDeskServiceResult?
    let rdp_ready: Bool?
    let arch: String?
    let remote_control_active: Bool?
    let remote_client: String?
    let latest_screenshot: DesktopScreenshotMeta?
}

struct InferenceHealth: Decodable {
    let auto_probe_enabled: Bool
    let selection_mode: String?
    let selected_model: String?
    let vram_spill_detected: Bool
    let last_ttft_ms: Int?
    let last_tokens_per_sec: Double?
    let baseline_mean_ttft_ms: Int?
    let baseline_mean_tps: Double?
    let delta_ttft_pct: Double?
    let within_baseline: Bool?
    let attention_needed: Bool?
    let run_count: Int?
    let last_probe_at: String?
    let status: String
    let diagnosis_zh: String
    let diagnosis_en: String
    let recommendation_zh: String
    let recommendation_en: String
}

struct ExternalProcessItem: Decodable, Identifiable {
    var id: String { "\(name)-\(pid)" }
    let name: String
    let pid: Int
    let ram_mb: Int
}

struct ChatAttachment: Decodable, Hashable {
    let url: String
    let mime: String?
    let size_bytes: Int?
}

struct ChatMessageItem: Decodable, Identifiable, Hashable {
    let id: String
    let role: String
    let content: String
    let model_name: String?
    let ttft_ms: Int?
    let tokens_per_sec: Double?
    let attachments: [ChatAttachment]?
    let created_at: String?
    let route_trace: String?
}

struct SelfCheckModelItem: Decodable, Identifiable {
    var id: String { name }
    let name: String
    let backend: String?
    let size_gb: Double?
    let quant: String?
    let runnable: Bool?
    let supports_vision: Bool?
    let capabilities: [String]?
    let status: String
    let last_ttft_ms: Int?
    let last_tokens_per_sec: Double?
    let note_zh: String?
    let note_en: String?
}

struct SelfCheckState: Decodable {
    let running: Bool?
    let mode: String?
    let checked_at: String?
    let total: Int?
    let done: Int?
    let current_model: String?
    let summary_zh: String?
    let summary_en: String?
    let results: [SelfCheckModelItem]?
}

struct ModelPullState: Decodable {
    let running: Bool?
    let model: String?
    let status: String?
    let percent: Int?
    let message_zh: String?
    let message_en: String?
    let updated_at: String?
}

struct ModelRoleInfo: Decodable {
    let model: String?
    let backend: String?
    let size_gb: Double?
    let ready: Bool?
    let pinned: Bool?
    let supports_vision: Bool?
    let last_ttft_ms: Int?
    let last_tokens_per_sec: Double?
    let label_zh: String?
    let label_en: String?
    let desc_zh: String?
    let desc_en: String?
}

struct ModelOrgRoles: Decodable {
    let router_search: ModelRoleInfo?
    let main_reasoning: ModelRoleInfo?
    let vision: ModelRoleInfo?
}

struct ModelVRAMBudget: Decodable {
    let router_gb: Double?
    let main_gb: Double?
    let vision_gb: Double?
    let combined_gb: Double?
    let all_three_gb: Double?
    let total_gb: Double?
    let headroom_gb: Double?
}

struct ArchPresetItem: Decodable, Identifiable {
    let id: String
    let title_zh: String
    let title_en: String
    let router: String?
    let main: String?
    let vision: String?
    let peak_vram_gb: Double?
    let strategy_zh: String
    let strategy_en: String
    let active: Bool?
}

struct ArchTestStage: Decodable, Identifiable {
    let id: String
    let title_zh: String
    let model: String?
    let ok: Bool
    let latency_ms: Int?
    let note_zh: String
}

struct ArchTestState: Decodable {
    let running: Bool?
    let ok: Bool?
    let tested_at: String?
    let summary_zh: String?
    let summary_en: String?
    let stages: [ArchTestStage]?
}

struct ModelOrgSummary: Decodable {
    let co_resident_ok: Bool?
    let has_dedicated_small_router: Bool?
    let vram_strategy: String?
    let vram_strategy_zh: String?
    let vram_strategy_en: String?
    let vram_policy_zh: String?
    let vram_policy_en: String?
    let presets: [ArchPresetItem]?
    let vram_budget: ModelVRAMBudget?
    let roles: ModelOrgRoles?
    let last_test: ArchTestState?
}

struct StressState: Decodable {
    let active: Bool?
    let phase: String?
    let mode: String?
    let target_name: String?
    let started_at: String?
    let max_temp_c: Double?
    let verify_note_zh: String?
    let verify_note_en: String?
    let last_error: String?
}

struct LocalToolItem: Decodable, Identifiable {
    let id: String
    let name: String
    let path: String
    let status: String
    let category: String?
}

struct LocalToolsResponse: Decodable {
    let tools: [LocalToolItem]
    let stress_state: StressState?
}

struct PendingAttachment: Identifiable {
    let id = UUID()
    let image: NSImage
    let jpegBase64: String
}

struct MemorySummary: Decodable {
    let alias_count: Int?
    let chat_turns: Int?
    let aliases: [String: String]?
}

struct SparkSummary: Decodable {
    let version: String
    let device_name: String
    let demo_mode: Bool?
    let collector_mode: String?
    let runtime_mode: String?
    let collector_online: Bool?
    let collector_error: String?
    let ssh_target: String?
    let execution_enabled: Bool?
    let capabilities: [String: CapabilityItem]?
    let node_state: String
    let headline_zh: String
    let headline_en: String
    let sample_interval_sec: Int?
    let sampled_at: String?
    let current: CurrentSample?
    let peaks: PeakSummary?
    let waveform: [WaveformPoint]?
    let primary_task: ManagedTask?
    let running_task_count: Int?
    let pending_access_count: Int?
    let pending_access: [AccessRequestItem]?
    let active_access: [AccessRequestItem]?
    let virtual_desktop: VirtualDesktopInfo?
    let inference: InferenceHealth?
    let self_check: SelfCheckState?
    let model_pull: ModelPullState?
    let model_org: ModelOrgSummary?
    let stress_state: StressState?
    let memory: MemorySummary?
    let chat_history: [ChatMessageItem]?
    let external_processes: [ExternalProcessItem]?
}

struct ModelEntry: Decodable, Identifiable {
    var id: String { name + location }
    let name: String
    let backend: String?
    let location: String
    let size_gb: Double?
    let quant: String?
    let state: String
    let runnable: Bool?
    let capabilities: [String]?
    let supports_vision: Bool?
    let run_count: Int?
    let last_ttft_ms: Int?
    let last_tokens_per_sec: Double?
    let self_check_status: String?
    let self_check_note_zh: String?
    let self_check_note_en: String?
}

struct ModelInventory: Decodable {
    let checked_at: String?
    let windows: [ModelEntry]
    let wsl: [ModelEntry]
}

// MARK: - Built-in Demo Snapshot (works offline / out-of-the-box)
extension SparkSummary {
    static func builtInDemo() -> SparkSummary {
        let watts: [Double] = [
            18, 19, 18, 20, 21, 19, 18, 22,
            118, 134, 138, 132, 124, 72, 24, 20,
            19, 18, 20, 19, 21, 18, 22, 20,
            68, 96, 114, 121, 115, 106, 76, 74,
            74, 73, 75, 74,
        ]
        let wf = watts.enumerated().map { idx, w in
            WaveformPoint(hhmm: String(format: "14:%02d", min(59, idx + 10)), power_w: w, is_peak: w >= 95.0)
        }
        return SparkSummary(
            version: "1.9.1",
            device_name: "RTX Spark",
            demo_mode: true,
            collector_mode: "demo",
            runtime_mode: "demo",
            collector_online: true,
            collector_error: nil,
            ssh_target: nil,
            execution_enabled: true,
            capabilities: nil,
            node_state: "running",
            headline_zh: "在 D:\\Media 里找「演讲素材」· 已找到 2 个",
            headline_en: "Found 2 matching clips in D:\\Media",
            sample_interval_sec: 30,
            sampled_at: "14:46",
            current: CurrentSample(hhmm: "14:46", power_w: 74.4, temp_c: 67, gpu_util: 96, vram_used_gb: 14.2, vram_total_gb: 48, is_peak: false),
            peaks: PeakSummary(power_w: 138, power_at: "14:20", temp_c: 76, temp_at: "14:20", vram_used_gb: 14.6, threshold_w: 95, is_peak_active: false),
            waveform: wf,
            primary_task: ManagedTask(
                id: "tsk_demo01",
                type: "media_search",
                title_zh: "查找本地视频片段",
                title_en: "Find local video clips",
                status: "completed",
                parser_tier: "rule_template",
                command_plan: CommandPlan(
                    natural_language: "按本地索引查找 11 月演讲视频片段",
                    parser_tier: "rule_template",
                    intermediate_command: "Get-ChildItem D:\\Media -Recurse -Filter *Keynote*",
                    risk_level: "read_only",
                    channel: "demo",
                    execution: CommandExecution(status: "completed", exit_code: 0, duration_ms: 140, artifact_url: nil, output: "2 files matched in D:\\Media")
                ),
                step_index: 2,
                step_total: 2,
                step_label_zh: "在 D:\\Media 找到 2 个相关文件。",
                step_label_en: "Found 2 matching files in D:\\Media.",
                reply: nil,
                reply_partial: nil,
                reply_model: nil,
                results: [
                    TaskResultItem(
                        id: "res_01",
                        filename: "A014_C022_Keynote_RAW.MOV",
                        path: "D:\\Media\\2026-11\\Keynote\\A014_C022_Keynote_RAW.MOV",
                        timecode: "00:01:14 - 00:01:24",
                        confidence: 0.94,
                        is_camera_original: true,
                        match_reason_zh: "文件名匹配（原始素材）",
                        match_reason_en: "Filename match (camera original)"
                    ),
                    TaskResultItem(
                        id: "res_02",
                        filename: "Keynote_Cut_v3_Subtitled.mp4",
                        path: "D:\\Exports\\2026-11\\Keynote_Cut_v3_Subtitled.mp4",
                        timecode: "00:00:38 - 00:00:48",
                        confidence: 0.89,
                        is_camera_original: false,
                        match_reason_zh: "文件名匹配（剪辑导出）",
                        match_reason_en: "Filename match (edited cut)"
                    ),
                ]
            ),
            running_task_count: 0,
            pending_access_count: 1,
            pending_access: [
                AccessRequestItem(
                    id: "acc_demo01",
                    tool: "ToDesk",
                    requester: "剪辑协作机 (Studio-Mac)",
                    requester_en: "Edit Collaborator (Studio-Mac)",
                    reason_zh: "请求通过 ToDesk 接入查看素材盘映射",
                    reason_en: "Requests ToDesk access to check media mount",
                    status: "pending",
                    ttl_minutes: 30,
                    expires_at: nil,
                    auto_approved: false,
                    service_applied: nil,
                    service_message_zh: nil,
                    service_message_en: nil
                )
            ],
            active_access: [],
            virtual_desktop: VirtualDesktopInfo(
                ok: false,
                status: "demo",
                error: nil,
                message_zh: "演示模式未连接真实桌面",
                message_en: "Demo mode is not connected to a live desktop",
                display_ready: false,
                capture_ready: nil,
                input_ready: nil,
                checks: [:],
                frame_id: nil,
                captured_at: nil,
                session_id: nil,
                geometry_id: nil,
                driver: "Demo",
                resolution: nil,
                session_state: "demo",
                session_locked: nil,
                todesk_standby: nil,
                todesk_service_result: nil,
                rdp_ready: nil,
                arch: "ARM64",
                remote_control_active: false,
                remote_client: nil,
                latest_screenshot: nil
            ),
            inference: InferenceHealth(
                auto_probe_enabled: false,
                selection_mode: "auto",
                selected_model: "qwen4:14b-q4_K_M",
                vram_spill_detected: false,
                last_ttft_ms: 184,
                last_tokens_per_sec: 68.4,
                baseline_mean_ttft_ms: 192,
                baseline_mean_tps: 66.8,
                delta_ttft_pct: -4.2,
                within_baseline: true,
                attention_needed: false,
                run_count: 2,
                last_probe_at: "14:40",
                status: "within_baseline",
                diagnosis_zh: "qwen4:14b-q4_K_M · 首字 184 ms · 68.4 tok/s",
                diagnosis_en: "qwen4:14b-q4_K_M · TTFT 184 ms · 68.4 tok/s",
                recommendation_zh: "运行正常，可自动选择或手动指定模型。",
                recommendation_en: "Running normally; auto-selected or choose manually."
            ),
            self_check: SelfCheckState(
                running: false, mode: "static", checked_at: "14:46", total: 3, done: 3, current_model: nil,
                summary_zh: "检测到 3 个模型：2 个可运行，1 个支持看图",
                summary_en: "3 models detected: 2 runnable, 1 supports vision",
                results: []
            ),
            model_pull: nil,
            model_org: nil,
            stress_state: StressState(active: false, phase: nil, mode: nil, target_name: nil, started_at: nil, max_temp_c: 88.0, verify_note_zh: nil, verify_note_en: nil, last_error: nil),
            memory: MemorySummary(alias_count: 0, chat_turns: 1, aliases: [:]),
            chat_history: [
                ChatMessageItem(id: "demo_u1", role: "user", content: "现在显存和温度怎么样，适合跑哪个模型？", model_name: nil, ttft_ms: nil, tokens_per_sec: nil, attachments: [], created_at: "14:45", route_trace: nil),
                ChatMessageItem(id: "demo_a1", role: "assistant", content: "当前显存 14.2/48 GB、温度 67°C，运行稳定。可直接用 qwen4 或 qwen3.8 处理对话与看图任务。", model_name: "qwen4:14b-q4_K_M", ttft_ms: 184, tokens_per_sec: 68.4, attachments: [], created_at: "14:45", route_trace: nil),
            ],
            external_processes: [
                ExternalProcessItem(name: "ollama", pid: 21420, ram_mb: 18)
            ]
        )
    }

    static func offlinePlaceholder(zh: String = "连不上服务", en: String = "Cannot reach daemon") -> SparkSummary {
        SparkSummary(
            version: "1.9.1",
            device_name: "RTX Spark",
            demo_mode: false,
            collector_mode: "offline",
            runtime_mode: "offline",
            collector_online: false,
            collector_error: en,
            ssh_target: nil,
            execution_enabled: false,
            capabilities: nil,
            node_state: "offline",
            headline_zh: zh,
            headline_en: en,
            sample_interval_sec: 30,
            sampled_at: nil,
            current: nil,
            peaks: nil,
            waveform: [],
            primary_task: nil,
            running_task_count: 0,
            pending_access_count: 0,
            pending_access: [],
            active_access: [],
            virtual_desktop: nil,
            inference: nil,
            self_check: nil,
            model_pull: nil,
            model_org: nil,
            stress_state: nil,
            memory: nil,
            chat_history: [],
            external_processes: []
        )
    }
}

extension ModelInventory {
    static func demoInventory() -> ModelInventory {
        ModelInventory(
            checked_at: "14:46",
            windows: [
                ModelEntry(name: "qwen4:14b-q4_K_M", backend: "ollama", location: "ollama", size_gb: 9.6, quant: "Q4_K_M", state: "loaded", runnable: true, capabilities: ["completion", "vision", "tools"], supports_vision: true, run_count: 2, last_ttft_ms: 184, last_tokens_per_sec: 68.4, self_check_status: "ok", self_check_note_zh: "实测通过 · 首字 184 ms · 68.4 tok/s", self_check_note_en: "Verified · 184 ms · 68.4 tok/s"),
                ModelEntry(name: "whisper-large-v3-turbo", backend: "folder", location: "D:\\Models\\whisper", size_gb: 1.6, quant: "FP16", state: "downloaded", runnable: false, capabilities: [], supports_vision: false, run_count: 0, last_ttft_ms: nil, last_tokens_per_sec: nil, self_check_status: "warning", self_check_note_zh: "本地目录", self_check_note_en: "Local folder"),
            ],
            wsl: [
                ModelEntry(name: "deepseek-r1:32b-q4", backend: "ollama", location: "/home/spark/.cache/ollama", size_gb: 19.8, quant: "Q4_K_M", state: "downloaded", runnable: true, capabilities: ["completion", "thinking"], supports_vision: false, run_count: 0, last_ttft_ms: nil, last_tokens_per_sec: nil, self_check_status: "ready", self_check_note_zh: "Ollama 就绪", self_check_note_en: "Ollama ready")
            ]
        )
    }
}

private final class LockedDataBuffer: @unchecked Sendable {
    private let lock = NSLock()
    private var storage = Data()

    func append(_ data: Data) {
        lock.lock()
        storage.append(data)
        lock.unlock()
    }

    func snapshot() -> Data {
        lock.lock()
        defer { lock.unlock() }
        return storage
    }
}

// MARK: - Store & Low-Frequency API Client
@MainActor
class SparkStore: ObservableObject {
    @Published var summary: SparkSummary = .offlinePlaceholder()
    @Published var inventory: ModelInventory = ModelInventory(checked_at: nil, windows: [], wsl: [])
    @Published var connected: Bool = false
    @Published var useDemoMode: Bool = false
    @Published var lang: AppLang
    @Published var theme: AppTheme
    @Published var promptText: String = ""
    @Published var toastMessage: String? = nil
    @Published var deployErrorMessage: String? = nil
    @Published var probingTTFT: Bool = false
    @Published var capturingDesktop: Bool = false
    @Published var deployingToRTX: Bool = false
    @Published var desktopScreenshotImage: NSImage? = nil
    @Published var previewImages: [String: NSImage] = [:]
    @Published var previewTexts: [String: String] = [:]
    @Published var loadingPreviewIDs: Set<String> = []
    @Published var downloadingIDs: Set<String> = []
    @Published var pendingAttachments: [PendingAttachment] = []
    @Published var attachmentImages: [String: NSImage] = [:]
    @Published var localTools: [LocalToolItem] = []
    @Published var selfCheckingModels: Bool = false
    @Published var testingArchitecture: Bool = false
    @Published var dropTargetedRole: String? = nil
    @Published var hoveringTrafficLights: Bool = false
    @Published var customPullTag: String = ""
    @Published var isPageExpanded: Bool = false
    @Published var isWideDrawer: Bool = false
    @Published var showLiveProcesses: Bool = false
    @Published var chatFontSize: CGFloat = 13.0
    @Published var activeTab: Int = 0 {
        didSet { syncDesktopAutoRefresh() }
    }
    @Published var experimentalFeaturesEnabled: Bool = false {
        didSet { prefs.set(experimentalFeaturesEnabled, forKey: "spark_experimental_features") }
    }
    @Published var liveDesktopStreaming: Bool = false
    @Published var vdeskClickMode: String = "click"
    @Published var vdeskTypeText: String = ""
    @Published var vdeskStatusNote: String? = nil
    @Published var lastClickNormPoint: CGPoint? = nil
    @Published var desktopFrameId: String? = nil
    @Published var desktopFrameCapturedAt: Date? = nil
    @Published var desktopFrameCapturedLabel: String? = nil
    @Published var desktopFrameStale: Bool = false
    @Published var checkingDesktop: Bool = false
    @Published var expandedTaskDetailsIDs: Set<String> = []
    @Published var lastOnlineHHMM: String? = nil

    @Published var connectionMode: ConnectionMode = .direct
    @Published var baseURL: String
    @Published var token: String
    @Published var sshTunnelTarget: String
    @Published var sshTunnelKey: String
    @Published var sshTunnelPort: Int
    @Published var tunnelRunning: Bool = false
    @Published var tunnelErrorZh: String? = nil
    @Published var tunnelErrorEn: String? = nil

    var onRequestRTXDeploy: ((String?, String?) -> Void)?
    var onOpenDetail: (() -> Void)?
    var onMorphMainPanel: ((Bool, Bool) -> Void)?

    private var lastLoadedArtifactURL: String? = nil
    private var activeTaskPollTask: Task<Void, Never>? = nil
    private var liveDesktopTask: Task<Void, Never>? = nil
    private var desktopAutoRefreshTask: Task<Void, Never>? = nil
    private var desktopFreshnessTimer: Timer? = nil
    private var tunnelProcess: Process? = nil
    private var tunnelStopping: Bool = false
    private var timer: Timer?
    private let prefs = UserDefaults.standard

    var effectiveBaseURL: String {
        connectionMode == .sshTunnel ? "http://127.0.0.1:17860" : baseURL
    }

    var displayAddressLabel: String {
        if connectionMode == .sshTunnel {
            return sshTunnelTarget.isEmpty ? "127.0.0.1:17860" : sshTunnelTarget
        }
        if let u = URL(string: baseURL), let host = u.host {
            if let port = u.port { return "\(host):\(port)" }
            return host
        }
        return baseURL
    }

    var displayState: SparkDisplayState {
        if !useDemoMode && (!connected || summary.node_state == "offline") {
            return .offline
        }
        let tempAlert = (summary.current?.temp_c ?? 0) >= 85.0
        let taskFailed = summary.primary_task?.status == "failed"
        let stressFailed = summary.stress_state?.phase == "failed"
        let hasPendingAccess = (summary.pending_access_count ?? 0) > 0
        if hasPendingAccess || taskFailed || stressFailed || tempAlert {
            return .attention
        }
        let busy = summary.node_state == "running"
            || summary.primary_task?.status == "running"
            || summary.stress_state?.active == true
            || summary.model_pull?.running == true
            || summary.self_check?.running == true
            || (summary.current?.gpu_util ?? 0) >= 35.0
        if busy {
            return .running
        }
        return .standby
    }

    var isDesktopFrameStale: Bool {
        if desktopFrameStale { return true }
        guard let ts = desktopFrameCapturedAt else { return true }
        return Date().timeIntervalSince(ts) >= 10.0
    }

    var needsRTXDeploy: Bool {
        !useDemoMode && connected && (summary.execution_enabled == false || summary.collector_mode == "ssh_monitor")
    }

    init() {
        if let savedLang = prefs.string(forKey: "spark_lang"), let l = AppLang(rawValue: savedLang) {
            self.lang = l
        } else {
            self.lang = AppLang.defaultFromSystem()
        }
        if let savedTheme = prefs.string(forKey: "spark_theme"), let th = AppTheme(rawValue: savedTheme) {
            self.theme = th
        } else {
            self.theme = .light
        }
        if let savedMode = prefs.string(forKey: "spark_conn_mode"), let cm = ConnectionMode(rawValue: savedMode) {
            self.connectionMode = cm
        } else {
            self.connectionMode = .direct
        }
        self.baseURL = prefs.string(forKey: "spark_url") ?? "http://127.0.0.1:7860"
        self.token = prefs.string(forKey: "spark_token") ?? ""
        self.sshTunnelTarget = prefs.string(forKey: "spark_ssh_tunnel_target") ?? ""
        self.sshTunnelKey = prefs.string(forKey: "spark_ssh_tunnel_key") ?? ""
        let savedPort = prefs.integer(forKey: "spark_ssh_tunnel_port")
        self.sshTunnelPort = (1...65535).contains(savedPort) ? savedPort : 22
        self.experimentalFeaturesEnabled = prefs.bool(forKey: "spark_experimental_features")
        let savedFont = prefs.double(forKey: "spark_chat_font")
        if savedFont >= 11.0 && savedFont <= 20.0 {
            self.chatFontSize = CGFloat(savedFont)
        } else {
            self.chatFontSize = 13.0
        }
    }

    func setChatFontSize(_ size: CGFloat) {
        chatFontSize = min(18.0, max(11.0, size))
        prefs.set(Double(chatFontSize), forKey: "spark_chat_font")
    }

    func adjustChatFont(_ delta: CGFloat) {
        setChatFontSize(chatFontSize + delta)
    }

    var l10n: L10n { L10n(lang: lang) }
    var isDarkTheme: Bool { theme == .dark }
    var colors: SparkColors { SparkColors(isDark: isDarkTheme) }

    func setLanguage(_ newLang: AppLang) {
        lang = newLang
        prefs.set(newLang.rawValue, forKey: "spark_lang")
    }

    func setTheme(_ newTheme: AppTheme) {
        theme = newTheme
        prefs.set(newTheme.rawValue, forKey: "spark_theme")
    }

    func toggleTheme() {
        setTheme(theme == .light ? .dark : .light)
    }

    func updateConnection(url: String, token: String) {
        stopSSHTunnel()
        self.connectionMode = .direct
        self.baseURL = url.trimmingCharacters(in: .whitespacesAndNewlines).trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        self.token = token.trimmingCharacters(in: .whitespacesAndNewlines)
        self.tunnelErrorZh = nil
        self.tunnelErrorEn = nil
        prefs.set(ConnectionMode.direct.rawValue, forKey: "spark_conn_mode")
        prefs.set(self.baseURL, forKey: "spark_url")
        prefs.set(self.token, forKey: "spark_token")
        useDemoMode = false
        startPolling()
    }

    func updateSSHTunnelConnection(target: String, keyPath: String, port: Int = 22, token: String) {
        self.connectionMode = .sshTunnel
        self.sshTunnelTarget = target.trimmingCharacters(in: .whitespacesAndNewlines)
        self.sshTunnelKey = keyPath.trimmingCharacters(in: .whitespacesAndNewlines)
        self.sshTunnelPort = (1...65535).contains(port) ? port : 22
        self.token = token.trimmingCharacters(in: .whitespacesAndNewlines)
        prefs.set(ConnectionMode.sshTunnel.rawValue, forKey: "spark_conn_mode")
        prefs.set(self.sshTunnelTarget, forKey: "spark_ssh_tunnel_target")
        prefs.set(self.sshTunnelKey, forKey: "spark_ssh_tunnel_key")
        prefs.set(self.sshTunnelPort, forKey: "spark_ssh_tunnel_port")
        prefs.set(self.token, forKey: "spark_token")
        useDemoMode = false
        startSSHTunnel()
        startPolling()
    }

    nonisolated private static func classifyTunnelError(exitCode: Int32, stderr: String, target: String, port: Int) -> (String, String) {
        let low = stderr.lowercased()
        if low.contains("host key verification failed") || low.contains("remote host identification") || low.contains("host key") {
            return (
                "SSH 隧道断开：主机指纹校验未通过，请先在终端执行 ssh -p \(port) \(target) 确认指纹",
                "SSH tunnel closed: host key verification failed; verify fingerprint in Terminal first"
            )
        }
        if low.contains("permission denied") || low.contains("authentication failed") || low.contains("load key") || low.contains("bad permissions") {
            return (
                "SSH 隧道断开：密钥认证失败，请检查用户名与密钥路径",
                "SSH tunnel closed: key authentication failed; check username and key path"
            )
        }
        if low.contains("address already in use") || low.contains("could not request local forwarding") || low.contains("cannot listen to port") {
            return (
                "SSH 隧道断开：本地端口 17860 已被占用",
                "SSH tunnel closed: local port 17860 is already in use"
            )
        }
        if low.contains("timed out") {
            return (
                "SSH 隧道断开：连接 \(target) 超时",
                "SSH tunnel closed: connection to \(target) timed out"
            )
        }
        if low.contains("connection refused") || low.contains("no route to host") || low.contains("could not resolve") {
            return (
                "SSH 隧道断开：无法连接 \(target)",
                "SSH tunnel closed: cannot reach \(target)"
            )
        }
        let firstLine = stderr.split(whereSeparator: { $0.isNewline }).first.map(String.init) ?? ""
        if !firstLine.isEmpty {
            let short = String(firstLine.prefix(80))
            return ("SSH 隧道断开：\(short)", "SSH tunnel closed: \(short)")
        }
        return ("SSH 隧道已断开（exit \(exitCode)）", "SSH tunnel closed (exit \(exitCode))")
    }

    func startSSHTunnel() {
        stopSSHTunnel()
        let target = sshTunnelTarget.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !target.isEmpty else {
            let zh = "未配置 SSH 隧道地址（user@host）"
            let en = "SSH tunnel target (user@host) is empty"
            tunnelErrorZh = zh
            tunnelErrorEn = en
            connected = false
            summary = .offlinePlaceholder(zh: zh, en: en)
            return
        }

        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: "/usr/bin/ssh")
        var args: [String] = []
        let keyTrimmed = sshTunnelKey.trimmingCharacters(in: .whitespacesAndNewlines)
        if !keyTrimmed.isEmpty {
            let expandedKey = (keyTrimmed as NSString).expandingTildeInPath
            args.append(contentsOf: ["-i", expandedKey, "-o", "IdentitiesOnly=yes"])
        }
        // Keep flags aligned with daemon/ssh_channel.py open_tunnel()
        args.append(contentsOf: [
            "-p", "\(sshTunnelPort)",
            "-S", "none",
            "-T",
            "-o", "BatchMode=yes",
            "-o", "StrictHostKeyChecking=yes",
            "-o", "ForwardAgent=no",
            "-o", "ConnectTimeout=6",
            "-N",
            "-L", "127.0.0.1:17860:127.0.0.1:7860",
            "-o", "ExitOnForwardFailure=yes",
            "-o", "ServerAliveInterval=15",
            "-o", "ServerAliveCountMax=3",
            target,
        ])
        proc.arguments = args
        proc.standardInput = FileHandle.nullDevice
        proc.standardOutput = FileHandle.nullDevice
        let errPipe = Pipe()
        proc.standardError = errPipe

        let errBuffer = LockedDataBuffer()
        let errDone = DispatchGroup()
        errDone.enter()
        DispatchQueue.global(qos: .utility).async {
            let d = errPipe.fileHandleForReading.readDataToEndOfFile()
            errBuffer.append(d)
            errDone.leave()
        }

        let capturedPort = sshTunnelPort
        tunnelStopping = false
        proc.terminationHandler = { [weak self] finished in
            _ = errDone.wait(timeout: .now() + 0.5)
            let errStr = String(decoding: errBuffer.snapshot(), as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
            let (zh, en) = Self.classifyTunnelError(exitCode: finished.terminationStatus, stderr: errStr, target: target, port: capturedPort)
            let weakStore = self
            Task { @MainActor in
                guard let store = weakStore else { return }
                guard store.tunnelProcess === finished else { return }
                store.tunnelProcess = nil
                store.tunnelRunning = false
                if !store.tunnelStopping && store.connectionMode == .sshTunnel && !store.useDemoMode {
                    store.tunnelErrorZh = zh
                    store.tunnelErrorEn = en
                    store.connected = false
                    store.summary = .offlinePlaceholder(zh: zh, en: en)
                    store.inventory = ModelInventory(checked_at: nil, windows: [], wsl: [])
                }
            }
        }

        do {
            try proc.run()
            self.tunnelProcess = proc
            self.tunnelRunning = true
            self.tunnelErrorZh = nil
            self.tunnelErrorEn = nil
            // Retry initial refresh briefly while tunnel finishes handshake
            Task { @MainActor [weak self] in
                for _ in 0..<8 {
                    try? await Task.sleep(nanoseconds: 450_000_000)
                    guard let self = self, self.connectionMode == .sshTunnel, self.tunnelRunning else { return }
                    self.refreshNow()
                    if self.connected { return }
                }
            }
        } catch {
            try? errPipe.fileHandleForWriting.close()
            let zh = "无法启动 SSH 隧道：\(error.localizedDescription)"
            let en = "Failed to launch SSH tunnel: \(error.localizedDescription)"
            self.tunnelRunning = false
            self.tunnelErrorZh = zh
            self.tunnelErrorEn = en
            self.connected = false
            self.summary = .offlinePlaceholder(zh: zh, en: en)
        }
    }

    func stopSSHTunnel() {
        tunnelStopping = true
        if let proc = tunnelProcess {
            if proc.isRunning {
                proc.terminate()
            }
            tunnelProcess = nil
        }
        tunnelRunning = false
    }

    func reconnectNow() {
        if connectionMode == .sshTunnel && !useDemoMode {
            startSSHTunnel()
        }
        refreshNow()
    }

    func startPolling() {
        timer?.invalidate()
        if connectionMode == .sshTunnel && !useDemoMode && !tunnelRunning {
            startSSHTunnel()
        }
        refreshNow()
        // Calm 30-second background cadence (no noisy 1s/5s churn)
        timer = Timer.scheduledTimer(withTimeInterval: 30, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.refreshNow() }
        }
    }

    private func makeRequest(_ path: String, method: String = "GET", body: [String: Any]? = nil, timeout: TimeInterval = 6) -> URLRequest? {
        guard let url = URL(string: "\(effectiveBaseURL)\(path)") else { return nil }
        var req = URLRequest(url: url, timeoutInterval: timeout)
        req.httpMethod = method
        if !token.isEmpty {
            req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        if let body = body {
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = try? JSONSerialization.data(withJSONObject: body)
        }
        return req
    }

    private func makeQueryRequest(_ path: String, queryItems: [URLQueryItem], timeout: TimeInterval = 15) -> URLRequest? {
        guard var comps = URLComponents(string: "\(effectiveBaseURL)\(path)") else { return nil }
        comps.queryItems = queryItems
        guard let url = comps.url else { return nil }
        var req = URLRequest(url: url, timeoutInterval: timeout)
        req.httpMethod = "GET"
        if !token.isEmpty {
            req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        return req
    }

    private static func formatClockTime(_ isoString: String?) -> String {
        let df = DateFormatter()
        df.dateFormat = "HH:mm:ss"
        if let raw = isoString, !raw.isEmpty {
            let iso = ISO8601DateFormatter()
            iso.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
            if let d = iso.date(from: raw) {
                return df.string(from: d)
            }
            iso.formatOptions = [.withInternetDateTime]
            if let d = iso.date(from: raw) {
                return df.string(from: d)
            }
        }
        return df.string(from: Date())
    }

    private static func currentHHMM() -> String {
        let df = DateFormatter()
        df.dateFormat = "HH:mm"
        return df.string(from: Date())
    }

    func refreshNow() {
        if useDemoMode {
            connected = false
            summary = .builtInDemo()
            inventory = .demoInventory()
            return
        }
        if connectionMode == .sshTunnel && !tunnelRunning, let errZh = tunnelErrorZh {
            self.connected = false
            self.summary = .offlinePlaceholder(zh: errZh, en: tunnelErrorEn ?? errZh)
            self.inventory = ModelInventory(checked_at: nil, windows: [], wsl: [])
            return
        }
        guard let req = makeRequest("/v1/summary") else { return }
        Task {
            do {
                let (data, resp) = try await URLSession.shared.data(for: req)
                guard let http = resp as? HTTPURLResponse, http.statusCode == 200 else {
                    self.connected = false
                    let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
                    let zh = code == 401 ? "访问令牌未通过验证" : "服务返回异常（HTTP \(code)）"
                    let en = code == 401 ? "Unauthorized token" : "Daemon returned HTTP \(code)"
                    self.summary = .offlinePlaceholder(zh: zh, en: en)
                    return
                }
                let decoded = try JSONDecoder().decode(SparkSummary.self, from: data)
                self.summary = decoded
                self.connected = true
                if decoded.node_state != "offline" {
                    self.lastOnlineHHMM = Self.currentHHMM()
                }
                if let sc = decoded.self_check {
                    self.selfCheckingModels = (sc.running == true)
                }
                if let lt = decoded.model_org?.last_test {
                    self.testingArchitecture = (lt.running == true)
                }
                if let art = decoded.primary_task?.command_plan?.execution?.artifact_url,
                   !art.isEmpty, art != self.lastLoadedArtifactURL {
                    self.lastLoadedArtifactURL = art
                    self.loadScreenshotFromRelativeURL(art)
                }
                for msg in decoded.chat_history ?? [] {
                    for att in msg.attachments ?? [] {
                        if self.attachmentImages[att.url] == nil {
                            self.loadAttachmentImage(relURL: att.url)
                        }
                    }
                }
            } catch {
                self.connected = false
                let addr = self.displayAddressLabel
                let lastSuffixZh = self.lastOnlineHHMM.map { "，上次在线 \($0)" } ?? ""
                let lastSuffixEn = self.lastOnlineHHMM.map { ", last seen \($0)" } ?? ""
                let zh = self.tunnelErrorZh ?? "连不上 \(addr)\(lastSuffixZh)"
                let en = self.tunnelErrorEn ?? "Cannot reach \(addr)\(lastSuffixEn)"
                self.summary = .offlinePlaceholder(zh: zh, en: en)
                self.inventory = ModelInventory(checked_at: nil, windows: [], wsl: [])
            }
        }
        if let invReq = makeRequest("/v1/inventory") {
            Task {
                if let (data, resp) = try? await URLSession.shared.data(for: invReq),
                   let http = resp as? HTTPURLResponse, http.statusCode == 200,
                   let inv = try? JSONDecoder().decode(ModelInventory.self, from: data) {
                    self.inventory = inv
                }
            }
        }
        if let toolsReq = makeRequest("/v1/tools") {
            Task {
                if let (data, resp) = try? await URLSession.shared.data(for: toolsReq),
                   let http = resp as? HTTPURLResponse, http.statusCode == 200,
                   let res = try? JSONDecoder().decode(LocalToolsResponse.self, from: data) {
                    self.localTools = res.tools
                }
            }
        }
    }

    private func loadAttachmentImage(relURL: String) {
        guard let imgReq = makeRequest(relURL) else { return }
        Task {
            if let (imgData, resp) = try? await URLSession.shared.data(for: imgReq),
               let http = resp as? HTTPURLResponse, http.statusCode == 200,
               let img = NSImage(data: imgData) {
                self.attachmentImages[relURL] = img
            }
        }
    }

    private func loadScreenshotFromRelativeURL(_ relURL: String) {
        guard let imgReq = makeRequest(relURL) else { return }
        Task {
            if let (imgData, resp) = try? await URLSession.shared.data(for: imgReq),
               let http = resp as? HTTPURLResponse, http.statusCode == 200,
               let img = NSImage(data: imgData) {
                self.desktopScreenshotImage = img
            }
        }
    }

    static func encodeAttachment(_ image: NSImage) -> PendingAttachment? {
        guard let tiff = image.tiffRepresentation,
              let srcRep = NSBitmapImageRep(data: tiff),
              let cgSrc = srcRep.cgImage else { return nil }
        let maxSide: CGFloat = 1280
        let w = CGFloat(cgSrc.width)
        let h = CGFloat(cgSrc.height)
        let scale = min(1.0, maxSide / max(1.0, max(w, h)))
        let outW = max(1, Int(round(w * scale)))
        let outH = max(1, Int(round(h * scale)))

        guard let rep = NSBitmapImageRep(
            bitmapDataPlanes: nil,
            pixelsWide: outW,
            pixelsHigh: outH,
            bitsPerSample: 8,
            samplesPerPixel: 4,
            hasAlpha: true,
            isPlanar: false,
            colorSpaceName: .deviceRGB,
            bytesPerRow: 0,
            bitsPerPixel: 0
        ) else { return nil }

        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
        NSGraphicsContext.current?.imageInterpolation = .high
        image.draw(in: NSRect(x: 0, y: 0, width: outW, height: outH), from: .zero, operation: .copy, fraction: 1.0)
        NSGraphicsContext.restoreGraphicsState()

        guard let jpegData = rep.representation(using: .jpeg, properties: [.compressionFactor: 0.82]) else { return nil }
        let thumb = NSImage(data: jpegData) ?? image
        return PendingAttachment(image: thumb, jpegBase64: jpegData.base64EncodedString())
    }

    func attachImage(_ image: NSImage) {
        guard pendingAttachments.count < 4 else {
            showToast(l10n.t("单次最多附带 4 张图片", "Up to 4 images per message"))
            return
        }
        if let att = Self.encodeAttachment(image) {
            pendingAttachments.append(att)
            onOpenDetail?()
        }
    }

    func removeAttachment(id: UUID) {
        pendingAttachments.removeAll { $0.id == id }
    }

    @discardableResult
    func pasteClipboardImage() -> Bool {
        let pb = NSPasteboard.general
        if let imgs = pb.readObjects(forClasses: [NSImage.self], options: nil) as? [NSImage], let first = imgs.first {
            attachImage(first)
            showToast(l10n.t("已粘贴剪贴板截图，直接发送即可看图分析", "Pasted screenshot from clipboard"))
            return true
        }
        if let urls = pb.readObjects(forClasses: [NSURL.self], options: [.urlReadingFileURLsOnly: true]) as? [URL] {
            for u in urls {
                if let img = NSImage(contentsOf: u) {
                    attachImage(img)
                    showToast(l10n.t("已附带图片：\(u.lastPathComponent)", "Attached image: \(u.lastPathComponent)"))
                    return true
                }
            }
        }
        return false
    }

    func captureMacScreenshotAttachment() {
        let tmpPath = FileManager.default.temporaryDirectory
            .appendingPathComponent("rtx_spark_cap_\(UUID().uuidString).png").path
        showToast(l10n.t("请框选要发给 RTX 模型的屏幕区域（Esc 取消）", "Drag to select screen area for RTX vision (Esc to cancel)"))
        Task.detached(priority: .userInitiated) {
            let proc = Process()
            proc.executableURL = URL(fileURLWithPath: "/usr/sbin/screencapture")
            proc.arguments = ["-i", "-x", tmpPath]
            do {
                try proc.run()
                proc.waitUntilExit()
            } catch {
                await MainActor.run {
                    self.showToast(self.l10n.t("无法启动系统截屏：\(error.localizedDescription)", "Screen capture failed"))
                }
                return
            }
            defer { try? FileManager.default.removeItem(atPath: tmpPath) }
            guard proc.terminationStatus == 0,
                  FileManager.default.fileExists(atPath: tmpPath),
                  let img = NSImage(contentsOfFile: tmpPath) else {
                return
            }
            await MainActor.run {
                self.attachImage(img)
                NSApp.activate(ignoringOtherApps: true)
                self.showToast(self.l10n.t("已附带框选截图，输入问题或直接回车发送", "Screenshot attached — type a question or press Return"))
            }
        }
    }

    func pickImageFromDisk() {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = true
        panel.canChooseDirectories = false
        panel.allowedContentTypes = [.png, .jpeg, .heic, .tiff, .gif, .bmp]
        NSApp.activate(ignoringOtherApps: true)
        if panel.runModal() == .OK {
            for url in panel.urls.prefix(4) {
                if let img = NSImage(contentsOf: url) {
                    attachImage(img)
                }
            }
        }
    }

    func setPageExpanded(_ expanded: Bool) {
        if isPageExpanded == expanded { return }
        isPageExpanded = expanded
        if !expanded {
            stopLiveDesktopStreaming()
            stopDesktopTabAutoRefresh()
        } else {
            syncDesktopAutoRefresh()
        }
        onMorphMainPanel?(isPageExpanded, isWideDrawer)
    }

    func toggleWideDrawer() {
        isWideDrawer.toggle()
        onMorphMainPanel?(isPageExpanded, isWideDrawer)
    }

    func stopDesktopTabAutoRefresh() {
        desktopAutoRefreshTask?.cancel()
        desktopAutoRefreshTask = nil
        desktopFreshnessTimer?.invalidate()
        desktopFreshnessTimer = nil
    }

    func syncDesktopAutoRefresh() {
        guard isPageExpanded && activeTab == 1 else {
            stopDesktopTabAutoRefresh()
            stopLiveDesktopStreaming()
            return
        }
        // 1-second timer to mark frame stale once > 10s old
        if desktopFreshnessTimer == nil {
            desktopFreshnessTimer = Timer.scheduledTimer(withTimeInterval: 1.0, repeats: true) { [weak self] _ in
                Task { @MainActor in
                    guard let self = self else { return }
                    if let ts = self.desktopFrameCapturedAt, Date().timeIntervalSince(ts) >= 10.0 {
                        if !self.desktopFrameStale {
                            self.desktopFrameStale = true
                            self.desktopFrameId = nil
                        }
                    }
                }
            }
        }
        if desktopAutoRefreshTask == nil {
            desktopAutoRefreshTask = Task { [weak self] in
                while !Task.isCancelled {
                    guard let self = self, self.isPageExpanded, self.activeTab == 1 else {
                        return
                    }
                    if self.connected && !self.useDemoMode && !self.liveDesktopStreaming {
                        let capAvail = self.summary.capabilities?["desktop_screenshot"]?.available
                        let mode = self.summary.runtime_mode
                        if capAvail == true || mode == "local_windows" || (capAvail == nil && mode == nil) {
                            await self.fetchLiveDesktopFrameAsync(silent: true)
                        }
                    }
                    try? await Task.sleep(nanoseconds: 3_000_000_000)
                }
            }
        }
    }

    func stopLiveDesktopStreaming() {
        liveDesktopStreaming = false
        liveDesktopTask?.cancel()
        liveDesktopTask = nil
    }

    func toggleLiveDesktopStreaming() {
        if liveDesktopStreaming {
            stopLiveDesktopStreaming()
            return
        }
        liveDesktopStreaming = true
        vdeskStatusNote = nil
        liveDesktopTask?.cancel()
        liveDesktopTask = Task { [weak self] in
            while !Task.isCancelled {
                guard let self = self, self.liveDesktopStreaming, self.isPageExpanded, self.activeTab == 1 else {
                    await MainActor.run { self?.liveDesktopStreaming = false }
                    return
                }
                await self.fetchLiveDesktopFrameAsync(silent: true)
                try? await Task.sleep(nanoseconds: 1_400_000_000)
            }
        }
    }

    func fetchLiveDesktopFrame() {
        capturingDesktop = true
        Task {
            await fetchLiveDesktopFrameAsync(silent: false)
            self.capturingDesktop = false
        }
    }

    private func fetchLiveDesktopFrameAsync(silent: Bool) async {
        if useDemoMode {
            self.desktopFrameStale = true
            self.desktopFrameId = nil
            if !silent {
                showToast(l10n.t("演示模式未连接真实桌面", "Demo mode is not connected to a live desktop"))
            }
            return
        }
        if !connected {
            self.desktopFrameStale = true
            self.desktopFrameId = nil
            if !silent {
                showToast(l10n.t("当前离线，无法刷新画面", "Offline: cannot refresh desktop frame"))
            }
            return
        }
        if needsRTXDeploy {
            if !silent { onRequestRTXDeploy?(nil, "screenshot") }
            return
        }
        guard let req = makeRequest("/v1/virtual-desktop/frame?w=960", method: "GET", timeout: 8) else { return }
        guard let (data, resp) = try? await URLSession.shared.data(for: req),
              let http = resp as? HTTPURLResponse else {
            self.desktopFrameStale = true
            self.desktopFrameId = nil
            if !silent { showToast(l10n.t("获取桌面画面失败，请稍后重试", "Failed to fetch desktop frame")) }
            return
        }
        let ctype = (http.value(forHTTPHeaderField: "Content-Type") ?? "").lowercased()
        if http.statusCode == 200, ctype.hasPrefix("image/"), let img = NSImage(data: data) {
            let fid = http.value(forHTTPHeaderField: "X-Frame-Id")
            let capturedIso = http.value(forHTTPHeaderField: "X-Captured-At")
            self.desktopScreenshotImage = img
            self.desktopFrameId = (fid?.isEmpty == false) ? fid : nil
            self.desktopFrameCapturedAt = Date()
            self.desktopFrameCapturedLabel = Self.formatClockTime(capturedIso)
            self.desktopFrameStale = false
            self.vdeskStatusNote = nil
            return
        }
        self.desktopFrameStale = true
        self.desktopFrameId = nil
        if let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
            let msg = (obj[self.lang == .zh ? "message_zh" : "message_en"] as? String)
                ?? (obj["message_zh"] as? String)
                ?? self.l10n.t("当前无法获取桌面画面", "Desktop frame unavailable")
            self.vdeskStatusNote = msg
            if !silent {
                self.showToast(msg)
            }
            if let err = obj["error"] as? String,
               ["screen_locked_or_blank", "session_locked", "session_zero", "session_disconnected"].contains(err) {
                self.stopLiveDesktopStreaming()
            }
        } else if !silent {
            self.showToast(self.l10n.t("获取桌面画面失败（HTTP \(http.statusCode)）", "Failed to fetch frame (HTTP \(http.statusCode))"))
        }
    }

    func sendDesktopInput(_ payload: [String: Any]) {
        if useDemoMode {
            showToast(l10n.t("演示模式未连接真实桌面", "Demo mode is not connected to a live desktop"))
            return
        }
        if !connected {
            showToast(l10n.t("当前离线，无法发送操作", "Offline: cannot send input"))
            return
        }
        let action = (payload["action"] as? String) ?? ""
        let isMouseAction = ["click", "double_click", "right_click"].contains(action)
        var body = payload
        if isMouseAction {
            if isDesktopFrameStale {
                showToast(l10n.t("画面已过期，请先刷新画面", "Frame expired — refresh before clicking"))
                return
            }
            guard let fid = desktopFrameId, !fid.isEmpty else {
                showToast(l10n.t("当前画面缺少帧编号，仅支持查看", "Frame has no ID; view-only"))
                return
            }
            body["frame_id"] = fid
            // Single-use frame_id: consume immediately so stale clicks cannot reuse it
            desktopFrameId = nil
            desktopFrameStale = true
        }
        if let x = body["x"] as? Double, let y = body["y"] as? Double {
            lastClickNormPoint = CGPoint(x: x, y: y)
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.65) { [weak self] in
                self?.lastClickNormPoint = nil
            }
        }
        guard let req = makeRequest("/v1/virtual-desktop/input", method: "POST", body: body, timeout: 10) else { return }
        Task {
            guard let (data, resp) = try? await URLSession.shared.data(for: req),
                  let http = resp as? HTTPURLResponse else {
                self.showToast(self.l10n.t("发送点击失败，请刷新画面后重试", "Input request failed; refresh and retry"))
                return
            }
            let obj = (try? JSONSerialization.jsonObject(with: data) as? [String: Any]) ?? [:]
            let ok = (http.statusCode == 200) && ((obj["ok"] as? Bool) ?? false)
            if ok {
                let msg = (obj[self.lang == .zh ? "message_zh" : "message_en"] as? String)
                    ?? (obj["message_zh"] as? String)
                    ?? self.l10n.t("点击事件已发送", "Click event sent")
                self.showToast(msg)
                try? await Task.sleep(nanoseconds: 380_000_000)
                await self.fetchLiveDesktopFrameAsync(silent: true)
            } else {
                let msg = (obj[self.lang == .zh ? "message_zh" : "message_en"] as? String)
                    ?? (obj["message_zh"] as? String)
                    ?? self.l10n.t("操作未执行（HTTP \(http.statusCode)）", "Action blocked (HTTP \(http.statusCode))")
                self.showToast(msg)
            }
        }
    }

    func openRDPConnection() {
        guard let host = URL(string: baseURL)?.host, !host.isEmpty else {
            showToast(l10n.t("未解析到 RTX 主机地址", "No RTX host address"))
            return
        }
        let rdpFile = FileManager.default.temporaryDirectory.appendingPathComponent("rtx-spark-\(host).rdp")
        let rdpContent = "full address:s:\(host):3389\nscreen mode id:i:1\ndesktopwidth:i:1440\ndesktopheight:i:900\nsmart sizing:i:1\n"
        do {
            try rdpContent.write(to: rdpFile, atomically: true, encoding: .utf8)
            if !NSWorkspace.shared.open(rdpFile) {
                showToast(l10n.t("未检测到 Windows App / 微软远程桌面，请在 App Store 安装或使用 ToDesk 连接 \(host)", "Install Windows App (RDP) or open ToDesk to connect to \(host)"))
            } else {
                showToast(l10n.t("已打开远程桌面连接 \(host):3389", "Opening RDP to \(host):3389"))
            }
        } catch {
            showToast(l10n.t("生成 RDP 连接文件失败：\(error.localizedDescription)", "RDP launch failed"))
        }
    }

    func openToDeskApp() {
        let candidates = ["/Applications/ToDesk.app", "/Applications/ToDesk_Session.app"]
        for path in candidates {
            if FileManager.default.fileExists(atPath: path) {
                NSWorkspace.shared.open(URL(fileURLWithPath: path))
                showToast(l10n.t("已打开本机 ToDesk", "Opened ToDesk"))
                return
            }
        }
        showToast(l10n.t("Mac 本机未安装 ToDesk", "ToDesk not found on Mac"))
    }

    func submitPrompt(overrideText: String? = nil) {
        let text = (overrideText ?? promptText).trimmingCharacters(in: .whitespacesAndNewlines)
        let attachedB64 = pendingAttachments.map { $0.jpegBase64 }
        guard !text.isEmpty || !attachedB64.isEmpty else { return }
        if overrideText == nil {
            promptText = ""
            pendingAttachments = []
        }

        if !connected || useDemoMode {
            showToast(l10n.t("演示模式已接收指令：\(text.isEmpty ? "[图片]" : text)", "Demo accepted: \(text.isEmpty ? "[Image]" : text)"))
            return
        }
        if needsRTXDeploy {
            onRequestRTXDeploy?(text, nil)
            return
        }
        let isRefine = attachedB64.isEmpty && (summary.primary_task?.status == "running") &&
            (text.contains("只要") || text.lowercased().contains("only"))

        let path: String
        var payload: [String: Any]
        if isRefine, let tid = summary.primary_task?.id {
            path = "/v1/tasks/\(tid)/refine"
            payload = ["instruction": text]
        } else {
            path = "/v1/tasks"
            payload = ["prompt": text, "client_request_id": "mac_\(Int(Date().timeIntervalSince1970 * 1000))"]
            if !attachedB64.isEmpty {
                payload["images"] = attachedB64
            }
        }

        guard let req = makeRequest(path, method: "POST", body: payload, timeout: 25) else { return }
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.activeTab = 0
            self.onOpenDetail?()
            self.refreshNow()
            self.startActiveTaskPolling()
        }
    }

    func runModelSelfCheck(mode: String) {
        if !connected || useDemoMode {
            showToast(l10n.t("演示模式：全部模型状态正常", "Demo: all models healthy"))
            return
        }
        selfCheckingModels = true
        guard let req = makeRequest("/v1/models/self-check", method: "POST", body: ["mode": mode], timeout: 30) else {
            selfCheckingModels = false
            return
        }
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.refreshNow()
            if mode == "live" {
                self.showToast(self.l10n.t("已启动逐个模型实跑自检，进度将自动刷新…", "Live self-check started across runnable models…"))
                for _ in 0..<120 {
                    try? await Task.sleep(nanoseconds: 2_000_000_000)
                    self.refreshNow()
                    if self.summary.self_check?.running == false {
                        self.selfCheckingModels = false
                        break
                    }
                }
            } else {
                self.selfCheckingModels = false
                self.showToast(self.l10n.t("已完成全部模型统一自检（Ollama + llama.cpp）", "Unified model self-check complete"))
            }
        }
    }

    func probeSingleModel(_ modelName: String) {
        if !connected || useDemoMode {
            showToast(l10n.t("演示测速完成：\(modelName)", "Demo probe ok: \(modelName)"))
            return
        }
        probingTTFT = true
        showToast(l10n.t("正在实测 \(modelName) 首字延迟与生成速度…", "Probing \(modelName)…"))
        guard let req = makeRequest("/v1/inference/probe", method: "POST", body: ["model": modelName], timeout: 120) else {
            probingTTFT = false
            return
        }
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.probingTTFT = false
            self.refreshNow()
        }
    }

    func assignModelRole(role: String, model: String?) {
        if !connected || useDemoMode {
            let mName = model ?? "auto"
            showToast(l10n.t("演示模式：已将 \(mName) 编排到 \(role)", "Demo: assigned \(mName) to \(role)"))
            return
        }
        var body: [String: Any] = ["role": role]
        if let m = model { body["model"] = m }
        guard let req = makeRequest("/v1/models/role", method: "POST", body: body, timeout: 15) else { return }
        Task {
            if let (data, _) = try? await URLSession.shared.data(for: req),
               let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
               let msg = obj[self.lang == .zh ? "message_zh" : "message_en"] as? String {
                self.showToast(msg)
            }
            self.refreshNow()
        }
    }

    func resetAllModelRoles() {
        assignModelRole(role: "reset_all", model: nil)
    }

    func applyArchitecturePreset(presetId: String) {
        if !connected || useDemoMode {
            showToast(l10n.t("演示模式：已切换架构方案", "Demo: applied architecture plan"))
            return
        }
        guard let req = makeRequest("/v1/models/architecture/apply", method: "POST", body: ["preset_id": presetId], timeout: 15) else { return }
        Task {
            if let (data, _) = try? await URLSession.shared.data(for: req),
               let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
               let msg = obj[self.lang == .zh ? "message_zh" : "message_en"] as? String {
                self.showToast(msg)
            }
            self.refreshNow()
        }
    }

    func cancelModelPull() {
        if !connected || useDemoMode {
            showToast(l10n.t("演示模式：已取消拉取", "Demo: cancelled pull"))
            return
        }
        guard let req = makeRequest("/v1/models/pull/cancel", method: "POST", body: [:], timeout: 10) else { return }
        Task {
            if let (data, _) = try? await URLSession.shared.data(for: req),
               let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
               let msg = obj[self.lang == .zh ? "message_zh" : "message_en"] as? String {
                self.showToast(msg)
            }
            self.refreshNow()
        }
    }

    func runArchitecturePipelineTest() {
        if !connected || useDemoMode {
            showToast(l10n.t("演示模式：三层模型架构测试完成", "Demo: 3-tier model test complete"))
            return
        }
        testingArchitecture = true
        showToast(l10n.t("正在测试三层模型路由与推理…", "Testing 3-tier model routing & inference…"))
        guard let req = makeRequest("/v1/models/architecture/test", method: "POST", body: [:], timeout: 20) else {
            testingArchitecture = false
            return
        }
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.refreshNow()
            for _ in 0..<90 {
                try? await Task.sleep(nanoseconds: 1_500_000_000)
                self.refreshNow()
                if self.summary.model_org?.last_test?.running == false {
                    self.testingArchitecture = false
                    break
                }
            }
            self.testingArchitecture = false
        }
    }

    func pullModel(tag rawTag: String) {
        let tag = rawTag.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !tag.isEmpty else { return }
        if !connected || useDemoMode {
            showToast(l10n.t("演示模式：已模拟拉取 \(tag)", "Demo: pulling \(tag)"))
            return
        }
        guard let req = makeRequest("/v1/models/pull", method: "POST", body: ["model": tag], timeout: 15) else { return }
        showToast(l10n.t("已开始在 RTX 后台拉取 \(tag)…", "Started pulling \(tag) on RTX…"))
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.refreshNow()
            for _ in 0..<240 {
                try? await Task.sleep(nanoseconds: 2_000_000_000)
                self.refreshNow()
                if self.summary.model_pull?.running == false {
                    break
                }
            }
        }
    }

    func launchLocalTool(_ toolId: String) {
        if !connected || useDemoMode {
            showToast(l10n.t("演示模式：已模拟启动 \(toolId)", "Demo: launched \(toolId)"))
            return
        }
        guard let req = makeRequest("/v1/tools/launch", method: "POST", body: ["tool_id": toolId], timeout: 20) else { return }
        Task {
            if let (data, _) = try? await URLSession.shared.data(for: req),
               let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
               let msg = obj[self.lang == .zh ? "message_zh" : "message_en"] as? String {
                self.showToast(msg)
            }
            self.refreshNow()
        }
    }

    func stopStressOrTool() {
        if !connected || useDemoMode {
            showToast(l10n.t("演示模式：已停止", "Demo: stopped"))
            return
        }
        guard let req = makeRequest("/v1/tools/stop", method: "POST", body: [:], timeout: 15) else { return }
        Task {
            if let (data, _) = try? await URLSession.shared.data(for: req),
               let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
               let msg = obj[self.lang == .zh ? "message_zh" : "message_en"] as? String {
                self.showToast(msg)
            }
            self.refreshNow()
        }
    }

    private func startActiveTaskPolling() {
        activeTaskPollTask?.cancel()
        activeTaskPollTask = Task { [weak self] in
            for step in 0..<120 {
                if Task.isCancelled { return }
                let delayNs: UInt64 = step == 0 ? 250_000_000 : (step < 6 ? 700_000_000 : 1_100_000_000)
                try? await Task.sleep(nanoseconds: delayNs)
                guard let self = self else { return }
                self.refreshNow()
                if step >= 2, let st = self.summary.primary_task?.status, st != "running" {
                    return
                }
            }
        }
    }

    func previewMedia(item: TaskResultItem) {
        if previewImages[item.id] != nil || previewTexts[item.id] != nil {
            previewImages.removeValue(forKey: item.id)
            previewTexts.removeValue(forKey: item.id)
            return
        }
        if !connected || useDemoMode {
            previewTexts[item.id] = l10n.t("演示模式预览：\(item.filename)（\(item.timecode)）", "Demo preview: \(item.filename) (\(item.timecode))")
            return
        }
        guard let req = makeQueryRequest("/v1/media/preview", queryItems: [URLQueryItem(name: "path", value: item.path)], timeout: 20) else { return }
        loadingPreviewIDs.insert(item.id)
        Task {
            defer { self.loadingPreviewIDs.remove(item.id) }
            guard let (data, resp) = try? await URLSession.shared.data(for: req),
                  let http = resp as? HTTPURLResponse else {
                self.showToast(self.l10n.t("预览请求失败", "Preview request failed"))
                return
            }
            let ctype = (http.value(forHTTPHeaderField: "Content-Type") ?? "").lowercased()
            if http.statusCode == 200, ctype.hasPrefix("image/"), let img = NSImage(data: data) {
                self.previewImages[item.id] = img
                self.previewTexts.removeValue(forKey: item.id)
                return
            }
            if let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
                if let snippet = obj["snippet"] as? String, !snippet.isEmpty {
                    self.previewTexts[item.id] = String(snippet.prefix(500))
                } else if let note = obj[self.lang == .zh ? "note_zh" : "note_en"] as? String {
                    self.previewTexts[item.id] = note
                } else if let msg = obj[self.lang == .zh ? "message_zh" : "message_en"] as? String {
                    self.showToast(msg)
                } else {
                    self.showToast(self.l10n.t("暂不支持该文件预览", "Preview unavailable"))
                }
            }
        }
    }

    func downloadMedia(item: TaskResultItem) {
        if !connected || useDemoMode {
            showToast(l10n.t("演示模式：需连接真实 RTX 后取回原片", "Demo mode: connect live RTX to fetch files"))
            return
        }
        guard let req = makeQueryRequest("/v1/media/download", queryItems: [URLQueryItem(name: "path", value: item.path)], timeout: 300) else { return }
        downloadingIDs.insert(item.id)
        showToast(l10n.t("正在从 RTX 取回：\(item.filename)…", "Fetching from RTX: \(item.filename)…"))
        Task {
            defer { self.downloadingIDs.remove(item.id) }
            do {
                let (tmpURL, resp) = try await URLSession.shared.download(for: req)
                guard let http = resp as? HTTPURLResponse, http.statusCode == 200 else {
                    let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
                    self.showToast(self.l10n.t("取回失败（HTTP \(code)，路径可能未授权）", "Fetch failed (HTTP \(code))"))
                    return
                }
                let fm = FileManager.default
                let dlDir = fm.urls(for: .downloadsDirectory, in: .userDomainMask).first!
                    .appendingPathComponent("RTX-Spark", isDirectory: true)
                try fm.createDirectory(at: dlDir, withIntermediateDirectories: true)
                let baseName = URL(fileURLWithPath: item.filename).lastPathComponent
                let stem = URL(fileURLWithPath: baseName).deletingPathExtension().lastPathComponent
                let ext = URL(fileURLWithPath: baseName).pathExtension
                var dest = dlDir.appendingPathComponent(baseName)
                var idx = 2
                while fm.fileExists(atPath: dest.path) {
                    let cand = ext.isEmpty ? "\(stem)-\(idx)" : "\(stem)-\(idx).\(ext)"
                    dest = dlDir.appendingPathComponent(cand)
                    idx += 1
                }
                try fm.moveItem(at: tmpURL, to: dest)
                self.showToast(self.l10n.t("已取回到 下载/RTX-Spark/\(dest.lastPathComponent)", "Saved to Downloads/RTX-Spark/\(dest.lastPathComponent)"))
                NSWorkspace.shared.activateFileViewerSelecting([dest])
            } catch {
                self.showToast(self.l10n.t("取回失败：\(error.localizedDescription)", "Fetch error: \(error.localizedDescription)"))
            }
        }
    }

    func clearChatMemory() {
        if !connected || useDemoMode {
            showToast(l10n.t("已清空本地对话记忆", "Cleared local chat memory"))
            return
        }
        guard let req = makeRequest("/v1/memory/clear", method: "POST", body: [:]) else { return }
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.refreshNow()
            self.showToast(self.l10n.t("已清空本地短期对话记忆", "Cleared local short-term chat memory"))
        }
    }

    func refineOriginals() {
        guard let tid = summary.primary_task?.id else { return }
        if !connected || useDemoMode {
            showToast(l10n.t("已筛选为相机原片", "Filtered to camera originals"))
            return
        }
        guard let req = makeRequest("/v1/tasks/\(tid)/refine", method: "POST", body: ["instruction": "只要原片"]) else { return }
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.refreshNow()
        }
    }

    func cancelActiveTask() {
        guard let tid = summary.primary_task?.id else { return }
        if !connected || useDemoMode {
            showToast(l10n.t("已停止剩余步骤（保留已有结果）", "Stopped remaining steps (results kept)"))
            return
        }
        guard let req = makeRequest("/v1/tasks/\(tid)/cancel", method: "POST", body: [:]) else { return }
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.refreshNow()
        }
    }

    func decideAccess(id: String, action: String, ttl: Int = 30) {
        if !connected || useDemoMode {
            showToast(action == "approve" ? l10n.t("演示：已放行 ToDesk 30 分钟", "Demo: Approved ToDesk (30m)") : l10n.t("演示：已处理放行请求", "Demo: Updated access request"))
            return
        }
        guard let req = makeRequest("/v1/access/\(id)/decide", method: "POST", body: ["action": action, "ttl_minutes": ttl]) else { return }
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.refreshNow()
        }
    }

    func prepareVirtualDesktop() {
        if useDemoMode {
            showToast(l10n.t("演示模式未连接真实桌面", "Demo mode is not connected to a live desktop"))
            return
        }
        if !connected {
            showToast(l10n.t("当前离线，无法检查桌面", "Offline: cannot check desktop"))
            return
        }
        if needsRTXDeploy {
            onRequestRTXDeploy?(nil, "vdesk")
            return
        }
        checkingDesktop = true
        guard let req = makeRequest("/v1/virtual-desktop/prepare", method: "POST", body: ["resolution": "1920x1080@60Hz"], timeout: 12) else {
            checkingDesktop = false
            return
        }
        Task {
            defer { self.checkingDesktop = false }
            guard let (data, resp) = try? await URLSession.shared.data(for: req),
                  let http = resp as? HTTPURLResponse else {
                self.desktopFrameStale = true
                self.desktopFrameId = nil
                self.showToast(self.l10n.t("检查桌面失败，请确认 RTX 服务在线", "Desktop check failed"))
                return
            }
            let json = (try? JSONSerialization.jsonObject(with: data) as? [String: Any]) ?? [:]
            if http.statusCode == 200, (json["ok"] as? Bool) != false {
                if let frameObj = json["frame"] as? [String: Any],
                   (frameObj["ok"] as? Bool) != false,
                   let relURL = frameObj["url"] as? String,
                   let imgReq = self.makeRequest(relURL) {
                    if let (imgData, imgResp) = try? await URLSession.shared.data(for: imgReq),
                       let imgHttp = imgResp as? HTTPURLResponse, imgHttp.statusCode == 200,
                       let img = NSImage(data: imgData) {
                        self.desktopScreenshotImage = img
                        self.desktopFrameId = frameObj["frame_id"] as? String
                        self.desktopFrameCapturedAt = Date()
                        self.desktopFrameCapturedLabel = Self.formatClockTime(frameObj["captured_at"] as? String)
                        self.desktopFrameStale = false
                        self.vdeskStatusNote = nil
                    }
                }
                if let msg = (json[self.lang == .zh ? "message_zh" : "message_en"] as? String) ?? (json["message_zh"] as? String) {
                    self.showToast(msg)
                }
            } else {
                self.desktopFrameStale = true
                self.desktopFrameId = nil
                if let msg = (json[self.lang == .zh ? "message_zh" : "message_en"] as? String) ?? (json["message_zh"] as? String) {
                    self.vdeskStatusNote = msg
                    self.showToast(msg)
                }
            }
            self.refreshNow()
        }
    }

    func captureDesktopScreenshot() {
        if !connected || useDemoMode {
            capturingDesktop = true
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                self.capturingDesktop = false
                self.showToast(self.l10n.t("演示模式：请启动 daemon 后接收真实桌面截屏", "Demo: start daemon to receive live desktop PNG"))
            }
            return
        }
        if needsRTXDeploy {
            onRequestRTXDeploy?(nil, "screenshot")
            return
        }
        capturingDesktop = true
        guard let req = makeRequest("/v1/virtual-desktop/screenshot", method: "POST", body: [:]) else {
            capturingDesktop = false
            return
        }
        Task {
            defer { self.capturingDesktop = false }
            guard let (data, resp) = try? await URLSession.shared.data(for: req),
                  let http = resp as? HTTPURLResponse,
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let shot = json["screenshot"] as? [String: Any] else {
                self.showToast(self.l10n.t("截屏失败，请检查虚拟桌面会话", "Screenshot failed; check virtual desktop session"))
                return
            }
            if !(200...299).contains(http.statusCode) || (shot["ok"] as? Bool) == false {
                self.desktopScreenshotImage = nil
                let errMsg = (shot[self.lang == .zh ? "message_zh" : "message_en"] as? String)
                    ?? self.l10n.t("截屏失败，请检查虚拟桌面会话", "Screenshot failed; check virtual desktop session")
                self.showToast(errMsg)
                self.refreshNow()
                return
            }
            guard let relURL = shot["url"] as? String,
                  let imgReq = self.makeRequest(relURL) else {
                self.showToast(self.l10n.t("截屏返回地址无效", "Invalid screenshot URL"))
                return
            }
            if let (imgData, imgResp) = try? await URLSession.shared.data(for: imgReq),
               let imgHttp = imgResp as? HTTPURLResponse, imgHttp.statusCode == 200,
               let img = NSImage(data: imgData) {
                self.desktopScreenshotImage = img
                self.lastLoadedArtifactURL = relURL
                self.showToast(self.l10n.t("已截屏回传真实桌面画面", "Live desktop screenshot received"))
            }
            self.refreshNow()
        }
    }

    func probeTTFT() {
        if !connected || useDemoMode {
            probingTTFT = true
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) {
                self.probingTTFT = false
                self.showToast(self.l10n.t("首字 168 ms · 71.2 tok/s · 正常", "TTFT 168 ms · 71.2 tok/s · Healthy"))
            }
            return
        }
        if needsRTXDeploy {
            onRequestRTXDeploy?(nil, "ttft")
            return
        }
        probingTTFT = true
        guard let req = makeRequest("/v1/inference/probe", method: "POST", body: [:], timeout: 45) else {
            probingTTFT = false
            return
        }
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.probingTTFT = false
            self.refreshNow()
        }
    }

    func deployToRTXAndRun(target: String, password: String, mediaRoots: [String], enableLan: Bool = false, pendingPrompt: String?, pendingAction: String?) {
        let trimmedTarget = target.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmedTarget.isEmpty else {
            showToast(l10n.t("请填写 RTX SSH 地址（如 user@ip）", "Please enter RTX SSH target (user@ip)"))
            return
        }
        deployingToRTX = true
        deployErrorMessage = nil
        onOpenDetail?()
        showToast(l10n.t("正在部署 RTX 服务…", "Deploying RTX daemon…"))

        Task.detached(priority: .userInitiated) {
            let result = Self.runEmbeddedSSHDeploy(target: trimmedTarget, password: password, mediaRoots: mediaRoots, enableLan: enableLan)
            await MainActor.run {
                self.deployingToRTX = false
                switch result {
                case .failure(let msg):
                    self.deployErrorMessage = msg
                    self.showToast(msg)
                case .success(let info):
                    self.deployErrorMessage = nil
                    self.prefs.set(trimmedTarget, forKey: "spark_last_ssh_target")
                    self.updateSSHTunnelConnection(
                        target: trimmedTarget,
                        keyPath: self.sshTunnelKey,
                        port: self.sshTunnelPort,
                        token: info.token
                    )
                    self.showToast(
                        self.l10n.t(
                            "已部署并切到 SSH 隧道（\(trimmedTarget)）",
                            "Deployed and switched to SSH tunnel (\(trimmedTarget))"
                        )
                    )
                    Task {
                        // Wait briefly for SSH tunnel & initial /v1/summary to confirm connection
                        for _ in 0..<16 {
                            if self.connected && !self.needsRTXDeploy { break }
                            try? await Task.sleep(nanoseconds: 350_000_000)
                        }
                        if let prompt = pendingPrompt, !prompt.isEmpty {
                            self.submitPrompt(overrideText: prompt)
                        } else if pendingAction == "screenshot" {
                            self.captureDesktopScreenshot()
                        } else if pendingAction == "vdesk" {
                            self.prepareVirtualDesktop()
                        } else if pendingAction == "ttft" {
                            self.probeTTFT()
                        }
                    }
                }
            }
        }
    }

    private struct DeploySuccess {
        let url: String
        let token: String
    }

    private enum DeployOutcome {
        case success(DeploySuccess)
        case failure(String)
    }

    nonisolated private static func resolvePayloadDirectory() -> URL? {
        if let res = Bundle.main.resourceURL?.appendingPathComponent("payload"),
           FileManager.default.fileExists(atPath: res.appendingPathComponent("daemon/spark_daemon.py").path) {
            return res
        }
        // Fallback when launched from project dist/ directory
        let exeDir = URL(fileURLWithPath: CommandLine.arguments[0]).deletingLastPathComponent()
        let repoRoot = exeDir.deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        if FileManager.default.fileExists(atPath: repoRoot.appendingPathComponent("daemon/spark_daemon.py").path) {
            return repoRoot
        }
        return nil
    }

    nonisolated private static func runEmbeddedSSHDeploy(target: String, password: String, mediaRoots: [String], enableLan: Bool) -> DeployOutcome {
        guard let payloadRoot = resolvePayloadDirectory() else {
            return .failure("未找到内置部署包（payload），请重新编译应用")
        }
        let relFiles = [
            "daemon/spark_daemon.py",
            "daemon/ssh_channel.py",
            "daemon/desktop_win.py",
            "daemon/mobile_pwa.html",
            "scripts/install_windows_rtx.ps1",
        ]
        var encodedFiles: [String: String] = [:]
        for rel in relFiles {
            let fileURL = payloadRoot.appendingPathComponent(rel)
            if let data = try? Data(contentsOf: fileURL) {
                encodedFiles[rel] = data.base64EncodedString()
            } else if rel.hasSuffix(".py") || rel.hasSuffix(".ps1") {
                return .failure("缺少部署文件：\(rel)")
            }
        }
        let pkgObj: [String: Any] = ["files": encodedFiles, "media_roots": mediaRoots, "lan": enableLan]
        guard let jsonData = try? JSONSerialization.data(withJSONObject: pkgObj) else {
            return .failure("打包部署数据失败")
        }

        let psBootstrap = """
        $ErrorActionPreference='Stop'
        $ProgressPreference='SilentlyContinue'
        [Console]::InputEncoding=[System.Text.UTF8Encoding]::new($false)
        [Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
        Write-Output '[STEP 1] Reading payload line...'
        $raw=[Console]::In.ReadLine()
        if([string]::IsNullOrWhiteSpace($raw)){ throw 'Empty payload received on stdin' }
        $pkg=$raw|ConvertFrom-Json
        $root=Join-Path $env:USERPROFILE 'rtx-spark'
        Write-Output '[STEP 2] Writing daemon files...'
        foreach($p in $pkg.files.PSObject.Properties){
          $dest=Join-Path $root ($p.Name -replace '/','\\')
          New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dest)|Out-Null
          [IO.File]::WriteAllBytes($dest,[Convert]::FromBase64String($p.Value))
        }
        Write-Output '[STEP 3] Running install_windows_rtx.ps1...'
        $inst=Join-Path $root 'scripts\\install_windows_rtx.ps1'
        $roots=@($pkg.media_roots)
        $instArgs=@{ RegisterStartup=$true; EmitToken=$true }
        if($pkg.lan){ $instArgs['Lan']=$true }
        if($roots.Count -gt 0){ $instArgs['MediaRoots']=$roots }
        & $inst @instArgs
        """
        guard let psUTF16 = psBootstrap.data(using: .utf16LittleEndian) else {
            return .failure("编码引导脚本失败")
        }
        let psB64 = psUTF16.base64EncodedString()

        var askpassURL: URL? = nil
        defer {
            if let u = askpassURL { try? FileManager.default.removeItem(at: u) }
        }

        let proc = Process()
        proc.executableURL = URL(fileURLWithPath: "/usr/bin/ssh")
        var sshArgs = [
            "-T", "-S", "none",
            "-o", "StrictHostKeyChecking=accept-new",
            "-o", "ClearAllForwardings=yes",
            "-o", "ForwardAgent=no",
            "-o", "ConnectTimeout=8",
            "-o", "NumberOfPasswordPrompts=1",
        ]
        var env = ProcessInfo.processInfo.environment
        if password.isEmpty {
            sshArgs.append(contentsOf: ["-o", "BatchMode=yes"])
        } else {
            let tmp = FileManager.default.temporaryDirectory.appendingPathComponent("spark_askpass_\(UUID().uuidString).sh")
            let script = "#!/bin/sh\nprintf '%s\\n' \"$SPARK_DEPLOY_PW\"\n"
            do {
                try script.write(to: tmp, atomically: true, encoding: .utf8)
                try FileManager.default.setAttributes([.posixPermissions: 0o700], ofItemAtPath: tmp.path)
                askpassURL = tmp
                env["SSH_ASKPASS"] = tmp.path
                env["SSH_ASKPASS_REQUIRE"] = "force"
                env["DISPLAY"] = ":0"
                env["SPARK_DEPLOY_PW"] = password
            } catch {
                return .failure("创建临时鉴权助手失败：\(error.localizedDescription)")
            }
        }
        sshArgs.append(contentsOf: [target, "powershell.exe -ExecutionPolicy Bypass -NoProfile -NonInteractive -EncodedCommand \(psB64)"])
        proc.arguments = sshArgs
        proc.environment = env

        let inPipe = Pipe()
        let outPipe = Pipe()
        let errPipe = Pipe()
        proc.standardInput = inPipe
        proc.standardOutput = outPipe
        proc.standardError = errPipe

        // Append trailing newline so PowerShell [Console]::In.ReadLine() returns immediately without waiting for SSH EOF
        var linePayload = jsonData
        linePayload.append(0x0A)

        // Read stdout and stderr concurrently so neither pipe can ever deadlock or lose output on timeout
        let bufLock = NSLock()
        var outChunks = Data()
        var errChunks = Data()
        let readGroup = DispatchGroup()
        readGroup.enter()
        DispatchQueue.global(qos: .userInitiated).async {
            let d = outPipe.fileHandleForReading.readDataToEndOfFile()
            bufLock.lock(); outChunks.append(d); bufLock.unlock()
            readGroup.leave()
        }
        readGroup.enter()
        DispatchQueue.global(qos: .userInitiated).async {
            let d = errPipe.fileHandleForReading.readDataToEndOfFile()
            bufLock.lock(); errChunks.append(d); bufLock.unlock()
            readGroup.leave()
        }

        let startTs = Date()
        do {
            try proc.run()
        } catch {
            return .failure("无法启动 SSH：\(error.localizedDescription)")
        }

        // Write single-line JSON payload safely on background queue (SIGPIPE ignored)
        DispatchQueue.global(qos: .userInitiated).async {
            do {
                try inPipe.fileHandleForWriting.write(contentsOf: linePayload)
            } catch {
                // Expected EPIPE if SSH authentication fails before reading stdin
            }
            try? inPipe.fileHandleForWriting.close()
        }

        // Safety timeout (45s)
        var timedOut = false
        let deadline = DispatchTime.now() + 45
        DispatchQueue.global().asyncAfter(deadline: deadline) {
            if proc.isRunning {
                timedOut = true
                proc.terminate()
            }
        }

        proc.waitUntilExit()
        _ = readGroup.wait(timeout: .now() + 2.0)

        bufLock.lock()
        let outData = outChunks
        let errData = errChunks
        bufLock.unlock()

        let elapsed = String(format: "%.1fs", Date().timeIntervalSince(startTs))
        let outStr = String(decoding: outData, as: UTF8.self)
        let errStr = String(decoding: errData, as: UTF8.self)
        let combined = outStr + "\n" + errStr
        let logContent = Self.redactTokensInLog(
            "exit=\(proc.terminationStatus) elapsed=\(elapsed) timedOut=\(timedOut)\n--- STDOUT ---\n\(outStr)\n--- STDERR ---\n\(errStr)\n"
        )
        let logPath = "/tmp/rtx-spark-deploy.log"
        if let logData = logContent.data(using: .utf8) {
            try? FileManager.default.removeItem(atPath: logPath)
            _ = FileManager.default.createFile(
                atPath: logPath,
                contents: logData,
                attributes: [.posixPermissions: 0o600]
            )
            try? FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: logPath)
        }
        for line in combined.split(whereSeparator: { $0.isNewline }).reversed() {
            let s = line.trimmingCharacters(in: .whitespacesAndNewlines)
            if s.hasPrefix("SPARK_DEPLOY_JSON=") {
                let jsonStr = String(s.dropFirst("SPARK_DEPLOY_JSON=".count))
                if let d = jsonStr.data(using: .utf8),
                   let obj = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
                   let token = obj["token"] as? String,
                   !token.isEmpty, !token.hasSuffix("…") {
                    let port = (obj["port"] as? Int) ?? 7860
                    let url = (obj["url"] as? String) ?? "http://127.0.0.1:\(port)"
                    return .success(DeploySuccess(url: url, token: token))
                }
            }
        }
        if combined.contains("No route to host") {
            return .failure("macOS 拦截了局域网访问：请在「系统设置 → 隐私与安全性 → 本地网络」中打开 RTX Spark 开关后重试")
        }
        if combined.contains("Permission denied") {
            return .failure("SSH 登录鉴权失败，请检查用户名或 Windows 密码")
        }
        if combined.contains("timed out") || combined.contains("Operation timed out") {
            return .failure("连接 RTX 超时，请确认两台机器在同一局域网")
        }
        let cleanLines = combined
            .split(whereSeparator: { $0.isNewline })
            .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { !$0.isEmpty && !$0.hasPrefix("#< CLIXML") && !$0.hasPrefix("<Objs ") }
        let snippet = Self.redactTokensInLog(cleanLines.suffix(2).joined(separator: " | "))
        return .failure("部署未完成：\(snippet.isEmpty ? "exit \(proc.terminationStatus)" : String(snippet.prefix(120)))")
    }

    nonisolated private static func redactTokensInLog(_ text: String) -> String {
        var result = text
        let patterns: [(String, String)] = [
            (#""token"\s*:\s*"[^"]*""#, #""token":"***REDACTED***""#),
            (#"(?i)Bearer\s+[A-Za-z0-9._\-]+"#, "Bearer ***REDACTED***"),
            (#"(?i)(token=)[^\s&"'\\]+"#, "$1***REDACTED***"),
            (#"(--token\s+)[^\s"'\\]+"#, "$1***REDACTED***"),
        ]
        for (pattern, replacement) in patterns {
            if let regex = try? NSRegularExpression(pattern: pattern, options: []) {
                let range = NSRange(result.startIndex..<result.endIndex, in: result)
                result = regex.stringByReplacingMatches(in: result, options: [], range: range, withTemplate: replacement)
            }
        }
        return result
    }

    func selectMonitoredModel(mode: String, model: String? = nil) {
        if !connected || useDemoMode {
            let label = mode == "auto" ? l10n.t("已切换为自动选择模型", "Switched to Auto model selection") : l10n.t("已选择模型：\(model ?? "")", "Selected model: \(model ?? "")")
            showToast(label)
            return
        }
        var body: [String: Any] = ["mode": mode]
        if let m = model { body["model"] = m }
        guard let req = makeRequest("/v1/inference/select-model", method: "POST", body: body) else { return }
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.refreshNow()
        }
    }

    func showToast(_ msg: String) {
        toastMessage = msg
        let delay: TimeInterval = msg.count > 26 ? 5.2 : 3.0
        DispatchQueue.main.asyncAfter(deadline: .now() + delay) { [weak self] in
            if self?.toastMessage == msg { self?.toastMessage = nil }
        }
    }
}

// MARK: - Native macOS Surfaces (Quiet Ambient Liquid Glass vs Clicked Frosted Blur Drawer)
enum GlassSurfaceStyle {
    case ambientLiquid // Quiet desktop widgets (1:1 & 2:1): pure native .glassEffect(.clear)
    case frostedDrawer // Clicked control panel: reduced liquid refraction, higher backdrop blur for legibility
}

struct VisualEffectGlass: NSViewRepresentable {
    var material: NSVisualEffectView.Material = .hudWindow
    var cornerRadius: CGFloat = Radius.widget
    var forceDark: Bool = true

    private static func roundedMaskImage(cornerRadius r: CGFloat) -> NSImage {
        let edge = max(1, r * 2 + 2)
        let img = NSImage(size: NSSize(width: edge, height: edge), flipped: false) { rect in
            NSColor.black.setFill()
            NSBezierPath(roundedRect: rect, xRadius: r, yRadius: r).fill()
            return true
        }
        img.capInsets = NSEdgeInsets(top: r, left: r, bottom: r, right: r)
        img.resizingMode = .stretch
        return img
    }

    func makeNSView(context: Context) -> NSVisualEffectView {
        let v = NSVisualEffectView()
        v.material = material
        v.blendingMode = .behindWindow
        v.state = .active
        v.wantsLayer = true
        v.layer?.cornerRadius = cornerRadius
        v.layer?.cornerCurve = .continuous
        v.layer?.masksToBounds = true
        v.maskImage = Self.roundedMaskImage(cornerRadius: cornerRadius)
        v.appearance = NSAppearance(named: forceDark ? .darkAqua : .aqua)
        return v
    }

    func updateNSView(_ nsView: NSVisualEffectView, context: Context) {
        nsView.material = material
        nsView.layer?.cornerRadius = cornerRadius
        nsView.maskImage = Self.roundedMaskImage(cornerRadius: cornerRadius)
        nsView.appearance = NSAppearance(named: forceDark ? .darkAqua : .aqua)
    }
}

struct LiquidGlassShell<Content: View>: View {
    let width: CGFloat
    let height: CGFloat?
    let cornerRadius: CGFloat
    let tint: Color
    var surfaceStyle: GlassSurfaceStyle = .ambientLiquid
    var isDark: Bool = false
    var useLiveBlur: Bool = true
    @ViewBuilder var content: () -> Content

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
        let inner = content()
            .shadow(color: isDark ? .black.opacity(surfaceStyle == .frostedDrawer ? 0.14 : 0.24) : .clear, radius: 1.2, x: 0, y: 0.6)
            .padding(Space.s5) // 20px generous corner clearance matching R=32 concentric (32 - 20 = 12)
            .frame(width: width, height: height, alignment: .topLeading)

        Group {
            if useLiveBlur {
                if isDark {
                    switch surfaceStyle {
                    case .ambientLiquid:
                        ZStack {
                            VisualEffectGlass(material: .hudWindow, cornerRadius: cornerRadius, forceDark: true)
                            shape
                                .fill(
                                    LinearGradient(
                                        colors: [
                                            Color(hex: 0x161D2C).opacity(0.28),
                                            Color(hex: 0x0C111C).opacity(0.42),
                                        ],
                                        startPoint: .topLeading,
                                        endPoint: .bottomTrailing
                                    )
                                )
                            shape
                                .fill(
                                    LinearGradient(
                                        colors: [Color.white.opacity(0.11), Color.clear, Color.white.opacity(0.03)],
                                        startPoint: .topLeading,
                                        endPoint: .bottomTrailing
                                    )
                                )
                            if tint != .clear {
                                shape.fill(tint.opacity(0.24))
                            }
                            inner
                        }
                        .frame(width: width, height: height)
                        .clipShape(shape)
                        .overlay(fresnelRim(shape, soft: false))
                    case .frostedDrawer:
                        ZStack {
                            VisualEffectGlass(material: .hudWindow, cornerRadius: cornerRadius, forceDark: true)
                            shape
                                .fill(
                                    LinearGradient(
                                        colors: [
                                            Color(hex: 0x121826).opacity(0.48),
                                            Color(hex: 0x0A0F18).opacity(0.62),
                                        ],
                                        startPoint: .topLeading,
                                        endPoint: .bottomTrailing
                                    )
                                )
                            if tint != .clear {
                                shape.fill(tint.opacity(0.18))
                            }
                            inner
                        }
                        .frame(width: width, height: height)
                        .clipShape(shape)
                        .overlay(fresnelRim(shape, soft: true))
                    }
                } else {
                    // Clean luminous white frosted glass (default light appearance)
                    ZStack {
                        VisualEffectGlass(material: .popover, cornerRadius: cornerRadius, forceDark: false)
                        shape
                            .fill(
                                LinearGradient(
                                    colors: surfaceStyle == .frostedDrawer
                                        ? [Color.white.opacity(0.92), Color(hex: 0xF8FAFC).opacity(0.95)]
                                        : [Color.white.opacity(0.80), Color(hex: 0xF8FAFC).opacity(0.88)],
                                    startPoint: .topLeading,
                                    endPoint: .bottomTrailing
                                )
                            )
                        if tint != .clear {
                            shape.fill(tint.opacity(0.10))
                        }
                        inner
                    }
                    .frame(width: width, height: height)
                    .clipShape(shape)
                    .overlay(fresnelRim(shape, soft: surfaceStyle == .frostedDrawer))
                }
            } else {
                // Headless screenshot preview matching Light / Dark visual hierarchy
                inner
                    .background(
                        ZStack {
                            if isDark {
                                if surfaceStyle == .frostedDrawer {
                                    Color(hex: 0x101622).opacity(0.58)
                                    LinearGradient(
                                        colors: [.white.opacity(0.08), .clear, .black.opacity(0.14)],
                                        startPoint: .topLeading, endPoint: .bottomTrailing
                                    )
                                } else {
                                    Color.white.opacity(0.05)
                                    tint.opacity(0.14)
                                    LinearGradient(
                                        colors: [.white.opacity(0.15), .white.opacity(0.01), .white.opacity(0.05)],
                                        startPoint: .topLeading, endPoint: .bottomTrailing
                                    )
                                }
                            } else {
                                LinearGradient(
                                    colors: surfaceStyle == .frostedDrawer
                                        ? [Color.white.opacity(0.95), Color(hex: 0xF8FAFC).opacity(0.97)]
                                        : [Color.white.opacity(0.88), Color(hex: 0xF1F5F9).opacity(0.92)],
                                    startPoint: .topLeading, endPoint: .bottomTrailing
                                )
                            }
                        }
                    )
                    .clipShape(shape)
                    .overlay(fresnelRim(shape, soft: surfaceStyle == .frostedDrawer))
                    .shadow(color: .black.opacity(isDark ? (surfaceStyle == .frostedDrawer ? 0.24 : 0.16) : 0.10), radius: 16, x: 0, y: 8)
            }
        }
        .environment(\.colorScheme, isDark ? .dark : .light)
    }

    func fresnelRim(_ shape: RoundedRectangle, soft: Bool) -> some View {
        shape
            .strokeBorder(
                LinearGradient(
                    colors: isDark
                        ? (soft
                            ? [.white.opacity(0.28), .white.opacity(0.08), .white.opacity(0.16)]
                            : [.white.opacity(0.62), .white.opacity(0.12), .white.opacity(0.36)])
                        : [Color(hex: 0xCBD5E1).opacity(0.85), Color(hex: 0xE2E8F0).opacity(0.70), Color(hex: 0xCBD5E1).opacity(0.75)],
                    startPoint: .topLeading, endPoint: .bottomTrailing
                ),
                lineWidth: 1.0
            )
    }
}

// MARK: - 4-State Status Indicator Dot + Label
struct StatusDotLabel: View {
    let state: SparkDisplayState
    let l: L10n
    var isDark: Bool = false

    var body: some View {
        let c = SparkColors(isDark: isDark)
        HStack(spacing: Space.s1) {
            Circle()
                .fill(state.dotColor(c))
                .frame(width: Space.s2, height: Space.s2)
            Text(state.label(l))
                .font(.system(size: 11, weight: .regular))
                .foregroundColor(c.muted)
        }
    }
}

// MARK: - Peak-Highlighted Discrete Load Bars (4px grid, Radius.bar = 4)
struct PeakBarsView: View {
    let points: [WaveformPoint]
    var isDark: Bool = false
    var body: some View {
        let c = SparkColors(isDark: isDark)
        let bars = Array(points.suffix(16))
        let vals = bars.map { $0.power_w ?? 0 }
        let maxV = max(140.0, vals.max() ?? 140.0)
        HStack(alignment: .bottom, spacing: Space.s1) {
            ForEach(Array(bars.enumerated()), id: \.offset) { _, pt in
                let ratio = max(0.16, min(1.0, (pt.power_w ?? 0) / maxV))
                RoundedRectangle(cornerRadius: Radius.bar, style: .continuous)
                    .fill(pt.is_peak ? c.primary : c.barIdle)
                    .frame(maxWidth: .infinity)
                    .frame(height: max(Space.s1, CGFloat(ratio) * Space.s6))
            }
        }
        .frame(height: Space.s6, alignment: .bottom)
    }
}

// MARK: - 1:1 Compact Liquid Glass Widget (200 x 200, padding 20, R=32)
struct CompactWidgetView: View {
    @ObservedObject var store: SparkStore
    var useLiveBlur: Bool = true
    var onOpenDetail: () -> Void
    var onMenu: () -> Void

    var body: some View {
        let s = store.summary
        let l = store.l10n
        let c = store.colors
        let dispState = store.displayState
        let offline = (dispState == .offline)
        let attention = (dispState == .attention)
        let running = (dispState == .running)
        let tempAlert = !offline && (s.current?.temp_c ?? 0) >= 85.0

        let hasLiveMetric = !offline && s.current != nil && (s.current?.vram_used_gb != nil || s.current?.gpu_util != nil || s.current?.temp_c != nil)
        let gpuText = hasLiveMetric ? "GPU \(Int(round(s.current?.gpu_util ?? 0)))%" : "GPU —"
        let tempStr = hasLiveMetric ? (s.current?.temp_c.map { String(format: "%.0f°", $0) } ?? "—") : "—"
        let vramUsed = s.current?.vram_used_gb
        let vramTotal = max(1.0, s.current?.vram_total_gb ?? 48.0)
        let rawRatio = (hasLiveMetric && vramUsed != nil) ? min(1.0, max(0.0, (vramUsed ?? 0) / vramTotal)) : 0.0
        let vramBarRatio = hasLiveMetric ? max(0.04, rawRatio) : 0.0
        let vramBig = (hasLiveMetric && vramUsed != nil) ? String(format: "%.1f", vramUsed!) : "—"
        let vramDenom = String(format: "/ %.0f GB", vramTotal)

        let lineText: String = {
            if offline { return l.t(s.headline_zh, s.headline_en) }
            if (s.pending_access_count ?? 0) > 0 { return l.t("ToDesk 待放行", "ToDesk request") }
            if s.stress_state?.active == true {
                return s.stress_state?.phase == "verified"
                    ? l.t("正在压测 · 已确认负载", "Stress active · verified")
                    : l.t("正在压测 · 确认负载中", "Stress starting")
            }
            if running { return l.t(s.headline_zh, s.headline_en) }
            return l.t("待命中", "On standby")
        }()

        LiquidGlassShell(width: 200, height: 200, cornerRadius: Radius.widget, tint: Color.clear, isDark: store.isDarkTheme, useLiveBlur: useLiveBlur) {
            VStack(alignment: .leading, spacing: 0) {
                HStack(spacing: Space.s2) {
                    Text(s.device_name)
                        .font(.system(size: 15, weight: .semibold))
                        .foregroundColor(c.ink)
                        .lineLimit(1)
                    Spacer(minLength: Space.s1)
                    StatusDotLabel(state: dispState, l: l, isDark: store.isDarkTheme)
                }

                Spacer(minLength: Space.s2)

                VStack(alignment: .leading, spacing: Space.s1) {
                    HStack(alignment: .firstTextBaseline, spacing: 0) {
                        HStack(alignment: .firstTextBaseline, spacing: Space.s1) {
                            Text(vramBig)
                                .font(.system(size: 32, weight: .medium, design: .rounded))
                                .monospacedDigit()
                                .foregroundColor(offline ? c.disabled : c.ink)
                            Text(vramDenom)
                                .font(.system(size: 11, weight: .regular, design: .rounded))
                                .monospacedDigit()
                                .foregroundColor(c.disabled)
                        }
                        .fixedSize(horizontal: true, vertical: false)
                        Spacer(minLength: Space.s1)
                        VStack(alignment: .trailing, spacing: 0) {
                            Text(tempStr)
                                .font(.system(size: 15, weight: .medium, design: .rounded))
                                .monospacedDigit()
                                .foregroundColor(tempAlert ? c.error : (offline ? c.disabled : c.ink))
                            Text(gpuText)
                                .font(.system(size: 11, weight: .regular, design: .rounded))
                                .monospacedDigit()
                                .foregroundColor(c.muted)
                        }
                        .fixedSize(horizontal: true, vertical: false)
                    }

                    Text(lineText)
                        .font(.system(size: 13, weight: .regular))
                        .foregroundColor(offline ? c.muted : (attention ? c.warning : c.body))
                        .lineLimit(1)
                }

                Spacer(minLength: Space.s3)

                VStack(alignment: .leading, spacing: Space.s1) {
                    HStack {
                        Text(l.t("显存", "VRAM"))
                            .font(.system(size: 11, weight: .regular))
                            .foregroundColor(c.muted)
                        Spacer()
                        Text(hasLiveMetric ? "\(Int(round(rawRatio * 100)))%" : "—")
                            .font(.system(size: 11, weight: .regular, design: .rounded))
                            .monospacedDigit()
                            .foregroundColor(c.muted)
                    }
                    GeometryReader { geo in
                        ZStack(alignment: .leading) {
                            RoundedRectangle(cornerRadius: Radius.bar, style: .continuous)
                                .fill(c.barTrack)
                            if hasLiveMetric {
                                RoundedRectangle(cornerRadius: Radius.bar, style: .continuous)
                                    .fill(attention ? c.warning : (running ? c.primary : c.muted))
                                    .frame(width: max(Space.s2, geo.size.width * CGFloat(vramBarRatio)))
                            }
                        }
                    }
                    .frame(height: Space.s1)
                }
            }
            .contentShape(Rectangle())
            .onTapGesture { onOpenDetail() }
            .contextMenu { Button(l.t("设置…", "Settings…"), action: onMenu) }
        }
    }
}

// MARK: - Calm Working Indicator (no breathing/marquee animation)
struct SparkWorkingIndicator: View {
    let label: String
    var isDark: Bool = false
    var body: some View {
        let c = SparkColors(isDark: isDark)
        HStack(spacing: Space.s2) {
            Circle()
                .fill(c.primary)
                .frame(width: Space.s2, height: Space.s2)
            Text(label)
                .font(.system(size: 13, weight: .regular))
                .foregroundColor(c.body)
                .fixedSize(horizontal: false, vertical: true)
        }
    }
}

// MARK: - Native-Style macOS Traffic Lights + Title-Bar-Only Window Drag Handle
struct MacTrafficLights: View {
    @ObservedObject var store: SparkStore
    var onClose: () -> Void
    var onMinimize: () -> Void
    var onZoom: () -> Void

    private func dot(fill: Color, rim: Color, glyph: String, helpText: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            ZStack {
                Circle()
                    .fill(
                        LinearGradient(
                            colors: [fill.opacity(0.92), fill],
                            startPoint: .top,
                            endPoint: .bottom
                        )
                    )
                    .overlay(Circle().strokeBorder(rim, lineWidth: 1))
                if store.hoveringTrafficLights {
                    Image(systemName: glyph)
                        .font(.system(size: 7, weight: .bold))
                        .foregroundColor(Color.black.opacity(0.62))
                }
            }
            .frame(width: Space.s3, height: Space.s3)
        }
        .buttonStyle(.plain)
        .help(helpText)
    }

    var body: some View {
        HStack(spacing: Space.s2) {
            dot(fill: Color(hex: 0xFF5F57), rim: Color(hex: 0xE0443E), glyph: "xmark", helpText: "隐藏到菜单栏", action: onClose)
            dot(fill: Color(hex: 0xFEBC2E), rim: Color(hex: 0xDEA123), glyph: "minus", helpText: "收起 / 最小化", action: onMinimize)
            dot(fill: Color(hex: 0x28C840), rim: Color(hex: 0x1AAB29), glyph: "arrow.up.left.and.arrow.down.right", helpText: "展开 / 切换宽窄", action: onZoom)
        }
        .onHover { store.hoveringTrafficLights = $0 }
    }
}

struct WindowTitleDragHandle: NSViewRepresentable {
    final class DragView: NSView {
        override var mouseDownCanMoveWindow: Bool { true }
        override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
        override func mouseDown(with event: NSEvent) {
            window?.performDrag(with: event)
        }
        override func hitTest(_ point: NSPoint) -> NSView? {
            let local = convert(point, from: superview)
            return bounds.contains(local) ? self : nil
        }
    }
    func makeNSView(context: Context) -> NSView {
        let v = DragView()
        v.wantsLayer = true
        v.layer?.backgroundColor = NSColor.clear.cgColor
        return v
    }
    func updateNSView(_ nsView: NSView, context: Context) {}
}

func prettyModelName(_ raw: String) -> String {
    let s = raw.trimmingCharacters(in: .whitespacesAndNewlines)
    if s.isEmpty { return "Ollama" }
    if s.hasPrefix("cloud:") {
        return String(s.dropFirst("cloud:".count))
    }
    let low = s.lowercased()
    if low.contains("wepocketmodel") || low.contains("wepocket") { return "WePocket-2B" }
    if low.contains("hunyuan-1.8b") { return "Hunyuan-1.8B" }
    if low.contains("hunyuan-4b") { return "Hunyuan-4B" }
    if low.contains("hunyuan-7b") { return "Hunyuan-7B" }
    if low.hasPrefix("qwen4:35b") { return "Qwen4-35B" }
    if low.hasPrefix("qwen4:14b") { return "Qwen4-14B" }
    if low.hasPrefix("qwen3.8:27b") { return "Qwen3.8-27B" }
    if low.hasPrefix("qwen3:30b-a3b") { return "Qwen3-30B-A3B" }
    if low.hasPrefix("qwen3:32b") { return "Qwen3-32B" }
    if low.hasPrefix("qwen2.5:7b") { return "Qwen2.5-7B" }
    if low.hasPrefix("qwen2.5vl:7b") { return "Qwen2.5VL-7B" }
    var tail = String(s.split(separator: "/").last ?? Substring(s))
    for prefix in ["tencent_", "bartowski_", "Qwen_", "qwen_"] {
        if tail.hasPrefix(prefix) { tail = String(tail.dropFirst(prefix.count)) }
    }
    if let r = tail.range(of: "-Instruct-GGUF", options: .caseInsensitive) {
        tail = String(tail[..<r.lowerBound])
    } else if let r = tail.range(of: "-GGUF", options: .caseInsensitive) {
        tail = String(tail[..<r.lowerBound])
    }
    return tail
}

func cleanJargonText(_ raw: String) -> String {
    raw
        .replacingOccurrences(of: "①", with: "")
        .replacingOccurrences(of: "②", with: "")
        .replacingOccurrences(of: "③", with: "")
        .replacingOccurrences(of: "☁", with: "")
        .replacingOccurrences(of: "  ", with: " ")
        .trimmingCharacters(in: .whitespacesAndNewlines)
}

struct ModelPickerMenu: View {
    @ObservedObject var store: SparkStore
    var compact: Bool = true

    var body: some View {
        let l = store.l10n
        let c = store.colors
        let active = store.summary.inference?.selected_model ?? ""
        let mode = store.summary.inference?.selection_mode ?? "auto"
        let shortLabel: String = {
            if mode == "auto" { return l.t("自动", "Auto") }
            if active.isEmpty { return l.t("自动", "Auto") }
            let pretty = prettyModelName(active)
            return compact ? String(pretty.prefix(15)) : pretty
        }()
        let allRunnable = (store.inventory.windows + store.inventory.wsl).filter { $0.runnable ?? ($0.location == "ollama") }
        let visibleModels = store.experimentalFeaturesEnabled
            ? allRunnable
            : allRunnable.filter { $0.backend != "cloud_api" }

        Menu {
            Button(action: { store.selectMonitoredModel(mode: "auto") }) {
                Text((mode == "auto" ? "✓ " : "") + l.t("自动", "Auto"))
            }
            if !visibleModels.isEmpty {
                Divider()
                ForEach(visibleModels) { m in
                    let isSel = (mode == "manual" && active == m.name)
                    let visTag = (m.supports_vision == true) ? l.t(" · 能看图", " · Vision") : ""
                    let szTag: String = (m.backend == "cloud_api")
                        ? l.t(" · 云端", " · Cloud")
                        : (m.size_gb.map { String(format: " (%.1f GB)", $0) } ?? "")
                    Button(action: { store.selectMonitoredModel(mode: "manual", model: m.name) }) {
                        Text("\(isSel ? "✓ " : "")\(prettyModelName(m.name))\(szTag)\(visTag)")
                    }
                }
            }
        } label: {
            Text(shortLabel)
                .font(.system(size: 11, weight: .regular))
                .foregroundColor(c.muted)
                .lineLimit(1)
                .padding(.horizontal, Space.s1)
                .frame(height: Space.s6)
        }
        .menuStyle(.borderlessButton)
        .fixedSize()
        .help(l.t("选择对话模型", "Select chat model"))
    }
}

// MARK: - 2:1 Expanded Liquid Glass Widget (420 x 200, padding 20, R=32 -> nested R=12)
struct ExpandedWidgetView: View {
    @ObservedObject var store: SparkStore
    var useLiveBlur: Bool = true
    var onOpenDetail: () -> Void
    var onHide: (() -> Void)? = nil
    var onMinimize: (() -> Void)? = nil
    var onMenu: () -> Void

    var body: some View {
        let s = store.summary
        let l = store.l10n
        let c = store.colors
        let dispState = store.displayState
        let offline = (dispState == .offline)
        let pendingCount = offline ? 0 : (s.pending_access_count ?? 0)
        let hasLiveMetric = !offline && s.current != nil && (s.current?.vram_used_gb != nil || s.current?.gpu_util != nil || s.current?.temp_c != nil)
        let gpuPct = Int(round(s.current?.gpu_util ?? 0))
        let tempVal = s.current?.temp_c
        let tempAlert = !offline && (tempVal ?? 0) >= 85.0
        let vramUsed = s.current?.vram_used_gb
        let vramTotal = s.current?.vram_total_gb ?? 48.0
        let vramBig = (hasLiveMetric && vramUsed != nil) ? String(format: "%.1f", vramUsed!) : "—"
        let vramDenom = String(format: "/ %.0f GB", vramTotal)
        let tempStr = (hasLiveMetric && tempVal != nil) ? String(format: "%.0f°", tempVal!) : "—"
        let gpuStr = hasLiveMetric ? "GPU \(gpuPct)%" : "GPU —"

        let activeHeadline: String = {
            if offline {
                return l.t(s.headline_zh, s.headline_en)
            }
            if s.model_pull?.running == true {
                let tag = prettyModelName(s.model_pull?.model ?? "")
                let pct = s.model_pull?.percent ?? 0
                return l.t("拉取 \(pct)% · \(tag)", "Pulling \(pct)% · \(tag)")
            }
            if s.stress_state?.active == true {
                if s.stress_state?.phase == "verified" {
                    return l.t("正在压测 · 已确认 GPU 负载", "Stress test · GPU load verified")
                }
                return l.t("正在压测 · 正在确认负载", "Stress test · verifying load")
            }
            if pendingCount > 0 {
                if let first = s.pending_access?.first {
                    return l.t("\(first.requester) 请求通过 \(first.tool) 接入", "\(first.requester_en) requested \(first.tool) access")
                }
                return l.t("有 \(pendingCount) 个待放行请求", "\(pendingCount) pending access request(s)")
            }
            if let pt = s.primary_task, pt.status == "running" {
                return l.t(pt.title_zh, pt.title_en)
            }
            if dispState == .running {
                return l.t(s.headline_zh, s.headline_en)
            }
            return l.t("待命中，随时可以开始任务", "Standing by, ready for tasks")
        }()

        let peakFooter: String = {
            let peakT = s.peaks?.temp_c.map { String(format: "%.0f°", $0) } ?? "—"
            let peakV = (s.peaks?.vram_used_gb ?? vramUsed).map { String(format: "%.1f GB", $0) } ?? "—"
            return l.t("高点 \(peakT) · \(peakV)", "Peak \(peakT) · \(peakV)")
        }()

        LiquidGlassShell(
            width: 420, height: 200, cornerRadius: Radius.widget,
            tint: Color.clear,
            isDark: store.isDarkTheme,
            useLiveBlur: useLiveBlur
        ) {
            VStack(alignment: .leading, spacing: 0) {
                // Header: Title + Status + single ••• menu
                HStack(alignment: .center, spacing: Space.s2) {
                    if useLiveBlur {
                        MacTrafficLights(
                            store: store,
                            onClose: { onHide?() },
                            onMinimize: { onMinimize?() ?? onHide?() },
                            onZoom: onOpenDetail
                        )
                    }
                    Text(s.device_name)
                        .font(.system(size: 15, weight: .semibold))
                        .foregroundColor(c.ink)
                    Spacer(minLength: Space.s2)
                    HStack(spacing: Space.s3) {
                        StatusDotLabel(state: dispState, l: l, isDark: store.isDarkTheme)
                        Button(action: onMenu) {
                            Image(systemName: "ellipsis")
                                .font(.system(size: 15, weight: .regular))
                                .foregroundColor(c.disabled)
                                .frame(width: Space.s6, height: Space.s5)
                        }
                        .buttonStyle(.plain)
                        .help(l.t("设置与选项", "Settings & options"))
                    }
                }

                // Main Metric Row: VRAM big hero + Temp / GPU%
                HStack(alignment: .bottom, spacing: Space.s3) {
                    HStack(alignment: .firstTextBaseline, spacing: Space.s1) {
                        Text(vramBig)
                            .font(.system(size: 40, weight: .medium, design: .rounded))
                            .monospacedDigit()
                            .foregroundColor(offline ? c.disabled : c.ink)
                        Text(vramDenom)
                            .font(.system(size: 15, weight: .regular, design: .rounded))
                            .monospacedDigit()
                            .foregroundColor(c.disabled)
                    }
                    Spacer(minLength: Space.s2)
                    VStack(alignment: .trailing, spacing: 0) {
                        Text(tempStr)
                            .font(.system(size: 20, weight: .medium, design: .rounded))
                            .monospacedDigit()
                            .foregroundColor(tempAlert ? c.error : (offline ? c.disabled : c.ink))
                        Text(gpuStr)
                            .font(.system(size: 11, weight: .regular, design: .rounded))
                            .monospacedDigit()
                            .foregroundColor(c.muted)
                    }
                }
                .padding(.top, Space.s3)
                .contentShape(Rectangle())
                .onTapGesture { onOpenDetail() }

                // One-line truthful activity summary
                Text(activeHeadline)
                    .font(.system(size: 13, weight: .regular))
                    .foregroundColor(c.body)
                    .lineLimit(1)
                    .padding(.top, Space.s1)
                    .contentShape(Rectangle())
                    .onTapGesture { onOpenDetail() }

                Spacer(minLength: Space.s2)

                // Footer: Waveform + Peak (online) OR Honest Offline Note + Reconnect (offline)
                if offline {
                    HStack {
                        Text(l.t("不会用演示数据填充", "No fake demo data"))
                            .font(.system(size: 11, weight: .regular))
                            .foregroundColor(c.muted)
                        Spacer()
                        Button(action: { store.reconnectNow() }) {
                            Text(l.t("重新连接", "Reconnect"))
                                .font(.system(size: 11, weight: .regular))
                                .foregroundColor(c.primary)
                        }
                        .buttonStyle(.plain)
                    }
                } else {
                    PeakBarsView(points: s.waveform ?? [], isDark: store.isDarkTheme)
                        .contentShape(Rectangle())
                        .onTapGesture { onOpenDetail() }
                    HStack {
                        Text(l.t("最近 1 小时", "Last 1 hour"))
                            .font(.system(size: 11, weight: .regular))
                            .foregroundColor(c.muted)
                        Spacer()
                        Text(peakFooter)
                            .font(.system(size: 11, weight: .regular, design: .rounded))
                            .monospacedDigit()
                            .foregroundColor(c.muted)
                    }
                    .padding(.top, Space.s1)
                }
            }
        }
    }
}

// MARK: - Unified Single Morphing Window (Collapsed 2:1 Widget <-> Expanded Full Page)
struct UnifiedSparkWindowView: View {
    @ObservedObject var store: SparkStore
    var onHide: () -> Void
    var onShowCompact: () -> Void
    var onMenu: () -> Void

    var body: some View {
        if store.isPageExpanded {
            DetailDrawerView(
                store: store,
                useLiveBlur: true,
                onClose: { store.setPageExpanded(false) },
                onHide: onHide,
                onMenu: onMenu
            )
            .onDrop(of: [.fileURL], isTargeted: nil) { providers in
                for provider in providers {
                    _ = provider.loadObject(ofClass: URL.self) { url, _ in
                        guard let u = url, let img = NSImage(contentsOf: u) else { return }
                        DispatchQueue.main.async {
                            store.attachImage(img)
                        }
                    }
                }
                return true
            }
        } else {
            ExpandedWidgetView(
                store: store,
                useLiveBlur: true,
                onOpenDetail: { store.setPageExpanded(true) },
                onHide: onHide,
                onMinimize: onShowCompact,
                onMenu: onMenu
            )
        }
    }
}

// MARK: - On-Demand High-Readability Control & Conversation Console (Unified Page View)
struct DetailDrawerView: View {
    @ObservedObject var store: SparkStore
    var useLiveBlur: Bool = true
    var showcase: Bool = false
    var showcaseTasks: [ManagedTask] = []
    var onClose: () -> Void
    var onHide: (() -> Void)? = nil
    var onMenu: (() -> Void)? = nil

    private func capabilityKey(for taskType: String?) -> String? {
        switch taskType {
        case "dual_stress": return "dual_stress"
        case "app_action": return "tool_launch"
        case "media_search": return "media_search"
        case "desktop_screenshot": return "desktop_screenshot"
        case "virtual_desktop_prepare": return "virtual_desktop"
        case "inference_probe": return "inference_probe"
        case "llm_chat": return "llm_chat"
        case "model_pull": return "model_pull"
        case "shell_exec": return "shell_exec"
        default: return nil
        }
    }

    var body: some View {
        let l = store.l10n
        let s = store.summary
        let c = store.colors
        let panelW: CGFloat = useLiveBlur ? (store.isWideDrawer ? 660 : 520) : (showcase ? 520 : 420)
        let panelH: CGFloat? = useLiveBlur ? 640 : (showcase ? nil : 420)

        LiquidGlassShell(
            width: panelW, height: panelH, cornerRadius: Radius.drawer,
            tint: Color.clear, surfaceStyle: .frostedDrawer, isDark: store.isDarkTheme, useLiveBlur: useLiveBlur
        ) {
            VStack(alignment: .leading, spacing: Space.s3) {
                // Clean Header: Traffic Lights + RTX Spark + 4-State Status + single ••• menu
                HStack(spacing: Space.s2) {
                    if useLiveBlur {
                        MacTrafficLights(
                            store: store,
                            onClose: { onHide?() ?? onClose() },
                            onMinimize: onClose,
                            onZoom: { store.toggleWideDrawer() }
                        )
                    }
                    Text(s.device_name)
                        .font(.system(size: 15, weight: .semibold))
                        .foregroundColor(c.ink)
                        .allowsHitTesting(false)
                    StatusDotLabel(state: store.displayState, l: l, isDark: store.isDarkTheme)
                        .allowsHitTesting(false)
                    Spacer()
                    if onMenu != nil || showcase {
                        Button(action: { onMenu?() }) {
                            Image(systemName: "ellipsis")
                                .font(.system(size: 15, weight: .regular))
                                .foregroundColor(c.disabled)
                                .frame(width: Space.s6, height: Space.s6)
                        }
                        .buttonStyle(.plain)
                        .help(l.t("设置与选项", "Settings & options"))
                    }
                    if useLiveBlur {
                        Button(action: onClose) {
                            Image(systemName: "chevron.up")
                                .font(.system(size: 11, weight: .semibold))
                                .foregroundColor(c.muted)
                                .frame(width: Space.s6, height: Space.s6)
                        }
                        .buttonStyle(.plain)
                        .help(l.t("收起为桌面小组件", "Collapse to desktop widget"))
                    }
                }
                .background(
                    Group {
                        if useLiveBlur {
                            WindowTitleDragHandle()
                                .padding(.top, -Space.s5)
                                .padding(.horizontal, -Space.s5)
                                .padding(.bottom, -Space.s2)
                        }
                    }
                )

                // Segmented 3 Tabs: 对话 / 桌面 / 模型 (outer R=12, padding 4 -> active R=8)
                HStack(spacing: Space.s1) {
                    tabBtn(0, l.t("对话", "Chat"))
                    tabBtn(1, l.t("桌面", "Desktop"), hasAttentionDot: (s.pending_access_count ?? 0) > 0)
                    tabBtn(2, l.t("模型", "Models"))
                }
                .padding(Space.s1)
                .background(
                    RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                        .fill(c.cardFill)
                )

                if store.deployingToRTX {
                    Text(l.t("正在部署 RTX 服务并测试连接…", "Deploying RTX service & checking connectivity…"))
                        .font(.system(size: 13, weight: .regular))
                        .foregroundColor(c.primary)
                        .padding(.horizontal, Space.s3).padding(.vertical, Space.s2)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous).fill(c.primary.opacity(0.08)))
                } else if let err = store.deployErrorMessage {
                    HStack(alignment: .top, spacing: Space.s2) {
                        Text(err)
                            .font(.system(size: 13, weight: .regular))
                            .foregroundColor(c.warning)
                            .fixedSize(horizontal: false, vertical: true)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        Button(action: { store.deployErrorMessage = nil }) {
                            Image(systemName: "xmark")
                                .font(.system(size: 11, weight: .semibold))
                                .foregroundColor(c.muted)
                                .frame(width: Space.s5, height: Space.s5)
                        }
                        .buttonStyle(.plain)
                    }
                    .padding(.horizontal, Space.s3).padding(.vertical, Space.s2)
                    .background(RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous).fill(c.warning.opacity(0.08)))
                    .overlay(RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous).strokeBorder(c.warning.opacity(0.36), lineWidth: 1))
                } else if let toast = store.toastMessage {
                    HStack(alignment: .top, spacing: Space.s2) {
                        Text(toast)
                            .font(.system(size: 13, weight: .regular))
                            .foregroundColor(c.ink)
                            .fixedSize(horizontal: false, vertical: true)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        Button(action: { store.toastMessage = nil }) {
                            Image(systemName: "xmark")
                                .font(.system(size: 11, weight: .semibold))
                                .foregroundColor(c.muted)
                                .frame(width: Space.s5, height: Space.s5)
                        }
                        .buttonStyle(.plain)
                    }
                    .padding(.horizontal, Space.s3).padding(.vertical, Space.s2)
                    .background(RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous).fill(c.cardFill))
                    .overlay(RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous).strokeBorder(c.line, lineWidth: 1))
                }

                // Experimental-only sticky 3-tier model orchestration dock
                if useLiveBlur && store.activeTab == 2 && store.experimentalFeaturesEnabled, s.model_org != nil {
                    pinnedOrgDropDock(s, l)
                }

                // Main Scroll Area: Tab 0 defaults to BOTTOM; Tabs 1 & 2 default to TOP
                if showcase && !useLiveBlur {
                    drawerContent(s, l)
                        .frame(maxWidth: .infinity, alignment: .topLeading)
                } else {
                    Group {
                        if useLiveBlur {
                            if store.activeTab == 0 {
                                ScrollViewReader { proxy in
                                    chatScrollView(s, l)
                                        .onAppear {
                                            DispatchQueue.main.asyncAfter(deadline: .now() + 0.06) {
                                                proxy.scrollTo("bottom-anchor", anchor: .bottom)
                                            }
                                        }
                                        .onChange(of: store.isPageExpanded) { _, expanded in
                                            if expanded {
                                                DispatchQueue.main.asyncAfter(deadline: .now() + 0.06) {
                                                    proxy.scrollTo("bottom-anchor", anchor: .bottom)
                                                }
                                            }
                                        }
                                        .onChange(of: s.chat_history?.last?.id ?? "") { _, _ in
                                            withAnimation(.easeOut(duration: 0.2)) {
                                                proxy.scrollTo("bottom-anchor", anchor: .bottom)
                                            }
                                        }
                                        .onChange(of: "\(s.primary_task?.id ?? "")-\(s.primary_task?.status ?? "")-\(s.primary_task?.reply_partial?.count ?? 0)") { _, _ in
                                            withAnimation(.easeOut(duration: 0.2)) {
                                                proxy.scrollTo("bottom-anchor", anchor: .bottom)
                                            }
                                        }
                                }
                            } else {
                                ScrollView {
                                    drawerContent(s, l)
                                }
                            }
                        } else {
                            drawerContent(s, l)
                        }
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                    .clipShape(RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous))
                }

                if (useLiveBlur || showcase) && store.activeTab == 0 {
                    composerBar(s, l)
                }
            }
        }
    }

    @ViewBuilder
    func chatScrollView(_ s: SparkSummary, _ l: L10n) -> some View {
        let base = ScrollView {
            drawerContent(s, l)
            Color.clear.frame(height: Space.s1).id("bottom-anchor")
        }
        if #available(macOS 14.0, *) {
            base.defaultScrollAnchor(.bottom)
        } else {
            base
        }
    }

    @ViewBuilder
    func composerBar(_ s: SparkSummary, _ l: L10n) -> some View {
        let c = store.colors
        VStack(alignment: .leading, spacing: Space.s2) {
            if !store.pendingAttachments.isEmpty {
                HStack(spacing: Space.s2) {
                    ForEach(store.pendingAttachments) { att in
                        ZStack(alignment: .topTrailing) {
                            Image(nsImage: att.image)
                                .resizable()
                                .aspectRatio(contentMode: .fill)
                                .frame(width: 48, height: 48)
                                .clipShape(RoundedRectangle(cornerRadius: Radius.button, style: .continuous))
                                .overlay(RoundedRectangle(cornerRadius: Radius.button, style: .continuous).strokeBorder(c.line, lineWidth: 1))
                            Button(action: { store.removeAttachment(id: att.id) }) {
                                Image(systemName: "xmark.circle.fill")
                                    .font(.system(size: 14))
                                    .foregroundColor(.white)
                                    .background(Circle().fill(Color.black.opacity(0.65)))
                            }
                            .buttonStyle(.plain)
                            .offset(x: Space.s1, y: -Space.s1)
                        }
                    }
                    VStack(alignment: .leading, spacing: Space.s1) {
                        Text(l.t("已附带 \(store.pendingAttachments.count) 张图片", "\(store.pendingAttachments.count) image(s) attached"))
                            .font(.system(size: 13, weight: .regular))
                            .foregroundColor(c.ink)
                        Text(l.t("发送时自动使用支持看图的模型", "Uses a vision-capable model automatically"))
                            .font(.system(size: 11, weight: .regular))
                            .foregroundColor(c.muted)
                    }
                    Spacer()
                }
            }

            // Concentric input bar: R=12 (32 - 20), padding 4 -> Send button R=8 (12 - 4)
            HStack(spacing: Space.s3) {
                if useLiveBlur {
                    Menu {
                        Button(l.t("框选截屏", "Capture Screen Area")) {
                            store.captureMacScreenshotAttachment()
                        }
                        Button(l.t("粘贴剪贴板图片 (⌘V)", "Paste Clipboard Image (⌘V)")) {
                            if !store.pasteClipboardImage() {
                                store.showToast(l.t("剪贴板里当前没有图片", "No image in clipboard"))
                            }
                        }
                        Button(l.t("选择本地图片…", "Choose Image…")) {
                            store.pickImageFromDisk()
                        }
                    } label: {
                        Image(systemName: "plus")
                            .font(.system(size: 15, weight: .medium))
                            .foregroundColor(c.muted)
                            .frame(width: Space.s6, height: Space.s6)
                    }
                    .menuStyle(.borderlessButton)
                    .fixedSize()
                    .help(l.t("添加图片（也支持 ⌘V 或拖放）", "Add image (⌘V or drag & drop also supported)"))

                    TextField(
                        l.t("问点什么，或让 RTX 做件事", "Ask something, or give RTX a task"),
                        text: $store.promptText
                    )
                        .textFieldStyle(.plain)
                        .font(.system(size: 13, weight: .regular))
                        .foregroundColor(c.ink)
                        .onSubmit { store.submitPrompt() }

                    ModelPickerMenu(store: store, compact: true)
                } else {
                    Image(systemName: "plus")
                        .font(.system(size: 15, weight: .medium))
                        .foregroundColor(c.muted)
                        .frame(width: Space.s6, height: Space.s6)

                    Text(l.t("问点什么，或让 RTX 做件事", "Ask something, or give RTX a task"))
                        .font(.system(size: 13, weight: .regular))
                        .foregroundColor(c.disabled)
                        .lineLimit(1)
                        .frame(maxWidth: .infinity, alignment: .leading)

                    Text(l.t("自动", "Auto"))
                        .font(.system(size: 11, weight: .regular))
                        .foregroundColor(c.muted)
                        .lineLimit(1)
                        .padding(.horizontal, Space.s1)
                        .frame(height: Space.s6)
                }

                Button(action: { store.submitPrompt() }) {
                    Image(systemName: "arrow.up")
                        .font(.system(size: 15, weight: .semibold))
                        .foregroundColor(c.accentFg)
                        .frame(width: Space.s8, height: Space.s8)
                        .background(
                            RoundedRectangle(cornerRadius: Radius.button, style: .continuous)
                                .fill(c.primary)
                        )
                }
                .buttonStyle(.plain)
                .help(l.t("发送", "Send"))
            }
            .padding(.leading, Space.s3)
            .padding(.trailing, Space.s1)
            .padding(.vertical, Space.s1)
            .frame(height: Space.s10)
            .background(
                RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                    .fill(c.composerFill)
                    .overlay(
                        RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                            .strokeBorder(c.composerBorder, lineWidth: 1)
                    )
            )
        }
    }

    @ViewBuilder
    func drawerContent(_ s: SparkSummary, _ l: L10n) -> some View {
        VStack(alignment: .leading, spacing: Space.s3) {
            if store.activeTab == 0 {
                tasksSection(s, l)
            } else if store.activeTab == 1 {
                accessAndVDeskSection(s, l)
            } else {
                ttftAndModelsSection(s, l)
            }
        }
        .padding(.trailing, useLiveBlur ? Space.s3 : 0)
        .padding(.bottom, (showcase && !useLiveBlur) ? 0 : Space.s3)
    }

    func tabBtn(_ idx: Int, _ title: String, hasAttentionDot: Bool = false) -> some View {
        let c = store.colors
        let active = store.activeTab == idx
        return Button(action: {
            withAnimation(.easeOut(duration: 0.2)) {
                store.activeTab = idx
            }
        }) {
            HStack(spacing: Space.s1) {
                Text(title)
                    .font(.system(size: 13, weight: active ? .semibold : .regular))
                if hasAttentionDot {
                    Circle()
                        .fill(c.warning)
                        .frame(width: Space.s2, height: Space.s2)
                }
            }
            .foregroundColor(active ? c.ink : c.muted)
            .frame(maxWidth: .infinity)
            .frame(height: Space.s7)
            .background(
                RoundedRectangle(cornerRadius: Radius.button, style: .continuous)
                    .fill(active ? c.tabActiveFill : c.tabInactiveFill)
            )
            .shadow(color: (!store.isDarkTheme && active) ? Color.black.opacity(0.08) : .clear, radius: 4, x: 0, y: 1)
        }
        .buttonStyle(.plain)
    }

    @ViewBuilder
    func tasksSection(_ s: SparkSummary, _ l: L10n) -> some View {
        let c = store.colors
        // 1. Slim Stress Test Banner (only when stress is active; reads stress_state.phase)
        if s.stress_state?.active == true {
            let phase = s.stress_state?.phase ?? ""
            let tempC = s.current?.temp_c
            let tempAlert = (tempC ?? 0) >= 85.0
            let phaseText: String = {
                if phase == "starting" {
                    return l.t("正在确认负载", "Verifying GPU load")
                } else if phase == "verified" {
                    return l.t("已确认 GPU 负载", "GPU load verified")
                } else if let note = l.lang == .zh ? s.stress_state?.verify_note_zh : s.stress_state?.verify_note_en, !note.isEmpty {
                    return note
                }
                return l.t("运行中", "Running")
            }()
            let tempSuffix = tempC.map { String(format: " · %.0f°C", $0) } ?? ""
            HStack(spacing: Space.s2) {
                Circle()
                    .fill(tempAlert ? c.error : c.primary)
                    .frame(width: Space.s2, height: Space.s2)
                Text(l.t("正在压测 · \(phaseText)\(tempSuffix)", "Stress test · \(phaseText)\(tempSuffix)"))
                    .font(.system(size: 13, weight: .regular))
                    .monospacedDigit()
                    .foregroundColor(tempAlert ? c.error : c.ink)
                    .lineLimit(1)
                Spacer(minLength: Space.s2)
                textAction(l.t("停止", "Stop"), color: tempAlert ? c.error : c.primary) {
                    store.stopStressOrTool()
                }
            }
            .padding(.horizontal, Space.s3)
            .padding(.vertical, Space.s2)
            .background(
                RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                    .fill((tempAlert ? c.error : c.primary).opacity(0.08))
            )
        }

        // 2. Conversation Feed (clean user blue bubbles + borderless assistant messages)
        let history = s.chat_history ?? []
        if !history.isEmpty {
            VStack(alignment: .leading, spacing: Space.s3) {
                if useLiveBlur {
                    HStack {
                        Spacer()
                        Button(action: { store.clearChatMemory() }) {
                            Text(l.t("清空对话", "Clear"))
                                .font(.system(size: 11, weight: .regular))
                                .foregroundColor(c.muted)
                        }
                        .buttonStyle(.plain)
                    }
                }

                ForEach(history) { msg in
                    if msg.role == "user" {
                        HStack {
                            Spacer(minLength: Space.s8)
                            VStack(alignment: .trailing, spacing: Space.s1) {
                                if let atts = msg.attachments, !atts.isEmpty {
                                    HStack(spacing: Space.s1) {
                                        ForEach(atts, id: \.url) { att in
                                            if let img = store.attachmentImages[att.url] {
                                                Image(nsImage: img)
                                                    .resizable()
                                                    .aspectRatio(contentMode: .fit)
                                                    .frame(maxWidth: 240, maxHeight: 160)
                                                    .clipShape(RoundedRectangle(cornerRadius: Radius.button, style: .continuous))
                                            } else {
                                                Text(l.t("图片加载中…", "Loading image…"))
                                                    .font(.system(size: 11, weight: .regular))
                                                    .foregroundColor(c.accentFg.opacity(0.85))
                                                    .padding(Space.s2)
                                            }
                                        }
                                    }
                                }
                                if !msg.content.isEmpty {
                                    Text(msg.content)
                                        .font(.system(size: store.chatFontSize, weight: .regular))
                                        .foregroundColor(c.userBubbleText)
                                        .lineSpacing(Space.s1)
                                        .fixedSize(horizontal: false, vertical: true)
                                        .textSelection(.enabled)
                                }
                            }
                            .padding(.horizontal, Space.s3)
                            .padding(.vertical, Space.s2)
                            .background(
                                RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                                    .fill(c.userBubbleFill)
                            )
                        }
                    } else {
                        VStack(alignment: .leading, spacing: Space.s1) {
                            HStack(spacing: Space.s1) {
                                Text(msg.model_name.map { prettyModelName($0) } ?? "RTX Spark")
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(c.muted)
                                if let ttft = msg.ttft_ms {
                                    Text(l.t("· 首字 \(ttft) ms", "· TTFT \(ttft) ms"))
                                        .font(.system(size: 11, weight: .regular, design: .rounded))
                                        .monospacedDigit()
                                        .foregroundColor(c.muted)
                                }
                                Spacer()
                            }
                            if store.experimentalFeaturesEnabled, let rt = msg.route_trace, !rt.isEmpty {
                                Text(cleanJargonText(rt))
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(c.disabled)
                            }
                            Text(msg.content)
                                .font(.system(size: store.chatFontSize, weight: .regular))
                                .foregroundColor(c.ink)
                                .lineSpacing(Space.s1)
                                .fixedSize(horizontal: false, vertical: true)
                                .textSelection(.enabled)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                    }
                }
            }
        } else if s.primary_task == nil {
            VStack(alignment: .leading, spacing: Space.s3) {
                Text(
                    store.needsRTXDeploy
                        ? l.t("现在只连了监控通道，没法直接在 RTX 上执行任务。部署执行通道后可以用。", "Monitor-only channel active. Deploy the RTX service to run tasks directly.")
                        : l.t("在下方输入问题，点「＋」添加图片，或直接让 RTX 查文件、看磁盘、跑压测。", "Ask a question below, use '+' to add an image, or ask RTX to find files, check disk, or run a stress test.")
                )
                    .font(.system(size: 13, weight: .regular))
                    .foregroundColor(c.muted)
                    .lineSpacing(Space.s1)
                if store.needsRTXDeploy {
                    primaryAction(
                        store.deployingToRTX ? l.t("部署中…", "Deploying…") : l.t("部署到 RTX", "Deploy to RTX")
                    ) {
                        store.onRequestRTXDeploy?(nil, nil)
                    }
                }
            }
            .padding(Space.s4)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(cardBorderBg())
        }

        // 3. Task Card (Title + Truthful Status + One-Line Result + Collapsible Details)
        if !showcaseTasks.isEmpty {
            ForEach(showcaseTasks) { pt in
                taskCardView(pt, s, l)
            }
        } else if let pt = s.primary_task {
            let isChatOnlyDone = (pt.type == "llm_chat" || pt.type == "save_alias" || pt.type == "app_action" || pt.type == "model_self_check" || pt.type == "architecture_test" || pt.type == "model_pull")
                && pt.status == "completed" && (pt.results ?? []).isEmpty
                && !history.isEmpty && useLiveBlur
            if !isChatOnlyDone {
                taskCardView(pt, s, l)
            }

            ForEach(pt.results ?? []) { item in
                VStack(alignment: .leading, spacing: Space.s2) {
                    HStack(spacing: Space.s2) {
                        Text(item.filename)
                            .font(.system(size: 13, weight: .semibold))
                            .foregroundColor(c.ink)
                            .lineLimit(1)
                        Spacer()
                        Text(item.timecode)
                            .font(.system(size: 11, weight: .regular))
                            .monospacedDigit()
                            .foregroundColor(c.muted)
                    }
                    Text(l.t(item.match_reason_zh, item.match_reason_en))
                        .font(.system(size: 13, weight: .regular))
                        .foregroundColor(c.muted)
                        .lineLimit(2)
                    Text(item.path)
                        .font(.system(size: 11, weight: .regular))
                        .foregroundColor(c.disabled)
                        .lineLimit(1)
                        .truncationMode(.middle)
                    HStack(spacing: Space.s2) {
                        let isPreviewOpen = store.previewImages[item.id] != nil || store.previewTexts[item.id] != nil
                        let isPreviewLoading = store.loadingPreviewIDs.contains(item.id)
                        let isDownloading = store.downloadingIDs.contains(item.id)
                        textAction(
                            isPreviewLoading ? l.t("加载中…", "Loading…") : (isPreviewOpen ? l.t("收起", "Hide") : l.t("预览", "Preview"))
                        ) { store.previewMedia(item: item) }
                        primaryAction(
                            isDownloading ? l.t("取回中…", "Fetching…") : l.t("取回原片", "Fetch")
                        ) { store.downloadMedia(item: item) }
                    }

                    if let previewImg = store.previewImages[item.id] {
                        Image(nsImage: previewImg)
                            .resizable()
                            .aspectRatio(contentMode: .fit)
                            .frame(maxHeight: 200)
                            .clipShape(RoundedRectangle(cornerRadius: Radius.button, style: .continuous))
                            .overlay(RoundedRectangle(cornerRadius: Radius.button, style: .continuous).strokeBorder(c.line, lineWidth: 1))
                    } else if let previewText = store.previewTexts[item.id] {
                        Text(previewText)
                            .font(.system(size: 11, weight: .regular))
                            .foregroundColor(c.body)
                            .fixedSize(horizontal: false, vertical: true)
                            .padding(Space.s2)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .background(RoundedRectangle(cornerRadius: Radius.button, style: .continuous).fill(c.codeFill))
                    }
                }
                .padding(Space.s3)
                .background(cardBorderBg())
            }
        }

        // 4. Experimental-only Live Process Strip
        if useLiveBlur && store.experimentalFeaturesEnabled, let procs = s.external_processes, !procs.isEmpty {
            VStack(alignment: .leading, spacing: Space.s2) {
                Button(action: {
                    withAnimation(.easeOut(duration: 0.2)) {
                        store.showLiveProcesses.toggle()
                    }
                }) {
                    HStack(spacing: Space.s2) {
                        Image(systemName: store.showLiveProcesses ? "chevron.down" : "chevron.right")
                            .font(.system(size: 11, weight: .regular))
                            .foregroundColor(c.muted)
                        Text(l.t("RTX 进程（\(procs.count)）", "RTX Processes (\(procs.count))"))
                            .font(.system(size: 13, weight: .regular))
                            .foregroundColor(c.muted)
                        Spacer()
                        Text(procs.prefix(3).map { $0.name }.joined(separator: " · "))
                            .font(.system(size: 11, weight: .regular))
                            .foregroundColor(c.disabled)
                            .lineLimit(1)
                    }
                }
                .buttonStyle(.plain)

                if store.showLiveProcesses {
                    ForEach(procs) { proc in
                        HStack(spacing: Space.s2) {
                            Text(proc.name)
                                .font(.system(size: 13, weight: .regular))
                                .foregroundColor(c.ink)
                            Text("PID \(String(proc.pid))")
                                .font(.system(size: 11, weight: .regular))
                                .foregroundColor(c.disabled)
                            Spacer()
                            Text("\(String(proc.ram_mb)) MB")
                                .font(.system(size: 11, weight: .regular, design: .rounded))
                                .monospacedDigit()
                                .foregroundColor(c.muted)
                        }
                    }
                }
            }
            .padding(.horizontal, Space.s3)
            .padding(.vertical, Space.s2)
            .background(cardBorderBg())
        }
    }

    @ViewBuilder
    func taskCardView(_ pt: ManagedTask, _ s: SparkSummary, _ l: L10n) -> some View {
        let c = store.colors
        let capInfo: CapabilityItem? = {
            guard let key = capabilityKey(for: pt.type) else { return nil }
            return s.capabilities?[key]
        }()
        let capBlocked = (pt.status == "blocked") || (capInfo?.available == false && pt.status != "completed")
        let statusInfo: (String, Color) = {
            if capBlocked { return (l.t("做不到", "Unavailable"), c.warning) }
            switch pt.status {
            case "running": return (l.t("进行中", "Running"), c.primary)
            case "completed": return (l.t("已完成", "Done"), c.success)
            case "failed": return (l.t("失败", "Failed"), c.error)
            case "cancelled": return (l.t("已停止", "Stopped"), c.disabled)
            default: return (l.t("进行中", "Running"), c.primary)
            }
        }()
        let resultLine: String = {
            if capBlocked, let cap = capInfo, cap.available == false {
                let reason = l.lang == .zh ? (cap.reason_zh ?? "") : (cap.reason_en ?? cap.reason_zh ?? "")
                if !reason.isEmpty { return reason }
            }
            return l.t(pt.step_label_zh, pt.step_label_en)
        }()
        let detailsExpanded = store.expandedTaskDetailsIDs.contains(pt.id)
        let hasDetails = (pt.command_plan != nil && pt.type != "llm_chat")

        VStack(alignment: .leading, spacing: Space.s2) {
            HStack(spacing: Space.s2) {
                Text(l.t(pt.title_zh, pt.title_en))
                    .font(.system(size: 13, weight: .semibold))
                    .foregroundColor(c.ink)
                    .lineLimit(1)
                Spacer(minLength: Space.s2)
                HStack(spacing: Space.s1) {
                    Circle()
                        .fill(statusInfo.1)
                        .frame(width: Space.s2, height: Space.s2)
                    Text(statusInfo.0)
                        .font(.system(size: 11, weight: .regular))
                        .foregroundColor(c.muted)
                }
            }

            if pt.status == "running" {
                SparkWorkingIndicator(label: resultLine, isDark: store.isDarkTheme)
            } else {
                Text(resultLine)
                    .font(.system(size: 13, weight: .regular))
                    .foregroundColor(capBlocked ? c.muted : (pt.status == "failed" ? c.error : c.body))
                    .lineSpacing(Space.s1)
                    .fixedSize(horizontal: false, vertical: true)
            }

            if let partial = pt.reply_partial, !partial.isEmpty {
                Text(partial)
                    .font(.system(size: store.chatFontSize, weight: .regular))
                    .foregroundColor(c.ink)
                    .lineSpacing(Space.s1)
                    .fixedSize(horizontal: false, vertical: true)
            }

            if pt.status == "blocked" && store.needsRTXDeploy {
                primaryAction(
                    store.deployingToRTX ? l.t("部署中…", "Deploying…") : l.t("部署到 RTX 并重跑", "Deploy & Run")
                ) {
                    store.onRequestRTXDeploy?(pt.command_plan?.natural_language ?? pt.title_zh, nil)
                }
            } else if pt.status == "running" || !(pt.results ?? []).isEmpty {
                HStack(spacing: Space.s2) {
                    if !(pt.results ?? []).isEmpty {
                        textAction(l.t("只留原片", "Originals Only")) { store.refineOriginals() }
                    }
                    if pt.status == "running" {
                        textAction(l.t("停止", "Stop")) { store.cancelActiveTask() }
                    }
                }
            }

            if let art = pt.command_plan?.execution?.artifact_url, !art.isEmpty,
               let img = store.desktopScreenshotImage {
                Image(nsImage: img)
                    .resizable()
                    .aspectRatio(contentMode: .fit)
                    .clipShape(RoundedRectangle(cornerRadius: Radius.button, style: .continuous))
                    .overlay(RoundedRectangle(cornerRadius: Radius.button, style: .continuous).strokeBorder(c.line, lineWidth: 1))
            }

            // Collapsible Details (monospaced command, channel, duration, output ONLY inside here)
            if hasDetails, let plan = pt.command_plan {
                Button(action: {
                    withAnimation(.easeOut(duration: 0.2)) {
                        if detailsExpanded {
                            store.expandedTaskDetailsIDs.remove(pt.id)
                        } else {
                            store.expandedTaskDetailsIDs.insert(pt.id)
                        }
                    }
                }) {
                    Text(detailsExpanded ? l.t("收起详情 ⌄", "Hide Details ⌄") : l.t("详情 ›", "Details ›"))
                        .font(.system(size: 11, weight: .regular))
                        .foregroundColor(c.disabled)
                }
                .buttonStyle(.plain)

                if detailsExpanded {
                    VStack(alignment: .leading, spacing: Space.s1) {
                        HStack(spacing: Space.s2) {
                            if let ch = plan.channel, !ch.isEmpty {
                                Text(l.t("通道：\(ch)", "Channel: \(ch)"))
                                    .font(.system(size: 11, design: .monospaced))
                                    .foregroundColor(c.muted)
                            }
                            if let ms = plan.execution?.duration_ms {
                                Text("\(ms) ms")
                                    .font(.system(size: 11, design: .monospaced))
                                    .foregroundColor(c.muted)
                            }
                            if let code = plan.execution?.exit_code {
                                Text("exit \(code)")
                                    .font(.system(size: 11, design: .monospaced))
                                    .foregroundColor(code == 0 ? c.muted : c.error)
                            }
                            Spacer()
                        }
                        Text(plan.intermediate_command)
                            .font(.system(size: 11, design: .monospaced))
                            .foregroundColor(c.body)
                            .fixedSize(horizontal: false, vertical: true)
                            .textSelection(.enabled)
                        if let out = plan.execution?.output, !out.isEmpty {
                            Text(out)
                                .font(.system(size: 11, design: .monospaced))
                                .foregroundColor(c.muted)
                                .lineLimit(10)
                                .fixedSize(horizontal: false, vertical: true)
                                .textSelection(.enabled)
                        }
                    }
                    .padding(Space.s2)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(RoundedRectangle(cornerRadius: Radius.button, style: .continuous).fill(c.codeFill))
                }
            }
        }
        .padding(Space.s3)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(cardBorderBg())
    }

    private func fittedImageRect(imageSize: CGSize, containerSize: CGSize) -> CGRect {
        guard imageSize.width > 0, imageSize.height > 0,
              containerSize.width > 0, containerSize.height > 0 else {
            return .zero
        }
        let scale = min(containerSize.width / imageSize.width, containerSize.height / imageSize.height)
        let w = imageSize.width * scale
        let h = imageSize.height * scale
        let x = (containerSize.width - w) / 2.0
        let y = (containerSize.height - h) / 2.0
        return CGRect(x: x, y: y, width: w, height: h)
    }

    private struct CheckRowItem: Identifiable {
        let id: String
        let status: String // pass | fail | unknown
        let title: String
        let detail: String?
    }

    private func buildDesktopChecklist(_ s: SparkSummary, _ l: L10n) -> [CheckRowItem] {
        if store.useDemoMode || s.runtime_mode == "demo" {
            return [
                CheckRowItem(
                    id: "demo",
                    status: "unknown",
                    title: l.t("演示模式（未连接真实 RTX 桌面）", "Demo mode (not connected to a live RTX desktop)"),
                    detail: l.t("关闭演示模式并连接 Windows RTX 服务后可检查真实桌面。", "Disable demo mode and connect to the Windows RTX daemon to inspect the live desktop.")
                )
            ]
        }
        if !store.connected || s.node_state == "offline" {
            return [
                CheckRowItem(
                    id: "service",
                    status: "fail",
                    title: l.t("RTX 服务离线", "RTX service offline"),
                    detail: l.t(s.headline_zh, s.headline_en)
                )
            ]
        }

        var rows: [CheckRowItem] = [
            CheckRowItem(id: "service", status: "pass", title: l.t("RTX 服务在线", "RTX service online"), detail: nil)
        ]

        let vd = s.virtual_desktop
        let checks = vd?.checks ?? [:]
        if !checks.isEmpty {
            let orderedKeys = ["interactive_session", "input_desktop", "dpi", "display", "capture", "input_permission"]
            let defaultTitlesZh: [String: String] = [
                "interactive_session": "已进入用户会话",
                "input_desktop": "可以访问当前桌面",
                "dpi": "已使用物理像素坐标",
                "display": "检测到显示器",
                "capture": "可以获取桌面画面",
                "input_permission": "点击权限在操作前检查",
            ]
            let defaultTitlesEn: [String: String] = [
                "interactive_session": "Interactive user session",
                "input_desktop": "Input desktop accessible",
                "dpi": "Physical pixel coordinates",
                "display": "Display detected",
                "capture": "Desktop frame capture",
                "input_permission": "Click permission checked before input",
            ]
            for key in orderedKeys {
                guard let item = checks[key] else { continue }
                let st = item.status ?? "unknown"
                let msgZh = item.message_zh ?? ""
                let msgEn = item.message_en ?? msgZh
                let rawMsg = l.lang == .zh ? msgZh : msgEn
                var title: String
                var detail: String? = nil
                if st == "pass" {
                    if key == "display", let res = vd?.resolution, !res.isEmpty {
                        title = l.t("检测到显示器 \(res)", "Display detected (\(res))")
                    } else {
                        title = !rawMsg.isEmpty ? rawMsg : l.t(defaultTitlesZh[key] ?? key, defaultTitlesEn[key] ?? key)
                    }
                } else if st == "fail" {
                    title = l.t(defaultTitlesZh[key] ?? key, defaultTitlesEn[key] ?? key)
                    detail = !rawMsg.isEmpty ? rawMsg : l.t("检查未通过", "Check failed")
                } else {
                    if key == "input_permission" {
                        title = l.t("点击权限在操作前检查", "Click permission checked before input")
                        detail = l.t("管理员窗口（例如图吧工具箱）无法点击", "Elevated admin windows cannot be clicked")
                    } else {
                        title = !rawMsg.isEmpty ? rawMsg : l.t(defaultTitlesZh[key] ?? key, defaultTitlesEn[key] ?? key)
                    }
                }
                rows.append(CheckRowItem(id: key, status: st, title: title, detail: detail))
            }
            return rows
        }

        // Fallback when virtual_desktop.checks is empty (e.g., SSH mode or older daemon)
        if let cap = s.capabilities?["virtual_desktop"], cap.available == false {
            let reason = l.lang == .zh ? (cap.reason_zh ?? "") : (cap.reason_en ?? cap.reason_zh ?? "")
            rows.append(
                CheckRowItem(
                    id: "cap_vdesk",
                    status: "fail",
                    title: l.t("当前模式无法访问桌面", "Desktop unavailable in current mode"),
                    detail: reason.isEmpty ? nil : reason
                )
            )
            return rows
        }

        if vd?.capture_ready == true {
            let resNote = vd?.resolution.map { " \($0)" } ?? ""
            rows.append(CheckRowItem(id: "display", status: "pass", title: l.t("检测到显示器\(resNote)", "Display detected\(resNote)"), detail: nil))
            rows.append(CheckRowItem(id: "capture", status: "pass", title: l.t("可以获取桌面画面", "Desktop frame capture available"), detail: nil))
        } else {
            rows.append(
                CheckRowItem(
                    id: "capture",
                    status: "unknown",
                    title: l.t("尚未验证桌面画面", "Desktop capture not yet verified"),
                    detail: store.vdeskStatusNote ?? vd?.message_zh ?? l.t("点击下方「检查桌面」验证当前会话和画面。", "Click Check Desktop below to verify session and capture.")
                )
            )
        }
        return rows
    }

    @ViewBuilder
    func accessAndVDeskSection(_ s: SparkSummary, _ l: L10n) -> some View {
        let c = store.colors
        let vd = s.virtual_desktop
        let pendingAcc = s.pending_access ?? []
        let activeAcc = s.active_access ?? []
        let allAcc = pendingAcc + activeAcc
        let checklist = buildDesktopChecklist(s, l)
        let isStale = store.isDesktopFrameStale
        let canClickFrame = store.connected && !store.useDemoMode && !isStale && (store.desktopFrameId?.isEmpty == false)

        VStack(alignment: .leading, spacing: Space.s3) {
            // 1. ToDesk Access Request Card (ONLY rendered when there is a pending or active request)
            if !allAcc.isEmpty {
                VStack(alignment: .leading, spacing: Space.s2) {
                    ForEach(allAcc) { req in
                        if req.status == "pending" {
                            // Request card: R=12, padding 8 -> inner button R=4 (12 - 8)
                            HStack(spacing: Space.s2) {
                                Text(l.t("\(req.requester) 请求通过 \(req.tool) 接入", "\(req.requester_en) requests \(req.tool) access"))
                                    .font(.system(size: 13, weight: .regular))
                                    .foregroundColor(c.ink)
                                    .lineLimit(2)
                                Spacer(minLength: Space.s2)
                                textAction(l.t("拒绝", "Reject"), color: c.primary) {
                                    store.decideAccess(id: req.id, action: "reject")
                                }
                                Button(action: {
                                    store.decideAccess(id: req.id, action: "approve", ttl: 30)
                                }) {
                                    Text(l.t("放行 30 分钟", "Approve 30m"))
                                        .font(.system(size: 13, weight: .medium))
                                        .foregroundColor(c.accentFg)
                                        .padding(.horizontal, Space.s3)
                                        .frame(height: Space.s7)
                                        .background(
                                            RoundedRectangle(cornerRadius: Radius.bar, style: .continuous)
                                                .fill(c.primary)
                                        )
                                }
                                .buttonStyle(.plain)
                            }
                            .padding(.leading, Space.s3)
                            .padding(.trailing, Space.s2)
                            .padding(.vertical, Space.s2)
                            .background(
                                RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                                    .fill(c.warning.opacity(0.08))
                                    .overlay(
                                        RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                                            .strokeBorder(c.warning.opacity(0.36), lineWidth: 1)
                                    )
                            )
                        } else {
                            // Honest separated ToDesk status: approval / service / connection
                            let svcApplied = req.service_applied ?? vd?.todesk_service_result?.applied
                            let svcLabel: String = {
                                if svcApplied == true { return l.t("服务运行中", "Service running") }
                                if svcApplied == false { return l.t("服务未启动", "Service not started") }
                                return l.t("服务状态未知", "Service unknown")
                            }()
                            let connLabel: String = (vd?.remote_control_active == true)
                                ? l.t("已连接", "Connected")
                                : l.t("连接状态未知", "Connection unknown")
                            HStack(spacing: Space.s2) {
                                VStack(alignment: .leading, spacing: Space.s1) {
                                    Text(l.t("\(req.requester) · \(req.tool) 请求已批准", "\(req.requester_en) · \(req.tool) approved"))
                                        .font(.system(size: 13, weight: .semibold))
                                        .foregroundColor(c.ink)
                                    Text("\(svcLabel) · \(connLabel)")
                                        .font(.system(size: 11, weight: .regular))
                                        .foregroundColor(c.muted)
                                }
                                Spacer(minLength: Space.s2)
                                textAction(l.t("收回", "Revoke"), color: c.primary) {
                                    store.decideAccess(id: req.id, action: "revoke")
                                }
                            }
                            .padding(.leading, Space.s3)
                            .padding(.trailing, Space.s2)
                            .padding(.vertical, Space.s2)
                            .background(
                                RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                                    .fill(c.cardFill)
                                    .overlay(
                                        RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                                            .strokeBorder(c.line, lineWidth: 1)
                                    )
                            )
                        }
                    }
                }
            }

            // 2. Desktop Readiness Checklist (✓ / ✗ / ○)
            VStack(alignment: .leading, spacing: 0) {
                ForEach(Array(checklist.enumerated()), id: \.element.id) { idx, item in
                    HStack(alignment: .top, spacing: Space.s3) {
                        Text(item.status == "pass" ? "✓" : (item.status == "fail" ? "✗" : "○"))
                            .font(.system(size: 13, weight: .semibold))
                            .foregroundColor(item.status == "pass" ? c.success : (item.status == "fail" ? c.error : c.disabled))
                            .frame(width: Space.s3, alignment: .center)
                        VStack(alignment: .leading, spacing: Space.s1) {
                            Text(item.title)
                                .font(.system(size: 13, weight: .regular))
                                .foregroundColor(c.ink)
                                .fixedSize(horizontal: false, vertical: true)
                            if let detail = item.detail, !detail.isEmpty {
                                Text(detail)
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(c.muted)
                                    .fixedSize(horizontal: false, vertical: true)
                            }
                        }
                        Spacer(minLength: 0)
                    }
                    .padding(.vertical, Space.s2)
                    if idx < checklist.count - 1 {
                        Rectangle()
                            .fill(c.line)
                            .frame(height: 1)
                    }
                }
            }

            // 3. Screenshot Stage (.fit + exact fitted-rect click coordinates + 10s stale dimming) + 3-Button Footer
            VStack(alignment: .leading, spacing: Space.s3) {
                if let img = store.desktopScreenshotImage {
                    GeometryReader { geo in
                        let rect = fittedImageRect(imageSize: img.size, containerSize: geo.size)
                        ZStack {
                            RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                                .fill(c.cardFill)
                            Image(nsImage: img)
                                .resizable()
                                .aspectRatio(contentMode: .fit)
                                .frame(width: geo.size.width, height: geo.size.height)
                                .saturation(isStale ? 0.1 : 1.0)
                                .opacity(isStale ? 0.45 : 1.0)

                            if let pt = store.lastClickNormPoint, rect.width > 0, rect.height > 0 {
                                Circle()
                                    .stroke(c.primary, lineWidth: 2)
                                    .background(Circle().fill(c.primary.opacity(0.24)))
                                    .frame(width: Space.s6, height: Space.s6)
                                    .position(
                                        x: rect.minX + pt.x * rect.width,
                                        y: rect.minY + pt.y * rect.height
                                    )
                            }

                            if isStale {
                                Text(l.t("画面已过期，点刷新", "Frame expired — click Refresh"))
                                    .font(.system(size: 13, weight: .regular))
                                    .foregroundColor(c.ink)
                                    .padding(.horizontal, Space.s3)
                                    .padding(.vertical, Space.s2)
                                    .background(
                                        RoundedRectangle(cornerRadius: Radius.button, style: .continuous)
                                            .fill(store.isDarkTheme ? Color.black.opacity(0.72) : Color.white.opacity(0.88))
                                    )
                            }
                        }
                        .contentShape(Rectangle())
                        .gesture(
                            DragGesture(minimumDistance: 0)
                                .onEnded { val in
                                    guard canClickFrame else {
                                        if isStale {
                                            store.showToast(l.t("画面已过期，请先点刷新", "Frame expired — click Refresh"))
                                        } else if store.desktopFrameId == nil {
                                            store.showToast(l.t("当前画面缺少帧编号，仅支持查看", "Frame has no ID; view-only"))
                                        }
                                        return
                                    }
                                    guard rect.width > 0, rect.height > 0, rect.contains(val.location) else {
                                        return
                                    }
                                    let nx = max(0.0, min(1.0, (val.location.x - rect.minX) / rect.width))
                                    let ny = max(0.0, min(1.0, (val.location.y - rect.minY) / rect.height))
                                    let action = store.experimentalFeaturesEnabled ? store.vdeskClickMode : "click"
                                    store.sendDesktopInput(["action": action, "x": Double(nx), "y": Double(ny)])
                                }
                        )
                    }
                    .frame(height: 168)
                    .clipShape(RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous))
                    .overlay(
                        RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                            .strokeBorder(c.line, lineWidth: 1)
                    )
                } else {
                    VStack(alignment: .leading, spacing: Space.s2) {
                        Text(
                            store.vdeskStatusNote
                                ?? (store.connected
                                    ? l.t("尚未获取桌面画面，点击下方「检查桌面」或「刷新画面」。", "No desktop frame yet. Click Check Desktop or Refresh below.")
                                    : l.t("当前未连接到 RTX 服务。", "Not connected to RTX daemon."))
                        )
                            .font(.system(size: 13, weight: .regular))
                            .foregroundColor(c.muted)
                            .lineSpacing(Space.s1)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    .padding(Space.s4)
                    .frame(maxWidth: .infinity, minHeight: 120, alignment: .leading)
                    .background(
                        RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                            .fill(c.cardFill)
                            .overlay(
                                RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                                    .strokeBorder(c.line, lineWidth: 1)
                            )
                    )
                }

                // Bottom action bar: Timestamp/hint + [打开 ToDesk] [刷新画面] [检查桌面] (only 1 primary blue button)
                HStack(spacing: Space.s2) {
                    let footText: String = {
                        if store.desktopScreenshotImage != nil {
                            if isStale {
                                return l.t("画面已过期，点刷新", "Frame expired — click Refresh")
                            }
                            if let ts = store.desktopFrameCapturedLabel {
                                return l.t("画面获取于 \(ts) · 点画面发送单击", "Captured at \(ts) · click frame to click")
                            }
                            return l.t("点画面发送单击", "Click frame to send click")
                        }
                        return l.t("尚未获取画面", "No frame yet")
                    }()
                    Text(footText)
                        .font(.system(size: 11, weight: .regular))
                        .monospacedDigit()
                        .foregroundColor(c.muted)
                        .lineLimit(1)
                    Spacer(minLength: Space.s2)
                    textAction(l.t("打开 ToDesk", "ToDesk")) {
                        store.openToDeskApp()
                    }
                    textAction(store.capturingDesktop ? l.t("刷新中…", "Refreshing…") : l.t("刷新画面", "Refresh")) {
                        store.fetchLiveDesktopFrame()
                    }
                    primaryAction(store.checkingDesktop ? l.t("检查中…", "Checking…") : l.t("检查桌面", "Check Desktop")) {
                        store.prepareVirtualDesktop()
                    }
                }
            }

            // 4. Experimental Desktop Controls & Local Tools (HIDDEN by default; code preserved!)
            if store.experimentalFeaturesEnabled {
                VStack(alignment: .leading, spacing: Space.s3) {
                    Rectangle().fill(c.line).frame(height: 1)
                    Text(l.t("实验功能 · 高级桌面控制", "Experimental · Advanced Desktop"))
                        .font(.system(size: 11, weight: .regular))
                        .foregroundColor(c.muted)

                    HStack(spacing: Space.s2) {
                        textAction(store.liveDesktopStreaming ? l.t("停止实时画面", "Stop Live") : l.t("开启实时画面", "Start Live")) {
                            store.toggleLiveDesktopStreaming()
                        }
                        textAction(l.t("唤醒屏幕", "Wake")) {
                            store.sendDesktopInput(["action": "wake"])
                        }
                        textAction(l.t("打开 RDP", "Open RDP")) {
                            store.openRDPConnection()
                        }
                    }

                    HStack(spacing: Space.s1) {
                        ForEach([("click", l.t("单击", "Click")), ("double_click", l.t("双击", "2x")), ("right_click", l.t("右键", "Right"))], id: \.0) { modeId, label in
                            Button(action: { store.vdeskClickMode = modeId }) {
                                Text(label)
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(store.vdeskClickMode == modeId ? c.accentFg : c.ink)
                                    .padding(.horizontal, Space.s2)
                                    .frame(height: Space.s6)
                                    .background(
                                        RoundedRectangle(cornerRadius: Radius.button, style: .continuous)
                                            .fill(store.vdeskClickMode == modeId ? c.primary : c.cardFill)
                                    )
                            }
                            .buttonStyle(.plain)
                        }
                        Button(action: { store.sendDesktopInput(["action": "scroll", "delta": 240]) }) {
                            Text(l.t("↑滚", "Up"))
                                .font(.system(size: 11, weight: .regular))
                                .foregroundColor(c.ink)
                                .padding(.horizontal, Space.s2)
                                .frame(height: Space.s6)
                                .background(RoundedRectangle(cornerRadius: Radius.button, style: .continuous).fill(c.cardFill))
                        }
                        .buttonStyle(.plain)
                        Button(action: { store.sendDesktopInput(["action": "scroll", "delta": -240]) }) {
                            Text(l.t("↓滚", "Down"))
                                .font(.system(size: 11, weight: .regular))
                                .foregroundColor(c.ink)
                                .padding(.horizontal, Space.s2)
                                .frame(height: Space.s6)
                                .background(RoundedRectangle(cornerRadius: Radius.button, style: .continuous).fill(c.cardFill))
                        }
                        .buttonStyle(.plain)
                        Spacer()
                        ForEach([("win", "Win"), ("esc", "Esc"), ("enter", "↵"), ("alt_tab", "Tab"), ("win_d", l.t("桌面", "Desk"))], id: \.0) { keyId, label in
                            Button(action: { store.sendDesktopInput(["action": "key", "key": keyId]) }) {
                                Text(label)
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(c.ink)
                                    .padding(.horizontal, Space.s2)
                                    .frame(height: Space.s6)
                                    .background(RoundedRectangle(cornerRadius: Radius.button, style: .continuous).fill(c.cardFill))
                            }
                            .buttonStyle(.plain)
                        }
                    }

                    HStack(spacing: Space.s2) {
                        TextField(l.t("向 RTX 输入文字并回车…", "Type text to RTX + Enter…"), text: $store.vdeskTypeText)
                            .textFieldStyle(.plain)
                            .font(.system(size: 13, weight: .regular))
                            .foregroundColor(c.ink)
                            .padding(.horizontal, Space.s2)
                            .frame(height: Space.s8)
                            .background(
                                RoundedRectangle(cornerRadius: Radius.button, style: .continuous)
                                    .fill(c.composerFill)
                                    .overlay(RoundedRectangle(cornerRadius: Radius.button, style: .continuous).strokeBorder(c.composerBorder, lineWidth: 1))
                            )
                            .onSubmit {
                                let txt = store.vdeskTypeText.trimmingCharacters(in: .whitespacesAndNewlines)
                                guard !txt.isEmpty else { return }
                                store.vdeskTypeText = ""
                                store.sendDesktopInput(["action": "type", "text": txt, "press_enter": true])
                            }
                        textAction(l.t("输入", "Send")) {
                            let txt = store.vdeskTypeText.trimmingCharacters(in: .whitespacesAndNewlines)
                            guard !txt.isEmpty else { return }
                            store.vdeskTypeText = ""
                            store.sendDesktopInput(["action": "type", "text": txt, "press_enter": true])
                        }
                    }

                    if !store.localTools.isEmpty {
                        VStack(alignment: .leading, spacing: Space.s2) {
                            HStack {
                                Text(l.t("本机工具与压测", "Local Tools & Stress"))
                                    .font(.system(size: 13, weight: .semibold))
                                    .foregroundColor(c.ink)
                                Spacer()
                                if s.stress_state?.active == true {
                                    textAction(l.t("停止压测", "Stop Stress"), color: c.error) { store.stopStressOrTool() }
                                }
                            }
                            ForEach(store.localTools) { tool in
                                HStack(spacing: Space.s2) {
                                    VStack(alignment: .leading, spacing: Space.s1) {
                                        Text(tool.name)
                                            .font(.system(size: 13, weight: .regular))
                                            .foregroundColor(c.ink)
                                        Text(tool.path)
                                            .font(.system(size: 11, weight: .regular))
                                            .foregroundColor(c.disabled)
                                            .lineLimit(1)
                                            .truncationMode(.middle)
                                    }
                                    Spacer()
                                    textAction(l.t("启动", "Launch")) {
                                        store.launchLocalTool(tool.id)
                                    }
                                }
                            }
                        }
                        .padding(Space.s3)
                        .background(cardBorderBg())
                    }
                }
            }
        }
        .onAppear {
            if useLiveBlur {
                store.syncDesktopAutoRefresh()
            }
        }
        .onDisappear {
            if useLiveBlur {
                store.stopDesktopTabAutoRefresh()
            }
        }
    }

    @ViewBuilder
    func compactOrgDropCell(
        roleKey: String,
        shortTitle: String,
        role: ModelRoleInfo?,
        runnableModels: [ModelEntry],
        l: L10n
    ) -> some View {
        let c = store.colors
        let isTargeted = store.dropTargetedRole == roleKey
        let isCloud = role?.backend == "cloud_api" || (role?.model?.hasPrefix("cloud:") == true)
        let visionWarn = (roleKey == "vision" && role?.model != nil && role?.supports_vision == false)
        let dotColor: Color = visionWarn ? c.warning : (isCloud ? c.primary : (role?.ready == true ? c.success : c.warning))
        let shortModelName: String = {
            guard let m = role?.model, !m.isEmpty else { return l.t("拖入模型", "Drop here") }
            return prettyModelName(m)
        }()

        let cell = VStack(alignment: .leading, spacing: Space.s1) {
            HStack(spacing: Space.s1) {
                Circle().fill(dotColor).frame(width: Space.s2, height: Space.s2)
                Text(shortTitle)
                    .font(.system(size: 11, weight: .regular))
                    .foregroundColor(isTargeted ? c.primary : c.muted)
                    .lineLimit(1)
                Spacer(minLength: Space.s1)
                if isCloud {
                    Text(l.t("云端", "Cloud"))
                        .font(.system(size: 11, weight: .regular, design: .rounded))
                        .foregroundColor(c.primary)
                } else if let sz = role?.size_gb {
                    Text(String(format: "%.1f GB", sz))
                        .font(.system(size: 11, weight: .regular, design: .rounded))
                        .monospacedDigit()
                        .foregroundColor(c.disabled)
                }
            }

            Text(shortModelName)
                .font(.system(size: 13, weight: .semibold))
                .foregroundColor(role?.model == nil ? c.disabled : c.ink)
                .lineLimit(1)

            HStack(spacing: Space.s1) {
                let tagText: String = {
                    if isTargeted { return l.t("松手放入", "Drop") }
                    if visionWarn { return l.t("不支持看图", "No Vision") }
                    if isCloud { return l.t("云端", "Cloud") }
                    if role?.pinned == true { return l.t("固定", "Pinned") }
                    return l.t("自动", "Auto")
                }()
                Text(tagText)
                    .font(.system(size: 11, weight: .regular))
                    .foregroundColor(visionWarn ? c.warning : (isTargeted ? c.primary : c.muted))
                Spacer(minLength: Space.s1)
                Menu {
                    Button(l.t("恢复自动", "Auto")) {
                        store.assignModelRole(role: roleKey, model: "auto")
                    }
                    if !runnableModels.isEmpty {
                        Divider()
                        ForEach(runnableModels) { m in
                            let vis = (m.supports_vision == true) ? l.t(" · 能看图", " · Vision") : ""
                            let sz = (m.backend == "cloud_api") ? l.t(" · 云端", " · Cloud") : (m.size_gb.map { String(format: " (%.1f GB)", $0) } ?? "")
                            Button("\(prettyModelName(m.name))\(sz)\(vis)") {
                                store.assignModelRole(role: roleKey, model: m.name)
                            }
                        }
                    }
                } label: {
                    Text(l.t("更换", "Pick"))
                        .font(.system(size: 11, weight: .regular))
                        .foregroundColor(c.primary)
                }
                .menuStyle(.borderlessButton)
                .fixedSize()
            }
        }
        .padding(Space.s2)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(
            RoundedRectangle(cornerRadius: Radius.button, style: .continuous)
                .fill(isTargeted ? c.primary.opacity(0.12) : c.subCardFill)
                .overlay(
                    RoundedRectangle(cornerRadius: Radius.button, style: .continuous)
                        .strokeBorder(
                            isTargeted ? c.primary : (visionWarn ? c.warning : c.line),
                            style: StrokeStyle(lineWidth: isTargeted ? 2 : 1, dash: isTargeted ? [4, 4] : [])
                        )
                )
        )
        .onDrop(
            of: [.plainText],
            isTargeted: Binding(
                get: { store.dropTargetedRole == roleKey },
                set: { active in
                    if active {
                        store.dropTargetedRole = roleKey
                    } else if store.dropTargetedRole == roleKey {
                        store.dropTargetedRole = nil
                    }
                }
            )
        ) { providers in
            guard let provider = providers.first else { return false }
            _ = provider.loadObject(ofClass: NSString.self) { obj, _ in
                guard let ns = obj as? NSString else { return }
                let text = ns as String
                guard text.hasPrefix("spark-model://") else { return }
                let modelName = String(text.dropFirst("spark-model://".count)).trimmingCharacters(in: .whitespacesAndNewlines)
                guard !modelName.isEmpty else { return }
                DispatchQueue.main.async {
                    store.dropTargetedRole = nil
                    store.assignModelRole(role: roleKey, model: modelName)
                }
            }
            return true
        }

        if let curModel = role?.model, !curModel.isEmpty {
            cell.onDrag {
                NSItemProvider(object: "spark-model://\(curModel)" as NSString)
            }
        } else {
            cell
        }
    }

    @ViewBuilder
    func pinnedOrgDropDock(_ s: SparkSummary, _ l: L10n) -> some View {
        let c = store.colors
        let allModels = store.inventory.windows + store.inventory.wsl
        let runnableModels = allModels.filter { $0.runnable ?? ($0.location == "ollama") }
        if let org = s.model_org {
            let isCloudHybrid = org.vram_strategy == "cloud_hybrid"
            let isAllRes = org.vram_strategy == "all_resident"
            VStack(alignment: .leading, spacing: Space.s2) {
                HStack(spacing: Space.s2) {
                    Text(l.t("三层模型编排", "3-Tier Model Routing"))
                        .font(.system(size: 13, weight: .semibold))
                        .foregroundColor(c.ink)
                    if let vb = org.vram_budget {
                        let shownUsed: Double = isCloudHybrid
                            ? ((vb.router_gb ?? 0) + 0.4 + (vb.vision_gb ?? 0))
                            : (isAllRes ? (vb.all_three_gb ?? 0) : (vb.combined_gb ?? 0))
                        let coOk = isCloudHybrid || (org.co_resident_ok == true)
                        Text(String(format: "%.1f / %.0f GB", shownUsed, vb.total_gb ?? 48))
                            .font(.system(size: 11, weight: .regular, design: .rounded))
                            .monospacedDigit()
                            .foregroundColor(coOk ? c.muted : c.warning)
                    }
                    Spacer()
                    textAction(store.testingArchitecture ? l.t("测试中…", "Testing…") : l.t("测试路由", "Test")) {
                        store.runArchitecturePipelineTest()
                    }
                    textAction(l.t("恢复自动", "Reset"), color: c.muted) {
                        store.resetAllModelRoles()
                    }
                }

                if let presets = org.presets, !presets.isEmpty {
                    HStack(spacing: Space.s2) {
                        ForEach(presets) { p in
                            let isCur = p.active == true
                            Button(action: { store.applyArchitecturePreset(presetId: p.id) }) {
                                Text(cleanJargonText(l.lang == .zh ? p.title_zh : p.title_en))
                                    .font(.system(size: 11, weight: isCur ? .semibold : .regular))
                                    .foregroundColor(isCur ? c.accentFg : c.ink)
                                    .lineLimit(1)
                                    .padding(.horizontal, Space.s2)
                                    .frame(maxWidth: .infinity)
                                    .frame(height: Space.s7)
                                    .background(
                                        RoundedRectangle(cornerRadius: Radius.button, style: .continuous)
                                            .fill(isCur ? c.primary : c.subCardFill)
                                            .overlay(
                                                RoundedRectangle(cornerRadius: Radius.button, style: .continuous)
                                                    .strokeBorder(isCur ? c.primary : c.line, lineWidth: 1)
                                            )
                                    )
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }

                HStack(spacing: Space.s2) {
                    compactOrgDropCell(
                        roleKey: "router_search",
                        shortTitle: l.t("调度", "Route"),
                        role: org.roles?.router_search,
                        runnableModels: runnableModels,
                        l: l
                    )
                    compactOrgDropCell(
                        roleKey: "main_reasoning",
                        shortTitle: l.t("主力", "Main"),
                        role: org.roles?.main_reasoning,
                        runnableModels: runnableModels,
                        l: l
                    )
                    compactOrgDropCell(
                        roleKey: "vision",
                        shortTitle: l.t("视觉", "Vision"),
                        role: org.roles?.vision,
                        runnableModels: runnableModels,
                        l: l
                    )
                }

                if let vb = org.vram_budget, let tot = vb.total_gb, tot > 0 {
                    let rGb = vb.router_gb ?? 0
                    let mGb = vb.main_gb ?? 0
                    let vGb = vb.vision_gb ?? 0
                    let freeCloud = max(0.0, tot - (rGb + 0.4 + vGb))
                    VStack(alignment: .leading, spacing: Space.s1) {
                        GeometryReader { geo in
                            let w = max(1, geo.size.width)
                            let rw = min(w * 0.25, w * CGFloat(max(0, rGb + 0.4) / tot))
                            let mw = isCloudHybrid ? 0 : min(w - rw, w * CGFloat(max(0, mGb) / tot))
                            let vw = (isAllRes || isCloudHybrid) ? min(max(0, w - rw - mw), w * CGFloat(max(0, vGb) / tot)) : 0
                            ZStack(alignment: .leading) {
                                RoundedRectangle(cornerRadius: Radius.bar, style: .continuous)
                                    .fill(c.barTrack)
                                HStack(spacing: Space.s1) {
                                    if rw > 1 { RoundedRectangle(cornerRadius: Radius.bar, style: .continuous).fill(c.primary.opacity(0.45)).frame(width: max(Space.s2, rw)) }
                                    if mw > 1 { RoundedRectangle(cornerRadius: Radius.bar, style: .continuous).fill(c.primary).frame(width: max(Space.s2, mw)) }
                                    if vw > 1 { RoundedRectangle(cornerRadius: Radius.bar, style: .continuous).fill(c.warning).frame(width: max(Space.s2, vw)) }
                                }
                                .clipShape(RoundedRectangle(cornerRadius: Radius.bar, style: .continuous))
                            }
                        }
                        .frame(height: Space.s1)
                        HStack(spacing: Space.s2) {
                            Text(String(format: l.t("调度 %.1f GB", "Route %.1f GB"), rGb + 0.4))
                                .font(.system(size: 11, weight: .regular))
                                .foregroundColor(c.muted)
                            if isCloudHybrid {
                                Text(l.t("主力 云端", "Main Cloud"))
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(c.primary)
                                Text(String(format: l.t("视觉 %.1f GB", "Vision %.1f GB"), vGb))
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(c.muted)
                            } else {
                                Text(String(format: l.t("主力 %.1f GB", "Main %.1f GB"), mGb))
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(c.muted)
                                Text(String(format: l.t("视觉 %.1f GB (%@)", "Vision %.1f GB (%@)"), vGb, isAllRes ? l.t("常驻", "resident") : l.t("按需加载", "on-demand")))
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(c.muted)
                            }
                            Spacer()
                            if isCloudHybrid {
                                Text(String(format: l.t("余 %.0f GB", "%.0f GB free"), freeCloud))
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(c.muted)
                                    .lineLimit(1)
                            }
                        }
                    }
                }
            }
            .padding(Space.s3)
            .background(cardBorderBg())
        }
    }

    private func radioCircle(selected: Bool, c: SparkColors) -> some View {
        Circle()
            .strokeBorder(selected ? c.primary : c.disabled, lineWidth: selected ? Space.s1 : 2)
            .frame(width: Space.s4, height: Space.s4)
    }

    @ViewBuilder
    func ttftAndModelsSection(_ s: SparkSummary, _ l: L10n) -> some View {
        let c = store.colors
        let allModels = store.inventory.windows + store.inventory.wsl
        let localModels = allModels.filter { $0.backend != "cloud_api" }
        let selectionMode = s.inference?.selection_mode ?? "auto"
        let selectedModel = s.inference?.selected_model ?? ""

        VStack(alignment: .leading, spacing: Space.s3) {
            // Section 1: Clean Model Selection Radio List (matching 定样 v2)
            VStack(alignment: .leading, spacing: Space.s1) {
                Text(l.t("对话用哪个模型", "Model for Chat"))
                    .font(.system(size: 11, weight: .regular))
                    .foregroundColor(c.muted)

                VStack(alignment: .leading, spacing: 0) {
                    // First item: 自动 (Auto)
                    Button(action: { store.selectMonitoredModel(mode: "auto") }) {
                        HStack(spacing: Space.s3) {
                            radioCircle(selected: selectionMode == "auto", c: c)
                            Text(l.t("自动", "Auto"))
                                .font(.system(size: 13, weight: .regular))
                                .foregroundColor(c.ink)
                            Spacer(minLength: Space.s2)
                            Text(l.t("按问题选择，看图时用支持看图的模型", "Auto-selected; uses vision model for images"))
                                .font(.system(size: 11, weight: .regular))
                                .foregroundColor(c.muted)
                                .lineLimit(1)
                        }
                        .padding(.vertical, Space.s2)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)

                    if !localModels.isEmpty {
                        Rectangle().fill(c.line).frame(height: 1)
                    }

                    ForEach(Array(localModels.enumerated()), id: \.element.id) { idx, m in
                        let isRunnable = m.runnable ?? (m.location == "ollama")
                        let isSelected = (selectionMode == "manual" && selectedModel == m.name)
                        let metaParts: [String] = {
                            var parts: [String] = []
                            if let sz = m.size_gb {
                                parts.append(String(format: "%.1f GB", sz))
                            }
                            if m.backend == "llama_cpp" {
                                parts.append("llama.cpp")
                            }
                            if m.supports_vision == true {
                                parts.append(l.t("能看图", "Vision"))
                            }
                            if let ttft = m.last_ttft_ms {
                                if let tps = m.last_tokens_per_sec {
                                    parts.append(l.t("首字 \(ttft) ms · \(Int(round(tps))) tok/s", "TTFT \(ttft) ms · \(Int(round(tps))) tok/s"))
                                } else {
                                    parts.append(l.t("首字 \(ttft) ms", "TTFT \(ttft) ms"))
                                }
                            } else if isRunnable {
                                parts.append(l.t("未测速", "Not tested"))
                            } else {
                                parts.append(l.t("本地目录", "Local folder"))
                            }
                            return parts
                        }()

                        Button(action: {
                            if isRunnable {
                                store.selectMonitoredModel(mode: "manual", model: m.name)
                            }
                        }) {
                            HStack(spacing: Space.s3) {
                                radioCircle(selected: isSelected, c: c)
                                    .opacity(isRunnable ? 1.0 : 0.35)
                                Text(m.name)
                                    .font(.system(size: 13, weight: .regular))
                                    .foregroundColor(isRunnable ? c.ink : c.muted)
                                    .lineLimit(1)
                                Spacer(minLength: Space.s2)
                                Text(metaParts.joined(separator: " · "))
                                    .font(.system(size: 11, weight: .regular, design: .rounded))
                                    .monospacedDigit()
                                    .foregroundColor(c.muted)
                                    .lineLimit(1)
                            }
                            .padding(.vertical, Space.s2)
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .disabled(!isRunnable)

                        if idx < localModels.count - 1 {
                            Rectangle().fill(c.line).frame(height: 1)
                        }
                    }

                    if localModels.isEmpty {
                        Rectangle().fill(c.line).frame(height: 1)
                        Text(store.connected
                            ? l.t("未检测到已安装模型", "No installed models found")
                            : l.t("离线状态下无法获取模型列表", "Offline — model list unavailable"))
                            .font(.system(size: 13, weight: .regular))
                            .foregroundColor(c.muted)
                            .padding(.vertical, Space.s2)
                    }
                }
            }

            // Section 2: One-line Benchmark Result + Single Primary Blue Button [测速]
            HStack(spacing: Space.s3) {
                let benchLine: String = {
                    guard let inf = s.inference else {
                        return l.t("尚未测速", "Not benchmarked yet")
                    }
                    if let ttft = inf.last_ttft_ms {
                        let tpsPart = inf.last_tokens_per_sec.map { String(format: " · %.0f tok/s", $0) } ?? ""
                        let atPart = inf.last_probe_at.map { " \($0)" } ?? ""
                        return l.t("上次测速\(atPart) · 首字 \(ttft) ms\(tpsPart)", "Last test\(atPart) · TTFT \(ttft) ms\(tpsPart)")
                    }
                    let diag = cleanJargonText(l.lang == .zh ? inf.diagnosis_zh : inf.diagnosis_en)
                    return diag.isEmpty ? l.t("尚未测速", "Not benchmarked yet") : diag
                }()
                Text(benchLine)
                    .font(.system(size: 11, weight: .regular, design: .rounded))
                    .monospacedDigit()
                    .foregroundColor(c.muted)
                    .lineLimit(2)
                Spacer(minLength: Space.s2)
                primaryAction(store.probingTTFT ? l.t("测速中…", "Testing…") : l.t("测速", "Benchmark")) {
                    store.probeTTFT()
                }
            }

            // Section 3: Experimental Features Toggle Row (matches 定样 v2; default OFF)
            VStack(alignment: .leading, spacing: Space.s3) {
                Rectangle().fill(c.line).frame(height: 1)
                HStack(spacing: Space.s3) {
                    VStack(alignment: .leading, spacing: Space.s1) {
                        Text(l.t("实验功能", "Experimental Features"))
                            .font(.system(size: 13, weight: .semibold))
                            .foregroundColor(c.ink)
                        Text(l.t("三层模型编排、云端路由、实时画面、工具启动", "3-tier model routing, cloud models, live view, local tools"))
                            .font(.system(size: 11, weight: .regular))
                            .foregroundColor(c.muted)
                    }
                    Spacer()
                    Toggle("", isOn: $store.experimentalFeaturesEnabled)
                        .labelsHidden()
                        .toggleStyle(.switch)
                        .controlSize(.small)
                }
            }
            .padding(.top, Space.s2)

            // Experimental Model Panels (HIDDEN by default; code preserved!)
            if store.experimentalFeaturesEnabled {
                if let stages = s.model_org?.last_test?.stages, !stages.isEmpty {
                    VStack(alignment: .leading, spacing: Space.s1) {
                        if let sum = l.lang == .zh ? s.model_org?.last_test?.summary_zh : s.model_org?.last_test?.summary_en, !sum.isEmpty {
                            Text(cleanJargonText(sum))
                                .font(.system(size: 13, weight: .semibold))
                                .foregroundColor(s.model_org?.last_test?.ok == true ? c.success : c.ink)
                        }
                        ForEach(stages) { stg in
                            HStack(alignment: .top, spacing: Space.s2) {
                                Text(stg.ok ? "✓" : "✗")
                                    .font(.system(size: 11, weight: .semibold))
                                    .foregroundColor(stg.ok ? c.success : c.error)
                                Text(cleanJargonText(stg.note_zh))
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(c.body)
                                    .fixedSize(horizontal: false, vertical: true)
                            }
                        }
                    }
                    .padding(Space.s3)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(cardBorderBg())
                }

                // Draggable Model Pool (including Cloud API models)
                VStack(alignment: .leading, spacing: Space.s2) {
                    HStack {
                        Text(l.t("模型池（\(allModels.count)）", "Model Pool (\(allModels.count))"))
                            .font(.system(size: 13, weight: .semibold))
                            .foregroundColor(c.ink)
                        Text(l.t("拖入上方槽位", "Drag to dock"))
                            .font(.system(size: 11, weight: .regular))
                            .foregroundColor(c.disabled)
                        Spacer()
                    }

                    ForEach(allModels) { m in
                        let isSelected = s.inference?.selected_model == m.name
                        let isRunnable = m.runnable ?? (m.location == "ollama")
                        let isCloud = m.backend == "cloud_api"
                        let backendLabel = isCloud ? l.t("云端", "Cloud") : ((m.backend == "llama_cpp") ? "llama.cpp" : ((m.backend == "ollama" || m.location == "ollama") ? "Ollama" : l.t("目录", "Folder")))
                        let shortName = prettyModelName(m.name)
                        let isRouter = s.model_org?.roles?.router_search?.model == m.name
                        let isMain = s.model_org?.roles?.main_reasoning?.model == m.name
                        let isVision = s.model_org?.roles?.vision?.model == m.name

                        let card = VStack(alignment: .leading, spacing: Space.s1) {
                            HStack(spacing: Space.s2) {
                                Text(shortName)
                                    .font(.system(size: 13, weight: .semibold))
                                    .foregroundColor(c.ink)
                                    .lineLimit(1)
                                Text(backendLabel)
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(c.muted)
                                if m.supports_vision == true {
                                    Text(l.t("能看图", "Vision"))
                                        .font(.system(size: 11, weight: .regular))
                                        .foregroundColor(c.primary)
                                }
                                if isRouter {
                                    Text(l.t("调度", "Route"))
                                        .font(.system(size: 11, weight: .regular))
                                        .foregroundColor(c.muted)
                                }
                                if isMain {
                                    Text(l.t("主力", "Main"))
                                        .font(.system(size: 11, weight: .regular))
                                        .foregroundColor(c.primary)
                                }
                                if isVision {
                                    Text(l.t("视觉", "Vision"))
                                        .font(.system(size: 11, weight: .regular))
                                        .foregroundColor(c.warning)
                                }
                                Spacer()
                                Text(isCloud ? l.t("云端", "Cloud") : (m.size_gb.map { String(format: "%.1f GB", $0) } ?? "—"))
                                    .font(.system(size: 11, weight: .regular, design: .rounded))
                                    .monospacedDigit()
                                    .foregroundColor(c.muted)
                            }

                            HStack(spacing: Space.s2) {
                                let noteText: String = {
                                    if let ttft = m.last_ttft_ms, let tps = m.last_tokens_per_sec {
                                        return l.t("首字 \(ttft) ms · \(Int(round(tps))) tok/s", "TTFT \(ttft) ms · \(Int(round(tps))) tok/s")
                                    }
                                    if isCloud { return l.t("云端 API", "Cloud API") }
                                    return isRunnable ? l.t("拖入上方分配角色", "Drag to assign role") : m.location
                                }()
                                Text(noteText)
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(c.muted)
                                    .lineLimit(1)
                                Spacer()
                                if isRunnable {
                                    Menu {
                                        Button(l.t("设为调度模型", "Set as Router")) {
                                            store.assignModelRole(role: "router_search", model: m.name)
                                        }
                                        Button(l.t("设为主力模型", "Set as Main")) {
                                            store.assignModelRole(role: "main_reasoning", model: m.name)
                                        }
                                        Button(l.t("设为视觉模型", "Set as Vision")) {
                                            store.assignModelRole(role: "vision", model: m.name)
                                        }
                                    } label: {
                                        Text(l.t("角色", "Role"))
                                            .font(.system(size: 11, weight: .regular))
                                            .foregroundColor(c.primary)
                                    }
                                    .menuStyle(.borderlessButton)
                                    .fixedSize()

                                    Button(action: { store.probeSingleModel(m.name) }) {
                                        Text(l.t("测速", "Probe"))
                                            .font(.system(size: 11, weight: .regular))
                                            .foregroundColor(c.primary)
                                    }
                                    .buttonStyle(.plain)

                                    Button(action: { store.selectMonitoredModel(mode: "manual", model: m.name) }) {
                                        Text(isSelected ? l.t("使用中", "Active") : l.t("选用", "Use"))
                                            .font(.system(size: 11, weight: isSelected ? .semibold : .regular))
                                            .foregroundColor(isSelected ? c.ink : c.primary)
                                    }
                                    .buttonStyle(.plain)
                                }
                            }
                        }
                        .padding(Space.s2)
                        .background(
                            RoundedRectangle(cornerRadius: Radius.button, style: .continuous)
                                .fill(c.subCardFill)
                                .overlay(RoundedRectangle(cornerRadius: Radius.button, style: .continuous).strokeBorder(c.line, lineWidth: 1))
                        )

                        if isRunnable && useLiveBlur {
                            card.onDrag {
                                NSItemProvider(object: "spark-model://\(m.name)" as NSString)
                            }
                        } else {
                            card
                        }
                    }
                }
                .padding(Space.s3)
                .background(cardBorderBg())

                // Experimental Self-Check Bar
                VStack(alignment: .leading, spacing: Space.s2) {
                    HStack(spacing: Space.s2) {
                        Text(l.t("批量模型检查", "Batch Model Check"))
                            .font(.system(size: 13, weight: .semibold))
                            .foregroundColor(c.ink)
                        if let sum = l.lang == .zh ? s.self_check?.summary_zh : s.self_check?.summary_en, !sum.isEmpty {
                            Text(sum)
                                .font(.system(size: 11, weight: .regular))
                                .foregroundColor(c.muted)
                                .lineLimit(1)
                        }
                        Spacer()
                    }
                    if s.self_check?.running == true, let total = s.self_check?.total, total > 0 {
                        let done = s.self_check?.done ?? 0
                        ProgressView(value: Double(done), total: Double(total))
                            .tint(c.primary)
                    }
                    HStack(spacing: Space.s2) {
                        textAction(store.selfCheckingModels ? l.t("检查中…", "Checking…") : l.t("快速检查", "Quick Check")) {
                            store.runModelSelfCheck(mode: "static")
                        }
                        textAction(l.t("全部测速", "Test All")) {
                            store.runModelSelfCheck(mode: "live")
                        }
                    }
                }
                .padding(Space.s3)
                .background(cardBorderBg())

                // Experimental Add Small Models & Custom Pull
                VStack(alignment: .leading, spacing: Space.s2) {
                    Text(l.t("下载模型", "Pull Models"))
                        .font(.system(size: 13, weight: .semibold))
                        .foregroundColor(c.ink)

                    let presets: [(String, String)] = [
                        ("hf.co/tencent/WePocketModel1.0-2B-GGUF:Q4_K_M", "WePocket 2B · 1.4 GB"),
                        ("hf.co/bartowski/tencent_Hunyuan-1.8B-Instruct-GGUF:Q4_K_M", "混元 1.8B · 1.1 GB"),
                        ("hf.co/bartowski/tencent_Hunyuan-4B-Instruct-GGUF:Q4_K_M", "混元 4B · 2.4 GB"),
                        ("qwen3:4b", "Qwen3 4B · 2.5 GB"),
                        ("qwen2.5vl:7b", "Qwen2.5VL 7B · 能看图"),
                        ("gemma3:4b", "Gemma3 4B · 能看图"),
                    ]
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 152), spacing: Space.s2)], alignment: .leading, spacing: Space.s2) {
                        ForEach(presets, id: \.0) { tag, label in
                            let installed = allModels.contains { $0.name.lowercased() == tag.lowercased() }
                            Button(action: {
                                if !installed { store.pullModel(tag: tag) }
                            }) {
                                HStack(spacing: Space.s1) {
                                    Image(systemName: installed ? "checkmark.circle.fill" : "arrow.down.circle")
                                        .font(.system(size: 11))
                                    Text(label)
                                        .font(.system(size: 11, weight: .regular))
                                        .lineLimit(1)
                                }
                                .foregroundColor(installed ? c.success : c.ink)
                                .padding(.horizontal, Space.s2)
                                .frame(maxWidth: .infinity, minHeight: Space.s7, alignment: .leading)
                                .background(
                                    RoundedRectangle(cornerRadius: Radius.button, style: .continuous)
                                        .fill(c.subCardFill)
                                        .overlay(RoundedRectangle(cornerRadius: Radius.button, style: .continuous).strokeBorder(installed ? c.success.opacity(0.45) : c.line, lineWidth: 1))
                                )
                            }
                            .buttonStyle(.plain)
                            .disabled(installed || s.model_pull?.running == true)
                        }
                    }

                    HStack(spacing: Space.s2) {
                        TextField(l.t("自定义 Ollama / hf.co 标签", "Custom Ollama / hf.co tag"), text: $store.customPullTag)
                            .textFieldStyle(.plain)
                            .font(.system(size: 13, weight: .regular))
                            .foregroundColor(c.ink)
                            .padding(.horizontal, Space.s2)
                            .frame(height: Space.s8)
                            .background(
                                RoundedRectangle(cornerRadius: Radius.button, style: .continuous)
                                    .fill(c.composerFill)
                                    .overlay(RoundedRectangle(cornerRadius: Radius.button, style: .continuous).strokeBorder(c.composerBorder, lineWidth: 1))
                            )
                            .onSubmit {
                                let tag = store.customPullTag
                                store.customPullTag = ""
                                store.pullModel(tag: tag)
                            }
                        if s.model_pull?.running == true {
                            textAction(l.t("取消", "Cancel"), color: c.error) {
                                store.cancelModelPull()
                            }
                        } else {
                            textAction(l.t("下载", "Pull")) {
                                let tag = store.customPullTag
                                store.customPullTag = ""
                                store.pullModel(tag: tag)
                            }
                        }
                    }

                    if let mp = s.model_pull, (mp.running == true || (mp.message_zh?.isEmpty == false)) {
                        VStack(alignment: .leading, spacing: Space.s1) {
                            HStack(spacing: Space.s2) {
                                Text(l.t(mp.message_zh ?? "", mp.message_en ?? ""))
                                    .font(.system(size: 11, weight: .regular))
                                    .foregroundColor(mp.status == "failed" ? c.error : (mp.status == "cancelled" ? c.warning : c.muted))
                                    .fixedSize(horizontal: false, vertical: true)
                                Spacer()
                                if mp.running == true {
                                    textAction(l.t("停止", "Stop"), color: c.error) {
                                        store.cancelModelPull()
                                    }
                                }
                            }
                            if mp.running == true {
                                ProgressView(value: Double(mp.percent ?? 0), total: 100.0)
                                    .tint(c.primary)
                            }
                        }
                    }
                }
                .padding(Space.s3)
                .background(cardBorderBg())
            }
        }
    }

    func cardBorderBg() -> some View {
        let c = store.colors
        return RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
            .strokeBorder(c.line, lineWidth: 1)
    }

    func slotBg() -> some View {
        let c = store.colors
        return RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
            .fill(c.cardFill)
            .overlay(RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous).strokeBorder(c.line, lineWidth: 1))
    }

    func primaryAction(_ title: String, action: @escaping () -> Void) -> some View {
        let c = store.colors
        return Button(action: action) {
            Text(title)
                .font(.system(size: 13, weight: .medium))
                .foregroundColor(c.accentFg)
                .padding(.horizontal, Space.s4)
                .frame(height: Space.s8)
                .background(
                    RoundedRectangle(cornerRadius: Radius.button, style: .continuous)
                        .fill(c.primary)
                )
        }
        .buttonStyle(.plain)
    }

    func textAction(_ title: String, color: Color? = nil, action: @escaping () -> Void) -> some View {
        let c = store.colors
        return Button(action: action) {
            Text(title)
                .font(.system(size: 13, weight: .regular))
                .foregroundColor(color ?? c.primary)
                .padding(.horizontal, Space.s2)
                .frame(height: Space.s8)
        }
        .buttonStyle(.plain)
    }

    func pillAction(_ title: String, accent: Bool, action: @escaping () -> Void) -> some View {
        if accent {
            return AnyView(primaryAction(title, action: action))
        } else {
            return AnyView(textAction(title, action: action))
        }
    }
}

// MARK: - Custom RTX Spark Monochrome Cutaway Core Menu Bar Icon
func makeSparkMenuBarIcon() -> NSImage {
    let img = NSImage(size: NSSize(width: 18, height: 18), flipped: true) { _ in
        NSColor.black.setFill()
        let scale: CGFloat = 18.0 / 256.0
        let cx: CGFloat = 128.0
        let cy: CGFloat = 128.0
        let c30: CGFloat = sqrt(3.0) / 2.0
        let s30: CGFloat = 0.5
        let R: CGFloat = 47.0
        let K: CGFloat = -2.5
        let D: CGFloat = 8.0 // optical-small widened seam for crisp 18x18 rendering
        let rc: CGFloat = 38.0

        func iso(_ a: CGFloat, _ b: CGFloat, _ c: CGFloat) -> CGPoint {
            CGPoint(x: cx + (a - b) * c30, y: cy + (a + b) * s30 - c)
        }
        func fillPoly(_ pts: [CGPoint], dx: CGFloat = 0, dy: CGFloat = 0) {
            let p = NSBezierPath()
            for (idx, pt) in pts.enumerated() {
                let mapped = NSPoint(x: (pt.x + dx) * scale, y: (pt.y + dy) * scale)
                if idx == 0 { p.move(to: mapped) } else { p.line(to: mapped) }
            }
            p.close()
            p.fill()
        }

        // Top cutaway roof
        fillPoly([iso(-R, -R, R), iso(R, -R, R), iso(R, K, R), iso(K, K, R), iso(K, R, R), iso(-R, R, R)],
                 dx: 0, dy: -D)
        // Left cutaway wall
        fillPoly([iso(-R, R, R), iso(K, R, R), iso(K, R, K), iso(R, R, K), iso(R, R, -R), iso(-R, R, -R)],
                 dx: -D * c30, dy: D * s30)
        // Right cutaway wall
        fillPoly([iso(R, -R, R), iso(R, -R, -R), iso(R, R, -R), iso(R, R, K), iso(R, K, K), iso(R, K, R)],
                 dx: D * c30, dy: D * s30)
        // Suspended isometric compute core
        fillPoly([
            CGPoint(x: cx, y: cy - rc),
            CGPoint(x: cx + rc * c30, y: cy - rc * s30),
            CGPoint(x: cx + rc * c30, y: cy + rc * s30),
            CGPoint(x: cx, y: cy + rc),
            CGPoint(x: cx - rc * c30, y: cy + rc * s30),
            CGPoint(x: cx - rc * c30, y: cy - rc * s30),
        ])
        return true
    }
    img.isTemplate = true
    return img
}

// MARK: - Floating Draggable Borderless Liquid Glass Panel
class GlassPanel: NSPanel {
    var allowBackgroundDrag: Bool = true
    var titleBarDragHeight: CGFloat = 0
    override var canBecomeKey: Bool { true }
    override func mouseDown(with event: NSEvent) {
        if allowBackgroundDrag || (titleBarDragHeight > 0 && event.locationInWindow.y >= frame.height - titleBarDragHeight) {
            performDrag(with: event)
        } else {
            super.mouseDown(with: event)
        }
    }
}

// MARK: - App Delegate
@MainActor
class AppController: NSObject, NSApplicationDelegate {
    let store = SparkStore()
    var statusItem: NSStatusItem!
    var compactPanel: GlassPanel?
    var mainPanel: GlassPanel?
    let prefs = UserDefaults.standard

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool {
        false
    }

    func applicationWillTerminate(_ notification: Notification) {
        store.stopDesktopTabAutoRefresh()
        store.stopLiveDesktopStreaming()
        store.stopSSHTunnel()
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        statusItem.button?.image = makeSparkMenuBarIcon()
        statusItem.button?.target = self
        statusItem.button?.action = #selector(openMenu)

        store.onRequestRTXDeploy = { [weak self] prompt, action in
            self?.showDeployToRTXDialog(pendingPrompt: prompt, pendingAction: action)
        }
        store.onOpenDetail = { [weak self] in
            guard let self = self else { return }
            self.ensureMainPanelVisible()
            self.store.setPageExpanded(true)
        }
        store.onMorphMainPanel = { [weak self] expanded, wide in
            self?.morphMainPanel(expanded: expanded, wide: wide)
        }

        // Intercept ⌘V when clipboard contains an image (leaves plain-text paste untouched)
        NSEvent.addLocalMonitorForEvents(matching: .keyDown) { [weak self] event in
            guard let self = self else { return event }
            if event.modifierFlags.contains(.command), event.charactersIgnoringModifiers?.lowercased() == "v" {
                let pb = NSPasteboard.general
                let hasPlainText = (pb.string(forType: .string)?.isEmpty == false)
                if !hasPlainText, self.store.pasteClipboardImage() {
                    return nil
                }
            }
            return event
        }

        ensureMainPanelVisible()
        store.startPolling()
    }

    func makePanel<V: View>(id: String, size: NSSize, offsetY: CGFloat, root: V) -> GlassPanel {
        let frame = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 900)
        let origin = NSPoint(x: frame.maxX - size.width - 24, y: frame.maxY - size.height - offsetY)
        let p = GlassPanel(
            contentRect: NSRect(origin: origin, size: size),
            styleMask: [.borderless, .nonactivatingPanel],
            backing: .buffered, defer: false
        )
        p.isReleasedWhenClosed = false
        p.backgroundColor = .clear
        p.isOpaque = false
        p.hasShadow = true
        p.isMovableByWindowBackground = true
        p.hidesOnDeactivate = false
        p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        p.level = prefs.bool(forKey: "spark_pin") ? .floating : .normal
        let host = NSHostingView(rootView: root)
        host.wantsLayer = true
        host.layer?.backgroundColor = NSColor.clear.cgColor
        host.layer?.cornerRadius = Radius.widget
        host.layer?.cornerCurve = .continuous
        host.layer?.masksToBounds = true
        p.contentView = host
        p.invalidateShadow()
        p.setFrameAutosaveName("RTXSparkPanelV4-\(id)")
        return p
    }

    func morphMainPanel(expanded: Bool, wide: Bool) {
        guard let p = mainPanel else { return }
        p.isMovableByWindowBackground = !expanded
        p.allowBackgroundDrag = !expanded
        p.titleBarDragHeight = expanded ? 64 : 0
        let newSize: NSSize = expanded
            ? (wide ? NSSize(width: 660, height: 640) : NSSize(width: 520, height: 640))
            : NSSize(width: 420, height: 200)
        let vis = (p.screen ?? NSScreen.main)?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 900)
        let cur = p.frame
        let topY = cur.maxY
        let clampedX = min(max(vis.minX + 12, cur.origin.x), max(vis.minX + 12, vis.maxX - newSize.width - 12))
        let clampedY = min(max(vis.minY + 12, topY - newSize.height), max(vis.minY + 12, vis.maxY - newSize.height - 12))
        p.setFrame(NSRect(origin: NSPoint(x: clampedX, y: clampedY), size: newSize), display: true, animate: false)
        p.invalidateShadow()
    }

    func showCompact() {
        if let p = compactPanel {
            p.isVisible ? p.orderOut(nil) : p.orderFrontRegardless()
            return
        }
        let p = makePanel(id: "compact", size: NSSize(width: 200, height: 200), offsetY: 20, root:
            CompactWidgetView(store: store, onOpenDetail: { [weak self] in
                self?.ensureMainPanelVisible()
                self?.store.setPageExpanded(true)
            }, onMenu: { [weak self] in self?.openMenu() })
        )
        compactPanel = p
        p.orderFrontRegardless()
    }

    func ensureMainPanelVisible() {
        if let p = mainPanel {
            p.orderFrontRegardless()
            if store.isPageExpanded && store.activeTab == 1 {
                store.syncDesktopAutoRefresh()
            }
            return
        }
        let sz = store.isPageExpanded
            ? (store.isWideDrawer ? NSSize(width: 660, height: 640) : NSSize(width: 520, height: 640))
            : NSSize(width: 420, height: 200)
        let p = makePanel(id: "main", size: sz, offsetY: 24, root:
            UnifiedSparkWindowView(
                store: store,
                onHide: { [weak self] in
                    self?.store.stopDesktopTabAutoRefresh()
                    self?.store.stopLiveDesktopStreaming()
                    self?.mainPanel?.orderOut(nil)
                },
                onShowCompact: { [weak self] in
                    self?.store.stopDesktopTabAutoRefresh()
                    self?.store.stopLiveDesktopStreaming()
                    self?.mainPanel?.orderOut(nil)
                    self?.showCompact()
                },
                onMenu: { [weak self] in self?.openMenu() }
            )
        )
        p.isMovableByWindowBackground = !store.isPageExpanded
        p.allowBackgroundDrag = !store.isPageExpanded
        p.titleBarDragHeight = store.isPageExpanded ? 64 : 0
        mainPanel = p
        p.orderFrontRegardless()
    }

    func showExpanded() {
        if let p = mainPanel {
            if p.isVisible && !store.isPageExpanded {
                store.stopDesktopTabAutoRefresh()
                p.orderOut(nil)
            } else {
                p.orderFrontRegardless()
                store.setPageExpanded(false)
            }
            return
        }
        ensureMainPanelVisible()
    }

    func toggleDetail() {
        ensureMainPanelVisible()
        store.setPageExpanded(!store.isPageExpanded)
    }

    @objc func openMenu() {
        let l = store.l10n
        let m = NSMenu()
        let stateLabel = store.displayState.label(l)
        let connSuffix: String = {
            if store.useDemoMode { return l.t(" · 演示", " · Demo") }
            if store.connectionMode == .sshTunnel { return l.t(" · SSH 隧道", " · SSH Tunnel") }
            return ""
        }()
        let statusRow = m.addItem(withTitle: l.t("状态：\(stateLabel)\(connSuffix)", "Status: \(stateLabel)\(connSuffix)"), action: nil, keyEquivalent: "")
        statusRow.isEnabled = false
        m.addItem(.separator())

        func add(_ title: String, _ tag: Int, _ on: Bool = false) {
            let item = m.addItem(withTitle: title, action: #selector(handleMenu(_:)), keyEquivalent: "")
            item.target = self
            item.tag = tag
            item.state = on ? .on : .off
        }

        add(l.t("1:1 小组件", "1:1 Compact Widget"), 1, compactPanel?.isVisible == true)
        add(l.t("2:1 小组件", "2:1 Widget"), 2, mainPanel?.isVisible == true && !store.isPageExpanded)
        add(l.t("控制台（对话 / 桌面 / 模型）", "Console (Chat / Desktop / Models)"), 3, mainPanel?.isVisible == true && store.isPageExpanded)
        m.addItem(.separator())

        add(l.t("连接地址与 SSH 隧道…", "Connection & SSH Tunnel…"), 12)
        add(l.t("立即刷新", "Refresh Now"), 6)
        add(l.t("保持置顶", "Keep on Top"), 4, prefs.bool(forKey: "spark_pin"))
        m.addItem(.separator())

        // Language
        add("简体中文", 10, store.lang == .zh)
        add("English", 11, store.lang == .en)
        m.addItem(.separator())

        // Appearance: Light / Dark
        add(l.t("外观：浅色", "Appearance: Light"), 15, store.theme == .light)
        add(l.t("外观：深色", "Appearance: Dark"), 16, store.theme == .dark)
        m.addItem(.separator())

        // Chat font size (affects chat body only)
        add(l.t("字号：小 (12 pt)", "Text Size: Small (12 pt)"), 21, Int(round(store.chatFontSize)) == 12)
        add(l.t("字号：默认 (13 pt)", "Text Size: Default (13 pt)"), 22, Int(round(store.chatFontSize)) == 13)
        add(l.t("字号：大 (15 pt)", "Text Size: Large (15 pt)"), 23, Int(round(store.chatFontSize)) == 15)
        add(l.t("字号：特大 (17 pt)", "Text Size: Extra Large (17 pt)"), 24, Int(round(store.chatFontSize)) >= 17)
        m.addItem(.separator())

        // Experimental features toggle (default OFF)
        add(l.t("实验功能", "Experimental Features"), 17, store.experimentalFeaturesEnabled)
        add(l.t("部署服务到 RTX…", "Deploy Daemon to RTX…"), 14)
        add(l.t("演示模式", "Demo Mode"), 13, store.useDemoMode)
        m.addItem(.separator())
        add(l.t("退出 RTX Spark", "Quit RTX Spark"), 99)
        m.popUp(positioning: nil, at: NSEvent.mouseLocation, in: nil)
    }

    @objc func handleMenu(_ sender: NSMenuItem) {
        switch sender.tag {
        case 1: showCompact()
        case 2: showExpanded()
        case 3: toggleDetail()
        case 4:
            let pin = !prefs.bool(forKey: "spark_pin")
            prefs.set(pin, forKey: "spark_pin")
            [compactPanel, mainPanel].forEach { $0?.level = pin ? .floating : .normal }
        case 5: store.probeTTFT()
        case 6: store.reconnectNow()
        case 10: store.setLanguage(.zh)
        case 11: store.setLanguage(.en)
        case 15: store.setTheme(.light)
        case 16: store.setTheme(.dark)
        case 21: store.setChatFontSize(12)
        case 22: store.setChatFontSize(13)
        case 23: store.setChatFontSize(15)
        case 24: store.setChatFontSize(17)
        case 17:
            store.experimentalFeaturesEnabled.toggle()
        case 12: showConnectionDialog()
        case 14: showDeployToRTXDialog(pendingPrompt: nil, pendingAction: nil)
        case 13:
            store.useDemoMode.toggle()
            if store.useDemoMode {
                store.stopSSHTunnel()
            } else if store.connectionMode == .sshTunnel {
                store.startSSHTunnel()
            }
            store.refreshNow()
        default:
            store.stopDesktopTabAutoRefresh()
            store.stopLiveDesktopStreaming()
            store.stopSSHTunnel()
            NSApp.terminate(nil)
        }
    }

    func showConnectionDialog() {
        let l = store.l10n
        let alert = NSAlert()
        alert.messageText = l.t("连接设置", "Connection Settings")
        alert.informativeText = l.t(
            "可选择直连地址，或通过 SSH 隧道将本地 17860 端口转发到 RTX 的 127.0.0.1:7860。两种方式均携带访问令牌。",
            "Connect via Direct URL or SSH Tunnel (forwards local 17860 to RTX 127.0.0.1:7860). Bearer token is sent in both modes."
        )

        let stack = NSStackView(frame: NSRect(x: 0, y: 0, width: 340, height: 224))
        stack.orientation = .vertical
        stack.alignment = .leading
        stack.spacing = 8

        let modeControl = NSSegmentedControl(
            labels: [l.t("直连地址", "Direct URL"), l.t("SSH 隧道", "SSH Tunnel")],
            trackingMode: .selectOne,
            target: nil,
            action: nil
        )
        modeControl.selectedSegment = (store.connectionMode == .sshTunnel) ? 1 : 0
        modeControl.frame.size.width = 340

        let directLabel = NSTextField(labelWithString: l.t("直连地址", "Direct URL"))
        directLabel.font = NSFont.systemFont(ofSize: 11)
        let urlField = NSTextField(string: store.baseURL)
        urlField.placeholderString = "http://100.x.x.x:7860"
        urlField.frame.size.width = 340

        let sshLabel = NSTextField(labelWithString: l.t("SSH 隧道（user@host 与密钥路径）", "SSH Tunnel (user@host & key path)"))
        sshLabel.font = NSFont.systemFont(ofSize: 11)
        let sshTargetField = NSTextField(string: store.sshTunnelTarget)
        sshTargetField.placeholderString = l.t("user@192.168.x.x（可选 :端口）", "user@192.168.x.x (optional :port)")
        sshTargetField.frame.size.width = 340

        let sshKeyField = NSTextField(string: store.sshTunnelKey)
        sshKeyField.placeholderString = l.t("SSH 密钥路径（如 ~/.ssh/id_ed25519）", "SSH key path (e.g. ~/.ssh/id_ed25519)")
        sshKeyField.frame.size.width = 340

        let tokenLabel = NSTextField(labelWithString: l.t("访问令牌（Bearer Token）", "Bearer Token"))
        tokenLabel.font = NSFont.systemFont(ofSize: 11)
        let tokenField = NSSecureTextField(string: store.token)
        tokenField.placeholderString = l.t("访问令牌（可选）", "Bearer Token (optional)")
        tokenField.frame.size.width = 340

        let fields: [NSView] = [modeControl, directLabel, urlField, sshLabel, sshTargetField, sshKeyField, tokenLabel, tokenField]
        for v in fields {
            v.translatesAutoresizingMaskIntoConstraints = false
            v.widthAnchor.constraint(equalToConstant: 340).isActive = true
            stack.addArrangedSubview(v)
        }
        alert.accessoryView = stack
        alert.addButton(withTitle: l.t("保存并连接", "Save & Connect"))
        alert.addButton(withTitle: l.t("取消", "Cancel"))
        NSApp.activate(ignoringOtherApps: true)
        if alert.runModal() == .alertFirstButtonReturn {
            if modeControl.selectedSegment == 1 {
                var rawTarget = sshTargetField.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
                var port = store.sshTunnelPort
                if let colonIdx = rawTarget.lastIndex(of: ":"),
                   let parsedPort = Int(rawTarget[rawTarget.index(after: colonIdx)...]),
                   (1...65535).contains(parsedPort) {
                    port = parsedPort
                    rawTarget = String(rawTarget[..<colonIdx])
                }
                store.updateSSHTunnelConnection(
                    target: rawTarget,
                    keyPath: sshKeyField.stringValue,
                    port: port,
                    token: tokenField.stringValue
                )
            } else {
                store.updateConnection(url: urlField.stringValue, token: tokenField.stringValue)
            }
        }
    }

    func showDeployToRTXDialog(pendingPrompt: String?, pendingAction: String?) {
        let l = store.l10n
        let alert = NSAlert()
        alert.messageText = l.t("首次执行 · 部署并连接 RTX", "First Command · Deploy & Connect RTX")
        let pendingHint: String = {
            if let p = pendingPrompt, !p.isEmpty {
                return l.t("部署连通后将自动执行：「\(p)」\n", "Will automatically run: \"\(p)\"\n")
            }
            if pendingAction == "screenshot" {
                return l.t("部署连通后将自动获取 RTX 桌面画面。\n", "Will automatically capture live RTX desktop screenshot.\n")
            }
            return ""
        }()
        alert.informativeText = pendingHint + l.t(
            "一次性通过 SSH 部署 RTX 服务（自动配置随机 Token 与登录启动，密码仅在内存中使用不落盘）。",
            "One-time SSH bootstrap to install & start the RTX daemon (random Bearer token, logon startup; password is never stored)."
        )

        let stack = NSStackView(frame: NSRect(x: 0, y: 0, width: 340, height: 152))
        stack.orientation = .vertical
        stack.alignment = .leading
        stack.spacing = 8

        let defaultTarget = store.summary.ssh_target ?? prefs.string(forKey: "spark_last_ssh_target") ?? ""
        let targetField = NSTextField(string: defaultTarget)
        targetField.placeholderString = l.t("RTX SSH 地址（如 user@192.168.x.x）", "RTX SSH target (e.g. user@192.168.x.x)")

        let passField = NSSecureTextField(string: "")
        passField.placeholderString = l.t("Windows 登录密码（已配密钥可留空）", "Windows login password (blank if key-based)")

        let rootsField = NSTextField(string: prefs.string(forKey: "spark_last_media_roots") ?? "")
        rootsField.placeholderString = l.t("授权素材目录（可选，逗号分隔，如 D:\\Media）", "Media roots (optional, comma-separated, e.g. D:\\Media)")

        let lanCheckbox = NSButton(
            checkboxWithTitle: l.t("允许手机在局域网访问", "Allow phone access on LAN"),
            target: nil,
            action: nil
        )
        lanCheckbox.state = .off

        let lanHint = NSTextField(labelWithString: l.t("仅在可信网络中使用", "Use on trusted networks only"))
        lanHint.font = NSFont.systemFont(ofSize: 11)
        lanHint.textColor = .secondaryLabelColor

        let lanGroup = NSStackView(views: [lanCheckbox, lanHint])
        lanGroup.orientation = .vertical
        lanGroup.alignment = .leading
        lanGroup.spacing = 4

        for field in [targetField, passField, rootsField] {
            field.translatesAutoresizingMaskIntoConstraints = false
            field.widthAnchor.constraint(equalToConstant: 340).isActive = true
            stack.addArrangedSubview(field)
        }
        stack.addArrangedSubview(lanGroup)
        alert.accessoryView = stack

        let primaryTitle = (pendingPrompt != nil || pendingAction != nil)
            ? l.t("部署并执行", "Deploy & Run")
            : l.t("部署并连接", "Deploy & Connect")
        alert.addButton(withTitle: primaryTitle)
        alert.addButton(withTitle: l.t("取消", "Cancel"))
        alert.window.initialFirstResponder = defaultTarget.isEmpty ? targetField : passField
        NSApp.activate(ignoringOtherApps: true)

        if alert.runModal() == .alertFirstButtonReturn {
            let rootsRaw = rootsField.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
            prefs.set(rootsRaw, forKey: "spark_last_media_roots")
            let roots = rootsRaw
                .split(whereSeparator: { $0 == "," || $0 == "，" || $0 == ";" })
                .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
                .filter { !$0.isEmpty }
            store.deployToRTXAndRun(
                target: targetField.stringValue,
                password: passField.stringValue,
                mediaRoots: roots,
                enableLan: lanCheckbox.state == .on,
                pendingPrompt: pendingPrompt,
                pendingAction: pendingAction
            )
        }
    }
}

// MARK: - Headless Bilingual Screenshot Generator (--render-screenshots <dir>)
@MainActor
func renderBilingualShowcase(to dir: String) {
    for lang in [AppLang.zh, AppLang.en] {
        let demo = SparkSummary.builtInDemo()

        let runningStore: SparkStore = {
            let st = SparkStore()
            st.lang = lang
            st.theme = .light
            st.useDemoMode = true
            st.summary = SparkSummary(
                version: demo.version, device_name: demo.device_name, demo_mode: true,
                collector_mode: "demo", runtime_mode: "demo", collector_online: true, collector_error: nil,
                ssh_target: nil, execution_enabled: true, capabilities: nil,
                node_state: "running",
                headline_zh: "在 D:\\Media 里找「海边日落」，已找到 2 个",
                headline_en: "Found 2 clips for \"beach sunset\" in D:\\Media",
                sample_interval_sec: 30, sampled_at: "14:46",
                current: demo.current, peaks: demo.peaks, waveform: demo.waveform,
                primary_task: nil, running_task_count: 1,
                pending_access_count: 0, pending_access: [], active_access: [],
                virtual_desktop: demo.virtual_desktop, inference: demo.inference,
                self_check: demo.self_check, model_pull: nil, model_org: nil, stress_state: nil,
                memory: demo.memory, chat_history: [],
                external_processes: []
            )
            return st
        }()

        let offlineStore: SparkStore = {
            let st = SparkStore()
            st.lang = lang
            st.theme = .light
            st.useDemoMode = false
            st.connected = false
            st.summary = .offlinePlaceholder(
                zh: "连不上 192.168.x.x:7860，上次在线 14:02",
                en: "Cannot reach 192.168.x.x:7860, last seen 14:02"
            )
            return st
        }()

        let consoleTasks: [ManagedTask] = [
            ManagedTask(
                id: "showcase_disk",
                type: "shell_exec",
                title_zh: "查看 RTX 磁盘空间",
                title_en: "Check RTX disk space",
                status: "completed",
                parser_tier: "rule_template",
                command_plan: CommandPlan(
                    natural_language: "查看 RTX 磁盘空间",
                    parser_tier: "rule_template",
                    intermediate_command: "Get-PSDrive -PSProvider FileSystem",
                    risk_level: "read_only",
                    channel: "local_windows",
                    execution: CommandExecution(status: "completed", exit_code: 0, duration_ms: 120, artifact_url: nil, output: "C: 182 GB free / D: 640 GB free")
                ),
                step_index: 1,
                step_total: 1,
                step_label_zh: "C 盘可用 182 GB，D 盘可用 640 GB。",
                step_label_en: "C: 182 GB free, D: 640 GB free.",
                reply: nil, reply_partial: nil, reply_model: nil, results: nil
            ),
            ManagedTask(
                id: "showcase_desktop",
                type: "desktop_screenshot",
                title_zh: "截一张 RTX 桌面",
                title_en: "Capture RTX desktop",
                status: "blocked",
                parser_tier: "rule_template",
                command_plan: nil,
                step_index: 1,
                step_total: 1,
                step_label_zh: "Windows 用户会话已锁屏，当前无法截取桌面画面。",
                step_label_en: "Windows user session is locked; desktop capture is unavailable.",
                reply: nil, reply_partial: nil, reply_model: nil, results: nil
            ),
        ]

        let consoleStore: SparkStore = {
            let st = SparkStore()
            st.lang = lang
            st.theme = .light
            st.useDemoMode = true
            st.activeTab = 0
            st.inventory = .demoInventory()
            let chat: [ChatMessageItem] = lang == .zh
                ? [
                    ChatMessageItem(id: "sc_u1", role: "user", content: "现在显存和温度怎么样，适合跑哪个模型？", model_name: nil, ttft_ms: nil, tokens_per_sec: nil, attachments: [], created_at: "14:45", route_trace: nil),
                    ChatMessageItem(id: "sc_a1", role: "assistant", content: "当前显存 14.2/48 GB、温度 72°C，负载正常。日常对话和看图可以直接用 qwen4:14b。", model_name: "qwen4:14b-q4_K_M", ttft_ms: 184, tokens_per_sec: 68.4, attachments: [], created_at: "14:45", route_trace: nil),
                ]
                : [
                    ChatMessageItem(id: "sc_u1", role: "user", content: "How are VRAM and temperature looking? Which model fits?", model_name: nil, ttft_ms: nil, tokens_per_sec: nil, attachments: [], created_at: "14:45", route_trace: nil),
                    ChatMessageItem(id: "sc_a1", role: "assistant", content: "VRAM is 14.2/48 GB at 72°C under load. Use qwen4:14b for daily chat and vision tasks.", model_name: "qwen4:14b-q4_K_M", ttft_ms: 184, tokens_per_sec: 68.4, attachments: [], created_at: "14:45", route_trace: nil),
                ]
            st.summary = SparkSummary(
                version: demo.version, device_name: demo.device_name, demo_mode: true,
                collector_mode: "demo", runtime_mode: "demo", collector_online: true, collector_error: nil,
                ssh_target: nil, execution_enabled: true,
                capabilities: [
                    "desktop_screenshot": CapabilityItem(
                        available: false,
                        via: "local_windows",
                        reason_zh: "Windows 用户会话已锁屏，当前无法截取桌面画面。",
                        reason_en: "Windows user session is locked; desktop capture is unavailable."
                    )
                ],
                node_state: "running", headline_zh: demo.headline_zh, headline_en: demo.headline_en,
                sample_interval_sec: 30, sampled_at: "14:46",
                current: CurrentSample(hhmm: "14:46", power_w: 118.0, temp_c: 72, gpu_util: 96, vram_used_gb: 14.2, vram_total_gb: 48, is_peak: true),
                peaks: demo.peaks, waveform: demo.waveform,
                primary_task: consoleTasks.first, running_task_count: 0,
                pending_access_count: 0, pending_access: [], active_access: [],
                virtual_desktop: demo.virtual_desktop, inference: demo.inference,
                self_check: demo.self_check, model_pull: nil, model_org: nil,
                stress_state: StressState(active: true, phase: "verified", mode: "dual", target_name: "CPU+GPU", started_at: "14:40", max_temp_c: 88.0, verify_note_zh: nil, verify_note_en: nil, last_error: nil),
                memory: demo.memory, chat_history: chat,
                external_processes: []
            )
            return st
        }()

        let showcase = HStack(alignment: .top, spacing: Space.s5) {
            VStack(alignment: .leading, spacing: Space.s5) {
                ExpandedWidgetView(store: runningStore, useLiveBlur: false, onOpenDetail: {}, onMenu: {})
                ExpandedWidgetView(store: offlineStore, useLiveBlur: false, onOpenDetail: {}, onMenu: {})
            }
            DetailDrawerView(
                store: consoleStore,
                useLiveBlur: false,
                showcase: true,
                showcaseTasks: consoleTasks,
                onClose: {},
                onMenu: {}
            )
        }
        .padding(Space.s6)
        .background(
            LinearGradient(
                colors: [Color(hex: 0xE2E8F0), Color(hex: 0xEDF2F7), Color(hex: 0xF8FAFC), Color(hex: 0xE0F2FE)],
                startPoint: .topLeading, endPoint: .bottomTrailing
            )
            .overlay(
                RadialGradient(
                    colors: [Color(hex: 0x0A84FF).opacity(0.10), .clear],
                    center: UnitPoint(x: 0.78, y: 0.85), startRadius: 20, endRadius: 540
                )
            )
        )

        let renderer = ImageRenderer(content: showcase)
        renderer.scale = 2.0
        guard let cg = renderer.cgImage else { exit(1) }
        let rep = NSBitmapImageRep(cgImage: cg)
        let data = rep.representation(using: .png, properties: [:])!
        let out = "\(dir)/rtx-spark-v2-\(lang.rawValue).png"
        try! data.write(to: URL(fileURLWithPath: out))
        print("Rendered \(out) (\(cg.width)x\(cg.height))")
    }
}

// MARK: - Entrypoint
signal(SIGPIPE, SIG_IGN)
let args = CommandLine.arguments
if let idx = args.firstIndex(of: "--render-screenshots"), idx + 1 < args.count {
    let app = NSApplication.shared
    app.setActivationPolicy(.prohibited)
    MainActor.assumeIsolated {
        renderBilingualShowcase(to: args[idx + 1])
    }
} else {
    MainActor.assumeIsolated {
        let app = NSApplication.shared
        let delegate = AppController()
        app.setActivationPolicy(.accessory)
        app.delegate = delegate
        app.run()
    }
}
