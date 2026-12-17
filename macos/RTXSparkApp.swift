import SwiftUI
import AppKit
import Darwin
import UniformTypeIdentifiers

// MARK: - DESIGN.md 4px Gestalt Token System
enum Space {
    static let s1: CGFloat = 4   // atomic pair
    static let s2: CGFloat = 8   // intra-group
    static let s3: CGFloat = 12  // sibling / input paddingX
    static let s4: CGFloat = 16  // card padding / cross-block
    static let s5: CGFloat = 20  // inter-card gap (> s4)
    static let s6: CGFloat = 24  // drawer section gap
}

enum Radius {
    static let segment: CGFloat = 4
    static let chip: CGFloat = 8
    static let nestedSlot: CGFloat = 12 // 32 - 20 = 12 exact concentric
    static let drawer: CGFloat = 32
    static let widget: CGFloat = 32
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

struct SparkColors {
    let isDark: Bool
    var primary: Color { isDark ? Color(hex: 0x5AC8FA) : Color(hex: 0x0284C7) }
    var primaryBright: Color { isDark ? Color(hex: 0xA5ECFF) : Color(hex: 0x0369A1) }
    var accentFg: Color { isDark ? Color(hex: 0x0B1220) : Color.white }
    var warning: Color { isDark ? Color(hex: 0xFBBF24) : Color(hex: 0xB45309) }
    var warningBadgeFill: Color { isDark ? Color(hex: 0xFBBF24) : Color(hex: 0xFEF3C7) }
    var warningBadgeFg: Color { isDark ? Color(hex: 0x1C1304) : Color(hex: 0x92400E) }
    var error: Color { isDark ? Color(hex: 0xF87171) : Color(hex: 0xDC2626) }
    var success: Color { isDark ? Color(hex: 0x4ADE80) : Color(hex: 0x16A34A) }
    var ink: Color { isDark ? Color.white.opacity(0.98) : Color(hex: 0x0F172A) }
    var body: Color { isDark ? Color.white.opacity(0.90) : Color(hex: 0x334155) }
    var muted: Color { isDark ? Color.white.opacity(0.76) : Color(hex: 0x64748B) }
    var disabled: Color { isDark ? Color.white.opacity(0.56) : Color(hex: 0x94A3B8) }
    var slotFill: Color { isDark ? Color.white.opacity(0.07) : Color(hex: 0xF1F5F9).opacity(0.92) }
    var slotBorder: Color { isDark ? Color.white.opacity(0.20) : Color(hex: 0xE2E8F0) }
    var subCardFill: Color { isDark ? Color.black.opacity(0.24) : Color.white.opacity(0.96) }
    var subCardBorder: Color { isDark ? Color.white.opacity(0.14) : Color(hex: 0xE2E8F0) }
    var pillFill: Color { isDark ? Color.white.opacity(0.14) : Color(hex: 0xE2E8F0).opacity(0.88) }
    var pillSubtleFill: Color { isDark ? Color.black.opacity(0.28) : Color(hex: 0xE2E8F0).opacity(0.78) }
    var tabActiveFill: Color { isDark ? Color.white.opacity(0.20) : Color.white }
    var tabInactiveFill: Color { isDark ? Color.white.opacity(0.07) : Color(hex: 0xE2E8F0).opacity(0.58) }
    var userBubbleFill: Color { isDark ? Color(hex: 0x5AC8FA).opacity(0.24) : Color(hex: 0xE0F2FE) }
    var userBubbleBorder: Color { isDark ? Color(hex: 0x5AC8FA).opacity(0.45) : Color(hex: 0x7DD3FC) }
    var userBubbleText: Color { isDark ? Color.white : Color(hex: 0x0C4A6E) }
    var assistantBubbleFill: Color { isDark ? Color.black.opacity(0.34) : Color.white }
    var assistantBubbleBorder: Color { isDark ? Color.white.opacity(0.18) : Color(hex: 0xE2E8F0) }
    var composerFill: Color { isDark ? Color.black.opacity(0.32) : Color.white }
    var composerBorder: Color { isDark ? Color.white.opacity(0.24) : Color(hex: 0xCBD5E1) }
    var codeFill: Color { isDark ? Color.black.opacity(0.28) : Color(hex: 0xF1F5F9) }
    var barTrack: Color { isDark ? Color.white.opacity(0.18) : Color(hex: 0xCBD5E1).opacity(0.65) }
    var barIdle: Color { isDark ? Color.white.opacity(0.26) : Color(hex: 0x94A3B8).opacity(0.55) }
    var glyphIdle: Color { isDark ? Color.white.opacity(0.84) : Color(hex: 0x334155) }
    var shimmerPeak: Color { isDark ? Color.white : Color(hex: 0x0284C7) }
}

enum Palette {
    static let primary = Color(hex: 0x5AC8FA)
    static let primaryBright = Color(hex: 0xA5ECFF)
    static let warning = Color(hex: 0xFBBF24)
    static let error = Color(hex: 0xF87171)
    static let ink = Color.white.opacity(0.98)
    static let body = Color.white.opacity(0.92)
    static let muted = Color.white.opacity(0.78)
    static let disabled = Color.white.opacity(0.56)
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

struct CommandPlan: Decodable {
    let natural_language: String
    let parser_tier: String
    let intermediate_command: String
    let risk_level: String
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
}

struct DesktopScreenshotMeta: Decodable {
    let id: String
    let url: String
    let resolution: String
    let captured_at: String
    let source: String?
}

struct VirtualDesktopInfo: Decodable {
    let display_ready: Bool
    let driver: String
    let resolution: String
    let session_state: String
    let session_locked: Bool?
    let todesk_standby: Bool?
    let rdp_ready: Bool?
    let arch: String?
    let remote_control_active: Bool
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
    let mode: String?
    let target_name: String?
    let started_at: String?
    let max_temp_c: Double?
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
    let collector_online: Bool?
    let collector_error: String?
    let ssh_target: String?
    let execution_enabled: Bool?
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
            version: "1.1.0",
            device_name: "RTX Spark",
            demo_mode: true,
            collector_mode: "demo",
            collector_online: true,
            collector_error: nil,
            ssh_target: nil,
            execution_enabled: true,
            node_state: "running",
            headline_zh: "定位本地视频片段",
            headline_en: "Locate local video clips",
            sample_interval_sec: 30,
            sampled_at: "14:46",
            current: CurrentSample(hhmm: "14:46", power_w: 74.4, temp_c: 67, gpu_util: 96, vram_used_gb: 14.2, vram_total_gb: 48, is_peak: false),
            peaks: PeakSummary(power_w: 138, power_at: "14:20", temp_c: 76, temp_at: "14:20", vram_used_gb: 14.6, threshold_w: 95, is_peak_active: false),
            waveform: wf,
            primary_task: ManagedTask(
                id: "tsk_demo01",
                type: "media_search",
                title_zh: "定位本地视频片段",
                title_en: "Locate local video clips",
                status: "running",
                parser_tier: "local_llm_fallback",
                command_plan: CommandPlan(
                    natural_language: "用 Qwen4 按本地索引和字幕定位 11 月演讲视频片段",
                    parser_tier: "local_llm_fallback",
                    intermediate_command: "ssh rtx-spark \"spark-exec local-find --model qwen4 --mode index-only\"",
                    risk_level: "read_only",
                    execution: nil
                ),
                step_index: 3,
                step_total: 5,
                step_label_zh: "Qwen4 查索引与字幕 · 零额外缓存",
                step_label_en: "Qwen4 local index · zero extra cache",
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
                        match_reason_zh: "Qwen4 命中索引与字幕（相机原片 · 原始环境声）",
                        match_reason_en: "Qwen4 matched index & captions (camera original)"
                    ),
                    TaskResultItem(
                        id: "res_02",
                        filename: "Keynote_Cut_v3_Subtitled.mp4",
                        path: "D:\\Exports\\2026-11\\Keynote_Cut_v3_Subtitled.mp4",
                        timecode: "00:00:38 - 00:00:48",
                        confidence: 0.89,
                        is_camera_original: false,
                        match_reason_zh: "内容命中，检测到烧录字幕（疑似剪辑成片）",
                        match_reason_en: "Content match, burned-in captions (edited cut)"
                    ),
                ]
            ),
            running_task_count: 1,
            pending_access_count: 1,
            pending_access: [
                AccessRequestItem(
                    id: "acc_demo01",
                    tool: "ToDesk",
                    requester: "剪辑协作机 (Studio-Mac)",
                    requester_en: "Edit Collaborator (Studio-Mac)",
                    reason_zh: "需要通过 ToDesk 核对虚拟桌面中的素材盘映射",
                    reason_en: "Requests ToDesk access to verify media mount on virtual desktop",
                    status: "pending",
                    ttl_minutes: 30,
                    expires_at: nil,
                    auto_approved: false
                )
            ],
            active_access: [],
            virtual_desktop: VirtualDesktopInfo(
                display_ready: true,
                driver: "Parsec VDD (Headless)",
                resolution: "1920x1080@60Hz",
                session_state: "headless_ready",
                session_locked: false,
                todesk_standby: false,
                rdp_ready: true,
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
                diagnosis_zh: "qwen4:14b-q4_K_M · 在均值范围内，无需关注（首字 184 ms ≈ 均值 192 ms）",
                diagnosis_en: "qwen4:14b-q4_K_M · Within baseline, no action needed (184 ms ≈ avg 192 ms)",
                recommendation_zh: "本次与上次运行波动在正常区间，可由智能体自动选模或在下方手动指定。",
                recommendation_en: "Run-to-run variance is normal; agent auto-selects or pick manually below."
            ),
            self_check: SelfCheckState(
                running: false, mode: "static", checked_at: "14:46", total: 3, done: 3, current_model: nil,
                summary_zh: "共检测到 3 个模型：2 个可运行，1 个支持看图",
                summary_en: "3 models detected: 2 runnable, 1 vision-capable",
                results: []
            ),
            model_pull: nil,
            model_org: nil,
            stress_state: StressState(active: false, mode: nil, target_name: nil, started_at: nil, max_temp_c: 88.0),
            memory: MemorySummary(alias_count: 0, chat_turns: 1, aliases: [:]),
            chat_history: [
                ChatMessageItem(id: "demo_u1", role: "user", content: "现在显存和温度怎么样，适合跑哪个模型？", model_name: nil, ttft_ms: nil, tokens_per_sec: nil, attachments: [], created_at: "14:45", route_trace: nil),
                ChatMessageItem(id: "demo_a1", role: "assistant", content: "当前显存 14.2/48 GB、温度 67°C，运行稳定。可直接用 qwen4 或 qwen3.8 处理对话与看图任务。", model_name: "qwen4:14b-q4_K_M", ttft_ms: 184, tokens_per_sec: 68.4, attachments: [], created_at: "14:45", route_trace: "① Hunyuan-1.8B 280ms → ② Qwen4-14B"),
            ],
            external_processes: [
                ExternalProcessItem(name: "ollama", pid: 21420, ram_mb: 18)
            ]
        )
    }

    static func offlinePlaceholder(zh: String = "等待连接本地服务", en: String = "Connecting to daemon…") -> SparkSummary {
        SparkSummary(
            version: "1.6.0",
            device_name: "RTX Spark",
            demo_mode: false,
            collector_mode: "offline",
            collector_online: false,
            collector_error: en,
            ssh_target: nil,
            execution_enabled: false,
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
    @Published var chatFontSize: CGFloat = 15.0
    @Published var activeTab: Int = 0
    @Published var liveDesktopStreaming: Bool = false
    @Published var vdeskClickMode: String = "click"
    @Published var vdeskTypeText: String = ""
    @Published var vdeskStatusNote: String? = nil
    @Published var lastClickNormPoint: CGPoint? = nil

    @Published var baseURL: String
    @Published var token: String

    var onRequestRTXDeploy: ((String?, String?) -> Void)?
    var onOpenDetail: (() -> Void)?
    var onMorphMainPanel: ((Bool, Bool) -> Void)?

    private var lastLoadedArtifactURL: String? = nil
    private var activeTaskPollTask: Task<Void, Never>? = nil
    private var liveDesktopTask: Task<Void, Never>? = nil
    private var timer: Timer?
    private let prefs = UserDefaults.standard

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
            self.theme = .light // Clean luminous white default (1-click toggle to dark)
        }
        self.baseURL = prefs.string(forKey: "spark_url") ?? "http://127.0.0.1:7860"
        self.token = prefs.string(forKey: "spark_token") ?? ""
        let savedFont = prefs.double(forKey: "spark_chat_font")
        if savedFont >= 12.0 && savedFont <= 22.0 {
            self.chatFontSize = CGFloat(savedFont)
        }
    }

    func adjustChatFont(_ delta: CGFloat) {
        chatFontSize = min(20.0, max(13.0, chatFontSize + delta))
        prefs.set(Double(chatFontSize), forKey: "spark_chat_font")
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
        self.baseURL = url.trimmingCharacters(in: .whitespacesAndNewlines).trimmingCharacters(in: CharacterSet(charactersIn: "/"))
        self.token = token.trimmingCharacters(in: .whitespacesAndNewlines)
        prefs.set(self.baseURL, forKey: "spark_url")
        prefs.set(self.token, forKey: "spark_token")
        useDemoMode = false
        startPolling()
    }

    func startPolling() {
        timer?.invalidate()
        refreshNow()
        // Calm 30-second background cadence (no noisy 1s/5s churn)
        timer = Timer.scheduledTimer(withTimeInterval: 30, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.refreshNow() }
        }
    }

    private func makeRequest(_ path: String, method: String = "GET", body: [String: Any]? = nil, timeout: TimeInterval = 6) -> URLRequest? {
        guard let url = URL(string: "\(baseURL)\(path)") else { return nil }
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
        guard var comps = URLComponents(string: "\(baseURL)\(path)") else { return nil }
        comps.queryItems = queryItems
        guard let url = comps.url else { return nil }
        var req = URLRequest(url: url, timeoutInterval: timeout)
        req.httpMethod = "GET"
        if !token.isEmpty {
            req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        return req
    }

    func refreshNow() {
        if useDemoMode {
            connected = false
            summary = .builtInDemo()
            inventory = .demoInventory()
            return
        }
        guard let req = makeRequest("/v1/summary") else { return }
        Task {
            do {
                let (data, resp) = try await URLSession.shared.data(for: req)
                guard let http = resp as? HTTPURLResponse, http.statusCode == 200 else {
                    self.connected = false
                    self.summary = .offlinePlaceholder(zh: "服务返回异常", en: "Daemon returned error")
                    return
                }
                let decoded = try JSONDecoder().decode(SparkSummary.self, from: data)
                self.summary = decoded
                self.connected = true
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
                self.summary = .offlinePlaceholder(zh: "未连接到监测服务", en: "Daemon unreachable")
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
        }
        onMorphMainPanel?(isPageExpanded, isWideDrawer)
    }

    func toggleWideDrawer() {
        isWideDrawer.toggle()
        onMorphMainPanel?(isPageExpanded, isWideDrawer)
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
        if !connected || useDemoMode {
            // Render a crisp demo frame preview when offline/demo
            if !silent {
                showToast(l10n.t("演示模式：点击画面可测试坐标操控", "Demo mode: click stage to test remote input"))
            }
            return
        }
        if needsRTXDeploy {
            if !silent { onRequestRTXDeploy?(nil, "screenshot") }
            return
        }
        guard let req = makeRequest("/v1/virtual-desktop/frame?w=960&q=72", method: "GET", timeout: 8) else { return }
        guard let (data, resp) = try? await URLSession.shared.data(for: req),
              let http = resp as? HTTPURLResponse else {
            if !silent { showToast(l10n.t("获取实时画面失败", "Failed to fetch live frame")) }
            return
        }
        let ctype = (http.value(forHTTPHeaderField: "Content-Type") ?? "").lowercased()
        if http.statusCode == 200, ctype.hasPrefix("image/"), let img = NSImage(data: data) {
            self.desktopScreenshotImage = img
            self.vdeskStatusNote = nil
            return
        }
        if let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
           let msg = obj[self.lang == .zh ? "message_zh" : "message_en"] as? String {
            self.desktopScreenshotImage = nil
            self.vdeskStatusNote = msg
            if !silent {
                self.showToast(msg)
            }
            if (obj["error"] as? String) == "screen_locked_or_blank" {
                self.stopLiveDesktopStreaming()
            }
        }
    }

    func sendDesktopInput(_ payload: [String: Any]) {
        if !connected || useDemoMode {
            showToast(l10n.t("演示：已发送操控动作 \(payload["action"] ?? "")", "Demo: sent \(payload["action"] ?? "")"))
            return
        }
        if let x = payload["x"] as? Double, let y = payload["y"] as? Double {
            lastClickNormPoint = CGPoint(x: x, y: y)
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.65) { [weak self] in
                self?.lastClickNormPoint = nil
            }
        }
        guard let req = makeRequest("/v1/virtual-desktop/input", method: "POST", body: payload, timeout: 10) else { return }
        Task {
            if let (data, _) = try? await URLSession.shared.data(for: req),
               let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
               let msg = obj[self.lang == .zh ? "message_zh" : "message_en"] as? String {
                self.showToast(msg)
            }
            try? await Task.sleep(nanoseconds: 380_000_000)
            await self.fetchLiveDesktopFrameAsync(silent: true)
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
                showToast(l10n.t("未检测到 Windows App / 微软远程桌面，请在 App Store 安装 Windows App 或使用 ToDesk 连接 \(host)", "Install Windows App (RDP) or open ToDesk to connect to \(host)"))
            } else {
                showToast(l10n.t("已唤起远程桌面连接 \(host):3389，解锁后即可在 RTX Spark 实时操控", "Opening RDP to \(host):3389"))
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
        showToast(l10n.t("Mac 本机未安装 ToDesk，可点击「唤起远程桌面 (RDP)」", "ToDesk not found on Mac; try RDP"))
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
            showToast(l10n.t("演示模式：三层模型架构全链路正常", "Demo: 3-tier model architecture healthy"))
            return
        }
        testingArchitecture = true
        showToast(l10n.t("正在执行「小模型检索路由 → 主力推理 → 视觉并存」全链路联调…", "Running 3-tier architecture pipeline test…"))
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
        if !connected || useDemoMode {
            showToast(l10n.t("虚拟桌面已就绪（1920x1080）", "Virtual desktop ready (1920x1080)"))
            return
        }
        if needsRTXDeploy {
            onRequestRTXDeploy?(nil, "vdesk")
            return
        }
        guard let req = makeRequest("/v1/virtual-desktop/prepare", method: "POST", body: ["resolution": "1920x1080@60Hz"]) else { return }
        Task {
            let (data, resp) = (try? await URLSession.shared.data(for: req)) ?? (Data(), URLResponse())
            if let http = resp as? HTTPURLResponse, http.statusCode >= 400,
               let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
               let msg = json[self.lang == .zh ? "message_zh" : "message_en"] as? String {
                self.showToast(msg)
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

    func deployToRTXAndRun(target: String, password: String, mediaRoots: [String], pendingPrompt: String?, pendingAction: String?) {
        let trimmedTarget = target.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmedTarget.isEmpty else {
            showToast(l10n.t("请填写 RTX SSH 地址（如 user@ip）", "Please enter RTX SSH target (user@ip)"))
            return
        }
        deployingToRTX = true
        deployErrorMessage = nil
        onOpenDetail?()
        showToast(l10n.t("正在内嵌部署 RTX 服务并连通执行通道…", "Deploying RTX daemon & opening execution channel…"))

        Task.detached(priority: .userInitiated) {
            let result = Self.runEmbeddedSSHDeploy(target: trimmedTarget, password: password, mediaRoots: mediaRoots)
            await MainActor.run {
                self.deployingToRTX = false
                switch result {
                case .failure(let msg):
                    self.deployErrorMessage = msg
                    self.showToast(msg)
                case .success(let info):
                    self.deployErrorMessage = nil
                    self.prefs.set(trimmedTarget, forKey: "spark_last_ssh_target")
                    self.updateConnection(url: info.url, token: info.token)
                    self.showToast(
                        self.l10n.t(
                            "已直连 RTX（\(info.url)），正在执行指令…",
                            "Connected to RTX (\(info.url)), executing…"
                        )
                    )
                    Task {
                        // Wait briefly for initial /v1/summary to confirm direct connection
                        for _ in 0..<8 {
                            if self.connected && !self.needsRTXDeploy { break }
                            try? await Task.sleep(nanoseconds: 250_000_000)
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

    nonisolated private static func runEmbeddedSSHDeploy(target: String, password: String, mediaRoots: [String]) -> DeployOutcome {
        guard let payloadRoot = resolvePayloadDirectory() else {
            return .failure("未找到内置部署包（payload），请重新编译应用")
        }
        let relFiles = [
            "daemon/spark_daemon.py",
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
        let pkgObj: [String: Any] = ["files": encodedFiles, "media_roots": mediaRoots]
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
        if($roots.Count -gt 0){ & $inst -RegisterStartup -MediaRoots $roots } else { & $inst -RegisterStartup }
        """
        guard let psUTF16 = psBootstrap.data(using: .utf16LittleEndian) else {
            return .failure("编码引导脚本失败")
        }
        let psB64 = psUTF16.base64EncodedString()

        var askpassURL: URL? = nil
        defer {
            if let u = askpassURL { try? FileManager.default.removeItem(at: u) }
        }

        let targetHostPre = target.contains("@") ? String(target.split(separator: "@").last ?? "") : target
        if !targetHostPre.isEmpty {
            // Touch LAN via URLSession first so macOS Sequoia/Tahoe surfaces the native Local Network prompt
            _ = Self.probeHealth(url: "http://\(targetHostPre):7860", token: "")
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
        try? "exit=\(proc.terminationStatus) elapsed=\(elapsed) timedOut=\(timedOut)\n--- STDOUT ---\n\(outStr)\n--- STDERR ---\n\(errStr)\n".write(
            toFile: "/tmp/rtx-spark-deploy.log",
            atomically: true,
            encoding: .utf8
        )
        for line in combined.split(whereSeparator: { $0.isNewline }).reversed() {
            let s = line.trimmingCharacters(in: .whitespacesAndNewlines)
            if s.hasPrefix("SPARK_DEPLOY_JSON=") {
                let jsonStr = String(s.dropFirst("SPARK_DEPLOY_JSON=".count))
                if let d = jsonStr.data(using: .utf8),
                   let obj = try? JSONSerialization.jsonObject(with: d) as? [String: Any],
                   let token = obj["token"] as? String {
                    let port = (obj["port"] as? Int) ?? 7860
                    let targetHost = target.contains("@") ? String(target.split(separator: "@").last ?? "") : target
                    var candidates: [String] = []
                    if !targetHost.isEmpty {
                        candidates.append("http://\(targetHost):\(port)")
                    }
                    if let ips = obj["ips"] as? [String] {
                        for ip in ips {
                            let u = "http://\(ip):\(port)"
                            if !candidates.contains(u) { candidates.append(u) }
                        }
                    }
                    if let u = obj["url"] as? String, !candidates.contains(u) {
                        candidates.append(u)
                    }
                    // Probe candidate URLs from Mac to guarantee reachability (skips WSL/Hyper-V virtual IPs)
                    for cand in candidates {
                        if Self.probeHealth(url: cand, token: token) {
                            return .success(DeploySuccess(url: cand, token: token))
                        }
                    }
                    let fallback = candidates.first ?? "http://\(targetHost):\(port)"
                    return .failure("RTX 服务已启动，但 Mac 无法连到 \(fallback)（请确认 Windows 防火墙允许局域网访问端口 \(port)）")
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
        let snippet = cleanLines.suffix(2).joined(separator: " | ")
        return .failure("部署未完成：\(snippet.isEmpty ? "exit \(proc.terminationStatus)" : String(snippet.prefix(120)))")
    }

    nonisolated private static func probeHealth(url: String, token: String) -> Bool {
        guard let u = URL(string: "\(url)/v1/health") else { return false }
        var req = URLRequest(url: u, timeoutInterval: 2.5)
        if !token.isEmpty {
            req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        }
        let sem = DispatchSemaphore(value: 0)
        var ok = false
        let task = URLSession.shared.dataTask(with: req) { _, resp, _ in
            if let http = resp as? HTTPURLResponse, http.statusCode == 200 {
                ok = true
            }
            sem.signal()
        }
        task.resume()
        _ = sem.wait(timeout: .now() + 3.0)
        return ok
    }

    func selectMonitoredModel(mode: String, model: String? = nil) {
        if !connected || useDemoMode {
            let label = mode == "auto" ? l10n.t("已切换为智能体自动选模", "Switched to Agent Auto model selection") : l10n.t("已指定监测模型：\(model ?? "")", "Monitoring model: \(model ?? "")")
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

// MARK: - 4-State Weather-Style Status Glyph
struct StatusGlyph: View {
    let state: String
    var size: CGFloat = 20
    var isDark: Bool = false

    var body: some View {
        let s = size / 20.0
        let c = SparkColors(isDark: isDark)
        ZStack {
            switch state {
            case "running":
                RoundedRectangle(cornerRadius: 4 * s, style: .continuous)
                    .fill(c.primary.opacity(0.18))
                    .overlay(RoundedRectangle(cornerRadius: 4 * s, style: .continuous).strokeBorder(c.primary, lineWidth: 1.6 * s))
                    .frame(width: 16 * s, height: 16 * s)
                Circle().fill(c.primary).frame(width: 5.5 * s, height: 5.5 * s)
            case "waiting":
                RoundedRectangle(cornerRadius: 4 * s, style: .continuous)
                    .fill(c.warning.opacity(0.20))
                    .overlay(RoundedRectangle(cornerRadius: 4 * s, style: .continuous).strokeBorder(c.warning, lineWidth: 1.6 * s))
                    .frame(width: 16 * s, height: 16 * s)
                Circle().fill(c.warning).frame(width: 5 * s, height: 5 * s).offset(x: 3 * s, y: -3 * s)
                Capsule().fill(c.warning).frame(width: 6.5 * s, height: 1.6 * s).offset(x: -1 * s, y: 3 * s)
            case "offline":
                RoundedRectangle(cornerRadius: 4 * s, style: .continuous)
                    .stroke(c.muted, style: StrokeStyle(lineWidth: 1.5 * s, dash: [3 * s, 2 * s]))
                    .frame(width: 16 * s, height: 16 * s)
                Capsule().fill(c.error).frame(width: 15 * s, height: 1.6 * s).rotationEffect(.degrees(-45))
            default: // idle
                RoundedRectangle(cornerRadius: 4 * s, style: .continuous)
                    .strokeBorder(c.glyphIdle, lineWidth: 1.6 * s)
                    .frame(width: 16 * s, height: 16 * s)
                Circle().strokeBorder(c.glyphIdle, lineWidth: 1.4 * s).frame(width: 4.5 * s, height: 4.5 * s)
            }
        }
        .frame(width: size, height: size)
    }
}

// MARK: - Peak-Highlighted Discrete Load Bars (Quiet Baseline + Highlighted High-Load Peaks)
struct PeakBarsView: View {
    let points: [WaveformPoint]
    var isDark: Bool = false
    var body: some View {
        let c = SparkColors(isDark: isDark)
        let bars = Array(points.suffix(18))
        let vals = bars.map { $0.power_w ?? 0 }
        let maxV = max(140.0, vals.max() ?? 140.0)
        HStack(alignment: .bottom, spacing: 3) {
            ForEach(Array(bars.enumerated()), id: \.offset) { _, pt in
                let ratio = max(0.12, min(1.0, (pt.power_w ?? 0) / maxV))
                RoundedRectangle(cornerRadius: 2, style: .continuous)
                    .fill(pt.is_peak ? c.primary : c.barIdle)
                    .frame(width: 4, height: max(4, CGFloat(ratio) * 32))
            }
        }
        .frame(height: 32, alignment: .bottom)
    }
}

// MARK: - 1:1 Compact Liquid Glass Widget (200 x 200, padding 20, R=32 -> Memory + Temp + Headless State)
struct CompactWidgetView: View {
    @ObservedObject var store: SparkStore
    var useLiveBlur: Bool = true
    var onOpenDetail: () -> Void
    var onMenu: () -> Void

    var body: some View {
        let s = store.summary
        let l = store.l10n
        let c = store.colors
        let offline = s.node_state == "offline"
        let waiting = !offline && (s.pending_access_count ?? 0) > 0
        let busy = !offline && s.node_state == "running"
        let tint = offline ? c.error.opacity(0.10) : (waiting ? Color(hex: 0xF59E0B).opacity(0.14) : Color.clear)

        let hasLiveMetric = !offline && s.current != nil && (s.current?.vram_used_gb != nil || s.current?.gpu_util != nil || s.current?.temp_c != nil)
        let gpuText = hasLiveMetric ? "GPU \(Int(round(s.current?.gpu_util ?? 0)))%" : "GPU —"
        let tempStr = hasLiveMetric ? (s.current?.temp_c.map { String(format: "%.0f°", $0) } ?? "—") : "—"
        let vramUsed = s.current?.vram_used_gb
        let vramTotal = max(1.0, s.current?.vram_total_gb ?? 48.0)
        let rawRatio = (hasLiveMetric && vramUsed != nil) ? min(1.0, max(0.0, (vramUsed ?? 0) / vramTotal)) : 0.0
        let vramBarRatio = hasLiveMetric ? max(0.04, rawRatio) : 0.0
        let vramBig = (hasLiveMetric && vramUsed != nil) ? String(format: "%.1f", vramUsed!) : "—"
        let vramDenom = (hasLiveMetric && s.current?.vram_total_gb != nil) ? String(format: "/%.0fG", vramTotal) : ""

        let badgeText = offline ? l.t("已离线", "Offline") : (waiting ? l.t("需关注", "Action") : (busy ? l.t("息屏运行", "Active") : l.t("息屏待命", "Standby")))
        let badgeBg = offline ? c.error.opacity(store.isDarkTheme ? 0.36 : 0.14) : (waiting ? c.warningBadgeFill : (busy ? c.primary.opacity(store.isDarkTheme ? 0.36 : 0.14) : c.pillSubtleFill))
        let badgeFg = waiting ? c.warningBadgeFg : (offline ? (store.isDarkTheme ? Color.white : c.error) : (busy ? (store.isDarkTheme ? Color.white : c.primaryBright) : c.ink))

        LiquidGlassShell(width: 200, height: 200, cornerRadius: Radius.widget, tint: tint, isDark: store.isDarkTheme, useLiveBlur: useLiveBlur) {
            VStack(alignment: .leading, spacing: 0) {
                HStack(spacing: Space.s2) {
                    Text(s.device_name)
                        .font(.system(size: 14.5, weight: .semibold))
                        .foregroundColor(c.ink)
                    Spacer()
                    Text(badgeText)
                        .font(.system(size: 10.5, weight: .semibold))
                        .foregroundColor(badgeFg)
                        .padding(.horizontal, Space.s2)
                        .frame(height: 20)
                        .background(Capsule().fill(badgeBg))
                }

                Spacer(minLength: Space.s2)

                VStack(alignment: .leading, spacing: Space.s1) {
                    HStack(alignment: .firstTextBaseline, spacing: 0) {
                        HStack(alignment: .firstTextBaseline, spacing: 2) {
                            Text(vramBig)
                                .font(.system(size: 32, weight: .light, design: .rounded))
                                .monospacedDigit().foregroundColor(c.ink)
                            if !vramDenom.isEmpty {
                                Text(vramDenom)
                                    .font(.system(size: 12.5, weight: .regular, design: .rounded))
                                    .monospacedDigit().foregroundColor(c.muted)
                            }
                        }
                        .fixedSize(horizontal: true, vertical: false)
                        Spacer(minLength: Space.s1)
                        VStack(alignment: .trailing, spacing: 2) {
                            Text(tempStr)
                                .font(.system(size: 16, weight: .medium, design: .rounded))
                                .monospacedDigit().foregroundColor(c.ink)
                            Text(gpuText)
                                .font(.system(size: 10.5, design: .rounded))
                                .monospacedDigit().foregroundColor(c.muted)
                        }
                        .fixedSize(horizontal: true, vertical: false)
                    }

                    Text(offline ? l.t(s.headline_zh, s.headline_en) : (waiting ? l.t("ToDesk 待放行", "ToDesk Approval") : (busy ? l.t(s.headline_zh, s.headline_en) : l.t("无需关注 · 息屏平稳", "All calm · Headless idle"))))
                        .font(.system(size: 12.5, weight: .medium))
                        .foregroundColor(offline ? c.error : (waiting ? c.warning : c.body))
                        .lineLimit(1)
                }

                Spacer(minLength: Space.s3)

                VStack(alignment: .leading, spacing: Space.s1) {
                    HStack {
                        Text(l.t("显存占用", "Memory"))
                            .font(.system(size: 11, weight: .medium)).foregroundColor(c.muted)
                        Spacer()
                        Text(hasLiveMetric ? "\(Int(round(rawRatio * 100)))%" : "—")
                            .font(.system(size: 11.5, weight: .medium, design: .rounded))
                            .monospacedDigit().foregroundColor(c.ink)
                    }
                    GeometryReader { geo in
                        ZStack(alignment: .leading) {
                            Capsule().fill(c.barTrack)
                            if hasLiveMetric {
                                Capsule()
                                    .fill(waiting ? c.warning : (busy ? c.primary : c.muted))
                                    .frame(width: max(8, geo.size.width * CGFloat(vramBarRatio)))
                            }
                        }
                    }
                    .frame(height: 4)
                }
            }
            .contentShape(Rectangle())
            .onTapGesture { onOpenDetail() }
            .contextMenu { Button(l.t("选项…", "Options…"), action: onMenu) }
        }
    }
}

// MARK: - Calm Continuous Breathing Indicator + Clickable Model Picker Menu
struct SparkThinkingPulse: View {
    let label: String
    var isDark: Bool = false
    var animate: Bool = true
    var body: some View {
        let c = SparkColors(isDark: isDark)
        if animate {
            TimelineView(.animation(minimumInterval: 1.0 / 60.0)) { context in
                let t = context.date.timeIntervalSinceReferenceDate
                let breath = 0.5 + 0.5 * sin(t * 2.4)
                let shimmerCenter = 0.5 + 0.48 * sin(t * 1.55)
                HStack(spacing: 10) {
                    ZStack {
                        Circle()
                            .fill(c.primary.opacity(0.14 + 0.22 * breath))
                            .frame(width: 16, height: 16)
                            .scaleEffect(0.86 + 0.24 * breath)
                        Circle()
                            .fill(c.primary.opacity(0.72 + 0.28 * breath))
                            .frame(width: 6.5, height: 6.5)
                    }
                    .frame(width: 18, height: 18)

                    Text(label)
                        .font(.system(size: 13.5, weight: .medium))
                        .foregroundStyle(
                            LinearGradient(
                                stops: [
                                    .init(color: c.muted, location: max(0.0, shimmerCenter - 0.32)),
                                    .init(color: c.shimmerPeak, location: shimmerCenter),
                                    .init(color: c.muted, location: min(1.0, shimmerCenter + 0.32)),
                                ],
                                startPoint: .leading,
                                endPoint: .trailing
                            )
                        )
                        .fixedSize(horizontal: false, vertical: true)
                }
            }
        } else {
            HStack(spacing: 10) {
                ZStack {
                    Circle().fill(c.primary.opacity(0.24)).frame(width: 16, height: 16)
                    Circle().fill(c.primary).frame(width: 6.5, height: 6.5)
                }
                .frame(width: 18, height: 18)
                Text(label)
                    .font(.system(size: 13.5, weight: .medium))
                    .foregroundColor(c.body)
                    .fixedSize(horizontal: false, vertical: true)
            }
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
                    .overlay(Circle().strokeBorder(rim, lineWidth: 0.7))
                if store.hoveringTrafficLights {
                    Image(systemName: glyph)
                        .font(.system(size: 7.2, weight: .bold))
                        .foregroundColor(Color.black.opacity(0.62))
                }
            }
            .frame(width: 12, height: 12)
        }
        .buttonStyle(.plain)
        .help(helpText)
    }

    var body: some View {
        HStack(spacing: 7) {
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
        return "☁ " + String(s.dropFirst("cloud:".count))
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

struct ModelPickerMenu: View {
    @ObservedObject var store: SparkStore
    var compact: Bool = true

    var body: some View {
        let l = store.l10n
        let c = store.colors
        let active = store.summary.inference?.selected_model ?? ""
        let mode = store.summary.inference?.selection_mode ?? "auto"
        let shortLabel: String = {
            if active.isEmpty { return "Ollama" }
            let pretty = prettyModelName(active)
            return compact ? String(pretty.prefix(15)) : pretty
        }()
        let runnable = (store.inventory.windows + store.inventory.wsl).filter { $0.runnable ?? ($0.location == "ollama") }

        Menu {
            Button(action: { store.selectMonitoredModel(mode: "auto") }) {
                Text((mode == "auto" ? "✓ " : "") + l.t("组织架构自动调度", "Org Auto-Route"))
            }
            if !runnable.isEmpty {
                Divider()
                ForEach(runnable) { m in
                    let isSel = (mode == "manual" && active == m.name)
                    let visTag = (m.supports_vision == true) ? l.t(" · 看图", " · Vision") : ""
                    let szTag: String = (m.backend == "cloud_api")
                        ? l.t(" · 云端0G", " · Cloud 0G")
                        : (m.size_gb.map { String(format: " (%.1fG)", $0) } ?? "")
                    Button(action: { store.selectMonitoredModel(mode: "manual", model: m.name) }) {
                        Text("\(isSel ? "✓ " : "")\(prettyModelName(m.name))\(szTag)\(visTag)")
                    }
                }
            }
        } label: {
            Text(shortLabel)
                .font(.system(size: compact ? 10.5 : 11.5, weight: .semibold))
                .foregroundColor(active.hasPrefix("cloud:") ? c.primaryBright : c.ink)
                .lineLimit(1)
                .padding(.horizontal, Space.s2)
                .frame(height: compact ? 22 : 26)
                .background(Capsule().fill(active.hasPrefix("cloud:") ? c.primary.opacity(0.14) : c.pillSubtleFill))
                .overlay(Capsule().strokeBorder(active.hasPrefix("cloud:") ? c.primary.opacity(0.35) : c.slotBorder, lineWidth: 0.8))
        }
        .menuStyle(.borderlessButton)
        .fixedSize()
        .help(l.t("切换对话模型（本地 / 云端）", "Switch active model"))
    }
}

// MARK: - 2:1 Expanded Liquid Glass Widget (420 x 200, exact 200*2 + 20, R=32 -> nested R=12)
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
        let offline = s.node_state == "offline"
        let waiting = !offline && (s.pending_access_count ?? 0) > 0
        let hasLiveMetric = !offline && s.current != nil && (s.current?.vram_used_gb != nil || s.current?.gpu_util != nil || s.current?.temp_c != nil)
        let gpuPct = Int(round(s.current?.gpu_util ?? 0))
        let vramUsed = s.current?.vram_used_gb ?? 0
        let vramTotal = s.current?.vram_total_gb ?? 48.0
        let modelTag: String = {
            if let m = s.inference?.selected_model, !m.isEmpty {
                return String(m.split(separator: ":").first ?? Substring(m))
            }
            return l.t("Ollama", "Ollama")
        }()
        let pullActive = s.model_pull?.running == true
        let selfCheckActive = s.self_check?.running == true
        let archTestActive = s.model_org?.last_test?.running == true
        let stressActive = s.stress_state?.active == true
        let taskRunning = s.primary_task?.status == "running"

        let activeHeadline: String = {
            if pullActive {
                let tag = prettyModelName(s.model_pull?.model ?? "")
                let pct = s.model_pull?.percent ?? 0
                return l.t("拉取 \(pct)% · \(tag)", "Pulling \(pct)% · \(tag)")
            }
            if selfCheckActive {
                return l.t("模型自检 \(s.self_check?.done ?? 0)/\(s.self_check?.total ?? 0)", "Self-Check \(s.self_check?.done ?? 0)/\(s.self_check?.total ?? 0)")
            }
            if archTestActive {
                return l.t("三层架构联调中…", "Testing 3-tier pipeline…")
            }
            if stressActive {
                return l.t("运行中 · \(s.stress_state?.target_name ?? "双烤压测")", "Active · \(s.stress_state?.target_name ?? "Stress")")
            }
            return l.t(s.headline_zh, s.headline_en)
        }()

        LiquidGlassShell(
            width: 420, height: 200, cornerRadius: Radius.widget,
            tint: offline ? c.error.opacity(0.08) : (waiting || stressActive ? Color(hex: 0xF59E0B).opacity(0.10) : Color.clear),
            isDark: store.isDarkTheme,
            useLiveBlur: useLiveBlur
        ) {
            VStack(alignment: .leading, spacing: 0) {
                HStack(alignment: .center, spacing: Space.s2) {
                    if useLiveBlur {
                        MacTrafficLights(
                            store: store,
                            onClose: { onHide?() },
                            onMinimize: { onMinimize?() ?? onHide?() },
                            onZoom: onOpenDetail
                        )
                    } else {
                        StatusGlyph(state: offline ? "offline" : (waiting ? "waiting" : s.node_state), size: 16, isDark: store.isDarkTheme)
                    }
                    HStack(spacing: Space.s1) {
                        Text(s.device_name)
                            .font(.system(size: 14.5, weight: .semibold)).foregroundColor(c.ink)
                        if let vd = s.virtual_desktop {
                            let modeLabel: String = {
                                if vd.remote_control_active { return l.t("ToDesk 远控", "ToDesk") }
                                if vd.session_state == "ssh_monitor" { return l.t("实时监测", "Live SSH") }
                                if vd.session_state == "locked" || vd.session_locked == true { return l.t("息屏锁屏", "Locked") }
                                if vd.display_ready { return l.t("虚拟屏就绪", "VDesk Ready") }
                                return l.t("无屏模式", "Headless")
                            }()
                            Text(modeLabel)
                                .font(.system(size: 10.5, weight: .semibold))
                                .foregroundColor(vd.remote_control_active ? c.warningBadgeFg : c.ink)
                                .padding(.horizontal, 7)
                                .frame(height: 19)
                                .background(Capsule().fill(vd.remote_control_active ? c.warningBadgeFill : c.pillSubtleFill))
                        }
                    }
                    Spacer()
                    HStack(spacing: Space.s2) {
                        if offline {
                            Text(l.t("已离线", "Offline"))
                                .font(.system(size: 10.5, weight: .semibold))
                                .foregroundColor(store.isDarkTheme ? Color.white : c.error)
                                .padding(.horizontal, Space.s2)
                                .frame(height: 20)
                                .background(Capsule().fill(c.error.opacity(store.isDarkTheme ? 0.38 : 0.14)))
                        } else if pullActive {
                            Button(action: {
                                store.activeTab = 2
                                onOpenDetail()
                            }) {
                                Text(l.t("拉取 \(s.model_pull?.percent ?? 0)%", "Pull \(s.model_pull?.percent ?? 0)%"))
                                    .font(.system(size: 10.5, weight: .semibold))
                                    .foregroundColor(c.accentFg)
                                    .padding(.horizontal, Space.s2)
                                    .frame(height: 20)
                                    .background(Capsule().fill(c.primary))
                            }.buttonStyle(.plain)
                        } else if stressActive {
                            Button(action: onOpenDetail) {
                                Text(l.t("双烤中", "Stress"))
                                    .font(.system(size: 10.5, weight: .semibold))
                                    .foregroundColor(c.warningBadgeFg)
                                    .padding(.horizontal, Space.s2)
                                    .frame(height: 20)
                                    .background(Capsule().fill(c.warningBadgeFill))
                            }.buttonStyle(.plain)
                        } else if waiting {
                            Button(action: onOpenDetail) {
                                Text(l.t("需放行 \(s.pending_access_count ?? 1)", "\(s.pending_access_count ?? 1) Pending"))
                                    .font(.system(size: 10.5, weight: .semibold))
                                    .foregroundColor(c.warningBadgeFg)
                                    .padding(.horizontal, Space.s2)
                                    .frame(height: 20)
                                    .background(Capsule().fill(c.warningBadgeFill))
                            }.buttonStyle(.plain)
                        } else if taskRunning || selfCheckActive || archTestActive {
                            Button(action: onOpenDetail) {
                                Text(l.t("进行中", "Working"))
                                    .font(.system(size: 10.5, weight: .semibold))
                                    .foregroundColor(c.accentFg)
                                    .padding(.horizontal, Space.s2)
                                    .frame(height: 20)
                                    .background(Capsule().fill(c.primary))
                            }.buttonStyle(.plain)
                        } else {
                            Text(l.t("无需关注", "All Calm"))
                                .font(.system(size: 10.5, weight: .medium))
                                .foregroundColor(c.muted)
                                .padding(.horizontal, Space.s2)
                                .frame(height: 20)
                                .background(Capsule().fill(c.pillFill))
                        }
                        if useLiveBlur {
                            Button(action: { store.toggleTheme() }) {
                                Image(systemName: store.isDarkTheme ? "sun.max" : "moon")
                                    .font(.system(size: 11.5, weight: .medium)).foregroundColor(c.muted)
                            }.buttonStyle(.plain).help(l.t("切换浅色 / 深色配色", "Toggle Light / Dark theme"))
                        }
                        Button(action: onMenu) {
                            Image(systemName: "ellipsis.circle")
                                .font(.system(size: 14)).foregroundColor(c.muted)
                        }.buttonStyle(.plain)
                    }
                }

                Spacer(minLength: Space.s3)

                HStack(alignment: .center, spacing: Space.s4) {
                    VStack(alignment: .leading, spacing: Space.s2) {
                        VStack(alignment: .leading, spacing: Space.s1) {
                            HStack(spacing: Space.s2) {
                                if pullActive || selfCheckActive || archTestActive || taskRunning || stressActive {
                                    Circle()
                                        .fill(stressActive ? c.warning : c.primary)
                                        .frame(width: 7, height: 7)
                                }
                                Text(activeHeadline)
                                    .font(.system(size: 13.5, weight: .semibold))
                                    .foregroundColor(offline ? c.error : (pullActive || taskRunning ? c.primaryBright : c.ink))
                                    .lineLimit(1)
                                if !pullActive, let count = s.primary_task?.results?.count, count > 0 {
                                    Text(l.t("\(count) 片段", "\(count) clips"))
                                        .font(.system(size: 10.5, weight: .semibold))
                                        .foregroundColor(c.accentFg)
                                        .padding(.horizontal, Space.s2)
                                        .frame(height: 19)
                                        .background(Capsule().fill(c.primary))
                                }
                            }
                            Text(
                                hasLiveMetric
                                    ? String(format: l.t("GPU %d%% · 显存 %.1f/%.0fG · %d°C · %.0fW", "GPU %d%% · VRAM %.1f/%.0fG · %d°C · %.0fW"), gpuPct, vramUsed, vramTotal, Int(round(s.current?.temp_c ?? 0)), s.current?.power_w ?? 0)
                                    : l.t("GPU — · 显存 — · 温度 —", "GPU — · VRAM — · Temp —")
                            )
                                .font(.system(size: 11.5, design: .rounded))
                                .monospacedDigit()
                                .foregroundColor(c.muted)
                                .lineLimit(1)
                        }

                        // Clear live progress bar ONLY when an activity is genuinely running; otherwise show live process strip!
                        if pullActive {
                            let pct = Double(s.model_pull?.percent ?? 0) / 100.0
                            GeometryReader { g in
                                ZStack(alignment: .leading) {
                                    Capsule().fill(c.barTrack)
                                    Capsule().fill(c.primary).frame(width: max(8, g.size.width * CGFloat(pct)))
                                }
                            }
                            .frame(height: 5)
                        } else if selfCheckActive, let tot = s.self_check?.total, tot > 0 {
                            let ratio = Double(s.self_check?.done ?? 0) / Double(tot)
                            GeometryReader { g in
                                ZStack(alignment: .leading) {
                                    Capsule().fill(c.barTrack)
                                    Capsule().fill(c.primary).frame(width: max(8, g.size.width * CGFloat(ratio)))
                                }
                            }
                            .frame(height: 5)
                        } else if taskRunning, let pt = s.primary_task {
                            HStack(spacing: Space.s1) {
                                ForEach(0..<max(1, pt.step_total), id: \.self) { i in
                                    RoundedRectangle(cornerRadius: Radius.segment, style: .continuous)
                                        .fill(i < pt.step_index ? c.primary : c.barTrack)
                                        .frame(height: 5)
                                }
                            }
                        } else if let procs = s.external_processes, !procs.isEmpty {
                            let procNames = Array(NSOrderedSet(array: procs.map { $0.name }).array as? [String] ?? []).prefix(4)
                            HStack(spacing: 4) {
                                Text(l.t("进程", "Procs"))
                                    .font(.system(size: 10, weight: .semibold)).foregroundColor(c.disabled)
                                ForEach(Array(procNames), id: \.self) { pname in
                                    Text(pname)
                                        .font(.system(size: 10, weight: .medium, design: .monospaced))
                                        .foregroundColor(c.body)
                                        .padding(.horizontal, 6).frame(height: 17)
                                        .background(Capsule().fill(c.pillFill))
                                }
                            }
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .contentShape(Rectangle())
                    .onTapGesture {
                        if pullActive || selfCheckActive || archTestActive {
                            store.activeTab = 2
                        }
                        onOpenDetail()
                    }

                    VStack(alignment: .trailing, spacing: Space.s1) {
                        PeakBarsView(points: s.waveform ?? [], isDark: store.isDarkTheme)
                        Text(s.peaks?.temp_c.map { String(format: l.t("高点 %.0f°C · %.1fG", "Peak %.0f°C · %.1fG"), $0, s.peaks?.vram_used_gb ?? vramUsed) } ?? l.t("等待采样", "Waiting"))
                            .font(.system(size: 10.5, weight: .medium, design: .rounded))
                            .monospacedDigit()
                            .foregroundColor(c.muted)
                    }
                    .fixedSize(horizontal: true, vertical: false)
                }

                Spacer(minLength: Space.s4)

                HStack(spacing: Space.s2) {
                    if useLiveBlur {
                        Button(action: { store.captureMacScreenshotAttachment() }) {
                            HStack(spacing: 3) {
                                Image(systemName: "camera.viewfinder")
                                    .font(.system(size: 13, weight: .medium))
                                if !store.pendingAttachments.isEmpty {
                                    Text("\(store.pendingAttachments.count)")
                                        .font(.system(size: 10, weight: .bold))
                                }
                            }
                            .foregroundColor(store.pendingAttachments.isEmpty ? c.muted : c.primary)
                        }
                        .buttonStyle(.plain)
                        .help(l.t("框选截图发给 RTX 看图模型（支持 ⌘V 粘贴图片）", "Capture screenshot for RTX vision (or ⌘V paste image)"))
                        TextField(
                            store.pendingAttachments.isEmpty
                                ? l.t("提问、贴图或发指令（双烤/查素材）…", "Chat, attach screenshot, or run tool…")
                                : l.t("已附带 \(store.pendingAttachments.count) 张图，输入问题或回车发送…", "\(store.pendingAttachments.count) image(s) ready — ask or press Return…"),
                            text: $store.promptText
                        )
                            .textFieldStyle(.plain)
                            .font(.system(size: 12.5))
                            .foregroundColor(c.ink)
                            .onSubmit { store.submitPrompt() }
                    } else {
                        Image(systemName: "sparkle")
                            .font(.system(size: 12, weight: .medium)).foregroundColor(c.muted)
                        Text(l.t("提问、贴图或发指令（双烤/查素材）…", "Chat, attach screenshot, or run tool…"))
                            .font(.system(size: 12))
                            .foregroundColor(c.muted)
                            .lineLimit(1)
                        Spacer(minLength: Space.s1)
                    }
                    if useLiveBlur {
                        ModelPickerMenu(store: store, compact: true)
                    } else {
                        Text(modelTag)
                            .font(.system(size: 10.5, weight: .semibold))
                            .foregroundColor(c.ink)
                            .padding(.horizontal, Space.s2)
                            .frame(height: 20)
                            .background(Capsule().fill(c.pillSubtleFill))
                    }
                    Button(action: { store.submitPrompt() }) {
                        Image(systemName: "arrow.up.circle.fill")
                            .font(.system(size: 20))
                            .foregroundColor(c.primary)
                    }.buttonStyle(.plain)
                }
                .padding(.horizontal, Space.s3)
                .frame(height: 36)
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
    var onClose: () -> Void
    var onHide: (() -> Void)? = nil
    var onMenu: (() -> Void)? = nil

    var body: some View {
        let l = store.l10n
        let s = store.summary
        let c = store.colors
        let panelW: CGFloat = useLiveBlur ? (store.isWideDrawer ? 660 : 520) : 420
        let panelH: CGFloat = useLiveBlur ? 640 : 420
        let offline = s.node_state == "offline"
        let hasLiveMetric = !offline && s.current != nil && (s.current?.vram_used_gb != nil || s.current?.gpu_util != nil || s.current?.temp_c != nil)
        let gpuPct = Int(round(s.current?.gpu_util ?? 0))
        let vramUsed = s.current?.vram_used_gb ?? 0
        let vramTotal = s.current?.vram_total_gb ?? 48.0

        LiquidGlassShell(
            width: panelW, height: panelH, cornerRadius: Radius.drawer,
            tint: Color.clear, surfaceStyle: .frostedDrawer, isDark: store.isDarkTheme, useLiveBlur: useLiveBlur
        ) {
            VStack(alignment: .leading, spacing: Space.s3) {
                // Integrated Header with Native macOS Traffic Lights + Title-Bar-Only Window Drag (body stays 100% free for drag & drop!)
                VStack(alignment: .leading, spacing: Space.s1) {
                    HStack(spacing: Space.s2) {
                        if useLiveBlur {
                            MacTrafficLights(
                                store: store,
                                onClose: { onHide?() ?? onClose() },
                                onMinimize: onClose,
                                onZoom: { store.toggleWideDrawer() }
                            )
                            .padding(.trailing, 2)
                        } else {
                            StatusGlyph(state: offline ? "offline" : ((s.pending_access_count ?? 0) > 0 ? "waiting" : s.node_state), size: 16, isDark: store.isDarkTheme)
                        }
                        Text(s.device_name)
                            .font(.system(size: 15, weight: .semibold)).foregroundColor(c.ink)
                            .allowsHitTesting(false)
                        if let vd = s.virtual_desktop {
                            let modeLabel: String = {
                                if vd.remote_control_active { return l.t("ToDesk 远控", "ToDesk") }
                                if vd.session_state == "ssh_monitor" { return l.t("实时监测", "Live SSH") }
                                if vd.session_state == "locked" || vd.session_locked == true { return l.t("息屏锁屏", "Locked") }
                                if vd.display_ready { return l.t("虚拟屏就绪", "VDesk Ready") }
                                return l.t("无屏模式", "Headless")
                            }()
                            Text(modeLabel)
                                .font(.system(size: 10.5, weight: .semibold))
                                .foregroundColor(vd.remote_control_active ? c.warningBadgeFg : c.ink)
                                .padding(.horizontal, 7).frame(height: 20)
                                .background(Capsule().fill(vd.remote_control_active ? c.warningBadgeFill : c.pillSubtleFill))
                                .allowsHitTesting(false)
                        }
                        Spacer()
                        if useLiveBlur {
                            Button(action: { store.toggleTheme() }) {
                                Image(systemName: store.isDarkTheme ? "sun.max.fill" : "moon.fill")
                                    .font(.system(size: 11, weight: .semibold))
                                    .foregroundColor(c.ink)
                                    .frame(width: 26, height: 24)
                                    .background(Capsule().fill(c.pillFill))
                            }.buttonStyle(.plain).help(l.t("切换纯净浅白 / 深色夜幕配色", "Toggle Light / Dark theme"))

                            HStack(spacing: 4) {
                                Button(action: { store.adjustChatFont(-1) }) {
                                    Text("A-")
                                        .font(.system(size: 11, weight: .semibold))
                                        .foregroundColor(c.ink)
                                        .padding(.horizontal, 6).frame(height: 24)
                                        .background(Capsule().fill(c.pillFill))
                                }.buttonStyle(.plain).help(l.t("缩小字号", "Smaller text"))
                                Button(action: { store.adjustChatFont(1) }) {
                                    Text("A+")
                                        .font(.system(size: 11, weight: .semibold))
                                        .foregroundColor(c.ink)
                                        .padding(.horizontal, 6).frame(height: 24)
                                        .background(Capsule().fill(c.pillFill))
                                }.buttonStyle(.plain).help(l.t("放大字号", "Larger text"))
                            }
                        }
                        Button(action: { store.setLanguage(store.lang == .zh ? .en : .zh) }) {
                            Text(store.lang == .zh ? "EN" : "中文")
                                .font(.system(size: 11, weight: .semibold))
                                .foregroundColor(c.ink)
                                .padding(.horizontal, Space.s2).frame(height: 24)
                                .background(Capsule().fill(c.pillFill))
                        }.buttonStyle(.plain)
                        if let menuFn = onMenu {
                            Button(action: menuFn) {
                                Image(systemName: "ellipsis.circle")
                                    .font(.system(size: 15)).foregroundColor(c.muted)
                            }.buttonStyle(.plain)
                        }
                        Button(action: onClose) {
                            HStack(spacing: 3) {
                                Image(systemName: "chevron.up")
                                    .font(.system(size: 10.5, weight: .bold))
                                if useLiveBlur {
                                    Text(l.t("收起", "Fold"))
                                        .font(.system(size: 11, weight: .semibold))
                                }
                            }
                            .foregroundColor(c.ink)
                            .padding(.horizontal, Space.s2).frame(height: 24)
                            .background(Capsule().fill(c.pillFill))
                        }.buttonStyle(.plain).help(l.t("收起回 2:1 桌面小组件", "Collapse back to 2:1 widget"))
                    }

                    if useLiveBlur {
                        HStack(spacing: Space.s2) {
                            Text(
                                hasLiveMetric
                                    ? String(format: l.t("GPU %d%% · 显存 %.1f/%.0fG · %d°C · %.0fW", "GPU %d%% · VRAM %.1f/%.0fG · %d°C · %.0fW"), gpuPct, vramUsed, vramTotal, Int(round(s.current?.temp_c ?? 0)), s.current?.power_w ?? 0)
                                    : l.t("GPU — · 显存 — · 温度 —", "GPU — · VRAM — · Temp —")
                            )
                                .font(.system(size: 11.5, design: .rounded))
                                .monospacedDigit()
                                .foregroundColor(c.muted)
                            Spacer()
                            if s.model_pull?.running == true {
                                Text(l.t("拉取中 \(s.model_pull?.percent ?? 0)%", "Pulling \(s.model_pull?.percent ?? 0)%"))
                                    .font(.system(size: 11.5, weight: .semibold))
                                    .foregroundColor(c.primary)
                            } else {
                                Text(l.t(s.headline_zh, s.headline_en))
                                    .font(.system(size: 11.5, weight: .medium))
                                    .foregroundColor(offline ? c.error : c.primaryBright)
                                    .lineLimit(1)
                            }
                        }
                        .allowsHitTesting(false)
                    }
                }
                .overlay(alignment: .top) {
                    if useLiveBlur {
                        Capsule()
                            .fill(c.slotBorder.opacity(0.9))
                            .frame(width: 34, height: 3.5)
                            .offset(y: -12)
                            .allowsHitTesting(false)
                    }
                }
                .background(
                    Group {
                        if useLiveBlur {
                            WindowTitleDragHandle()
                                .padding(.top, -Space.s5)
                                .padding(.horizontal, -Space.s5)
                                .padding(.bottom, -6)
                        }
                    }
                )

                // Segmented 3 Tabs
                HStack(spacing: Space.s2) {
                    tabBtn(0, l.t("跟进与对话", "Feed & Chat"))
                    tabBtn(1, l.t("虚拟屏与操控", "VDesk & Control"), badge: s.pending_access_count ?? 0)
                    tabBtn(2, l.t("模型自检", "Model Check"))
                }

                if store.deployingToRTX {
                    Text(l.t("正在内嵌部署 RTX 服务并测试连通性…", "Deploying RTX service & checking connectivity…"))
                        .font(.system(size: 12.5, weight: .medium))
                        .foregroundColor(c.primaryBright)
                        .padding(.horizontal, Space.s3).padding(.vertical, Space.s2)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).fill(c.primary.opacity(0.14)))
                } else if let err = store.deployErrorMessage {
                    Text(err)
                        .font(.system(size: 12, weight: .medium))
                        .foregroundColor(c.warning)
                        .padding(.horizontal, Space.s3).padding(.vertical, Space.s2)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).fill(c.warningBadgeFill.opacity(store.isDarkTheme ? 0.16 : 0.85)))
                } else if let toast = store.toastMessage {
                    HStack(alignment: .top, spacing: Space.s2) {
                        Text(toast)
                            .font(.system(size: 12.5, weight: .medium))
                            .foregroundColor(c.primaryBright)
                            .fixedSize(horizontal: false, vertical: true)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        Button(action: { store.toastMessage = nil }) {
                            Image(systemName: "xmark")
                                .font(.system(size: 10.5, weight: .semibold))
                                .foregroundColor(c.muted)
                                .frame(width: 18, height: 18)
                        }.buttonStyle(.plain)
                    }
                    .padding(.horizontal, Space.s3).padding(.vertical, Space.s2)
                    .background(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).fill(c.primary.opacity(0.12)))
                    .overlay(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).strokeBorder(c.primary.opacity(0.26), lineWidth: 0.8))
                }

                // Sticky Pinned 3-Column Drag-and-Drop Architecture Dock on Model Check tab (NEVER scrolls out of view!)
                if useLiveBlur && store.activeTab == 2, s.model_org != nil {
                    pinnedOrgDropDock(s, l)
                }

                // Main Scroll Area: Tab 0 defaults to BOTTOM (latest messages); Tabs 1 & 2 default to TOP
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
                                        withAnimation(.easeOut(duration: 0.18)) {
                                            proxy.scrollTo("bottom-anchor", anchor: .bottom)
                                        }
                                    }
                                    .onChange(of: "\(s.primary_task?.id ?? "")-\(s.primary_task?.status ?? "")-\(s.primary_task?.reply_partial?.count ?? 0)") { _, _ in
                                        withAnimation(.easeOut(duration: 0.16)) {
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

                if useLiveBlur && store.activeTab == 0 {
                    composerBar(s, l)
                }
            }
        }
    }

    @ViewBuilder
    func chatScrollView(_ s: SparkSummary, _ l: L10n) -> some View {
        let base = ScrollView {
            drawerContent(s, l)
            Color.clear.frame(height: 1).id("bottom-anchor")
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
        let activeModel = s.inference?.selected_model ?? "Ollama"
        VStack(alignment: .leading, spacing: Space.s2) {
            if !store.pendingAttachments.isEmpty {
                HStack(spacing: Space.s2) {
                    ForEach(store.pendingAttachments) { att in
                        ZStack(alignment: .topTrailing) {
                            Image(nsImage: att.image)
                                .resizable()
                                .aspectRatio(contentMode: .fill)
                                .frame(width: 54, height: 54)
                                .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                                .overlay(RoundedRectangle(cornerRadius: 8, style: .continuous).strokeBorder(c.slotBorder, lineWidth: 1))
                            Button(action: { store.removeAttachment(id: att.id) }) {
                                Image(systemName: "xmark.circle.fill")
                                    .font(.system(size: 14))
                                    .foregroundColor(.white)
                                    .background(Circle().fill(Color.black.opacity(0.65)))
                            }
                            .buttonStyle(.plain)
                            .offset(x: 4, y: -4)
                        }
                    }
                    VStack(alignment: .leading, spacing: 2) {
                        Text(l.t("已附带 \(store.pendingAttachments.count) 张图片", "\(store.pendingAttachments.count) image(s) attached"))
                            .font(.system(size: 12, weight: .semibold)).foregroundColor(c.primaryBright)
                        Text(l.t("发送时自动启用支持看图的本地模型", "Auto-routes to vision-capable local model"))
                            .font(.system(size: 11)).foregroundColor(c.muted)
                    }
                    Spacer()
                }
            }

            HStack(spacing: Space.s2) {
                Button(action: { store.captureMacScreenshotAttachment() }) {
                    Image(systemName: "camera.viewfinder")
                        .font(.system(size: 15, weight: .medium))
                        .foregroundColor(c.primary)
                        .frame(width: 28, height: 28)
                        .background(RoundedRectangle(cornerRadius: 7, style: .continuous).fill(c.pillFill))
                }
                .buttonStyle(.plain)
                .help(l.t("框选屏幕截图", "Capture screen area"))

                Button(action: {
                    if !store.pasteClipboardImage() {
                        store.showToast(l.t("剪贴板中当前没有图片，可先截图或点右侧选图", "No image in clipboard"))
                    }
                }) {
                    Image(systemName: "doc.on.clipboard")
                        .font(.system(size: 13.5, weight: .medium))
                        .foregroundColor(c.ink)
                        .frame(width: 28, height: 28)
                        .background(RoundedRectangle(cornerRadius: 7, style: .continuous).fill(c.pillFill))
                }
                .buttonStyle(.plain)
                .help(l.t("粘贴剪贴板截图（支持 ⌘V）", "Paste clipboard image (⌘V)"))

                Button(action: { store.pickImageFromDisk() }) {
                    Image(systemName: "photo")
                        .font(.system(size: 13.5, weight: .medium))
                        .foregroundColor(c.ink)
                        .frame(width: 28, height: 28)
                        .background(RoundedRectangle(cornerRadius: 7, style: .continuous).fill(c.pillFill))
                }
                .buttonStyle(.plain)
                .help(l.t("选择本地图片文件", "Pick local image"))

                TextField(
                    l.t("提问、贴图，或「发给 v4.1 / 启动双烤」…", "Ask, attach image, or say '@v4.1 / self-check'…"),
                    text: $store.promptText
                )
                    .textFieldStyle(.plain)
                    .font(.system(size: 13.5))
                    .foregroundColor(c.ink)
                    .onSubmit { store.submitPrompt() }

                ModelPickerMenu(store: store, compact: true)

                Button(action: { store.submitPrompt() }) {
                    Image(systemName: "arrow.up.circle.fill")
                        .font(.system(size: 24))
                        .foregroundColor(c.primary)
                }
                .buttonStyle(.plain)
                .help(l.t("发送给 \(prettyModelName(activeModel))", "Send to \(prettyModelName(activeModel))"))
            }
            .padding(.horizontal, Space.s2)
            .padding(.vertical, 6)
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
        .padding(.leading, Space.s1)
        .padding(.trailing, useLiveBlur ? 14 : Space.s1) // Clear macOS overlay scrollbar thumb (zero bubble overlap)
        .padding(.bottom, Space.s3)
    }

    func tabBtn(_ idx: Int, _ title: String, badge: Int = 0) -> some View {
        let c = store.colors
        let active = store.activeTab == idx
        return Button(action: { store.activeTab = idx }) {
            HStack(spacing: Space.s1) {
                Text(title).font(.system(size: 12.5, weight: active ? .semibold : .medium))
                if badge > 0 {
                    Text("\(badge)")
                        .font(.system(size: 10, weight: .bold))
                        .foregroundColor(c.warningBadgeFg)
                        .padding(.horizontal, 5).frame(height: 16)
                        .background(Capsule().fill(c.warningBadgeFill))
                }
            }
            .foregroundColor(active ? c.ink : c.muted)
            .frame(maxWidth: .infinity).frame(height: 30)
            .background(
                RoundedRectangle(cornerRadius: Radius.chip, style: .continuous)
                    .fill(active ? c.tabActiveFill : c.tabInactiveFill)
                    .overlay(
                        RoundedRectangle(cornerRadius: Radius.chip, style: .continuous)
                            .strokeBorder(active ? c.slotBorder : Color.clear, lineWidth: 0.9)
                    )
            )
            .shadow(color: (!store.isDarkTheme && active) ? Color.black.opacity(0.06) : .clear, radius: 3, x: 0, y: 1)
        }.buttonStyle(.plain)
    }

    @ViewBuilder
    func tasksSection(_ s: SparkSummary, _ l: L10n) -> some View {
        let c = store.colors
        // 1. Active Stress Alert Banner
        if s.stress_state?.active == true {
            HStack(spacing: Space.s2) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(l.t("受控工具运行中：\(s.stress_state?.target_name ?? "双烤压测")", "Active Tool: \(s.stress_state?.target_name ?? "Stress")"))
                        .font(.system(size: 13.5, weight: .semibold)).foregroundColor(c.warning)
                    Text(l.t("正在实时监测温度与功耗，可随时一键停止", "Monitoring temp & power live; stop anytime"))
                        .font(.system(size: 12)).foregroundColor(c.muted)
                }
                Spacer()
                pillAction(l.t("立即停止", "Stop Now"), accent: true) { store.stopStressOrTool() }
            }
            .padding(Space.s3)
            .background(
                RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                    .fill(c.warningBadgeFill.opacity(store.isDarkTheme ? 0.14 : 0.72))
                    .overlay(RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous).strokeBorder(c.warning.opacity(0.45), lineWidth: 1))
            )
        }

        // 2. High-Readability Multi-Turn Conversation Feed (chronological, newest at bottom, retains up to 120 messages)
        let history = s.chat_history ?? []
        if !history.isEmpty {
            VStack(alignment: .leading, spacing: Space.s2) {
                HStack {
                    Text(l.t("内容跟进与本地模型对话", "Conversation & Content Feed"))
                        .font(.system(size: 12.5, weight: .semibold)).foregroundColor(c.muted)
                    Spacer()
                    if let mem = s.memory {
                        Text(l.t("\(mem.chat_turns ?? 0) 轮 · \(mem.alias_count ?? 0) 别名", "\(mem.chat_turns ?? 0) turns · \(mem.alias_count ?? 0) aliases"))
                            .font(.system(size: 11.5)).foregroundColor(c.disabled)
                    }
                    Button(action: { store.clearChatMemory() }) {
                        Text(l.t("清空", "Clear"))
                            .font(.system(size: 11.5, weight: .medium))
                            .foregroundColor(c.primaryBright)
                    }.buttonStyle(.plain)
                }

                ForEach(history) { msg in
                    if msg.role == "user" {
                        HStack {
                            Spacer(minLength: 36)
                            VStack(alignment: .trailing, spacing: Space.s1) {
                                if let atts = msg.attachments, !atts.isEmpty {
                                    HStack(spacing: Space.s1) {
                                        ForEach(atts, id: \.url) { att in
                                            if let img = store.attachmentImages[att.url] {
                                                Image(nsImage: img)
                                                    .resizable()
                                                    .aspectRatio(contentMode: .fit)
                                                    .frame(maxWidth: 240, maxHeight: 160)
                                                    .clipShape(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous))
                                                    .overlay(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).strokeBorder(c.slotBorder, lineWidth: 1))
                                            } else {
                                                HStack(spacing: 4) {
                                                    ProgressView().scaleEffect(0.6)
                                                    Text(l.t("图片加载中…", "Loading image…"))
                                                        .font(.system(size: 11.5)).foregroundColor(c.muted)
                                                }
                                                .padding(Space.s2)
                                                .background(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).fill(c.codeFill))
                                            }
                                        }
                                    }
                                }
                                if !msg.content.isEmpty {
                                    Text(msg.content)
                                        .font(.system(size: store.chatFontSize))
                                        .foregroundColor(c.userBubbleText)
                                        .lineSpacing(5)
                                        .fixedSize(horizontal: false, vertical: true)
                                        .textSelection(.enabled)
                                }
                            }
                            .padding(.horizontal, Space.s3)
                            .padding(.vertical, Space.s2)
                            .background(
                                RoundedRectangle(cornerRadius: 14, style: .continuous)
                                    .fill(c.userBubbleFill)
                                    .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).strokeBorder(c.userBubbleBorder, lineWidth: 0.9))
                            )
                        }
                    } else {
                        VStack(alignment: .leading, spacing: Space.s2) {
                            HStack(spacing: Space.s2) {
                                Text(msg.model_name.map { prettyModelName($0) } ?? "RTX Spark")
                                    .font(.system(size: max(12.5, store.chatFontSize - 2), weight: .semibold))
                                    .foregroundColor(c.primaryBright)
                                if let ttft = msg.ttft_ms, let tps = msg.tokens_per_sec {
                                    Text("· \(ttft) ms · \(String(format: "%.1f", tps)) tok/s")
                                        .font(.system(size: max(12, store.chatFontSize - 2.5), design: .rounded))
                                        .monospacedDigit()
                                        .foregroundColor(c.disabled)
                                }
                                Spacer()
                            }
                            if let rt = msg.route_trace, !rt.isEmpty {
                                Text(rt)
                                    .font(.system(size: 10.5, weight: .medium, design: .rounded))
                                    .foregroundColor(c.muted)
                                    .padding(.horizontal, 7).padding(.vertical, 2)
                                    .background(Capsule().fill(c.pillSubtleFill))
                            }
                            Text(msg.content)
                                .font(.system(size: store.chatFontSize))
                                .foregroundColor(c.ink)
                                .lineSpacing(5.5)
                                .fixedSize(horizontal: false, vertical: true)
                                .textSelection(.enabled)
                        }
                        .padding(.horizontal, Space.s3)
                        .padding(.vertical, Space.s3)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(
                            RoundedRectangle(cornerRadius: 14, style: .continuous)
                                .fill(c.assistantBubbleFill)
                                .overlay(RoundedRectangle(cornerRadius: 14, style: .continuous).strokeBorder(c.assistantBubbleBorder, lineWidth: 0.9))
                        )
                    }
                }
            }
        } else if s.primary_task == nil {
            VStack(alignment: .leading, spacing: Space.s2) {
                Text(
                    store.needsRTXDeploy
                        ? l.t("当前为只读监测；发出第一条指令时会自动弹出一次性内嵌部署并连通 RTX。", "Read-only monitor active; your first command will trigger one-time RTX deploy & connect.")
                        : l.t("可以直接在下方输入问题、附带截图让 RTX 本地看图，或发送指令：\n• 「模型自检」：统一检查 Ollama 与 Qwen4 状态\n• 「跑通模型架构」：测试小模型检索路由 + 主力推理联调\n• 「打开图吧工具箱 / 启动无屏双烤」：受控运行本机压测", "Ask below, attach screenshots for local vision, or run commands like 'model self-check' or 'test architecture'.")
                )
                    .font(.system(size: store.chatFontSize - 1))
                    .foregroundColor(c.body)
                    .lineSpacing(4.5)
                if store.needsRTXDeploy {
                    pillAction(
                        store.deployingToRTX ? l.t("部署连通中…", "Deploying…") : l.t("现在就一键内嵌部署到 RTX", "Deploy & Connect RTX Now"),
                        accent: true
                    ) {
                        store.onRequestRTXDeploy?(nil, nil)
                    }
                }
            }
            .padding(Space.s3)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(slotBg())
        }

        // 3. Live In-Progress / Active Task & Streaming Reply Card
        if let pt = s.primary_task {
            let isChatOnlyDone = (pt.type == "llm_chat" || pt.type == "save_alias" || pt.type == "app_action" || pt.type == "model_self_check" || pt.type == "architecture_test" || pt.type == "model_pull")
                && pt.status == "completed" && (pt.results ?? []).isEmpty
                && !history.isEmpty && useLiveBlur
            if !isChatOnlyDone {
                VStack(alignment: .leading, spacing: Space.s2) {
                    HStack(spacing: Space.s2) {
                        Text(pt.status == "running" ? l.t("RTX 正在处理", "RTX Working") : l.t(pt.title_zh, pt.title_en))
                            .font(.system(size: 13, weight: .semibold)).foregroundColor(c.primaryBright)
                            .lineLimit(1)
                        Spacer()
                        Text("\(pt.step_index)/\(pt.step_total)")
                            .font(.system(size: 12, weight: .semibold, design: .rounded))
                            .monospacedDigit().foregroundColor(c.muted)
                    }
                    if pt.status == "running" {
                        SparkThinkingPulse(label: l.t(pt.step_label_zh, pt.step_label_en), isDark: store.isDarkTheme, animate: useLiveBlur)
                    } else {
                        Text(l.t(pt.step_label_zh, pt.step_label_en))
                            .font(.system(size: 13))
                            .foregroundColor(pt.status == "blocked" ? c.warning : (pt.status == "failed" ? c.error : c.body))
                            .fixedSize(horizontal: false, vertical: true)
                    }

                    if let partial = pt.reply_partial, !partial.isEmpty {
                        Text(partial)
                            .font(.system(size: store.chatFontSize))
                            .foregroundColor(c.ink)
                            .lineSpacing(5.5)
                            .fixedSize(horizontal: false, vertical: true)
                            .padding(.top, 2)
                    } else if let plan = pt.command_plan, pt.type != "llm_chat" {
                        VStack(alignment: .leading, spacing: 3) {
                            Text(plan.intermediate_command)
                                .font(.system(size: 11, design: .monospaced))
                                .foregroundColor(c.primaryBright)
                                .lineLimit(2)
                                .fixedSize(horizontal: false, vertical: true)
                            if let out = plan.execution?.output, !out.isEmpty, pt.reply == nil {
                                Text(out)
                                    .font(.system(size: 12.5, design: .monospaced))
                                    .foregroundColor(c.body)
                                    .lineLimit(10)
                                    .fixedSize(horizontal: false, vertical: true)
                                    .padding(.top, 2)
                            }
                        }
                        .padding(.horizontal, Space.s2)
                        .padding(.vertical, Space.s1)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).fill(c.codeFill))
                    }

                    if pt.status == "blocked" && store.needsRTXDeploy {
                        pillAction(
                            store.deployingToRTX ? l.t("部署连通中…", "Deploying…") : l.t("一键内嵌部署到 RTX 并重跑", "Deploy to RTX & Run"),
                            accent: true
                        ) {
                            store.onRequestRTXDeploy?(pt.command_plan?.natural_language ?? pt.title_zh, nil)
                        }
                    } else if pt.status == "running" || !(pt.results ?? []).isEmpty {
                        HStack(spacing: Space.s2) {
                            if !(pt.results ?? []).isEmpty {
                                pillAction(l.t("只留相机原片", "Originals Only"), accent: false) { store.refineOriginals() }
                            }
                            if pt.status == "running" {
                                pillAction(l.t("停止当前步骤", "Stop"), accent: false) { store.cancelActiveTask() }
                            }
                        }
                    }
                    if let art = pt.command_plan?.execution?.artifact_url, !art.isEmpty,
                       let img = store.desktopScreenshotImage {
                        Image(nsImage: img)
                            .resizable()
                            .aspectRatio(contentMode: .fit)
                            .clipShape(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous))
                            .overlay(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).strokeBorder(c.slotBorder, lineWidth: 1))
                    }
                }
                .padding(Space.s3)
                .background(
                    RoundedRectangle(cornerRadius: 14, style: .continuous)
                        .fill(pt.status == "running" ? c.primary.opacity(store.isDarkTheme ? 0.14 : 0.08) : c.slotFill)
                        .overlay(
                            RoundedRectangle(cornerRadius: 14, style: .continuous)
                                .strokeBorder(pt.status == "running" ? c.primary.opacity(0.42) : c.slotBorder, lineWidth: 0.9)
                        )
                )
            }

            ForEach(pt.results ?? []) { item in
                VStack(alignment: .leading, spacing: Space.s1) {
                    HStack {
                        Text(item.filename)
                            .font(.system(size: 13.5, weight: .semibold)).foregroundColor(c.ink).lineLimit(1)
                        Spacer()
                        Text(item.timecode)
                            .font(.system(size: 11.5, design: .monospaced)).foregroundColor(c.primaryBright)
                    }
                    Text(l.t(item.match_reason_zh, item.match_reason_en))
                        .font(.system(size: 12.5)).foregroundColor(c.muted).lineLimit(2)
                    Text(item.path)
                        .font(.system(size: 11, design: .monospaced)).foregroundColor(c.disabled).lineLimit(1).truncationMode(.middle)
                    HStack(spacing: Space.s2) {
                        let isPreviewOpen = store.previewImages[item.id] != nil || store.previewTexts[item.id] != nil
                        let isPreviewLoading = store.loadingPreviewIDs.contains(item.id)
                        let isDownloading = store.downloadingIDs.contains(item.id)
                        pillAction(
                            isPreviewLoading ? l.t("加载中…", "Loading…") : (isPreviewOpen ? l.t("收起预览", "Hide") : l.t("预览", "Preview")),
                            accent: false
                        ) { store.previewMedia(item: item) }
                        pillAction(
                            isDownloading ? l.t("取回中…", "Fetching…") : l.t("取回原片", "Fetch"),
                            accent: true
                        ) { store.downloadMedia(item: item) }
                    }
                    .padding(.top, 2)

                    if let previewImg = store.previewImages[item.id] {
                        Image(nsImage: previewImg)
                            .resizable()
                            .aspectRatio(contentMode: .fit)
                            .frame(maxHeight: 200)
                            .clipShape(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous))
                            .overlay(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).strokeBorder(c.slotBorder, lineWidth: 1))
                            .padding(.top, Space.s1)
                    } else if let previewText = store.previewTexts[item.id] {
                        Text(previewText)
                            .font(.system(size: 12, design: .monospaced))
                            .foregroundColor(c.body)
                            .fixedSize(horizontal: false, vertical: true)
                            .padding(Space.s2)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .background(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).fill(c.codeFill))
                            .padding(.top, Space.s1)
                    }
                }
                .padding(Space.s3)
                .background(slotBg())
            }
        }

        // 4. Collapsible Compact Live Process Strip
        if useLiveBlur, let procs = s.external_processes, !procs.isEmpty {
            VStack(alignment: .leading, spacing: Space.s2) {
                Button(action: { store.showLiveProcesses.toggle() }) {
                    HStack {
                        Image(systemName: store.showLiveProcesses ? "chevron.down" : "chevron.right")
                            .font(.system(size: 10.5, weight: .semibold)).foregroundColor(c.muted)
                        Text(l.t("RTX 实时监测进程（\(procs.count)）", "Live RTX Processes (\(procs.count))"))
                            .font(.system(size: 12, weight: .semibold)).foregroundColor(c.muted)
                        Spacer()
                        Text(procs.prefix(3).map { $0.name }.joined(separator: " · "))
                            .font(.system(size: 11, design: .monospaced)).foregroundColor(c.disabled).lineLimit(1)
                    }
                }.buttonStyle(.plain)

                if store.showLiveProcesses {
                    ForEach(procs) { proc in
                        HStack {
                            Text(proc.name)
                                .font(.system(size: 12, weight: .medium, design: .monospaced))
                                .foregroundColor(c.ink)
                            Text("PID \(String(proc.pid))")
                                .font(.system(size: 11, design: .monospaced))
                                .foregroundColor(c.disabled)
                            Spacer()
                            Text("\(String(proc.ram_mb)) MB")
                                .font(.system(size: 11.5, design: .rounded))
                                .monospacedDigit()
                                .foregroundColor(c.primaryBright)
                        }
                    }
                }
            }
            .padding(.horizontal, Space.s3)
            .padding(.vertical, Space.s2)
            .background(slotBg())
        }
    }

    @ViewBuilder
    func accessAndVDeskSection(_ s: SparkSummary, _ l: L10n) -> some View {
        let c = store.colors
        if let vd = s.virtual_desktop {
            let isLocked = (vd.session_state == "locked" || vd.session_locked == true)
            let statusText: String = {
                if vd.remote_control_active { return l.t("ToDesk 远控中", "ToDesk Active") }
                if store.liveDesktopStreaming { return l.t("内嵌实时操控中", "Embedded Live") }
                if isLocked { return l.t("锁屏 / 无画面", "Locked / Blank") }
                if vd.display_ready { return l.t("内嵌可操控", "Ready") }
                return l.t("无显示器", "Headless")
            }()
            VStack(alignment: .leading, spacing: Space.s2) {
                HStack {
                    Text(l.t("内嵌交互式虚拟桌面 · 点击画面即可操控", "Embedded Interactive Virtual Desktop"))
                        .font(.system(size: 14, weight: .semibold)).foregroundColor(c.ink)
                    Spacer()
                    Text(statusText)
                        .font(.system(size: 11.5, weight: .semibold))
                        .foregroundColor(store.liveDesktopStreaming ? c.success : (vd.remote_control_active ? c.warning : c.primaryBright))
                }
                Text("\(vd.driver) · \(vd.resolution)" + (vd.arch.map { " · \($0)" } ?? ""))
                    .font(.system(size: 12)).foregroundColor(c.muted)

                HStack(spacing: Space.s2) {
                    pillAction(
                        store.liveDesktopStreaming ? l.t("停止实时画面", "Stop Live") : l.t("开启内嵌实时画面", "Start Live"),
                        accent: !store.liveDesktopStreaming
                    ) {
                        store.toggleLiveDesktopStreaming()
                    }
                    pillAction(store.capturingDesktop ? l.t("刷新中…", "Refreshing…") : l.t("刷新一帧", "Refresh"), accent: false) {
                        store.fetchLiveDesktopFrame()
                    }
                    pillAction(l.t("唤醒屏幕", "Wake"), accent: false) {
                        store.sendDesktopInput(["action": "wake"])
                    }
                }

                if let img = store.desktopScreenshotImage {
                    VStack(alignment: .leading, spacing: Space.s2) {
                        GeometryReader { geo in
                            ZStack {
                                Image(nsImage: img)
                                    .resizable()
                                    .aspectRatio(contentMode: .fill)
                                    .frame(width: geo.size.width, height: geo.size.height)
                                    .clipped()
                                if let pt = store.lastClickNormPoint {
                                    Circle()
                                        .stroke(c.primary, lineWidth: 2.5)
                                        .background(Circle().fill(c.primary.opacity(0.28)))
                                        .frame(width: 24, height: 24)
                                        .position(x: pt.x * geo.size.width, y: pt.y * geo.size.height)
                                }
                            }
                            .contentShape(Rectangle())
                            .gesture(
                                DragGesture(minimumDistance: 0)
                                    .onEnded { val in
                                        let nx = max(0.0, min(1.0, val.location.x / max(1, geo.size.width)))
                                        let ny = max(0.0, min(1.0, val.location.y / max(1, geo.size.height)))
                                        store.sendDesktopInput(["action": store.vdeskClickMode, "x": Double(nx), "y": Double(ny)])
                                    }
                            )
                        }
                        .aspectRatio(16.0 / 9.0, contentMode: .fit)
                        .clipShape(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous))
                        .overlay(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).strokeBorder(c.primary.opacity(0.45), lineWidth: 1))

                        HStack(spacing: Space.s1) {
                            ForEach([("click", l.t("单击", "Click")), ("double_click", l.t("双击", "2x")), ("right_click", l.t("右键", "Right"))], id: \.0) { modeId, label in
                                Button(action: { store.vdeskClickMode = modeId }) {
                                    Text(label)
                                        .font(.system(size: 11, weight: .semibold))
                                        .foregroundColor(store.vdeskClickMode == modeId ? c.accentFg : c.ink)
                                        .padding(.horizontal, 8).frame(height: 22)
                                        .background(Capsule().fill(store.vdeskClickMode == modeId ? c.primary : c.pillFill))
                                }.buttonStyle(.plain)
                            }
                            Button(action: { store.sendDesktopInput(["action": "scroll", "delta": 240]) }) {
                                Text("↑滚")
                                    .font(.system(size: 10.5, weight: .medium))
                                    .foregroundColor(c.ink)
                                    .padding(.horizontal, 6).frame(height: 22)
                                    .background(RoundedRectangle(cornerRadius: 6, style: .continuous).fill(c.pillFill))
                            }.buttonStyle(.plain)
                            Button(action: { store.sendDesktopInput(["action": "scroll", "delta": -240]) }) {
                                Text("↓滚")
                                    .font(.system(size: 10.5, weight: .medium))
                                    .foregroundColor(c.ink)
                                    .padding(.horizontal, 6).frame(height: 22)
                                    .background(RoundedRectangle(cornerRadius: 6, style: .continuous).fill(c.pillFill))
                            }.buttonStyle(.plain)
                            Spacer()
                            ForEach([("win", "Win"), ("esc", "Esc"), ("enter", "↵"), ("alt_tab", "Tab"), ("win_d", l.t("桌面", "Desk"))], id: \.0) { keyId, label in
                                Button(action: { store.sendDesktopInput(["action": "key", "key": keyId]) }) {
                                    Text(label)
                                        .font(.system(size: 10.5, weight: .medium, design: .monospaced))
                                        .foregroundColor(c.ink)
                                        .padding(.horizontal, 6).frame(height: 22)
                                        .background(RoundedRectangle(cornerRadius: 6, style: .continuous).fill(c.pillFill))
                                }.buttonStyle(.plain)
                            }
                        }

                        HStack(spacing: Space.s2) {
                            TextField(l.t("向 RTX 当前焦点窗口输入文字并回车…", "Type text to RTX desktop + Enter…"), text: $store.vdeskTypeText)
                                .textFieldStyle(.plain)
                                .font(.system(size: 12.5))
                                .foregroundColor(c.ink)
                                .padding(.horizontal, Space.s2).frame(height: 28)
                                .background(
                                    RoundedRectangle(cornerRadius: Radius.chip, style: .continuous)
                                        .fill(c.composerFill)
                                        .overlay(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).strokeBorder(c.composerBorder, lineWidth: 0.9))
                                )
                                .onSubmit {
                                    let txt = store.vdeskTypeText.trimmingCharacters(in: .whitespacesAndNewlines)
                                    guard !txt.isEmpty else { return }
                                    store.vdeskTypeText = ""
                                    store.sendDesktopInput(["action": "type", "text": txt, "press_enter": true])
                                }
                            pillAction(l.t("输入", "Send"), accent: true) {
                                let txt = store.vdeskTypeText.trimmingCharacters(in: .whitespacesAndNewlines)
                                guard !txt.isEmpty else { return }
                                store.vdeskTypeText = ""
                                store.sendDesktopInput(["action": "type", "text": txt, "press_enter": true])
                            }
                        }
                    }
                } else {
                    VStack(alignment: .leading, spacing: Space.s2) {
                        Text(
                            store.vdeskStatusNote
                            ?? l.t(
                                "本页已内置画面显示与点击/滚轮/键盘操控；当前未显示画面是因为 Windows 处于无显示器或锁屏会话，系统暂停了桌面渲染。点下方「唤起远程桌面 (RDP)」或「打开 ToDesk」解锁后，点「开启内嵌实时画面」即可在本窗口内直接操控。",
                                "Embedded click/scroll/type control is built into this tab. Windows currently has no active unlocked display session; unlock once via RDP or ToDesk, then click Start Live."
                            )
                        )
                            .font(.system(size: 12.5))
                            .foregroundColor(c.body)
                            .lineSpacing(4)
                            .fixedSize(horizontal: false, vertical: true)

                        HStack(spacing: Space.s2) {
                            pillAction(l.t("唤起远程桌面 (RDP)", "Open RDP"), accent: true) {
                                store.openRDPConnection()
                            }
                            pillAction(l.t("打开本机 ToDesk", "Open ToDesk"), accent: false) {
                                store.openToDeskApp()
                            }
                        }
                        Text(l.t("永久无屏免解锁方案（Windows 11 ARM64）：插一枚 HDMI/DP 显卡欺骗器，或在 RTX 上安装 VirtualDisplayDriver-ARM64 驱动。", "Permanent headless tip (Win11 ARM64): attach an HDMI/DP dummy plug or install VirtualDisplayDriver-ARM64."))
                            .font(.system(size: 11)).foregroundColor(c.disabled)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    .padding(Space.s3)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(
                        RoundedRectangle(cornerRadius: Radius.chip, style: .continuous)
                            .fill(c.subCardFill)
                            .overlay(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).strokeBorder(c.subCardBorder, lineWidth: 0.8))
                    )
                }
            }
            .padding(Space.s3)
            .background(slotBg())
        }

        if !store.localTools.isEmpty {
            VStack(alignment: .leading, spacing: Space.s2) {
                HStack {
                    Text(l.t("受控本机工具与双烤测试", "Controlled Local Tools & Stress"))
                        .font(.system(size: 13.5, weight: .semibold)).foregroundColor(c.ink)
                    Spacer()
                    if s.stress_state?.active == true {
                        pillAction(l.t("停止双烤/工具", "Stop All"), accent: true) { store.stopStressOrTool() }
                    }
                }
                ForEach(store.localTools) { tool in
                    HStack(spacing: Space.s2) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(tool.name)
                                .font(.system(size: 13, weight: .medium)).foregroundColor(c.ink)
                            Text(tool.path)
                                .font(.system(size: 10.5, design: .monospaced)).foregroundColor(c.disabled).lineLimit(1).truncationMode(.middle)
                        }
                        Spacer()
                        pillAction(l.t("启动", "Launch"), accent: tool.id == "tuba") {
                            store.launchLocalTool(tool.id)
                        }
                    }
                }
            }
            .padding(Space.s3)
            .background(slotBg())
        }

        let allAcc = (s.pending_access ?? []) + (s.active_access ?? [])
        if allAcc.isEmpty {
            Text(l.t("当前没有待放行的 ToDesk 接入请求。", "No pending ToDesk access requests."))
                .font(.system(size: 12.5)).foregroundColor(c.muted)
                .padding(Space.s3)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(slotBg())
        } else {
            ForEach(allAcc) { req in
                VStack(alignment: .leading, spacing: Space.s2) {
                    HStack {
                        Text("\(req.tool) · \(l.t(req.requester, req.requester_en))")
                            .font(.system(size: 13.5, weight: .semibold)).foregroundColor(c.ink)
                        Spacer()
                        Text(req.status)
                            .font(.system(size: 11.5, weight: .medium))
                            .foregroundColor(req.status == "pending" ? c.warning : c.primaryBright)
                    }
                    Text(l.t(req.reason_zh, req.reason_en))
                        .font(.system(size: 12.5)).foregroundColor(c.muted)
                    HStack(spacing: Space.s2) {
                        if req.status == "pending" {
                            pillAction(l.t("放行 30 分钟", "Approve 30m"), accent: true) { store.decideAccess(id: req.id, action: "approve", ttl: 30) }
                            pillAction(l.t("拒绝", "Reject"), accent: false) { store.decideAccess(id: req.id, action: "reject") }
                        } else {
                            pillAction(l.t("立即收回放行", "Revoke Now"), accent: false) { store.decideAccess(id: req.id, action: "revoke") }
                        }
                    }
                }
                .padding(Space.s3)
                .background(slotBg())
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

        let cell = VStack(alignment: .leading, spacing: 3) {
            HStack(spacing: 4) {
                Circle().fill(dotColor).frame(width: 6, height: 6)
                Text(shortTitle)
                    .font(.system(size: 10.5, weight: .semibold))
                    .foregroundColor(isTargeted ? c.primary : c.muted)
                    .lineLimit(1)
                Spacer(minLength: 2)
                if isCloud {
                    Text("0G")
                        .font(.system(size: 10, weight: .semibold, design: .rounded)).monospacedDigit()
                        .foregroundColor(c.primaryBright)
                } else if let sz = role?.size_gb {
                    Text(String(format: "%.1fG", sz))
                        .font(.system(size: 10, design: .rounded)).monospacedDigit().foregroundColor(c.disabled)
                }
            }

            Text(shortModelName)
                .font(.system(size: 11.5, weight: .semibold, design: .rounded))
                .foregroundColor(role?.model == nil ? c.disabled : (isCloud ? c.primaryBright : c.ink))
                .lineLimit(1)

            HStack(spacing: 4) {
                if isTargeted {
                    Text(l.t("松手放入", "Drop"))
                        .font(.system(size: 9.5, weight: .bold))
                        .foregroundColor(c.accentFg)
                        .padding(.horizontal, 6).frame(height: 16)
                        .background(Capsule().fill(c.primary))
                } else if visionWarn {
                    Text(l.t("非视觉", "No Vis"))
                        .font(.system(size: 9.5, weight: .semibold))
                        .foregroundColor(c.warningBadgeFg)
                        .padding(.horizontal, 5).frame(height: 16)
                        .background(Capsule().fill(c.warningBadgeFill))
                } else if isCloud {
                    Text(l.t("云端", "Cloud"))
                        .font(.system(size: 9.5, weight: .semibold))
                        .foregroundColor(c.primaryBright)
                        .padding(.horizontal, 5).frame(height: 16)
                        .background(Capsule().fill(c.primary.opacity(0.14)))
                } else if role?.pinned == true {
                    Text(l.t("固定", "Pin"))
                        .font(.system(size: 9.5, weight: .semibold))
                        .foregroundColor(c.primaryBright)
                        .padding(.horizontal, 5).frame(height: 16)
                        .background(Capsule().fill(c.primary.opacity(0.14)))
                } else {
                    Text(l.t("自动", "Auto"))
                        .font(.system(size: 9.5, weight: .medium))
                        .foregroundColor(c.disabled)
                        .padding(.horizontal, 5).frame(height: 16)
                        .background(Capsule().fill(c.pillFill))
                }
                Spacer(minLength: 2)
                Menu {
                    Button(l.t("恢复自动", "Auto")) {
                        store.assignModelRole(role: roleKey, model: "auto")
                    }
                    if !runnableModels.isEmpty {
                        Divider()
                        ForEach(runnableModels) { m in
                            let vis = (m.supports_vision == true) ? l.t(" · 看图", " · Vis") : ""
                            let sz = (m.backend == "cloud_api") ? l.t(" · 云端0G", " · 0G") : (m.size_gb.map { String(format: " (%.1fG)", $0) } ?? "")
                            Button("\(prettyModelName(m.name))\(sz)\(vis)") {
                                store.assignModelRole(role: roleKey, model: m.name)
                            }
                        }
                    }
                } label: {
                    Text(l.t("换", "Pick"))
                        .font(.system(size: 9.5, weight: .medium))
                        .foregroundColor(c.muted)
                        .padding(.horizontal, 5).frame(height: 16)
                        .background(RoundedRectangle(cornerRadius: 4, style: .continuous).fill(c.pillFill))
                }
                .menuStyle(.borderlessButton)
                .fixedSize()
            }
        }
        .padding(.vertical, 6).padding(.horizontal, 7)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(
            RoundedRectangle(cornerRadius: Radius.chip, style: .continuous)
                .fill(isTargeted ? c.primary.opacity(store.isDarkTheme ? 0.24 : 0.14) : (isCloud ? c.primary.opacity(store.isDarkTheme ? 0.10 : 0.06) : c.subCardFill))
                .overlay(
                    RoundedRectangle(cornerRadius: Radius.chip, style: .continuous)
                        .strokeBorder(
                            isTargeted ? c.primary : (visionWarn ? c.warning : (isCloud ? c.primary.opacity(0.45) : c.subCardBorder)),
                            style: StrokeStyle(lineWidth: isTargeted ? 1.8 : 0.9, dash: isTargeted ? [4, 3] : [])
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
            VStack(alignment: .leading, spacing: 6) {
                // Row 1: Crisp Title + Local VRAM Pill + Test & Auto Actions
                HStack(spacing: Space.s1) {
                    Text(l.t("架构编排", "Org Dock"))
                        .font(.system(size: 12.5, weight: .semibold)).foregroundColor(c.ink)
                    if let vb = org.vram_budget {
                        let shownUsed: Double = isCloudHybrid
                            ? ((vb.router_gb ?? 0) + 0.4 + (vb.vision_gb ?? 0))
                            : (isAllRes ? (vb.all_three_gb ?? 0) : (vb.combined_gb ?? 0))
                        let coOk = isCloudHybrid || (org.co_resident_ok == true)
                        Text(String(format: "%.1f/%.0fG", shownUsed, vb.total_gb ?? 48))
                            .font(.system(size: 10.5, weight: .semibold, design: .rounded)).monospacedDigit()
                            .foregroundColor(coOk ? c.success : c.warning)
                            .padding(.horizontal, 6).frame(height: 18)
                            .background(Capsule().fill((coOk ? c.success : c.warning).opacity(0.14)))
                    }
                    Spacer()
                    Button(action: { store.runArchitecturePipelineTest() }) {
                        Text(store.testingArchitecture ? l.t("联调中…", "Testing…") : l.t("全链路联调", "Test"))
                            .font(.system(size: 10.5, weight: .semibold))
                            .foregroundColor(c.accentFg)
                            .padding(.horizontal, 8).frame(height: 20)
                            .background(Capsule().fill(c.primary))
                    }.buttonStyle(.plain)
                    Button(action: { store.resetAllModelRoles() }) {
                        Text(l.t("自动", "Auto"))
                            .font(.system(size: 10.5, weight: .medium))
                            .foregroundColor(c.muted)
                            .padding(.horizontal, 7).frame(height: 20)
                            .background(Capsule().fill(c.pillFill))
                    }.buttonStyle(.plain)
                }

                // Row 2: Compact 1-Click Architecture Presets (混编主力 | 三层同驻 | 优势布局) — zero truncation, zero prose!
                if let presets = org.presets, !presets.isEmpty {
                    HStack(spacing: 5) {
                        ForEach(presets) { p in
                            let isCur = p.active == true
                            let isAdv = p.id == "advantage_hybrid"
                            Button(action: { store.applyArchitecturePreset(presetId: p.id) }) {
                                HStack(spacing: 4) {
                                    if isAdv {
                                        Image(systemName: "cloud.fill")
                                            .font(.system(size: 9.5))
                                            .foregroundColor(isCur ? c.accentFg : c.primaryBright)
                                    }
                                    Text(l.lang == .zh ? p.title_zh : p.title_en)
                                        .font(.system(size: 11, weight: .semibold))
                                        .foregroundColor(isCur ? c.accentFg : c.ink)
                                        .lineLimit(1)
                                    Text(l.lang == .zh ? p.strategy_zh : p.strategy_en)
                                        .font(.system(size: 9.5, weight: .medium, design: .rounded))
                                        .foregroundColor(isCur ? c.accentFg.opacity(0.85) : c.muted)
                                        .lineLimit(1)
                                }
                                .padding(.horizontal, 7)
                                .frame(maxWidth: .infinity, minHeight: 24)
                                .background(
                                    RoundedRectangle(cornerRadius: 7, style: .continuous)
                                        .fill(isCur ? c.primary : c.subCardFill)
                                        .overlay(
                                            RoundedRectangle(cornerRadius: 7, style: .continuous)
                                                .strokeBorder(isCur ? c.primary : c.subCardBorder, lineWidth: 0.8)
                                        )
                                )
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }

                // Row 3: 3-column horizontal sticky drop targets — ALWAYS visible even when scrolling bottom of model pool!
                HStack(spacing: 5) {
                    compactOrgDropCell(
                        roleKey: "router_search",
                        shortTitle: l.t("① 调度", "1·Route"),
                        role: org.roles?.router_search,
                        runnableModels: runnableModels,
                        l: l
                    )
                    Image(systemName: "arrow.right")
                        .font(.system(size: 9, weight: .bold))
                        .foregroundColor(c.disabled)
                    compactOrgDropCell(
                        roleKey: "main_reasoning",
                        shortTitle: l.t("② 主力", "2·Main"),
                        role: org.roles?.main_reasoning,
                        runnableModels: runnableModels,
                        l: l
                    )
                    Image(systemName: "arrow.right")
                        .font(.system(size: 9, weight: .bold))
                        .foregroundColor(c.disabled)
                    compactOrgDropCell(
                        roleKey: "vision",
                        shortTitle: l.t("③ 视觉", "3·Vision"),
                        role: org.roles?.vision,
                        runnableModels: runnableModels,
                        l: l
                    )
                }

                // Row 4: Visual 48GB VRAM Stacked Bar
                if let vb = org.vram_budget, let tot = vb.total_gb, tot > 0 {
                    let rGb = vb.router_gb ?? 0
                    let mGb = vb.main_gb ?? 0
                    let vGb = vb.vision_gb ?? 0
                    let freeCloud = max(0.0, tot - (rGb + 0.4 + vGb))
                    VStack(alignment: .leading, spacing: 3) {
                        GeometryReader { geo in
                            let w = max(1, geo.size.width)
                            let rw = min(w * 0.25, w * CGFloat(max(0, rGb + 0.4) / tot))
                            let mw = isCloudHybrid ? 0 : min(w - rw, w * CGFloat(max(0, mGb) / tot))
                            let vw = (isAllRes || isCloudHybrid) ? min(max(0, w - rw - mw), w * CGFloat(max(0, vGb) / tot)) : 0
                            ZStack(alignment: .leading) {
                                Capsule().fill(c.barTrack)
                                HStack(spacing: 1.5) {
                                    if rw > 1 { RoundedRectangle(cornerRadius: 3).fill(c.success).frame(width: max(6, rw)) }
                                    if mw > 1 { RoundedRectangle(cornerRadius: 3).fill(c.primary).frame(width: max(6, mw)) }
                                    if vw > 1 { RoundedRectangle(cornerRadius: 3).fill(c.warning).frame(width: max(6, vw)) }
                                }
                                .clipShape(Capsule())
                            }
                        }
                        .frame(height: 6)
                        HStack(spacing: Space.s2) {
                            Text(String(format: "●①%.1fG", rGb + 0.4)).font(.system(size: 10)).foregroundColor(c.success)
                            if isCloudHybrid {
                                Text(l.t("☁②云0G", "☁2:0G")).font(.system(size: 10, weight: .semibold)).foregroundColor(c.primaryBright)
                                Text(String(format: "●③%.1fG", vGb)).font(.system(size: 10)).foregroundColor(c.warning)
                            } else {
                                Text(String(format: "●②%.1fG", mGb)).font(.system(size: 10)).foregroundColor(c.primary)
                                Text(String(format: "●③%.1fG(%@)", vGb, isAllRes ? l.t("同驻", "live") : l.t("热切", "swap"))).font(.system(size: 10)).foregroundColor(c.warning)
                            }
                            Spacer()
                            if isCloudHybrid {
                                Text(String(format: l.t("余 %.0fG 显存", "%.0fG free"), freeCloud))
                                    .font(.system(size: 10, weight: .semibold)).foregroundColor(c.success).lineLimit(1)
                            } else if let stText = l.lang == .zh ? org.vram_strategy_zh : org.vram_strategy_en {
                                Text(stText).font(.system(size: 10, weight: .semibold)).foregroundColor(c.primaryBright).lineLimit(1)
                            }
                        }
                    }
                }
            }
            .padding(Space.s2)
            .background(slotBg())
        }
    }

    @ViewBuilder
    func ttftAndModelsSection(_ s: SparkSummary, _ l: L10n) -> some View {
        let c = store.colors
        let allModels = store.inventory.windows + store.inventory.wsl

        // 0. Compact Pipeline Test Trace (only rendered after running a test — zero clutter at rest)
        if let stages = s.model_org?.last_test?.stages, !stages.isEmpty {
            VStack(alignment: .leading, spacing: 3) {
                if let sum = l.lang == .zh ? s.model_org?.last_test?.summary_zh : s.model_org?.last_test?.summary_en, !sum.isEmpty {
                    Text(sum)
                        .font(.system(size: 11.5, weight: .semibold))
                        .foregroundColor(s.model_org?.last_test?.ok == true ? c.success : c.primaryBright)
                }
                ForEach(stages) { stg in
                    HStack(alignment: .top, spacing: 5) {
                        Text(stg.ok ? "✓" : "✗")
                            .font(.system(size: 11, weight: .bold))
                            .foregroundColor(stg.ok ? c.success : c.error)
                        Text(stg.note_zh)
                            .font(.system(size: 11))
                            .foregroundColor(c.body)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
            .padding(Space.s2)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(slotBg())
        }

        // 1. Draggable Model Pool (directly below sticky dock — grab any card and drop onto ① ② ③ above!)
        VStack(alignment: .leading, spacing: Space.s2) {
            HStack {
                Text(l.t("模型池（\(allModels.count)）", "Models (\(allModels.count))"))
                    .font(.system(size: 13, weight: .semibold)).foregroundColor(c.ink)
                Text(l.t("拖入上方", "Drag up"))
                    .font(.system(size: 10.5)).foregroundColor(c.disabled)
                Spacer()
                if let curSel = s.inference?.selected_model {
                    Text(l.t("默认：\(prettyModelName(curSel))", "Active: \(prettyModelName(curSel))"))
                        .font(.system(size: 11, weight: .medium)).foregroundColor(c.primaryBright).lineLimit(1)
                }
            }

            ForEach(allModels) { m in
                let isSelected = s.inference?.selected_model == m.name
                let isRunnable = m.runnable ?? (m.location == "ollama")
                let isCloud = m.backend == "cloud_api"
                let backendLabel = isCloud ? l.t("云端", "Cloud") : ((m.backend == "llama_cpp") ? "llama.cpp" : ((m.backend == "ollama" || m.location == "ollama") ? "Ollama" : l.t("目录", "Dir")))
                let statusColor: Color = {
                    if isCloud { return c.primary }
                    switch m.self_check_status {
                    case "ok": return c.success
                    case "ready": return c.primary
                    case "error": return c.error
                    default: return c.warning
                    }
                }()
                let shortName = prettyModelName(m.name)
                let isRouter = s.model_org?.roles?.router_search?.model == m.name
                let isMain = s.model_org?.roles?.main_reasoning?.model == m.name
                let isVision = s.model_org?.roles?.vision?.model == m.name

                let card = VStack(alignment: .leading, spacing: 4) {
                    HStack(spacing: 6) {
                        if isRunnable {
                            Image(systemName: "line.3.horizontal")
                                .font(.system(size: 10, weight: .semibold))
                                .foregroundColor(c.disabled)
                        }
                        Circle().fill(statusColor).frame(width: 7, height: 7)
                        Text(shortName)
                            .font(.system(size: 12.5, weight: .semibold)).foregroundColor(c.ink)
                            .lineLimit(1)
                        Text(backendLabel)
                            .font(.system(size: 10, weight: .semibold))
                            .foregroundColor(isCloud ? c.primaryBright : (m.backend == "llama_cpp" ? c.warningBadgeFg : c.ink))
                            .padding(.horizontal, 5).frame(height: 17)
                            .background(Capsule().fill(isCloud ? c.primary.opacity(0.14) : (m.backend == "llama_cpp" ? c.warningBadgeFill : c.pillFill)))
                        if m.supports_vision == true {
                            Text(l.t("看图", "Vision"))
                                .font(.system(size: 10, weight: .semibold))
                                .foregroundColor(c.accentFg)
                                .padding(.horizontal, 5).frame(height: 17)
                                .background(Capsule().fill(c.primary))
                        }
                        if isRouter {
                            Text(l.t("①调度", "1·Route"))
                                .font(.system(size: 9.5, weight: .bold))
                                .foregroundColor(c.success)
                                .padding(.horizontal, 5).frame(height: 17)
                                .background(Capsule().fill(c.success.opacity(0.14)))
                        }
                        if isMain {
                            Text(l.t("②主力", "2·Main"))
                                .font(.system(size: 9.5, weight: .bold))
                                .foregroundColor(c.primaryBright)
                                .padding(.horizontal, 5).frame(height: 17)
                                .background(Capsule().fill(c.primary.opacity(0.14)))
                        }
                        if isVision {
                            Text(l.t("③视觉", "3·Vis"))
                                .font(.system(size: 9.5, weight: .bold))
                                .foregroundColor(c.warning)
                                .padding(.horizontal, 5).frame(height: 17)
                                .background(Capsule().fill(c.warningBadgeFill.opacity(store.isDarkTheme ? 0.22 : 0.85)))
                        }
                        Spacer()
                        Text(isCloud ? "0G" : (m.size_gb.map { String(format: "%.1fG", $0) } ?? "—"))
                            .font(.system(size: 11.5, design: .rounded)).monospacedDigit()
                            .foregroundColor(isCloud ? c.primaryBright : c.muted)
                    }

                    HStack(spacing: Space.s2) {
                        let noteText: String = {
                            if let ttft = m.last_ttft_ms, let tps = m.last_tokens_per_sec {
                                return l.t("首字 \(ttft)ms · \(String(format: "%.0f", tps)) t/s", "TTFT \(ttft)ms · \(String(format: "%.0f", tps)) t/s")
                            }
                            if isCloud {
                                return l.t("云端 API · 0G 本地显存", "Cloud API · 0G VRAM")
                            }
                            return isRunnable ? l.t("就绪 · 拖入上方层位", "Ready · drag up") : m.location
                        }()
                        Text(noteText)
                            .font(.system(size: 11))
                            .foregroundColor(c.muted)
                            .lineLimit(1)
                        Spacer()
                        if isRunnable {
                            Menu {
                                Button(l.t("设为 ① 调度", "1 · Router")) {
                                    store.assignModelRole(role: "router_search", model: m.name)
                                }
                                Button(l.t("设为 ② 主力", "2 · Main")) {
                                    store.assignModelRole(role: "main_reasoning", model: m.name)
                                }
                                Button(l.t("设为 ③ 视觉", "3 · Vision")) {
                                    store.assignModelRole(role: "vision", model: m.name)
                                }
                            } label: {
                                Text(l.t("分配 ▾", "Role ▾"))
                                    .font(.system(size: 10.5, weight: .medium))
                                    .foregroundColor(c.ink)
                                    .padding(.horizontal, 7).frame(height: 22)
                                    .background(Capsule().fill(c.pillFill))
                            }
                            .menuStyle(.borderlessButton)
                            .fixedSize()

                            Button(action: { store.probeSingleModel(m.name) }) {
                                Text(l.t("测速", "Probe"))
                                    .font(.system(size: 10.5, weight: .medium))
                                    .foregroundColor(c.ink)
                                    .padding(.horizontal, 7).frame(height: 22)
                                    .background(Capsule().fill(c.pillFill))
                            }.buttonStyle(.plain)
                            Button(action: { store.selectMonitoredModel(mode: "manual", model: m.name) }) {
                                Text(isSelected ? l.t("使用中", "Active") : l.t("选用", "Use"))
                                    .font(.system(size: 10.5, weight: .semibold))
                                    .foregroundColor(isSelected ? c.accentFg : c.ink)
                                    .padding(.horizontal, 7).frame(height: 22)
                                    .background(Capsule().fill(isSelected ? c.primary : c.pillFill))
                            }.buttonStyle(.plain)
                        }
                    }
                }
                .padding(.vertical, 6)
                .padding(.horizontal, Space.s2)
                .background(
                    RoundedRectangle(cornerRadius: Radius.chip, style: .continuous)
                        .fill(c.subCardFill)
                        .overlay(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).strokeBorder(c.subCardBorder, lineWidth: 0.8))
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
        .background(slotBg())

        // 2. Compact Self-Check Bar
        VStack(alignment: .leading, spacing: Space.s2) {
            HStack(spacing: Space.s2) {
                Text(l.t("模型自检", "Self-Check"))
                    .font(.system(size: 13, weight: .semibold)).foregroundColor(c.ink)
                if let sum = l.lang == .zh ? s.self_check?.summary_zh : s.self_check?.summary_en, !sum.isEmpty {
                    Text(sum)
                        .font(.system(size: 11)).foregroundColor(c.primaryBright).lineLimit(1)
                }
                Spacer()
            }
            if s.self_check?.running == true, let total = s.self_check?.total, total > 0 {
                let done = s.self_check?.done ?? 0
                ProgressView(value: Double(done), total: Double(total))
                    .tint(c.primary)
            }
            HStack(spacing: Space.s2) {
                pillAction(store.selfCheckingModels ? l.t("自检中…", "Checking…") : l.t("快速自检", "Quick Check"), accent: true) {
                    store.runModelSelfCheck(mode: "static")
                }
                pillAction(l.t("全量测速", "Benchmark"), accent: false) {
                    store.runModelSelfCheck(mode: "live")
                }
                pillAction(l.t("自动选模", "Auto"), accent: false) {
                    store.selectMonitoredModel(mode: "auto")
                }
            }
        }
        .padding(Space.s3)
        .background(slotBg())

        // 3. Compact Add Small Models Card
        VStack(alignment: .leading, spacing: Space.s2) {
            Text(l.t("添加小模型", "Add Small Models"))
                .font(.system(size: 13, weight: .semibold)).foregroundColor(c.ink)

            let presets: [(String, String)] = [
                ("hf.co/tencent/WePocketModel1.0-2B-GGUF:Q4_K_M", "WePocket 2B · 1.4G"),
                ("hf.co/bartowski/tencent_Hunyuan-1.8B-Instruct-GGUF:Q4_K_M", "混元 1.8B · 1.1G"),
                ("hf.co/bartowski/tencent_Hunyuan-4B-Instruct-GGUF:Q4_K_M", "混元 4B · 2.4G"),
                ("qwen3:4b", "Qwen3 4B · 2.5G"),
                ("qwen2.5vl:7b", "Qwen2.5VL 7B · 看图"),
                ("gemma3:4b", "Gemma3 4B · 多模态"),
            ]
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 150), spacing: Space.s2)], alignment: .leading, spacing: Space.s2) {
                ForEach(presets, id: \.0) { tag, label in
                    let installed = allModels.contains { $0.name.lowercased() == tag.lowercased() }
                    Button(action: {
                        if !installed { store.pullModel(tag: tag) }
                    }) {
                        HStack(spacing: 4) {
                            Image(systemName: installed ? "checkmark.circle.fill" : "arrow.down.circle")
                                .font(.system(size: 11))
                            Text(label)
                                .font(.system(size: 11, weight: .medium))
                                .lineLimit(1)
                        }
                        .foregroundColor(installed ? c.success : c.ink)
                        .padding(.horizontal, Space.s2).frame(maxWidth: .infinity, minHeight: 26, alignment: .leading)
                        .background(
                            RoundedRectangle(cornerRadius: Radius.chip, style: .continuous)
                                .fill(c.subCardFill)
                                .overlay(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).strokeBorder(installed ? c.success.opacity(0.45) : c.subCardBorder, lineWidth: 0.8))
                        )
                    }
                    .buttonStyle(.plain)
                    .disabled(installed || s.model_pull?.running == true)
                }
            }

            HStack(spacing: Space.s2) {
                TextField(l.t("自定义 Ollama / hf.co 标签", "Custom Ollama / hf.co tag"), text: $store.customPullTag)
                    .textFieldStyle(.plain)
                    .font(.system(size: 12.5))
                    .foregroundColor(c.ink)
                    .padding(.horizontal, Space.s2)
                    .frame(height: 28)
                    .background(
                        RoundedRectangle(cornerRadius: Radius.chip, style: .continuous)
                            .fill(c.composerFill)
                            .overlay(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).strokeBorder(c.composerBorder, lineWidth: 0.9))
                    )
                    .onSubmit {
                        let tag = store.customPullTag
                        store.customPullTag = ""
                        store.pullModel(tag: tag)
                    }
                if s.model_pull?.running == true {
                    Button(action: { store.cancelModelPull() }) {
                        Text(l.t("取消拉取", "Cancel"))
                            .font(.system(size: 12, weight: .semibold))
                            .foregroundColor(.white)
                            .padding(.horizontal, Space.s3).frame(height: 28)
                            .background(Capsule().fill(c.error))
                    }.buttonStyle(.plain)
                } else {
                    pillAction(l.t("拉取", "Pull"), accent: true) {
                        let tag = store.customPullTag
                        store.customPullTag = ""
                        store.pullModel(tag: tag)
                    }
                }
            }

            if let mp = s.model_pull, (mp.running == true || (mp.message_zh?.isEmpty == false)) {
                VStack(alignment: .leading, spacing: 4) {
                    HStack(spacing: Space.s2) {
                        Text(l.t(mp.message_zh ?? "", mp.message_en ?? ""))
                            .font(.system(size: 11.5, weight: .medium))
                            .foregroundColor(mp.status == "failed" ? c.error : (mp.status == "cancelled" ? c.warning : c.primaryBright))
                            .fixedSize(horizontal: false, vertical: true)
                        Spacer()
                        if mp.running == true {
                            Button(action: { store.cancelModelPull() }) {
                                Text(l.t("打断", "Stop"))
                                    .font(.system(size: 10.5, weight: .semibold))
                                    .foregroundColor(c.error)
                                    .padding(.horizontal, 7).frame(height: 20)
                                    .background(Capsule().fill(c.error.opacity(0.14)))
                            }.buttonStyle(.plain)
                        }
                    }
                    if mp.running == true {
                        ProgressView(value: Double(mp.percent ?? 0), total: 100.0)
                            .tint(c.primary)
                    }
                }
                .padding(.top, 2)
            }
        }
        .padding(Space.s3)
        .background(slotBg())
    }

    func slotBg() -> some View {
        let c = store.colors
        return RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
            .fill(c.slotFill)
            .overlay(RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous).strokeBorder(c.slotBorder, lineWidth: 0.9))
    }

    func pillAction(_ title: String, accent: Bool, action: @escaping () -> Void) -> some View {
        let c = store.colors
        return Button(action: action) {
            Text(title)
                .font(.system(size: 12, weight: .semibold))
                .foregroundColor(accent ? c.accentFg : c.ink)
                .padding(.horizontal, Space.s3).frame(height: 28)
                .background(Capsule().fill(accent ? c.primary : c.pillFill))
        }.buttonStyle(.plain)
    }
}

// MARK: - Custom RTX Spark Monochrome Front-Grille Menu Bar Icon
func makeSparkMenuBarIcon() -> NSImage {
    let img = NSImage(size: NSSize(width: 18, height: 18), flipped: false) { rect in
        NSColor.black.setStroke()
        NSColor.black.setFill()
        let frame = NSBezierPath(roundedRect: NSRect(x: 1.5, y: 1.5, width: 15, height: 15), xRadius: 3.4, yRadius: 3.4)
        frame.lineWidth = 1.4
        frame.stroke()

        let coords: [CGFloat] = [4.6, 7.9, 11.2]
        for (rIdx, y) in coords.enumerated() {
            for (cIdx, x) in coords.enumerated() {
                if rIdx == 1 && cIdx == 2 {
                    NSBezierPath(ovalIn: NSRect(x: x - 0.3, y: y - 0.3, width: 2.8, height: 2.8)).fill()
                } else {
                    NSBezierPath(roundedRect: NSRect(x: x, y: y, width: 2.0, height: 2.0), xRadius: 0.4, yRadius: 0.4).fill()
                }
            }
        }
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
        p.hasShadow = true // Native macOS WindowServer shadow traces the exact rounded silhouette with zero rectangular halo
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
        // Disable full-window background drag when expanded so dragging model cards or selecting text never drags the window;
        // top 82px title bar stays 100% draggable via WindowTitleDragHandle + GlassPanel fallback.
        p.isMovableByWindowBackground = !expanded
        p.allowBackgroundDrag = !expanded
        p.titleBarDragHeight = expanded ? 82 : 0
        let newSize: NSSize = expanded
            ? (wide ? NSSize(width: 660, height: 640) : NSSize(width: 520, height: 640))
            : NSSize(width: 420, height: 200)
        let vis = (p.screen ?? NSScreen.main)?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 900)
        let cur = p.frame
        let topY = cur.maxY
        // Anchor exact top-left corner in place; only clamp if expanding would cross screen edge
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
            return
        }
        let sz = store.isPageExpanded
            ? (store.isWideDrawer ? NSSize(width: 660, height: 640) : NSSize(width: 520, height: 640))
            : NSSize(width: 420, height: 200)
        let p = makePanel(id: "main", size: sz, offsetY: 24, root:
            UnifiedSparkWindowView(
                store: store,
                onHide: { [weak self] in self?.mainPanel?.orderOut(nil) },
                onShowCompact: { [weak self] in
                    self?.mainPanel?.orderOut(nil)
                    self?.showCompact()
                },
                onMenu: { [weak self] in self?.openMenu() }
            )
        )
        p.isMovableByWindowBackground = !store.isPageExpanded
        p.allowBackgroundDrag = !store.isPageExpanded
        p.titleBarDragHeight = store.isPageExpanded ? 82 : 0
        mainPanel = p
        p.orderFrontRegardless()
    }

    func showExpanded() {
        if let p = mainPanel {
            if p.isVisible && !store.isPageExpanded {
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
        let statusTitle: String = {
            if store.useDemoMode { return l.t("状态：演示模式", "Status: Demo Mode") }
            if !store.connected { return l.t("状态：未连接本地服务", "Status: Daemon Offline") }
            if store.summary.node_state == "offline" { return l.t("状态：RTX 工作站离线", "Status: RTX Offline") }
            let mode = store.summary.collector_mode == "ssh_monitor" ? "SSH" : "Live"
            return l.t("状态：实时在线 (\(mode))", "Status: Connected (\(mode))")
        }()
        let statusRow = m.addItem(withTitle: statusTitle, action: nil, keyEquivalent: "")
        statusRow.isEnabled = false
        m.addItem(.separator())
        func add(_ title: String, _ tag: Int, _ on: Bool = false) {
            let item = m.addItem(withTitle: title, action: #selector(handleMenu(_:)), keyEquivalent: "")
            item.target = self
            item.tag = tag
            item.state = on ? .on : .off
        }
        add(l.t("1:1 静默小卡", "1:1 Compact Card"), 1, compactPanel?.isVisible == true)
        add(l.t("一体化主窗口（小组件形态）", "Unified Window (Widget)"), 2, mainPanel?.isVisible == true && !store.isPageExpanded)
        add(l.t("展开完整页面（对话 / 虚拟屏 / 模型）", "Expand Full Page"), 3, mainPanel?.isVisible == true && store.isPageExpanded)
        m.addItem(.separator())
        add(l.t("保持置顶", "Keep on Top"), 4, prefs.bool(forKey: "spark_pin"))
        add(l.t("按需首字延迟检测 (TTFT)", "Probe TTFT Now"), 5)
        add(l.t("立即刷新", "Refresh Now"), 6)
        m.addItem(.separator())
        add(l.t("外观：浅色纯净白", "Appearance: Clean Light"), 15, store.theme == .light)
        add(l.t("外观：深色夜幕", "Appearance: Dark Glass"), 16, store.theme == .dark)
        m.addItem(.separator())
        add("简体中文", 10, store.lang == .zh)
        add("English", 11, store.lang == .en)
        m.addItem(.separator())
        add(l.t("一键内嵌部署到 RTX…", "Deploy & Connect RTX…"), 14)
        add(l.t("连接设置…", "Connection Settings…"), 12)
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
        case 6: store.refreshNow()
        case 10: store.setLanguage(.zh)
        case 11: store.setLanguage(.en)
        case 15: store.setTheme(.light)
        case 16: store.setTheme(.dark)
        case 12: showConnectionDialog()
        case 14: showDeployToRTXDialog(pendingPrompt: nil, pendingAction: nil)
        case 13:
            store.useDemoMode.toggle()
            store.refreshNow()
        default:
            NSApp.terminate(nil)
        }
    }

    func showConnectionDialog() {
        let l = store.l10n
        let alert = NSAlert()
        alert.messageText = l.t("连接 RTX Spark 控制服务", "Connect to RTX Spark Daemon")
        alert.informativeText = l.t(
            "填写局域网或 Tailscale 上的服务地址（如 http://100.x.x.x:7860）及可选访问令牌。默认 30 秒低频刷新并凸显峰值。",
            "Enter the LAN or Tailscale daemon URL (e.g. http://100.x.x.x:7860) and optional Bearer token. Uses calm 30s peak-aware refresh."
        )
        let stack = NSStackView(frame: NSRect(x: 0, y: 0, width: 320, height: 60))
        stack.orientation = .vertical
        stack.spacing = 8
        let urlField = NSTextField(string: store.baseURL)
        urlField.placeholderString = "http://100.x.x.x:7860"
        let tokenField = NSSecureTextField(string: store.token)
        tokenField.placeholderString = l.t("访问令牌（可选）", "Bearer Token (optional)")
        stack.addArrangedSubview(urlField)
        stack.addArrangedSubview(tokenField)
        alert.accessoryView = stack
        alert.addButton(withTitle: l.t("保存并连接", "Save & Connect"))
        alert.addButton(withTitle: l.t("取消", "Cancel"))
        NSApp.activate(ignoringOtherApps: true)
        if alert.runModal() == .alertFirstButtonReturn {
            store.updateConnection(url: urlField.stringValue, token: tokenField.stringValue)
        }
    }

    func showDeployToRTXDialog(pendingPrompt: String?, pendingAction: String?) {
        let l = store.l10n
        let alert = NSAlert()
        alert.messageText = l.t("首次执行 · 一键内嵌部署并连通 RTX", "First Command · Deploy & Connect RTX")
        let pendingHint: String = {
            if let p = pendingPrompt, !p.isEmpty {
                return l.t("部署连通后将自动执行：「\(p)」\n", "Will automatically run: \"\(p)\"\n")
            }
            if pendingAction == "screenshot" {
                return l.t("部署连通后将自动截取真实 RTX 桌面画面。\n", "Will automatically capture live RTX desktop screenshot.\n")
            }
            return ""
        }()
        alert.informativeText = pendingHint + l.t(
            "只需一次性鉴权推送 RTX 控制服务（自动配好局域网防火墙、随机 Token 与开机自启，不改动原有只读密钥，密码仅内存使用不落盘）。之后所有指令直连 RTX，无需再输密码。",
            "One-time SSH bootstrap to install & start the RTX daemon (LAN-only firewall, random Bearer token, logon startup; read-only monitor key stays untouched and password is never stored)."
        )

        let stack = NSStackView(frame: NSRect(x: 0, y: 0, width: 340, height: 96))
        stack.orientation = .vertical
        stack.spacing = 8

        let defaultTarget = store.summary.ssh_target ?? prefs.string(forKey: "spark_last_ssh_target") ?? ""
        let targetField = NSTextField(string: defaultTarget)
        targetField.placeholderString = l.t("RTX SSH 地址（如 user@192.168.x.x）", "RTX SSH target (e.g. user@192.168.x.x)")

        let passField = NSSecureTextField(string: "")
        passField.placeholderString = l.t("Windows 登录密码（若已配免密公钥可留空）", "Windows login password (leave blank if key-based)")

        let rootsField = NSTextField(string: prefs.string(forKey: "spark_last_media_roots") ?? "")
        rootsField.placeholderString = l.t("授权素材目录（可选，逗号分隔，如 D:\\Media；留空自动扫常用目录）", "Media roots (optional, comma-separated, e.g. D:\\Media)")

        stack.addArrangedSubview(targetField)
        stack.addArrangedSubview(passField)
        stack.addArrangedSubview(rootsField)
        alert.accessoryView = stack

        let primaryTitle = (pendingPrompt != nil || pendingAction != nil)
            ? l.t("一键部署并执行", "Deploy & Run")
            : l.t("一键部署并连接", "Deploy & Connect")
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
        let store = SparkStore()
        store.lang = lang
        store.theme = .light
        store.summary = .builtInDemo()
        store.inventory = .demoInventory()

        let showcase = ZStack {
            LinearGradient(
                colors: [Color(hex: 0xE2E8F0), Color(hex: 0xEDF2F7), Color(hex: 0xF8FAFC), Color(hex: 0xE0F2FE)],
                startPoint: .topLeading, endPoint: .bottomTrailing
            )
            .overlay(
                RadialGradient(
                    colors: [Color(hex: 0x38BDF8).opacity(0.18), .clear],
                    center: UnitPoint(x: 0.78, y: 0.85), startRadius: 20, endRadius: 540
                )
            )

            HStack(alignment: .top, spacing: Space.s5) {
                VStack(alignment: .leading, spacing: Space.s5) {
                    HStack(spacing: Space.s5) {
                        let runStore: SparkStore = {
                            let st = SparkStore()
                            st.lang = lang
                            st.theme = .light
                            let demo = SparkSummary.builtInDemo()
                            st.summary = SparkSummary(
                                version: demo.version, device_name: demo.device_name, demo_mode: true,
                                collector_mode: "demo", collector_online: true, collector_error: nil,
                                ssh_target: nil, execution_enabled: true,
                                node_state: "running", headline_zh: "定位本地视频片段", headline_en: "Locate local video clips",
                                sample_interval_sec: 30, sampled_at: "14:46",
                                current: demo.current, peaks: demo.peaks, waveform: demo.waveform,
                                primary_task: demo.primary_task, running_task_count: 1,
                                pending_access_count: 0, pending_access: [], active_access: [],
                                virtual_desktop: demo.virtual_desktop, inference: demo.inference,
                                self_check: demo.self_check, model_pull: nil, model_org: nil, stress_state: demo.stress_state,
                                memory: demo.memory, chat_history: demo.chat_history,
                                external_processes: demo.external_processes
                            )
                            return st
                        }()
                        CompactWidgetView(store: runStore, useLiveBlur: false, onOpenDetail: {}, onMenu: {})
                        let idleStore: SparkStore = {
                            let st = SparkStore()
                            st.lang = lang
                            st.theme = .light
                            let demo = SparkSummary.builtInDemo()
                            st.summary = SparkSummary(
                                version: demo.version, device_name: demo.device_name, demo_mode: true,
                                collector_mode: "demo", collector_online: true, collector_error: nil,
                                ssh_target: nil, execution_enabled: true,
                                node_state: "idle", headline_zh: "空闲待命", headline_en: "Idle & ready",
                                sample_interval_sec: 30, sampled_at: "14:46",
                                current: CurrentSample(hhmm: "14:46", power_w: 1.1, temp_c: 29, gpu_util: 1, vram_used_gb: 0.9, vram_total_gb: 48, is_peak: false),
                                peaks: demo.peaks, waveform: demo.waveform, primary_task: nil,
                                running_task_count: 0, pending_access_count: 0, pending_access: [], active_access: [],
                                virtual_desktop: demo.virtual_desktop, inference: demo.inference,
                                self_check: demo.self_check, model_pull: nil, model_org: nil, stress_state: demo.stress_state,
                                memory: demo.memory, chat_history: [],
                                external_processes: demo.external_processes
                            )
                            return st
                        }()
                        CompactWidgetView(store: idleStore, useLiveBlur: false, onOpenDetail: {}, onMenu: {})
                    }
                    ExpandedWidgetView(store: store, useLiveBlur: false, onOpenDetail: {}, onMenu: {})
                }
                DetailDrawerView(store: store, useLiveBlur: false, onClose: {})
            }
            .padding(Space.s6)
        }
        .frame(width: 908, height: 468)

        let renderer = ImageRenderer(content: showcase)
        renderer.scale = 2.0
        guard let cg = renderer.cgImage else { exit(1) }
        let rep = NSBitmapImageRep(cgImage: cg)
        let data = rep.representation(using: .png, properties: [:])!
        let out = "\(dir)/rtx-spark-liquid-glass-\(lang.rawValue).png"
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
