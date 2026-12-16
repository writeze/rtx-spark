import SwiftUI
import AppKit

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

enum Palette {
    static let primary = Color(hex: 0x5AC8FA)
    static let primaryBright = Color(hex: 0xA5ECFF) // High-contrast cyan over bright/warm Liquid Glass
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

struct CommandPlan: Decodable {
    let natural_language: String
    let parser_tier: String
    let intermediate_command: String
    let risk_level: String
}

struct ManagedTask: Decodable, Identifiable {
    let id: String
    let title_zh: String
    let title_en: String
    let status: String
    let parser_tier: String
    let command_plan: CommandPlan?
    let step_index: Int
    let step_total: Int
    let step_label_zh: String
    let step_label_en: String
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

struct SparkSummary: Decodable {
    let version: String
    let device_name: String
    let demo_mode: Bool?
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
}

struct ModelEntry: Decodable, Identifiable {
    var id: String { name + location }
    let name: String
    let location: String
    let size_gb: Double?
    let quant: String?
    let state: String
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
            version: "1.0.0",
            device_name: "RTX Spark",
            demo_mode: true,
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
                title_zh: "定位本地视频片段",
                title_en: "Locate local video clips",
                status: "running",
                parser_tier: "local_llm_fallback",
                command_plan: CommandPlan(
                    natural_language: "用 Qwen4 按本地索引和字幕定位 11 月演讲视频片段",
                    parser_tier: "local_llm_fallback",
                    intermediate_command: "ssh rtx-spark \"spark-exec local-find --model qwen4 --mode index-only\"",
                    risk_level: "read_only"
                ),
                step_index: 3,
                step_total: 5,
                step_label_zh: "Qwen4 查索引与字幕 · 零额外缓存",
                step_label_en: "Qwen4 local index · zero extra cache",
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
            )
        )
    }
}

extension ModelInventory {
    static func demoInventory() -> ModelInventory {
        ModelInventory(
            checked_at: "14:46",
            windows: [
                ModelEntry(name: "qwen4:14b-q4_K_M", location: "C:\\Users\\Spark\\.ollama\\models", size_gb: 9.6, quant: "Q4_K_M", state: "loaded"),
                ModelEntry(name: "whisper-large-v3-turbo", location: "D:\\Models\\whisper", size_gb: 1.6, quant: "FP16", state: "downloaded"),
                ModelEntry(name: "siglip-so400m", location: "D:\\Models\\siglip", size_gb: 1.7, quant: "FP16", state: "downloaded"),
            ],
            wsl: [
                ModelEntry(name: "deepseek-r1:32b-q4", location: "/home/spark/.cache/ollama", size_gb: 19.8, quant: "Q4_K_M", state: "downloaded")
            ]
        )
    }
}

// MARK: - Store & Low-Frequency API Client
@MainActor
class SparkStore: ObservableObject {
    @Published var summary: SparkSummary = .builtInDemo()
    @Published var inventory: ModelInventory = .demoInventory()
    @Published var connected: Bool = false
    @Published var useDemoMode: Bool = false
    @Published var lang: AppLang
    @Published var promptText: String = ""
    @Published var toastMessage: String? = nil
    @Published var probingTTFT: Bool = false
    @Published var capturingDesktop: Bool = false
    @Published var desktopScreenshotImage: NSImage? = nil
    @Published var activeTab: Int = 0

    @Published var baseURL: String
    @Published var token: String

    private var timer: Timer?
    private let prefs = UserDefaults.standard

    init() {
        if let savedLang = prefs.string(forKey: "spark_lang"), let l = AppLang(rawValue: savedLang) {
            self.lang = l
        } else {
            self.lang = AppLang.defaultFromSystem()
        }
        self.baseURL = prefs.string(forKey: "spark_url") ?? "http://127.0.0.1:7860"
        self.token = prefs.string(forKey: "spark_token") ?? ""
    }

    var l10n: L10n { L10n(lang: lang) }

