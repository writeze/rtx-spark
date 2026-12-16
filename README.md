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

## Why RTX Spark?

Running a headless desktop GPU workstation (such as an **RTX Spark / ASUS ProArt GR1X**) should not require keeping remote desktop open, babysitting SSH terminals, or watching noisy second-by-second power charts.

RTX Spark turns workstation oversight into a **calm, Weather-widget-style Liquid Glass companion** that respects your attention:

- **Peak-First, Not Noisy Real-Time:** Polls calmly at 30–60s intervals and highlights **rolling-window peaks** (`Peak 138W · Max 76°`) and significant compute bursts instead of twitching every second.
- **Deterministic Supervision, Zero Always-On Local Scheduler LLM:** Monitoring, peak aggregation, task queues, virtual desktop detection, and access approvals run in a lightweight, zero-dependency Python daemon. Natural language commands use a **3-tier fallback**:
  1. Deterministic rule templates (instant, zero LLM cost)
  2. Optional cloud LLM (only when configured)
  3. On-demand local LLM fallback via Ollama (only when cloud is unavailable — never resident for supervision)
- **3-Stage Auditable Pipeline (Natural Language → Intermediate SSH/CLI → Execution):** Type plain language in the 2:1 Liquid Glass card or phone; RTX Spark translates it into an auditable intermediate SSH/CLI command plan (`POST /v1/plan`), then executes safely within allowlisted handlers — no manual SSH terminal juggling.
- **One-Click Headless Desktop Screenshot (`POST /v1/virtual-desktop/screenshot`):** Tap **Capture Desktop** (or type `"screenshot"`) to snap the virtual desktop screen and stream a PNG straight back to macOS or iPhone without launching remote desktop.
- **ToDesk Controlled Access Gate & Headless Virtual Desktop Awareness:** Receive a gentle alert when a collaborator requests ToDesk access, approve with a 30-minute auto-expiring TTL (or auto-approve trusted whitelist devices with notification), and track virtual display readiness (`VDD / 1920x1080`) without black-screen guesswork.
- **On-Demand TTFT & VRAM Diagnostics:** Passively checks Ollama VRAM-vs-RAM spill at zero token cost; runs a tiny 8-token **Time-To-First-Token (TTFT)** & throughput probe strictly on demand.
- **Cross-Device Ready (macOS + Mobile PWA):** The same lightweight HTTP + SSE daemon powers both the native macOS Liquid Glass app (`RTX Spark.app`) and a responsive mobile Liquid Glass PWA (add to iPhone Home Screen over LAN or Tailscale).
- **Bilingual (EN / 简体中文) & 4 px Gestalt Spacing:** Instant language switching across macOS UI and mobile PWA, built strictly on the 4 px grid and concentric corner-radius tokens in [`DESIGN.md`](./DESIGN.md).

---

## Architecture

```text
┌──────────────────────────────────────────────────────────────────────┐
│  Clients (Calm 30s refresh + event-driven SSE, bilingual EN/中文)    │
│  ├─ macOS Native Liquid Glass App (1:1 184×184, 2:1 388×184, Drawer) │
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

# Production on Windows RTX workstation (bind to Tailscale or LAN IP with Bearer token)
python3 daemon/spark_daemon.py \
  --host 100.x.x.x \
  --port 7860 \
  --token "your-secret-token" \
  --interval 30 \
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
| `GET /v1/virtual-desktop` · `POST /prepare` · `POST /screenshot` | Inspect virtual display status, prepare 1080p headless display, or capture & return a desktop PNG (`/v1/screenshots/{id}.png`) |
| `GET /v1/inference` · `POST /probe` | Passive VRAM spill inspection + optional on-demand TTFT & tok/s probe |
| `GET /v1/inventory` | Read-only model inventory across Windows and WSL |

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
