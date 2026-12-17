<p align="center">
  <img src="assets/icons/AppIcon-1024.png" width="128" height="128" alt="RTX Spark Icon" />
</p>

<h1 align="center">RTX Spark</h1>

<p align="center">
  <strong>Low-distraction Liquid Glass supervision, peak-aware monitoring, ToDesk access gate, and task dispatch for headless RTX workstations — on macOS and mobile.</strong>
</p>

<p align="center">
  <strong>English</strong> · <a href="./README.zh-CN.md">简体中文</a>
</p>

---

<p align="center">
  <img src="assets/screenshots/rtx-spark-liquid-glass-en.png" alt="RTX Spark macOS Liquid Glass UI (English)" width="860" />
</p>

## What This Project Is & Why It Exists

**RTX Spark** turns a headless GPU workstation (no physical monitor attached) into a quiet, glanceable, controllable compute companion on macOS and mobile — designed to **form clear work progress while minimizing attention fragmentation**.

1. **What you get first:** A native macOS **Liquid Glass** desktop widget (built with real macOS 26+ `.glassEffect(.clear)` and strict 4 px Gestalt concentric geometry) paired with a zero-dependency Python control daemon on your RTX machine and a mobile Liquid Glass PWA.
2. **How it helps day-to-day:**
   - **Headless / Screen-Off Clarity at a Glance:** Focuses on **VRAM occupancy, temperature, and headless state** (`Active` vs `Standby` vs `Action`) rather than noisy second-by-second wattage twitching.
   - **Natural Language → Auditable SSH/CLI Command → Execution:** Speak or type your goal in plain language; RTX Spark builds a transparent intermediate command plan (`POST /v1/plan`) and delegates local space-saving search/execution (e.g., **Qwen4** local index & caption lookup with zero extra cache bloat) without requiring an always-on scheduler LLM.
   - **Per-Model Baseline & Drift Tracking:** Tracks each installed model (e.g., `qwen4:14b-q4_K_M`) across runs — automatically picked by the agent or chosen manually from the installed model list — staying silent when within baseline and flagging tuning gains or regressions.
   - **ToDesk Access Gate & One-Click Virtual Desktop Screenshot:** Approve collaborator ToDesk access with an auto-expiring TTL (or auto-approve whitelisted devices with notification), and snap the headless virtual desktop screen back to macOS or iPhone in one tap.
3. **Privacy & Security First:** Zero external telemetry, zero hardcoded SSH keys/hosts/IPs, LAN or private Tailscale binding with Bearer token enforcement, and allowlisted execution only.

### Feature Highlights

- **Unified Morphing Window + Light/Dark Adaptive Theme:** One single desktop window smoothly morphs in place between the quiet `420×200` 2:1 widget and the full control console (`520×640` / Wide `660×640`) with zero corner drift. Defaults to a clean light frosted surface with a 1-click Light/Dark switcher and adjustable readable chat typography (`13–20 pt`).
- **Drag-and-Drop Tiered Model Organization (Small Search/Router + Main Reasoning + Vision):** Drag any detected model card directly into the 3 connected role slots (`Small Search & Router` → `Main Reasoning` → `Vision`) with SQLite persistence and live VRAM co-residency math. Pairs a lightweight resident small model (e.g., **Tencent Hunyuan 1.8B / 4B GGUF** via `hf.co/...` or `qwen3:4b`) for sub-second routing, local search keyword expansion, and model pulls with a main reasoning model (**Qwen4 `llama.cpp` GGUF**, `qwen3:30b-a3b`, `qwen3:32b`) and a native vision model (`qwen3.8:27b`), preserving small-router VRAM co-residency on 48 GB GPUs. Includes a 1-click **3-Tier Pipeline Test** (`POST /v1/models/architecture/test`) and **Unified All-Model Self-Check** (`POST /v1/models/self-check`).
- **Multimodal Vision Chat & SQLite Memory:** Capture Mac screen areas (`screencapture -i`), paste screenshots (`⌘V`), or drag-drop images directly into the composer; RTX Spark auto-routes to a vision-capable local model, streams partial replies, and persists up to 120 messages and directory aliases in zero-VRAM SQLite.
- **Controlled Tools, Dual Stress & Embedded Interactive Virtual Desktop:** Launch local tools (e.g., benchmark/stress suites with automatic UAC fallback to an 88°C-protected headless dual stress), manage ToDesk TTL access gates, and view/click/scroll/type directly on the unlocked RTX virtual desktop inside the console (`GET /v1/virtual-desktop/frame`, `POST /v1/virtual-desktop/input`).
- **Peak-First, Not Noisy Real-Time:** Polls calmly at 30–60s intervals and highlights **rolling-window peaks** (`Peak 138W · Max 76°`) instead of twitching every second.
- **Cross-Device Ready & Bilingual (EN / 简体中文):** The same zero-dependency Python HTTP + SSE daemon powers both the native macOS app (`RTX Spark.app`) and the mobile PWA, following the 4 px spacing tokens in [`DESIGN.md`](./DESIGN.md).

---

## Architecture