    func setLanguage(_ newLang: AppLang) {
        lang = newLang
        prefs.set(newLang.rawValue, forKey: "spark_lang")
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

    private func makeRequest(_ path: String, method: String = "GET", body: [String: Any]? = nil) -> URLRequest? {
        guard let url = URL(string: "\(baseURL)\(path)") else { return nil }
        var req = URLRequest(url: url, timeoutInterval: 6)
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

    func refreshNow() {
        if useDemoMode {
            connected = false
            return
        }
        guard let req = makeRequest("/v1/summary") else { return }
        Task {
            do {
                let (data, resp) = try await URLSession.shared.data(for: req)
                guard let http = resp as? HTTPURLResponse, http.statusCode == 200 else {
                    self.connected = false
                    return
                }
                let decoded = try JSONDecoder().decode(SparkSummary.self, from: data)
                self.summary = decoded
                self.connected = true
            } catch {
                self.connected = false
                // Gracefully keep demo preview visible if daemon is not started yet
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
    }

    func submitPrompt() {
        let text = promptText.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty else { return }
        promptText = ""

        if !connected || useDemoMode {
            showToast(l10n.t("演示模式已接收指令：\(text)", "Demo accepted: \(text)"))
            return
        }
        let isRefine = (summary.primary_task?.status == "running") &&
            (text.contains("只要") || text.lowercased().contains("only"))

        let path: String
        let payload: [String: Any]
        if isRefine, let tid = summary.primary_task?.id {
            path = "/v1/tasks/\(tid)/refine"
            payload = ["instruction": text]
        } else {
            path = "/v1/tasks"
            payload = ["prompt": text, "client_request_id": "mac_\(Int(Date().timeIntervalSince1970))"]
        }

        guard let req = makeRequest(path, method: "POST", body: payload) else { return }
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.refreshNow()
            self.showToast(self.l10n.t("已派发到 RTX Spark", "Dispatched to RTX Spark"))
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
        guard let req = makeRequest("/v1/virtual-desktop/prepare", method: "POST", body: ["resolution": "1920x1080@60Hz"]) else { return }
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.refreshNow()
        }
    }

    func captureDesktopScreenshot() {
        capturingDesktop = true
        if !connected || useDemoMode {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                self.capturingDesktop = false
                self.showToast(self.l10n.t("演示模式：请启动 daemon 后接收真实桌面截屏", "Demo: start daemon to receive live desktop PNG"))
            }
            return
        }
        guard let req = makeRequest("/v1/virtual-desktop/screenshot", method: "POST", body: [:]) else {
            capturingDesktop = false
            return
        }
        Task {
            defer { self.capturingDesktop = false }
            guard let (data, resp) = try? await URLSession.shared.data(for: req),
                  let http = resp as? HTTPURLResponse, (200...299).contains(http.statusCode),
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let shot = json["screenshot"] as? [String: Any],
                  let relURL = shot["url"] as? String,
                  let imgReq = self.makeRequest(relURL) else {
                self.showToast(self.l10n.t("截屏失败，请检查虚拟桌面会话", "Screenshot failed; check virtual desktop session"))
                return
            }
            if let (imgData, _) = try? await URLSession.shared.data(for: imgReq),
               let img = NSImage(data: imgData) {
                self.desktopScreenshotImage = img
                self.showToast(self.l10n.t("已截屏回传桌面画面", "Desktop screenshot received"))
            }
            self.refreshNow()
        }
    }

    func probeTTFT() {
        probingTTFT = true
        if !connected || useDemoMode {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) {
                self.probingTTFT = false
                self.showToast(self.l10n.t("首字 168 ms · 71.2 tok/s · 正常", "TTFT 168 ms · 71.2 tok/s · Healthy"))
            }
            return
        }
        guard let req = makeRequest("/v1/inference/probe", method: "POST", body: [:]) else {
            probingTTFT = false
            return
        }
        Task {
            _ = try? await URLSession.shared.data(for: req)
            self.probingTTFT = false
            self.refreshNow()
        }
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
        DispatchQueue.main.asyncAfter(deadline: .now() + 2.8) { [weak self] in
            if self?.toastMessage == msg { self?.toastMessage = nil }
        }
    }
}

// MARK: - Native macOS Liquid Glass Surface (Real macOS 26+ .glassEffect(.clear) + Fallback)
struct VisualEffectGlass: NSViewRepresentable {
    var material: NSVisualEffectView.Material = .underWindowBackground
    func makeNSView(context: Context) -> NSVisualEffectView {
        let v = NSVisualEffectView()
        v.material = material
        v.blendingMode = .behindWindow
        v.state = .active
        return v
    }
    func updateNSView(_ nsView: NSVisualEffectView, context: Context) {}
}

struct LiquidGlassShell<Content: View>: View {
    let width: CGFloat
    let height: CGFloat?
    let cornerRadius: CGFloat
    let tint: Color
    var useLiveBlur: Bool = true
    @ViewBuilder var content: () -> Content

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
        let inner = content()
            .shadow(color: .black.opacity(0.30), radius: 1.5, x: 0, y: 0.8) // Crisp foreground legibility on ultra-clear Liquid Glass
            .padding(Space.s5) // 20px generous corner clearance matching R=32 concentric (32 - 20 = 12)
            .frame(width: width, height: height, alignment: .topLeading)