```text
┌──────────────────────────────────────────────────────────────────────┐
│  Clients (Calm 30s refresh + event-driven SSE, bilingual EN/中文)    │
│  ├─ macOS Native Liquid Glass App (1:1 200×200, 2:1 420×200, Drawer) │
│  └─ Mobile Liquid Glass PWA (iPhone/Android via LAN or Tailscale)    │
└─────────────────────────────────┬────────────────────────────────────┘
                                  │ HTTP REST + SSE (/v1/*) + Bearer Token
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│  RTX Spark Control Daemon (daemon/spark_daemon.py, stdlib only)      │
│  ├─ Peak-Aware Sampler (nvidia-smi + 60m peak window + external proc)│
│  ├─ 3-Tier Task Dispatcher (Template -> Cloud -> Local LLM Fallback) │
│  ├─ ToDesk Access Gate (Approve TTL / Whitelist Auto-Approve+Notify) │
│  ├─ Virtual Desktop Monitor (Headless VDD / Session / Remote state)  │
│  └─ TTFT & VRAM Spill Diagnostics (Passive check + On-Demand Probe)  │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Quick Start

### 1. Start the Control Daemon (Windows RTX Workstation or macOS Demo)

Zero third-party packages required (Python 3.9+ stdlib only):

```bash
# Try immediately in Demo Mode (realistic peaks, task progress, ToDesk approval & TTFT)
python3 daemon/spark_daemon.py --demo --host 127.0.0.1 --port 7860

# Option A: Mac-side read-only SSH monitor bridge (zero Windows firewall changes; preserves read-only key)
python3 daemon/spark_daemon.py \
  --host 127.0.0.1 \
  --port 7860 \
  --interval 30 \
  --ssh-target "user@192.168.x.x" \
  --ssh-key "~/.ssh/spark_monitor_key" \
  --ssh-command "spark-monitor"

# Option B: Production directly on Windows RTX workstation (full real search, controlled exec, TTFT & desktop capture)
# One-step interactive deploy from macOS (does NOT touch any read-only monitor key):
./scripts/deploy_to_rtx.sh user@192.168.x.x "D:\Media"

# Or run directly on Windows RTX:
powershell -ExecutionPolicy Bypass -File scripts\install_windows_rtx.ps1 -RegisterStartup -MediaRoots "D:\Media"

# Manual launch on Windows RTX:
python3 daemon/spark_daemon.py \
  --host 100.x.x.x \
  --port 7860 \
  --token "your-secret-token" \
  --interval 30 \
  --allow-exec \
  --allow-system-control \
  --media-root "D:\Media"
```

Open `http://127.0.0.1:7860` on Mac or `http://100.x.x.x:7860/?token=your-secret-token` on iPhone Safari (tap **Share → Add to Home Screen** for the Liquid Glass mobile companion).

### 2. Build & Launch the Native macOS Liquid Glass App

Requires macOS 13+ with Xcode Command Line Tools (`swiftc`):

```bash
./scripts/build_macos_app.sh
open "dist/RTX Spark.app"
```

Use the menu bar grille icon (or `•••` on any card) to toggle `1:1 Compact Card`, `2:1 Expanded Card`, `Details & Access Control`, switch `English / 简体中文`, or configure your RTX daemon URL and token.

### 3. Run Automated Verification

```bash
python3 tests/test_daemon.py
```

---

## Core API Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /v1/summary` | Single-fetch snapshot for 1:1 / 2:1 widgets: 4-state status, rolling peaks, peak-tagged waveform, primary task, virtual desktop, pending ToDesk grants, and TTFT health |
| `GET /v1/events` | Event-driven SSE stream (peaks, task progress, access requests — no steady-state spam) |
| `POST /v1/plan` | Dry-run 3-stage translation: Natural Language → Intermediate SSH/CLI Command Plan (with risk level) |
| `GET /v1/tasks` · `POST /v1/tasks` | List or submit idempotent tasks (`client_request_id`) with attached `command_plan` |
| `POST /v1/tasks/{id}/refine` · `cancel` | Refine results (e.g. camera originals only) or stop remaining steps while preserving hits |
| `POST /v1/access/request` · `/{id}/decide` | Trigger ToDesk approval (or whitelist auto-approve), approve with TTL, reject, or revoke |
| `GET /v1/virtual-desktop` · `/frame` · `POST /input` · `/screenshot` | Inspect virtual display status, stream live desktop frames, send click/scroll/type/hotkey input, or capture a desktop PNG |
| `GET/POST /v1/models/self-check` · `/pull` · `/architecture` · `/architecture/test` | Unified self-check across Ollama & `llama.cpp` GGUF, background model pull (Ollama & `hf.co` GGUF), 3-tier role topology & live pipeline test |
| `GET /v1/tools` · `POST /v1/tools/launch` · `/stop` | Discover and launch controlled local tools or 88°C-protected headless dual stress |
| `GET /v1/media/preview` · `GET /v1/media/download` | Authorized-root media thumbnail/text preview and streaming file fetch |
| `GET /v1/inference` · `POST /probe` · `GET /v1/inventory` | Passive VRAM spill inspection, on-demand TTFT/throughput probe, and unified Ollama + `llama.cpp` inventory |

---

## Security Boundaries

- Never exposes arbitrary remote shell execution or upgrades read-only keys to admin SSH.
- ToDesk grants always carry a finite TTL (auto-revoked on expiry) and an immediate **Revoke** button; Windows service control is opt-in via `--allow-system-control` and strictly allowlisted.
- Bind only to loopback, LAN, or private Tailscale interfaces and set `--token` outside localhost.

## Project Documentation

- [`DESIGN.md`](./DESIGN.md) — 4 px Gestalt spacing tokens, concentric corner-radius math, and Liquid Glass rules
- [`docs/RTX工作站监管与任务协作-任务书-v0.3.md`](./docs/RTX工作站监管与任务协作-任务书-v0.3.md) — Detailed product & architecture specification (Chinese)

## License

MIT — see [`LICENSE`](./LICENSE).