        Group {
            if useLiveBlur {
                if #available(macOS 26.0, *) {
                    // Pure native macOS Liquid Glass widget material — zero hand-faked frosted tint or artificial border
                    GlassEffectContainer(spacing: Space.s3) {
                        inner
                            .glassEffect(
                                tint == .clear ? .clear : .clear.tint(tint),
                                in: shape
                            )
                    }
                } else {
                    inner
                        .background(VisualEffectGlass(material: .underWindowBackground))
                        .clipShape(shape)
                        .overlay(fresnelRim(shape))
                }
            } else {
                // Ultra-clear optical glass preview for headless screenshot export
                inner
                    .background(
                        ZStack {
                            Color.white.opacity(0.05)
                            tint.opacity(0.14)
                            LinearGradient(
                                colors: [.white.opacity(0.15), .white.opacity(0.01), .white.opacity(0.05)],
                                startPoint: .topLeading, endPoint: .bottomTrailing
                            )
                        }
                    )
                    .clipShape(shape)
                    .overlay(fresnelRim(shape))
                    .shadow(color: .black.opacity(0.16), radius: 16, x: 0, y: 8)
            }
        }
        .environment(\.colorScheme, .dark)
    }

    func fresnelRim(_ shape: RoundedRectangle) -> some View {
        shape
            .strokeBorder(
                LinearGradient(
                    colors: [.white.opacity(0.62), .white.opacity(0.12), .white.opacity(0.36)],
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

    var body: some View {
        let s = size / 20.0
        ZStack {
            switch state {
            case "running":
                RoundedRectangle(cornerRadius: 4 * s, style: .continuous)
                    .fill(Palette.primary.opacity(0.20))
                    .overlay(RoundedRectangle(cornerRadius: 4 * s, style: .continuous).strokeBorder(Palette.primary, lineWidth: 1.6 * s))
                    .frame(width: 16 * s, height: 16 * s)
                Circle().fill(Palette.primary).frame(width: 5.5 * s, height: 5.5 * s)
            case "waiting":
                RoundedRectangle(cornerRadius: 4 * s, style: .continuous)
                    .fill(Palette.warning.opacity(0.22))
                    .overlay(RoundedRectangle(cornerRadius: 4 * s, style: .continuous).strokeBorder(Palette.warning, lineWidth: 1.6 * s))
                    .frame(width: 16 * s, height: 16 * s)
                Circle().fill(Palette.warning).frame(width: 5 * s, height: 5 * s).offset(x: 3 * s, y: -3 * s)
                Capsule().fill(Palette.warning).frame(width: 6.5 * s, height: 1.6 * s).offset(x: -1 * s, y: 3 * s)
            case "offline":
                RoundedRectangle(cornerRadius: 4 * s, style: .continuous)
                    .stroke(Palette.muted, style: StrokeStyle(lineWidth: 1.5 * s, dash: [3 * s, 2 * s]))
                    .frame(width: 16 * s, height: 16 * s)
                Capsule().fill(Palette.error).frame(width: 15 * s, height: 1.6 * s).rotationEffect(.degrees(-45))
            default: // idle
                RoundedRectangle(cornerRadius: 4 * s, style: .continuous)
                    .strokeBorder(Color.white.opacity(0.84), lineWidth: 1.6 * s)
                    .frame(width: 16 * s, height: 16 * s)
                Circle().strokeBorder(Color.white.opacity(0.84), lineWidth: 1.4 * s).frame(width: 4.5 * s, height: 4.5 * s)
            }
        }
        .frame(width: size, height: size)
    }
}

// MARK: - Peak-Highlighted Discrete Load Bars (Quiet Baseline + Highlighted High-Load Peaks)
struct PeakBarsView: View {
    let points: [WaveformPoint]
    var body: some View {
        let bars = Array(points.suffix(18))
        let vals = bars.map { $0.power_w ?? 0 }
        let maxV = max(140.0, vals.max() ?? 140.0)
        HStack(alignment: .bottom, spacing: 3) {
            ForEach(Array(bars.enumerated()), id: \.offset) { _, pt in
                let ratio = max(0.12, min(1.0, (pt.power_w ?? 0) / maxV))
                RoundedRectangle(cornerRadius: 2, style: .continuous)
                    .fill(pt.is_peak ? Palette.primary : Color.white.opacity(0.24))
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
        let waiting = (s.pending_access_count ?? 0) > 0
        let busy = s.node_state == "running"
        let tint = waiting ? Color(hex: 0xF59E0B).opacity(0.14) : Color.clear

        let gpuPct = Int(round(s.current?.gpu_util ?? 0))
        let tempStr = s.current?.temp_c.map { String(format: "%.0f°", $0) } ?? "—"
        let vramUsed = s.current?.vram_used_gb ?? 0
        let vramTotal = max(1.0, s.current?.vram_total_gb ?? 48.0)
        let rawRatio = min(1.0, max(0.0, vramUsed / vramTotal))
        let vramBarRatio = max(0.04, rawRatio)
        let vramBig = String(format: "%.1f", vramUsed)
        let vramDenom = String(format: "/%.0fG", vramTotal)

        // Headless screen-off state judgment at a glance (high-contrast pills for Liquid Glass legibility)
        let badgeText = waiting ? l.t("需关注", "Action") : (busy ? l.t("息屏运行", "Active") : l.t("息屏待命", "Standby"))
        let badgeBg = waiting ? Palette.warning : (busy ? Palette.primary.opacity(0.36) : Color.black.opacity(0.28))
        let badgeFg = waiting ? Color(hex: 0x1C1304) : (busy ? Color.white : Palette.ink)

        LiquidGlassShell(width: 200, height: 200, cornerRadius: Radius.widget, tint: tint, useLiveBlur: useLiveBlur) {
            VStack(alignment: .leading, spacing: 0) {
                // Row 1: Identity + Headless/Screen-Off State Verdict
                HStack(spacing: Space.s2) {
                    Text(s.device_name)
                        .font(.system(size: 14.5, weight: .semibold))
                        .foregroundColor(Palette.ink)
                    Spacer()
                    Text(badgeText)
                        .font(.system(size: 10.5, weight: .semibold))
                        .foregroundColor(badgeFg)
                        .padding(.horizontal, Space.s2)
                        .frame(height: 20)
                        .background(Capsule().fill(badgeBg))
                }

                Spacer(minLength: Space.s2)

                // Row 2: Core Hero — VRAM Occupancy + Temperature (never truncates even at 47.9/48G)
                VStack(alignment: .leading, spacing: Space.s1) {
                    HStack(alignment: .firstTextBaseline, spacing: 0) {
                        HStack(alignment: .firstTextBaseline, spacing: 2) {
                            Text(vramBig)
                                .font(.system(size: 32, weight: .light, design: .rounded))
                                .monospacedDigit().foregroundColor(Palette.ink)
                            Text(vramDenom)
                                .font(.system(size: 12.5, weight: .regular, design: .rounded))
                                .monospacedDigit().foregroundColor(Palette.muted)
                        }
                        .fixedSize(horizontal: true, vertical: false)
                        Spacer(minLength: Space.s1)
                        VStack(alignment: .trailing, spacing: 2) {
                            Text(tempStr)
                                .font(.system(size: 16, weight: .medium, design: .rounded))
                                .monospacedDigit().foregroundColor(Palette.ink)
                            Text("GPU \(gpuPct)%")
                                .font(.system(size: 10.5, design: .rounded))
                                .monospacedDigit().foregroundColor(Palette.muted)
                        }
                        .fixedSize(horizontal: true, vertical: false)
                    }

                    Text(waiting ? l.t("ToDesk 待放行", "ToDesk Approval") : (busy ? l.t(s.headline_zh, s.headline_en) : l.t("无需关注 · 息屏平稳", "All calm · Headless idle")))
                        .font(.system(size: 12.5, weight: .medium))
                        .foregroundColor(waiting ? Palette.warning : Palette.body)
                        .lineLimit(1)
                }

                Spacer(minLength: Space.s3)

                // Row 3: Visual Memory Occupancy Bar (instant remaining headroom)
                VStack(alignment: .leading, spacing: Space.s1) {
                    HStack {
                        Text(l.t("显存占用", "Memory"))
                            .font(.system(size: 11, weight: .medium)).foregroundColor(Palette.muted)
                        Spacer()
                        Text("\(Int(round(rawRatio * 100)))%")
                            .font(.system(size: 11.5, weight: .medium, design: .rounded))
                            .monospacedDigit().foregroundColor(Palette.ink)
                    }
                    GeometryReader { geo in
                        ZStack(alignment: .leading) {
                            Capsule().fill(Color.white.opacity(0.16))
                            Capsule()
                                .fill(waiting ? Palette.warning : (busy ? Palette.primary : Color.white.opacity(0.62)))
                                .frame(width: max(8, geo.size.width * CGFloat(vramBarRatio)))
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

// MARK: - 2:1 Expanded Liquid Glass Widget (420 x 200, exact 200*2 + 20, R=32 -> nested R=12)
struct ExpandedWidgetView: View {
    @ObservedObject var store: SparkStore
    var useLiveBlur: Bool = true
    var onOpenDetail: () -> Void
    var onMenu: () -> Void

    var body: some View {
        let s = store.summary
        let l = store.l10n
        let waiting = (s.pending_access_count ?? 0) > 0
        let gpuPct = Int(round(s.current?.gpu_util ?? 0))
        let vramUsed = s.current?.vram_used_gb ?? 0
        let vramTotal = s.current?.vram_total_gb ?? 48.0

        LiquidGlassShell(
            width: 420, height: 200, cornerRadius: Radius.widget,
            tint: waiting ? Color(hex: 0xF59E0B).opacity(0.10) : Color.clear,
            useLiveBlur: useLiveBlur
        ) {
            VStack(alignment: .leading, spacing: 0) {
                // Row 1: Identity + Virtual Desktop + Attention verdict
                HStack(alignment: .center, spacing: Space.s2) {
                    StatusGlyph(state: waiting ? "waiting" : s.node_state, size: 16)
                    HStack(spacing: Space.s1) {
                        Text(s.device_name)
                            .font(.system(size: 15, weight: .semibold)).foregroundColor(Palette.ink)
                        if let vd = s.virtual_desktop {
                            Text(vd.remote_control_active ? l.t("ToDesk 远控", "ToDesk") : l.t("虚拟屏就绪", "VDesk Ready"))
                                .font(.system(size: 11, weight: .semibold))
                                .foregroundColor(vd.remote_control_active ? Color(hex: 0x1C1304) : Palette.ink)
                                .padding(.horizontal, Space.s2)
                                .frame(height: 20)
                                .background(Capsule().fill(vd.remote_control_active ? Palette.warning : Color.black.opacity(0.26)))
                        }
                    }
                    Spacer()
                    HStack(spacing: Space.s2) {
                        if waiting {
                            Button(action: onOpenDetail) {
                                Text(l.t("需放行 \(s.pending_access_count ?? 1)", "\(s.pending_access_count ?? 1) Pending"))
                                    .font(.system(size: 11, weight: .semibold))
                                    .foregroundColor(Color(hex: 0x1C1304))
                                    .padding(.horizontal, Space.s2)
                                    .frame(height: 20)
                                    .background(Capsule().fill(Palette.warning))
                            }.buttonStyle(.plain)
                        } else if s.inference?.attention_needed == true {
                            Button(action: onOpenDetail) {
                                Text(l.t("模型需关注", "Model Drift"))
                                    .font(.system(size: 11, weight: .semibold))
                                    .foregroundColor(Color(hex: 0x1C1304))
                                    .padding(.horizontal, Space.s2)
                                    .frame(height: 20)
                                    .background(Capsule().fill(Palette.warning))
                            }.buttonStyle(.plain)
                        } else {
                            Text(l.t("无需关注", "All Calm"))
                                .font(.system(size: 11, weight: .medium))
                                .foregroundColor(Color.white.opacity(0.84))
                                .padding(.horizontal, Space.s2)
                                .frame(height: 20)
                                .background(Capsule().fill(Color.white.opacity(0.14)))
                        }
                        Button(action: onOpenDetail) {
                            Image(systemName: "slider.horizontal.3")
                                .font(.system(size: 12, weight: .medium)).foregroundColor(Palette.muted)
                        }.buttonStyle(.plain).help(l.t("详情与放行", "Details & Access"))
                        Button(action: onMenu) {
                            Image(systemName: "ellipsis.circle")
                                .font(.system(size: 14)).foregroundColor(Palette.muted)
                        }.buttonStyle(.plain)
                    }
                }

                Spacer(minLength: Space.s3)

                // Row 2: Task Progress & Occupancy (left) + Discrete Peak History Bars (right)
                HStack(alignment: .center, spacing: Space.s4) {
                    VStack(alignment: .leading, spacing: Space.s2) {
                        VStack(alignment: .leading, spacing: Space.s1) {
                            HStack(spacing: Space.s2) {
                                Text(l.t(s.headline_zh, s.headline_en))
                                    .font(.system(size: 14, weight: .medium))
                                    .foregroundColor(Palette.ink)
                                    .lineLimit(1)
                                if let count = s.primary_task?.results?.count, count > 0 {
                                    Text(l.t("\(count) 片段", "\(count) clips"))
                                        .font(.system(size: 11, weight: .semibold))
                                        .foregroundColor(Color.white)
                                        .padding(.horizontal, Space.s2)
                                        .frame(height: 20)
                                        .background(Capsule().fill(Palette.primary.opacity(0.38)))
                                }
                            }
                            Text(String(format: l.t("GPU %d%% · 显存 %.1f/%.0fG · %d°C", "GPU %d%% · VRAM %.1f/%.0fG · %d°C"), gpuPct, vramUsed, vramTotal, Int(round(s.current?.temp_c ?? 0))))
                                .font(.system(size: 11.5, design: .rounded))
                                .monospacedDigit()
                                .foregroundColor(Palette.muted)
                                .lineLimit(1)
                        }

                        if let pt = s.primary_task {
                            HStack(spacing: Space.s1) {
                                ForEach(0..<max(1, pt.step_total), id: \.self) { i in
                                    RoundedRectangle(cornerRadius: Radius.segment, style: .continuous)
                                        .fill(i < pt.step_index ? Palette.primary : Color.white.opacity(0.18))
                                        .frame(height: 4)
                                }
                            }
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .contentShape(Rectangle())
                    .onTapGesture { onOpenDetail() }

                    // Right Discrete Thermal/Memory Activity Bars (focus on temp & memory peak)
                    VStack(alignment: .trailing, spacing: Space.s1) {
                        PeakBarsView(points: s.waveform ?? [])
                        Text(s.peaks?.temp_c.map { String(format: l.t("高点 %.0f°C · %.1fG", "Peak %.0f°C · %.1fG"), $0, s.peaks?.vram_used_gb ?? vramUsed) } ?? "")
                            .font(.system(size: 10.5, weight: .medium, design: .rounded))
                            .monospacedDigit()
                            .foregroundColor(Palette.muted)
                    }
                    .fixedSize(horizontal: true, vertical: false)
                }

                Spacer(minLength: Space.s4)

                // Row 3: Concentric Nested Command Input Slot (height 36, radius 12 = 32 - 20)
                HStack(spacing: Space.s2) {
                    Image(systemName: "sparkle")
                        .font(.system(size: 12, weight: .medium)).foregroundColor(Palette.muted)
                    if useLiveBlur {
                        TextField(l.t("输入任务或补充条件，免 SSH…", "Dispatch task or refine, no SSH…"), text: $store.promptText)
                            .textFieldStyle(.plain)
                            .font(.system(size: 12))
                            .foregroundColor(Palette.ink)
                            .onSubmit { store.submitPrompt() }
                    } else {
                        Text(l.t("输入任务或补充条件，免 SSH…", "Dispatch task or refine, no SSH…"))
                            .font(.system(size: 12))
                            .foregroundColor(Palette.muted)
                            .lineLimit(1)
                        Spacer(minLength: Space.s1)
                    }
                    Text(l.t("Qwen4 兜底", "Qwen4"))
                        .font(.system(size: 10.5, weight: .semibold))
                        .foregroundColor(Palette.ink)
                        .padding(.horizontal, Space.s2)
                        .frame(height: 20)
                        .background(Capsule().fill(Color.black.opacity(0.28)))
                    Button(action: { store.submitPrompt() }) {
                        Image(systemName: "arrow.up.circle.fill")
                            .font(.system(size: 20))
                            .foregroundColor(Color.white.opacity(0.90))
                    }.buttonStyle(.plain)
                }
                .padding(.horizontal, Space.s3)
                .frame(height: 36)
                .background(
                    RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                        .fill(Color.white.opacity(0.08))
                        .overlay(
                            RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
                                .strokeBorder(Color.white.opacity(0.28), lineWidth: 0.9)
                        )
                )
            }
        }
    }
}

// MARK: - On-Demand Detail Panel (Tasks | Access & VDesk | TTFT & Models)
struct DetailDrawerView: View {
    @ObservedObject var store: SparkStore
    var useLiveBlur: Bool = true
    var onClose: () -> Void

    var body: some View {
        let l = store.l10n
        let s = store.summary

        LiquidGlassShell(width: 420, height: 420, cornerRadius: Radius.drawer, tint: Color.clear, useLiveBlur: useLiveBlur) {
            VStack(alignment: .leading, spacing: Space.s3) {
                // Header
                HStack {
                    Text(l.t("RTX Spark · 控制台", "RTX Spark · Control"))
                        .font(.system(size: 15, weight: .semibold)).foregroundColor(Palette.ink)
                    Spacer()
                    Button(action: { store.setLanguage(store.lang == .zh ? .en : .zh) }) {
                        Text(store.lang == .zh ? "EN" : "中文")
                            .font(.system(size: 11, weight: .semibold))
                            .foregroundColor(Palette.ink)
                            .padding(.horizontal, Space.s2).frame(height: 24)
                            .background(Capsule().fill(Color.white.opacity(0.14)))
                    }.buttonStyle(.plain)
                    Button(action: onClose) {
                        Image(systemName: "xmark.circle.fill")
                            .font(.system(size: 16)).foregroundColor(Palette.muted)
                    }.buttonStyle(.plain)
                }

                // Segmented 3 Tabs
                HStack(spacing: Space.s2) {
                    tabBtn(0, l.t("任务与结果", "Tasks"))
                    tabBtn(1, l.t("放行与虚拟屏", "Access"), badge: s.pending_access_count ?? 0)
                    tabBtn(2, l.t("模型基线", "Models"))
                }

                if let toast = store.toastMessage {
                    Text(toast)
                        .font(.system(size: 12, weight: .medium))
                        .foregroundColor(Palette.primaryBright)
                        .padding(.horizontal, Space.s3).padding(.vertical, Space.s2)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).fill(Palette.primary.opacity(0.16)))
                }

                // Strictly clipped inside the 20px safe padding with exact concentric R=12 (32 - 20 = 12)
                Group {
                    if useLiveBlur {
                        ScrollView {
                            drawerContent(s, l)
                        }
                    } else {
                        drawerContent(s, l)
                    }
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                .clipShape(RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous))
            }
        }
    }

    @ViewBuilder
    func drawerContent(_ s: SparkSummary, _ l: L10n) -> some View {
        VStack(alignment: .leading, spacing: Space.s2) {
            if store.activeTab == 0 {
                tasksSection(s, l)
            } else if store.activeTab == 1 {
                accessAndVDeskSection(s, l)
            } else {
                ttftAndModelsSection(s, l)
            }
        }
    }

    func tabBtn(_ idx: Int, _ title: String, badge: Int = 0) -> some View {
        Button(action: { store.activeTab = idx }) {
            HStack(spacing: Space.s1) {
                Text(title).font(.system(size: 12, weight: store.activeTab == idx ? .semibold : .medium))
                if badge > 0 {
                    Text("\(badge)")
                        .font(.system(size: 10, weight: .bold))
                        .foregroundColor(Color(hex: 0x1C1304))
                        .padding(.horizontal, 5).frame(height: 16)
                        .background(Capsule().fill(Palette.warning))
                }
            }
            .foregroundColor(store.activeTab == idx ? Palette.ink : Palette.muted)
            .frame(maxWidth: .infinity).frame(height: 28)
            .background(
                RoundedRectangle(cornerRadius: Radius.chip, style: .continuous)
                    .fill(store.activeTab == idx ? Color.white.opacity(0.18) : Color.white.opacity(0.06))
            )
        }.buttonStyle(.plain)
    }

    @ViewBuilder
    func tasksSection(_ s: SparkSummary, _ l: L10n) -> some View {
        if let pt = s.primary_task {
            VStack(alignment: .leading, spacing: Space.s2) {
                HStack {
                    Text(l.t(pt.title_zh, pt.title_en))
                        .font(.system(size: 14, weight: .semibold)).foregroundColor(Palette.ink)
                    Spacer()
                    Text("\(pt.step_index)/\(pt.step_total)")
                        .font(.system(size: 12, weight: .medium, design: .rounded))
                        .monospacedDigit().foregroundColor(Palette.primaryBright)
                }
                Text(l.t(pt.step_label_zh, pt.step_label_en))
                    .font(.system(size: 12)).foregroundColor(Palette.muted)
                if let plan = pt.command_plan {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(l.t("中间命令（自然语言 → SSH/CLI → 执行）", "Intermediate Command (NL → SSH/CLI → Exec)"))
                            .font(.system(size: 10.5, weight: .medium)).foregroundColor(Palette.disabled)
                        Text(plan.intermediate_command)
                            .font(.system(size: 10.5, design: .monospaced))
                            .foregroundColor(Palette.primaryBright)
                            .lineLimit(1)
                            .truncationMode(.middle)
                    }
                    .padding(.horizontal, Space.s2)
                    .padding(.vertical, Space.s1)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).fill(Color.black.opacity(0.24)))
                }
                HStack(spacing: Space.s2) {
                    pillAction(l.t("只留相机原片", "Originals Only"), accent: false) { store.refineOriginals() }
                    pillAction(l.t("停止剩余步骤", "Stop Remaining"), accent: false) { store.cancelActiveTask() }
                }
            }
            .padding(.horizontal, Space.s3)
            .padding(.vertical, Space.s2)
            .background(slotBg())

            ForEach(pt.results ?? []) { item in
                VStack(alignment: .leading, spacing: Space.s1) {
                    HStack {
                        Text(item.filename)
                            .font(.system(size: 12.5, weight: .semibold)).foregroundColor(Palette.ink).lineLimit(1)
                        Spacer()
                        Text(item.timecode)
                            .font(.system(size: 11, design: .monospaced)).foregroundColor(Palette.primaryBright)
                    }
                    Text(l.t(item.match_reason_zh, item.match_reason_en))
                        .font(.system(size: 11.5)).foregroundColor(Palette.muted).lineLimit(1)
                    Text(item.path)
                        .font(.system(size: 10.5, design: .monospaced)).foregroundColor(Palette.disabled).lineLimit(1).truncationMode(.middle)
                }
                .padding(.horizontal, Space.s3)
                .padding(.vertical, Space.s2)
                .background(slotBg())
            }
        } else {
            Text(l.t("当前无受管任务，在上方展开卡输入即可派发。", "No managed tasks. Dispatch directly from the expanded card."))
                .font(.system(size: 12.5)).foregroundColor(Palette.muted)
        }
    }

    @ViewBuilder
    func accessAndVDeskSection(_ s: SparkSummary, _ l: L10n) -> some View {
        // Virtual Desktop Card
        if let vd = s.virtual_desktop {
            VStack(alignment: .leading, spacing: Space.s2) {
                HStack {
                    Text(l.t("无屏虚拟桌面", "Headless Virtual Desktop"))
                        .font(.system(size: 13.5, weight: .semibold)).foregroundColor(Palette.ink)
                    Spacer()
                    Text(vd.remote_control_active ? l.t("ToDesk 远控中", "ToDesk Active") : (vd.display_ready ? l.t("已就绪", "Ready") : l.t("未挂载", "No Display")))
                        .font(.system(size: 11, weight: .medium))
                        .foregroundColor(vd.remote_control_active ? Palette.warning : Palette.primaryBright)
                }
                Text("\(vd.driver) · \(vd.resolution)")
                    .font(.system(size: 12)).foregroundColor(Palette.muted)
                HStack(spacing: Space.s2) {
                    pillAction(store.capturingDesktop ? l.t("截屏中…", "Capturing…") : l.t("一键截屏回传", "Capture Desktop"), accent: true) {
                        store.captureDesktopScreenshot()
                    }
                    pillAction(l.t("准备虚拟屏", "Prepare VDesk"), accent: false) {
                        store.prepareVirtualDesktop()
                    }
                }
                if let img = store.desktopScreenshotImage {
                    Image(nsImage: img)
                        .resizable()
                        .aspectRatio(contentMode: .fit)
                        .clipShape(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous))
                        .overlay(RoundedRectangle(cornerRadius: Radius.chip, style: .continuous).strokeBorder(Color.white.opacity(0.18), lineWidth: 1))
                }
            }
            .padding(Space.s3)
            .background(slotBg())
        }

        // ToDesk Access Requests
        let allAcc = (s.pending_access ?? []) + (s.active_access ?? [])
        if allAcc.isEmpty {
            Text(l.t("当前没有待放行的 ToDesk 接入请求。", "No pending ToDesk access requests."))
                .font(.system(size: 12.5)).foregroundColor(Palette.muted)
        } else {
            ForEach(allAcc) { req in
                VStack(alignment: .leading, spacing: Space.s2) {
                    HStack {
                        Text("\(req.tool) · \(l.t(req.requester, req.requester_en))")
                            .font(.system(size: 13, weight: .semibold)).foregroundColor(Palette.ink)
                        Spacer()
                        Text(req.status)
                            .font(.system(size: 11, weight: .medium))
                            .foregroundColor(req.status == "pending" ? Palette.warning : Palette.primaryBright)
                    }
                    Text(l.t(req.reason_zh, req.reason_en))
                        .font(.system(size: 12)).foregroundColor(Palette.muted)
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
    func ttftAndModelsSection(_ s: SparkSummary, _ l: L10n) -> some View {
        if let inf = s.inference {
            let modeLabel = (inf.selection_mode ?? "auto") == "auto"
                ? l.t("智能体自动选模", "Agent Auto")
                : l.t("人工指定", "Manual")
            VStack(alignment: .leading, spacing: Space.s2) {
                HStack {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(inf.selected_model ?? l.t("未选定模型", "No Model"))
                            .font(.system(size: 13.5, weight: .semibold)).foregroundColor(Palette.ink)
                        Text("\(modeLabel) · \(l.t("累计 \(inf.run_count ?? 0) 次基线", "\(inf.run_count ?? 0) baseline runs"))")
                            .font(.system(size: 11)).foregroundColor(Palette.muted)
                    }
                    Spacer()
                    HStack(spacing: Space.s1) {
                        pillAction(l.t("自动选模", "Auto"), accent: false) {
                            store.selectMonitoredModel(mode: "auto")
                        }
                        pillAction(store.probingTTFT ? l.t("检测中…", "Probing…") : l.t("测一次对比", "Run Check"), accent: true) {
                            store.probeTTFT()
                        }
                    }
                }
                Text(l.t(inf.diagnosis_zh, inf.diagnosis_en))
                    .font(.system(size: 12, weight: .medium))
                    .foregroundColor((inf.attention_needed ?? false) ? Palette.warning : Palette.primaryBright)
                Text(l.t(inf.recommendation_zh, inf.recommendation_en))
                    .font(.system(size: 11.5)).foregroundColor(Palette.muted)
            }
            .padding(Space.s3)
            .background(slotBg())
        }

        // Read-only Model Inventory with 1-click Manual Monitor Selector
        VStack(alignment: .leading, spacing: Space.s2) {
            Text(l.t("已安装模型（点击可指定监测）", "Installed Models (Click to Monitor)"))
                .font(.system(size: 12.5, weight: .semibold)).foregroundColor(Palette.ink)
            ForEach(store.inventory.windows) { m in
                let isSelected = store.summary.inference?.selected_model == m.name
                HStack(spacing: Space.s2) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(m.name).font(.system(size: 12, weight: .medium)).foregroundColor(Palette.ink)
                        Text("Windows · \(m.location)").font(.system(size: 10.5, design: .monospaced)).foregroundColor(Palette.disabled).lineLimit(1)
                    }
                    Spacer()
                    Text(m.size_gb.map { String(format: "%.1fG", $0) } ?? "—")
                        .font(.system(size: 11.5, design: .rounded)).monospacedDigit().foregroundColor(Palette.muted)
                    Button(action: { store.selectMonitoredModel(mode: "manual", model: m.name) }) {
                        Text(isSelected ? l.t("监测中", "Active") : l.t("监测", "Pick"))
                            .font(.system(size: 10.5, weight: .semibold))
                            .foregroundColor(isSelected ? Color(hex: 0x0B1220) : Palette.ink)
                            .padding(.horizontal, Space.s2).frame(height: 20)
                            .background(Capsule().fill(isSelected ? Palette.primary : Color.white.opacity(0.14)))
                    }.buttonStyle(.plain)
                }
            }
            if !store.inventory.wsl.isEmpty {
                Divider().overlay(Color.white.opacity(0.12))
                ForEach(store.inventory.wsl) { m in
                    let isSelected = store.summary.inference?.selected_model == m.name
                    HStack(spacing: Space.s2) {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(m.name).font(.system(size: 12, weight: .medium)).foregroundColor(Palette.ink)
                            Text("WSL · \(m.location)").font(.system(size: 10.5, design: .monospaced)).foregroundColor(Palette.disabled).lineLimit(1)
                        }
                        Spacer()
                        Text(m.size_gb.map { String(format: "%.1fG", $0) } ?? "—")
                            .font(.system(size: 11.5, design: .rounded)).monospacedDigit().foregroundColor(Palette.muted)
                        Button(action: { store.selectMonitoredModel(mode: "manual", model: m.name) }) {
                            Text(isSelected ? l.t("监测中", "Active") : l.t("监测", "Pick"))
                                .font(.system(size: 10.5, weight: .semibold))
                                .foregroundColor(isSelected ? Color(hex: 0x0B1220) : Palette.ink)
                                .padding(.horizontal, Space.s2).frame(height: 20)
                                .background(Capsule().fill(isSelected ? Palette.primary : Color.white.opacity(0.14)))
                        }.buttonStyle(.plain)
                    }
                }
            }
        }
        .padding(Space.s3)
        .background(slotBg())
    }

    func slotBg() -> some View {
        RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous)
            .fill(Color.white.opacity(0.07))
            .overlay(RoundedRectangle(cornerRadius: Radius.nestedSlot, style: .continuous).strokeBorder(Color.white.opacity(0.22), lineWidth: 0.9))
    }

    func pillAction(_ title: String, accent: Bool, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(title)
                .font(.system(size: 11.5, weight: .semibold))
                .foregroundColor(accent ? Color(hex: 0x0B1220) : Palette.ink)
                .padding(.horizontal, Space.s3).frame(height: 26)
                .background(Capsule().fill(accent ? Palette.primary : Color.white.opacity(0.14)))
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
    override var canBecomeKey: Bool { true }
    override func mouseDown(with event: NSEvent) { performDrag(with: event) }
}

// MARK: - App Delegate
@MainActor
class AppController: NSObject, NSApplicationDelegate {
    let store = SparkStore()
    var statusItem: NSStatusItem!
    var compactPanel: GlassPanel?
    var expandedPanel: GlassPanel?
    var detailPanel: GlassPanel?
    let prefs = UserDefaults.standard

    func applicationDidFinishLaunching(_ notification: Notification) {
        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        statusItem.button?.image = makeSparkMenuBarIcon()
        statusItem.button?.target = self
        statusItem.button?.action = #selector(openMenu)

        showExpanded()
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
        p.hasShadow = false // SwiftUI LiquidGlassShell renders clean shadow
        p.isMovableByWindowBackground = true
        p.hidesOnDeactivate = false
        p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        p.level = prefs.bool(forKey: "spark_pin") ? .floating : .normal
        p.contentView = NSHostingView(rootView: root)
        p.setFrameAutosaveName("RTXSparkPanel-\(id)")
        return p
    }

    func showCompact() {
        if let p = compactPanel {
            p.isVisible ? p.orderOut(nil) : p.orderFrontRegardless()
            return
        }
        let p = makePanel(id: "compact", size: NSSize(width: 232, height: 232), offsetY: 20, root:
            CompactWidgetView(store: store, onOpenDetail: { [weak self] in self?.toggleDetail() }, onMenu: { [weak self] in self?.openMenu() })
                .padding(16)
        )
        compactPanel = p
        p.orderFrontRegardless()
    }

    func showExpanded() {
        if let p = expandedPanel {
            p.isVisible ? p.orderOut(nil) : p.orderFrontRegardless()
            return
        }
        let p = makePanel(id: "expanded", size: NSSize(width: 452, height: 232), offsetY: 20, root:
            ExpandedWidgetView(store: store, onOpenDetail: { [weak self] in self?.toggleDetail() }, onMenu: { [weak self] in self?.openMenu() })
                .padding(16)
        )
        expandedPanel = p
        p.orderFrontRegardless()
    }

    func toggleDetail() {
        if let p = detailPanel {
            p.isVisible ? p.orderOut(nil) : p.orderFrontRegardless()
            return
        }
        let p = makePanel(id: "detail", size: NSSize(width: 452, height: 452), offsetY: 264, root:
            DetailDrawerView(store: store, onClose: { [weak self] in self?.detailPanel?.orderOut(nil) })
                .padding(16)
        )
        detailPanel = p
        p.orderFrontRegardless()
    }

    @objc func openMenu() {
        let l = store.l10n
        let m = NSMenu()
        func add(_ title: String, _ tag: Int, _ on: Bool = false) {
            let item = m.addItem(withTitle: title, action: #selector(handleMenu(_:)), keyEquivalent: "")
            item.target = self
            item.tag = tag
            item.state = on ? .on : .off
        }
        add(l.t("1:1 静默小卡", "1:1 Compact Card"), 1, compactPanel?.isVisible == true)
        add(l.t("2:1 展开卡片（含输入框）", "2:1 Expanded Card"), 2, expandedPanel?.isVisible == true)
        add(l.t("详情与放行控制台", "Details & Access Control"), 3, detailPanel?.isVisible == true)
        m.addItem(.separator())
        add(l.t("保持置顶", "Keep on Top"), 4, prefs.bool(forKey: "spark_pin"))
        add(l.t("按需首字延迟检测 (TTFT)", "Probe TTFT Now"), 5)
        add(l.t("立即刷新", "Refresh Now"), 6)
        m.addItem(.separator())
        add("简体中文", 10, store.lang == .zh)
        add("English", 11, store.lang == .en)
        m.addItem(.separator())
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
            [compactPanel, expandedPanel, detailPanel].forEach { $0?.level = pin ? .floating : .normal }
        case 5: store.probeTTFT()
        case 6: store.refreshNow()
        case 10: store.setLanguage(.zh)
        case 11: store.setLanguage(.en)
        case 12: showConnectionDialog()
        case 13:
            store.useDemoMode.toggle()
            if !store.useDemoMode { store.refreshNow() }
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
}

// MARK: - Headless Bilingual Screenshot Generator (--render-screenshots <dir>)
@MainActor
func renderBilingualShowcase(to dir: String) {
    for lang in [AppLang.zh, AppLang.en] {
        let store = SparkStore()
        store.lang = lang
        store.summary = .builtInDemo()
        store.inventory = .demoInventory()

        let showcase = ZStack {
            LinearGradient(
                colors: [Color(hex: 0x24304A), Color(hex: 0x413E52), Color(hex: 0x7E4A3B), Color(hex: 0xB2603C)],
                startPoint: .topLeading, endPoint: .bottomTrailing
            )
            .overlay(
                RadialGradient(
                    colors: [Color(hex: 0xE07A48).opacity(0.42), .clear],
                    center: UnitPoint(x: 0.72, y: 0.90), startRadius: 20, endRadius: 560
                )
            )

            HStack(alignment: .top, spacing: Space.s5) {
                VStack(alignment: .leading, spacing: Space.s5) {
                    HStack(spacing: Space.s5) {
                        let runStore: SparkStore = {
                            let st = SparkStore()
                            st.lang = lang
                            let demo = SparkSummary.builtInDemo()
                            st.summary = SparkSummary(
                                version: demo.version, device_name: demo.device_name, demo_mode: true,
                                node_state: "running", headline_zh: "定位本地视频片段", headline_en: "Locate local video clips",
                                sample_interval_sec: 30, sampled_at: "14:46",
                                current: demo.current, peaks: demo.peaks, waveform: demo.waveform,
                                primary_task: demo.primary_task, running_task_count: 1,
                                pending_access_count: 0, pending_access: [], active_access: [],
                                virtual_desktop: demo.virtual_desktop, inference: demo.inference
                            )
                            return st
                        }()
                        CompactWidgetView(store: runStore, useLiveBlur: false, onOpenDetail: {}, onMenu: {})
                        let idleStore: SparkStore = {
                            let st = SparkStore()
                            st.lang = lang
                            let demo = SparkSummary.builtInDemo()
                            st.summary = SparkSummary(
                                version: demo.version, device_name: demo.device_name, demo_mode: true,
                                node_state: "idle", headline_zh: "空闲待命", headline_en: "Idle & ready",
                                sample_interval_sec: 30, sampled_at: "14:46",
                                current: CurrentSample(hhmm: "14:46", power_w: 1.1, temp_c: 29, gpu_util: 1, vram_used_gb: 0.9, vram_total_gb: 48, is_peak: false),
                                peaks: demo.peaks, waveform: demo.waveform, primary_task: nil,
                                running_task_count: 0, pending_access_count: 0, pending_access: [], active_access: [],
                                virtual_desktop: demo.virtual_desktop, inference: demo.inference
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
