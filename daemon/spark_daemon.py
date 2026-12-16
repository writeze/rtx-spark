#!/usr/bin/env python3
"""
RTX Spark Control Daemon (v1.0)
Zero-dependency Python 3.10+ headless workstation supervision & task dispatch service.

Core principles:
- Low-frequency sampling + Peak highlighting (no noisy second-by-second churn)
- Deterministic daemon handles monitoring, peaks, queue, ToDesk access gate, virtual desktop & TTFT diagnostics
- 3-tier task parsing: deterministic rule template -> optional cloud LLM -> on-demand local LLM fallback (never always-on)
- Unified REST + SSE API shared by macOS Liquid Glass app and mobile PWA (iPhone/Android over LAN or Tailscale)
"""

from __future__ import annotations

import argparse
import datetime
import json
import math
import os
import platform
import queue
import re
import sqlite3
import struct
import subprocess
import threading
import time
import urllib.error
import urllib.request
import uuid
import zlib
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

VERSION = "1.1.0"
ALLOWED_SERVICE_ACTIONS = {"todesk_start", "todesk_stop", "virtual_display_prepare", "desktop_screenshot"}


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def _generate_demo_desktop_png(out_path: str, width: int = 640, height: int = 360) -> None:
    """Zero-dependency pure-Python PNG encoder simulating a clean headless RTX virtual desktop frame."""
    rows = []
    for y in range(height):
        row = bytearray([0])  # filter type 0
        # Subtle twilight slate desktop background
        bg_r = int(20 + (y / height) * 18)
        bg_g = int(26 + (y / height) * 16)
        bg_b = int(38 + (y / height) * 20)
        for x in range(width):
            r, g, b = bg_r, bg_g, bg_b
            # Simulated workstation app window (left)
            if 32 <= x <= 380 and 32 <= y <= 290:
                if y <= 58:
                    r, g, b = 42, 52, 68
                else:
                    r, g, b = 26, 32, 44
                if (x in (32, 380)) or (y in (32, 290)):
                    r, g, b = 82, 102, 128
                # Simulated progress bar inside window
                if 56 <= x <= 290 and 120 <= y <= 132:
                    r, g, b = (90, 200, 250) if x <= 220 else (56, 68, 86)
            # Simulated GPU monitor terminal window (right)
            elif 404 <= x <= 608 and 32 <= y <= 290:
                if y <= 58:
                    r, g, b = 38, 48, 62
                else:
                    r, g, b = 18, 23, 32
                if (x in (404, 608)) or (y in (32, 290)):
                    r, g, b = 76, 94, 118
                # Simulated green/cyan load bars
                if 426 <= x <= 584 and (96 <= y <= 106 or 126 <= y <= 136 or 156 <= y <= 166):
                    r, g, b = (90, 200, 250) if x <= 536 else (44, 54, 70)
            # Bottom taskbar
            if y >= 324:
                r, g, b = 16, 20, 28
                if 288 <= x <= 352 and 334 <= y <= 350:
                    r, g, b = 90, 200, 250
            row.extend((r, g, b))
        rows.append(bytes(row))
    raw_img = b"".join(rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", zlib.compress(raw_img, 6)) + _png_chunk(b"IEND", b"")
    with open(out_path, "wb") as f:
        f.write(png)


def utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def local_hhmm(ts: float | None = None) -> str:
    dt = datetime.datetime.fromtimestamp(ts if ts is not None else time.time())
    return dt.strftime("%H:%M")


def _local_urlopen(req: urllib.request.Request, timeout: float = 5.0):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return opener.open(req, timeout=timeout)


def safe_float(val: Any) -> float | None:
    try:
        return float(str(val).strip())
    except (TypeError, ValueError):
        return None


@dataclass
class DaemonConfig:
    host: str = "127.0.0.1"
    port: int = 7860
    token: str = ""
    sample_interval_sec: int = 30
    peak_window_min: int = 60
    peak_power_threshold_w: float = 95.0
    demo: bool = False
    media_roots: tuple[str, ...] = ()
    state_db: str = ""
    cloud_api_url: str = ""
    cloud_api_key: str = ""
    cloud_model: str = "gpt-4o-mini"
    ollama_url: str = "http://127.0.0.1:11434"
    local_model: str = "qwen2.5:7b"
    auto_probe_enabled: bool = False
    todesk_auto_whitelist: tuple[str, ...] = ()
    allow_system_control: bool = False


class EventBroker:
    """Broadcasts meaningful state changes over SSE without spamming steady-state ticks."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._clients: list[queue.Queue[str]] = []

    def subscribe(self) -> queue.Queue[str]:
        q: queue.Queue[str] = queue.Queue(maxsize=64)
        with self._lock:
            self._clients.append(q)
        return q

    def unsubscribe(self, q: queue.Queue[str]) -> None:
        with self._lock:
            if q in self._clients:
                self._clients.remove(q)

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        msg = f"event: {event_type}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
        with self._lock:
            dead: list[queue.Queue[str]] = []
            for q in self._clients:
                try:
                    q.put_nowait(msg)
                except queue.Full:
                    dead.append(q)
            for d in dead:
                if d in self._clients:
                    self._clients.remove(d)


class SparkState:
    def __init__(self, cfg: DaemonConfig) -> None:
        self.cfg = cfg
        self.lock = threading.RLock()
        self.broker = EventBroker()
        self.stop_event = threading.Event()

        db_path = cfg.state_db or os.path.join(Path.home(), ".rtx-spark", "state.db")
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._init_db()

        # Telemetry & peak window state
        self.samples: list[dict[str, Any]] = []
        self.external_processes: list[dict[str, Any]] = []
        self.last_peak_notified_ts: float = 0.0

        # Virtual desktop & headless session state
        self.virtual_desktop: dict[str, Any] = {
            "display_ready": True,
            "driver": "Parsec VDD (Headless)" if cfg.demo else "Unknown",
            "resolution": "1920x1080@60Hz" if cfg.demo else "Unknown",
            "session_state": "headless_ready",
            "remote_control_active": False,
            "remote_client": None,
            "remote_since": None,
            "checked_at": utc_now_iso(),
        }

        # Token / TTFT per-model baseline & drift diagnostics
        self.inference: dict[str, Any] = {
            "auto_probe_enabled": cfg.auto_probe_enabled,
            "probe_interval_min": 10,
            "backend": "ollama",
            "endpoint": cfg.ollama_url,
            "selection_mode": "auto",  # auto (agent picks from installed models) | manual
            "selected_model": None,
            "loaded_models": [],
            "vram_spill_detected": False,
            "last_ttft_ms": None,
            "last_tokens_per_sec": None,
            "prev_ttft_ms": None,
            "prev_tokens_per_sec": None,
            "baseline_mean_ttft_ms": None,
            "baseline_mean_tps": None,
            "delta_ttft_pct": None,
            "delta_tps_pct": None,
            "within_baseline": True,
            "attention_needed": False,
            "run_count": 0,
            "last_probe_at": None,
            "last_probe_mode": "passive",
            "status": "within_baseline",
            "diagnosis_zh": "数值在均值范围内，无需关注（按需检测）",
            "diagnosis_en": "Within baseline range — no action needed",
            "recommendation_zh": "可由智能体从已安装模型自动选定目标，或在模型清单中手动指定。",
            "recommendation_en": "Agent auto-selects from installed models, or pick one manually in Models.",
        }
        self.model_runs: dict[str, list[dict[str, Any]]] = {}

        # Access gate policy (ToDesk controlled pass-through)
        self.access_policy: dict[str, Any] = {
            "todesk_enabled": True,
            "default_ttl_minutes": 30,
            "auto_approve_whitelist": list(cfg.todesk_auto_whitelist),
            "block_auto_during_high_load": True,
        }

        # In-memory mirrors backed by SQLite
        self.tasks: dict[str, dict[str, Any]] = {}
        self.client_req_index: dict[str, str] = {}
        self.access_requests: dict[str, dict[str, Any]] = {}
        self.notifications: list[dict[str, Any]] = []
        self.screenshots_dir = os.path.join(os.path.dirname(self.db_path), "screenshots")
        os.makedirs(self.screenshots_dir, exist_ok=True)
        self.screenshots: dict[str, dict[str, Any]] = {}

        self._load_persisted_state()
        if cfg.demo:
            self._seed_demo_state()

    # ------------------------------------------------------------------
    # SQLite persistence
    # ------------------------------------------------------------------
    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    client_request_id TEXT,
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS access_requests (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS model_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    model_name TEXT NOT NULL,
                    ttft_ms INTEGER NOT NULL,
                    tokens_per_sec REAL NOT NULL,
                    vram_gb REAL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _load_persisted_state(self) -> None:
        with self._conn() as conn:
            for row in conn.execute("SELECT id, client_request_id, payload FROM tasks"):
                task = json.loads(row[2])
                self.tasks[row[0]] = task
                if row[1]:
                    self.client_req_index[row[1]] = row[0]
            for row in conn.execute("SELECT id, payload FROM access_requests"):
                self.access_requests[row[0]] = json.loads(row[1])
            for row in conn.execute("SELECT model_name, ttft_ms, tokens_per_sec, vram_gb, created_at FROM model_runs ORDER BY id ASC"):
                self.model_runs.setdefault(row[0], []).append(
                    {"ttft_ms": row[1], "tokens_per_sec": row[2], "vram_gb": row[3], "created_at": row[4]}
                )

    def _record_model_run(self, model_name: str, ttft_ms: int, tps: float, vram_gb: float | None = None) -> dict[str, Any]:
        ts = utc_now_iso()
        entry = {"ttft_ms": int(ttft_ms), "tokens_per_sec": round(float(tps), 1), "vram_gb": vram_gb, "created_at": ts}
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO model_runs (model_name, ttft_ms, tokens_per_sec, vram_gb, created_at) VALUES (?, ?, ?, ?, ?)",
                (model_name, entry["ttft_ms"], entry["tokens_per_sec"], vram_gb, ts),
            )
            conn.commit()
        runs = self.model_runs.setdefault(model_name, [])
        runs.append(entry)
        self.model_runs[model_name] = runs[-30:]
        return self._evaluate_model_baseline(model_name)

    def _evaluate_model_baseline(self, model_name: str) -> dict[str, Any]:
        runs = self.model_runs.get(model_name, [])
        if not runs:
            return {
                "selected_model": model_name,
                "run_count": 0,
                "within_baseline": True,
                "attention_needed": False,
                "status": "idle_unprobed",
                "diagnosis_zh": f"{model_name} 尚未建立基线，点一次检测即可记录首轮基准",
                "diagnosis_en": f"{model_name} has no baseline yet; run one probe to record baseline",
            }
        latest = runs[-1]
        prev = runs[-2] if len(runs) >= 2 else None
        hist = runs[:-1] if len(runs) >= 2 else runs
        mean_ttft = round(sum(r["ttft_ms"] for r in hist) / len(hist))
        mean_tps = round(sum(r["tokens_per_sec"] for r in hist) / len(hist), 1)
        delta_ttft_pct = round(((latest["ttft_ms"] - mean_ttft) / max(1, mean_ttft)) * 100, 1)
        delta_tps_pct = round(((latest["tokens_per_sec"] - mean_tps) / max(0.1, mean_tps)) * 100, 1)

        spill = self.inference.get("vram_spill_detected", False)
        if spill:
            within, attention, status = False, True, "vram_spill"
            dz = f"{model_name} · 显存溢出（首字 {latest['ttft_ms']} ms，均值 {mean_ttft} ms）"
            de = f"{model_name} · VRAM spill (TTFT {latest['ttft_ms']} ms vs avg {mean_ttft} ms)"
            rz = "建议换用较小量化版本或清理外部显存占用。"
            re_msg = "Switch to smaller quantization or free VRAM."
        elif delta_ttft_pct > 20.0 or delta_tps_pct < -18.0:
            within, attention, status = False, True, "drift_degraded"
            dz = f"{model_name} · 偏离均值（首字 {latest['ttft_ms']} ms / {delta_ttft_pct:+.0f}%，需关注）"
            de = f"{model_name} · Drift alert (TTFT {latest['ttft_ms']} ms / {delta_ttft_pct:+.0f}%)"
            rz = "较历史均值明显变慢，请核查显存碎片、并发排队或调优参数回退。"
            re_msg = "Slower than baseline; inspect VRAM contention or recent tuning changes."
        elif delta_ttft_pct < -15.0 or delta_tps_pct > 15.0:
            within, attention, status = True, False, "tuned_improved"
            dz = f"{model_name} · 调优见效（首字 {latest['ttft_ms']} ms / {delta_ttft_pct:+.0f}%，{latest['tokens_per_sec']} tok/s）"
            de = f"{model_name} · Tuning improved (TTFT {latest['ttft_ms']} ms / {delta_ttft_pct:+.0f}%, {latest['tokens_per_sec']} tok/s)"
            rz = "相对历史均值表现更好，当前配置稳定，无需干预。"
            re_msg = "Faster than baseline; current tuning is healthy."
        else:
            within, attention, status = True, False, "within_baseline"
            dz = f"{model_name} · 在均值范围内，无需关注（首字 {latest['ttft_ms']} ms ≈ 均值 {mean_ttft} ms · {latest['tokens_per_sec']} tok/s）"
            de = f"{model_name} · Within baseline, no action needed (TTFT {latest['ttft_ms']} ms ≈ avg {mean_ttft} ms · {latest['tokens_per_sec']} tok/s)"
            rz = "本次与上次运行波动在正常范围内，保持静默即可。"
            re_msg = "Run-to-run variance is within normal band."

        return {
            "selected_model": model_name,
            "last_ttft_ms": latest["ttft_ms"],
            "last_tokens_per_sec": latest["tokens_per_sec"],
            "prev_ttft_ms": prev["ttft_ms"] if prev else None,
            "prev_tokens_per_sec": prev["tokens_per_sec"] if prev else None,
            "baseline_mean_ttft_ms": mean_ttft,
            "baseline_mean_tps": mean_tps,
            "delta_ttft_pct": delta_ttft_pct,
            "delta_tps_pct": delta_tps_pct,
            "within_baseline": within,
            "attention_needed": attention,
            "run_count": len(runs),
            "status": status,
            "diagnosis_zh": dz,
            "diagnosis_en": de,
            "recommendation_zh": rz,
            "recommendation_en": re_msg,
        }

    def resolve_target_model(self) -> str:
        """Auto agent selects loaded model or primary installed model; manual honors user pick."""
        with self.lock:
            if self.inference.get("selection_mode") == "manual" and self.inference.get("selected_model"):
                return str(self.inference["selected_model"])
            loaded = self.inference.get("loaded_models") or []
            if loaded:
                return str(loaded[0]["name"])
        inv = self.get_inventory()
        all_models = (inv.get("windows") or []) + (inv.get("wsl") or [])
        # Prefer loaded LLM, then qwen/deepseek/llama family
        for m in all_models:
            if m.get("state") == "loaded":
                return str(m["name"])
        for m in all_models:
            low = str(m.get("name", "")).lower()
            if any(k in low for k in ("qwen", "deepseek", "llama", "gemma")):
                return str(m["name"])
        return self.cfg.local_model

    def select_monitored_model(self, mode: str, model_name: str | None = None) -> dict[str, Any]:
        with self.lock:
            self.inference["selection_mode"] = "manual" if mode == "manual" and model_name else "auto"
            target = model_name if self.inference["selection_mode"] == "manual" else self.resolve_target_model()
            self.inference["selected_model"] = target
            eval_res = self._evaluate_model_baseline(target)
            self.inference.update(eval_res)
            snap = dict(self.inference)
        self.broker.publish("inference_model_selected", snap)
        return snap

    def _save_task(self, task: dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO tasks (id, client_request_id, payload, updated_at) VALUES (?, ?, ?, ?)",
                (
                    task["id"],
                    task.get("client_request_id"),
                    json.dumps(task, ensure_ascii=False),
                    utc_now_iso(),
                ),
            )
            conn.commit()

    def _save_access_request(self, req: dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO access_requests (id, payload, updated_at) VALUES (?, ?, ?)",
                (req["id"], json.dumps(req, ensure_ascii=False), utc_now_iso()),
            )
            conn.commit()

    def add_notification(
        self,
        level: str,
        kind: str,
        title_zh: str,
        title_en: str,
        body_zh: str,
        body_en: str,
    ) -> dict[str, Any]:
        note = {
            "id": f"ntf_{uuid.uuid4().hex[:8]}",
            "level": level,  # silent | subtle | alert
            "kind": kind,
            "title_zh": title_zh,
            "title_en": title_en,
            "body_zh": body_zh,
            "body_en": body_en,
            "created_at": utc_now_iso(),
        }
        with self.lock:
            self.notifications.insert(0, note)
            self.notifications = self.notifications[:30]
        self.broker.publish(kind, note)
        return note

    # ------------------------------------------------------------------
    # Demo seed (realistic peak waveform + task + ToDesk request + TTFT)
    # ------------------------------------------------------------------
    def _seed_demo_state(self) -> None:
        now = time.time()
        # 36 buckets across the last 36 minutes, highlighting two realistic compute peaks
        demo_watts = [
            18, 19, 18, 20, 22, 19, 21, 18,
            118, 134, 138, 132, 126, 72, 24, 20,
            19, 18, 21, 20, 19, 18, 22, 20,
            68, 96, 114, 121, 116, 108, 76, 74,
            74, 72, 75, 74,
        ]
        self.samples = []
        for idx, w in enumerate(demo_watts):
            ts = now - (len(demo_watts) - 1 - idx) * 60
            is_peak = w >= self.cfg.peak_power_threshold_w
            temp = round(35 + (w / 140.0) * 42, 1)
            gpu = min(99, max(2, int((w - 14) / 1.28)))
            vram = round(1.2 + (13.4 if w > 60 else 0.0), 1)
            self.samples.append(
                {
                    "ts": ts,
                    "hhmm": local_hhmm(ts),
                    "power_w": float(w),
                    "temp_c": temp,
                    "gpu_util": float(gpu),
                    "vram_used_gb": vram,
                    "vram_total_gb": 48.0,
                    "is_peak": is_peak,
                }
            )

        if "qwen4:14b-q4_K_M" not in self.model_runs:
            self._record_model_run("qwen4:14b-q4_K_M", ttft_ms=192, tps=66.8, vram_gb=9.6)
            self._record_model_run("qwen4:14b-q4_K_M", ttft_ms=184, tps=68.4, vram_gb=9.6)

        eval_demo = self._evaluate_model_baseline("qwen4:14b-q4_K_M")
        self.inference.update(
            {
                "selection_mode": "auto",
                "loaded_models": [
                    {
                        "name": "qwen4:14b-q4_K_M",
                        "vram_gb": 9.6,
                        "ram_gb": 0.0,
                        "vram_ratio": 1.0,
                        "state": "warm",
                    }
                ],
                "last_probe_at": utc_now_iso(),
                "last_probe_mode": "on_demand",
                **eval_demo,
            }
        )

        if not self.tasks:
            task = {
                "id": "tsk_demo01",
                "client_request_id": "demo-local-clip-search",
                "title_zh": "定位本地视频片段",
                "title_en": "Locate local video clips",
                "prompt": "用 Qwen4 按本地索引和字幕定位 11 月演讲视频片段，不生成额外缓存",
                "type": "media_search",
                "status": "running",
                "parser_tier": "local_llm_fallback",
                "command_plan": {
                    "natural_language": "用 Qwen4 按本地索引和字幕定位 11 月演讲视频片段，不生成额外缓存",
                    "parser_tier": "local_llm_fallback",
                    "intermediate_command": 'ssh rtx-spark "spark-exec local-find --model qwen4 --mode index-only --range 2026-11"',
                    "risk_level": "read_only",
                    "execution": {"status": "running", "exit_code": None, "duration_ms": None, "artifact_url": None},
                },
                "step_index": 3,
                "step_total": 5,
                "step_label_zh": "Qwen4 查索引与字幕 · 零额外缓存",
                "step_label_en": "Qwen4 index & captions · zero extra cache",
                "conditions": {
                    "date_range": "2026-11-01 .. 2026-11-30",
                    "executor": "qwen4:14b-q4_K_M",
                    "storage_mode": "index_only",
                    "refinements": [],
                },
                "offline_roots": ["/Volumes/Mac-Archive/2026-11 (Mac 休眠离线)"],
                "results": [
                    {
                        "id": "res_01",
                        "filename": "A014_C022_Keynote_RAW.MOV",
                        "path": "D:\\Media\\2026-11\\Keynote\\A014_C022_Keynote_RAW.MOV",
                        "timecode": "00:01:14 - 00:01:24",
                        "confidence": 0.94,
                        "is_camera_original": True,
                        "match_reason_zh": "Qwen4 命中索引与字幕（相机原片 · 原始环境声）",
                        "match_reason_en": "Qwen4 matched index & captions (camera original · raw audio)",
                    },
                    {
                        "id": "res_02",
                        "filename": "Keynote_Cut_v3_Subtitled.mp4",
                        "path": "D:\\Exports\\2026-11\\Keynote_Cut_v3_Subtitled.mp4",
                        "timecode": "00:00:38 - 00:00:48",
                        "confidence": 0.89,
                        "is_camera_original": False,
                        "match_reason_zh": "画面命中，但检测到外挂烧录字幕（疑似剪辑成片）",
                        "match_reason_en": "Visual match, burned-in captions detected (likely edited export)",
                    },
                    {
                        "id": "res_03",
                        "filename": "B003_C008_1119_Speech.MOV",
                        "path": "D:\\Media\\2026-11\\Keynote\\B003_C008_1119_Speech.MOV",
                        "timecode": "00:04:02 - 00:04:12",
                        "confidence": 0.62,
                        "is_camera_original": True,
                        "match_reason_zh": "仅字幕提到机器人，画面尚未确认举手动作",
                        "match_reason_en": "Transcript mentions robot only; gesture not visually confirmed",
                    },
                ],
                "created_at": utc_now_iso(),
                "updated_at": utc_now_iso(),
            }
            self.tasks[task["id"]] = task
            self.client_req_index[task["client_request_id"]] = task["id"]
            self._save_task(task)

        if not self.access_requests:
            req = {
                "id": "acc_demo01",
                "tool": "ToDesk",
                "requester": "剪辑协作机 (Studio-Mac)",
                "requester_en": "Edit Collaborator (Studio-Mac)",
                "reason_zh": "需要通过 ToDesk 核对虚拟桌面中的素材盘映射",
                "reason_en": "Requests ToDesk access to verify media drive mount on virtual desktop",
                "status": "pending",
                "ttl_minutes": 30,
                "created_at": utc_now_iso(),
                "decided_at": None,
                "expires_at": None,
                "auto_approved": False,
            }
            self.access_requests[req["id"]] = req
            self._save_access_request(req)

    # ------------------------------------------------------------------
    # Hardware sampling, Virtual Desktop, Passive Inference Check
    # ------------------------------------------------------------------
    def collect_sample(self) -> dict[str, Any]:
        if self.cfg.demo:
            sample = self._collect_demo_sample()
        else:
            sample = self._collect_real_sample()

        with self.lock:
            self.samples.append(sample)
            cutoff = time.time() - self.cfg.peak_window_min * 60
            self.samples = [s for s in self.samples if s["ts"] >= cutoff][-120:]

            # Notify only when entering a significant new peak (avoid alert fatigue)
            if sample["is_peak"] and (time.time() - self.last_peak_notified_ts) > 300:
                self.last_peak_notified_ts = time.time()
                self.add_notification(
                    level="subtle",
                    kind="peak_highlight",
                    title_zh=f"算力高峰 · {sample['power_w']:.0f} W",
                    title_en=f"Compute Peak · {sample['power_w']:.0f} W",
                    body_zh=f"{sample['hhmm']} GPU 功耗达到 {sample['power_w']:.0f} W，温度 {sample['temp_c']:.0f}°C。",
                    body_en=f"{sample['hhmm']} GPU reached {sample['power_w']:.0f} W at {sample['temp_c']:.0f}°C.",
                )
        return sample

    def _collect_demo_sample(self) -> dict[str, Any]:
        with self.lock:
            has_running = any(t["status"] == "running" for t in self.tasks.values())
            prev_w = self.samples[-1]["power_w"] if self.samples else 22.0
        # Calm steady state unless a managed task is actively running
        target_w = 74.0 if has_running else 18.5
        jitter = math.sin(time.time() / 23.0) * (2.5 if has_running else 0.8)
        w = round(max(12.0, (prev_w * 0.4 + target_w * 0.6) + jitter), 1)
        temp = round(35.0 + (w / 140.0) * 42.0, 1)
        gpu = round(min(99.0, max(2.0, (w - 14.0) / 1.28)), 0)
        vram = round(14.2 if has_running else 1.4, 1)
        ts = time.time()
        return {
            "ts": ts,
            "hhmm": local_hhmm(ts),
            "power_w": w,
            "temp_c": temp,
            "gpu_util": gpu,
            "vram_used_gb": vram,
            "vram_total_gb": 48.0,
            "is_peak": w >= self.cfg.peak_power_threshold_w,
        }

    def _collect_real_sample(self) -> dict[str, Any]:
        ts = time.time()
        w = t = g = mem_used = mem_total = None
        try:
            proc = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=power.draw,temperature.gpu,utilization.gpu,memory.used,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=4,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                parts = [p.strip() for p in proc.stdout.strip().splitlines()[0].split(",")]
                if len(parts) >= 5:
                    w = safe_float(parts[0])
                    t = safe_float(parts[1])
                    g = safe_float(parts[2])
                    mu = safe_float(parts[3])
                    mt = safe_float(parts[4])
                    mem_used = round(mu / 1024.0, 1) if mu is not None else None
                    mem_total = round(mt / 1024.0, 1) if mt is not None else None
        except Exception:
            pass

        self._refresh_external_processes_real()
        self._refresh_virtual_desktop_real()
        self._refresh_passive_inference_real()

        return {
            "ts": ts,
            "hhmm": local_hhmm(ts),
            "power_w": w,
            "temp_c": t,
            "gpu_util": g,
            "vram_used_gb": mem_used,
            "vram_total_gb": mem_total,
            "is_peak": bool(w is not None and w >= self.cfg.peak_power_threshold_w),
        }

    def _refresh_external_processes_real(self) -> None:
        if platform.system() != "Windows":
            return
        try:
            ps = (
                "Get-Process -ErrorAction SilentlyContinue | "
                "Where-Object {$_.Name -match 'python|llama|ollama|vmmem|ffmpeg|comfy|whisper|vllm|todesk'} | "
                "Sort-Object WorkingSet64 -Descending | Select-Object -First 12 Name,Id,WorkingSet64 | ConvertTo-Json -Compress"
            )
            proc = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
                capture_output=True,
                text=True,
                timeout=4,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                raw = json.loads(proc.stdout.strip())
                items = raw if isinstance(raw, list) else [raw]
                with self.lock:
                    self.external_processes = [
                        {
                            "name": it.get("Name", ""),
                            "pid": it.get("Id", 0),
                            "ram_mb": round((it.get("WorkingSet64") or 0) / (1024 * 1024)),
                        }
                        for it in items
                    ]
        except Exception:
            pass

    def _refresh_virtual_desktop_real(self) -> None:
        if platform.system() != "Windows":
            return
        try:
            ps = (
                "$d = @(Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue | "
                "Select-Object Name,CurrentHorizontalResolution,CurrentVerticalResolution); "
                "$td = @(Get-Process -Name '*ToDesk*' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name); "
                "[ordered]@{displays=$d; todesk=$td} | ConvertTo-Json -Compress"
            )
            proc = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
                capture_output=True,
                text=True,
                timeout=4,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                info = json.loads(proc.stdout.strip())
                displays = info.get("displays") or []
                if isinstance(displays, dict):
                    displays = [displays]
                todesk_procs = info.get("todesk") or []
                active_disp = next((d for d in displays if d.get("CurrentHorizontalResolution")), None)
                with self.lock:
                    self.virtual_desktop.update(
                        {
                            "display_ready": active_disp is not None,
                            "driver": active_disp.get("Name", "Virtual Display") if active_disp else "No Active Display",
                            "resolution": (
                                f"{active_disp['CurrentHorizontalResolution']}x{active_disp['CurrentVerticalResolution']}"
                                if active_disp
                                else "Headless"
                            ),
                            "session_state": "remote_active" if todesk_procs else ("active" if active_disp else "headless"),
                            "remote_control_active": bool(todesk_procs),
                            "remote_client": "ToDesk" if todesk_procs else None,
                            "checked_at": utc_now_iso(),
                        }
                    )
        except Exception:
            pass

    def _refresh_passive_inference_real(self) -> None:
        """Passively checks Ollama /api/ps for loaded models & VRAM spill — consumes zero tokens."""
        try:
            req = urllib.request.Request(f"{self.cfg.ollama_url.rstrip('/')}/api/ps", method="GET")
            with _local_urlopen(req, timeout=2) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            models = data.get("models") or []
            parsed = []
            spill = False
            for m in models:
                total = float(m.get("size") or 0)
                vram = float(m.get("size_vram") or 0)
                ram = max(0.0, total - vram)
                ratio = round(vram / total, 2) if total > 0 else 1.0
                if total > 0 and ratio < 0.92:
                    spill = True
                parsed.append(
                    {
                        "name": m.get("name", "unknown"),
                        "vram_gb": round(vram / (1024**3), 2),
                        "ram_gb": round(ram / (1024**3), 2),
                        "vram_ratio": ratio,
                        "state": "warm",
                    }
                )
            with self.lock:
                self.inference["loaded_models"] = parsed
                self.inference["vram_spill_detected"] = spill
                if spill:
                    self.inference["status"] = "vram_spill"
                    self.inference["diagnosis_zh"] = "检测到模型部分回退到系统内存，首字与生成速度可能下降"
                    self.inference["diagnosis_en"] = "Model partially spilled to system RAM; TTFT and tok/s may degrade"
                    self.inference["recommendation_zh"] = "建议换用更低量化版本，或释放占用显存的外部进程。"
                    self.inference["recommendation_en"] = "Use a smaller quantization or free VRAM held by external jobs."
                elif parsed and self.inference["status"] == "idle_unprobed":
                    self.inference["diagnosis_zh"] = f"已加载 {parsed[0]['name']}（全量显存，未触发额外 Token 探测）"
                    self.inference["diagnosis_en"] = f"Loaded {parsed[0]['name']} (100% VRAM, no extra probe tokens spent)"
        except Exception:
            pass

    # ------------------------------------------------------------------
    # On-Demand Token / TTFT Probe
    # ------------------------------------------------------------------
    def run_inference_probe(self, model_override: str | None = None) -> dict[str, Any]:
        target_model = model_override or self.resolve_target_model()
        if self.cfg.demo:
            time.sleep(0.12)
            # Slight realistic run-to-run variation around baseline
            ttft_ms = 178
            tps = 70.4
            with self.lock:
                self.inference["vram_spill_detected"] = False
                eval_res = self._record_model_run(target_model, ttft_ms=ttft_ms, tps=tps, vram_gb=9.6)
                self.inference.update(
                    {
                        "last_probe_at": utc_now_iso(),
                        "last_probe_mode": "on_demand",
                        **eval_res,
                    }
                )
                result = dict(self.inference)
            self.broker.publish("inference_probe", result)
            return result

        # Real minimal 8-token streaming probe against local Ollama
        self._refresh_passive_inference_real()
        model = target_model
        t0 = time.perf_counter()
        ttft_ms = None
        token_count = 0
        try:
            body = json.dumps(
                {
                    "model": model,
                    "prompt": "Reply with OK.",
                    "stream": True,
                    "options": {"num_predict": 8, "temperature": 0},
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                f"{self.cfg.ollama_url.rstrip('/')}/api/generate",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with _local_urlopen(req, timeout=20) as resp:
                for raw_line in resp:
                    if not raw_line.strip():
                        continue
                    chunk = json.loads(raw_line.decode("utf-8"))
                    if chunk.get("response"):
                        if ttft_ms is None:
                            ttft_ms = round((time.perf_counter() - t0) * 1000)
                        token_count += 1
                    if chunk.get("done"):
                        eval_count = chunk.get("eval_count") or token_count
                        eval_ns = chunk.get("eval_duration") or 0
                        tps = round(eval_count / (eval_ns / 1e9), 1) if eval_ns > 0 else None
                        break
            elapsed_ms = round((time.perf_counter() - t0) * 1000)
            ttft_ms = ttft_ms if ttft_ms is not None else elapsed_ms
            tps = tps if "tps" in locals() and tps is not None else (round(token_count / max(0.05, (elapsed_ms - ttft_ms) / 1000.0), 1))

            with self.lock:
                eval_res = self._record_model_run(model, ttft_ms=ttft_ms, tps=tps)
                self.inference.update(
                    {
                        "last_probe_at": utc_now_iso(),
                        "last_probe_mode": "on_demand",
                        **eval_res,
                    }
                )
                result = dict(self.inference)
        except Exception as exc:
            with self.lock:
                self.inference.update(
                    {
                        "last_probe_at": utc_now_iso(),
                        "last_probe_mode": "on_demand",
                        "status": "offline",
                        "diagnosis_zh": f"本地推理端点未响应（{type(exc).__name__}）",
                        "diagnosis_en": f"Local inference endpoint unreachable ({type(exc).__name__})",
                        "recommendation_zh": "请确认 Ollama/推理服务已启动，或仅在需要时开启本地兜底。",
                        "recommendation_en": "Ensure Ollama/inference service is running when local fallback is needed.",
                    }
                )
                result = dict(self.inference)
        self.broker.publish("inference_probe", result)
        return result

    # ------------------------------------------------------------------
    # ToDesk Access Gate & Virtual Desktop Control
    # ------------------------------------------------------------------
    def create_access_request(self, data: dict[str, Any]) -> dict[str, Any]:
        requester = str(data.get("requester") or "Unknown Device").strip()
        requester_en = str(data.get("requester_en") or requester).strip()
        tool = str(data.get("tool") or "ToDesk").strip()
        ttl = max(5, min(240, int(data.get("ttl_minutes") or self.access_policy["default_ttl_minutes"])))
        reason_zh = str(data.get("reason_zh") or data.get("reason") or f"请求通过 {tool} 临时接入虚拟桌面").strip()
        reason_en = str(data.get("reason_en") or data.get("reason") or f"Requests temporary {tool} access to virtual desktop").strip()

        req = {
            "id": f"acc_{uuid.uuid4().hex[:8]}",
            "tool": tool,
            "requester": requester,
            "requester_en": requester_en,
            "reason_zh": reason_zh,
            "reason_en": reason_en,
            "status": "pending",
            "ttl_minutes": ttl,
            "created_at": utc_now_iso(),
            "decided_at": None,
            "expires_at": None,
            "auto_approved": False,
        }

        with self.lock:
            latest_w = self.samples[-1]["power_w"] if self.samples else 0.0
            high_load = bool(latest_w and latest_w >= self.cfg.peak_power_threshold_w)
            in_whitelist = requester in self.access_policy["auto_approve_whitelist"]
            can_auto = in_whitelist and not (self.access_policy["block_auto_during_high_load"] and high_load)

            if can_auto:
                now_dt = datetime.datetime.now(datetime.timezone.utc)
                req["status"] = "auto_approved"
                req["auto_approved"] = True
                req["decided_at"] = now_dt.isoformat(timespec="seconds")
                req["expires_at"] = (now_dt + datetime.timedelta(minutes=ttl)).isoformat(timespec="seconds")
                self._apply_todesk_state(enabled=True, client=tool)
                self.access_requests[req["id"]] = req
                self._save_access_request(req)
                self.add_notification(
                    level="subtle",
                    kind="access_auto_approved",
                    title_zh=f"已自动放行 {tool}（{ttl} 分钟）",
                    title_en=f"Auto-approved {tool} ({ttl}m)",
                    body_zh=f"白名单设备 {requester} 已接入，到期自动收回，可随时在组件内断开。",
                    body_en=f"Whitelisted {requester_en} granted temporary access; auto-revokes on expiry.",
                )
            else:
                self.access_requests[req["id"]] = req
                self._save_access_request(req)
                self.add_notification(
                    level="alert",
                    kind="access_requested",
                    title_zh=f"{tool} 接入待放行",
                    title_en=f"{tool} Access Request",
                    body_zh=f"{requester} 请求接入 {ttl} 分钟，点击组件即可一键放行或拒绝。",
                    body_en=f"{requester_en} requests {ttl}m access. Tap widget to approve or reject.",
                )
        return req

    def decide_access_request(self, req_id: str, action: str, ttl_minutes: int | None = None) -> dict[str, Any] | None:
        with self.lock:
            req = self.access_requests.get(req_id)
            if not req:
                return None
            now_dt = datetime.datetime.now(datetime.timezone.utc)
            if action == "approve":
                ttl = max(5, min(240, int(ttl_minutes or req.get("ttl_minutes") or 30)))
                req["ttl_minutes"] = ttl
                req["status"] = "approved"
                req["decided_at"] = now_dt.isoformat(timespec="seconds")
                req["expires_at"] = (now_dt + datetime.timedelta(minutes=ttl)).isoformat(timespec="seconds")
                self._apply_todesk_state(enabled=True, client=req["tool"])
                self._save_access_request(req)
                self.add_notification(
                    level="subtle",
                    kind="access_approved",
                    title_zh=f"已放行 {req['tool']}（{ttl} 分钟）",
                    title_en=f"Approved {req['tool']} ({ttl}m)",
                    body_zh=f"已准备虚拟桌面并放行 {req['requester']}，到期自动收回。",
                    body_en=f"Virtual desktop ready; granted {req['requester_en']} for {ttl}m.",
                )
            elif action == "reject":
                req["status"] = "rejected"
                req["decided_at"] = now_dt.isoformat(timespec="seconds")
                self._save_access_request(req)
                self.broker.publish("access_rejected", req)
            elif action == "revoke":
                req["status"] = "revoked"
                req["decided_at"] = now_dt.isoformat(timespec="seconds")
                self._apply_todesk_state(enabled=False, client=None)
                self._save_access_request(req)
                self.add_notification(
                    level="subtle",
                    kind="access_revoked",
                    title_zh=f"已收回 {req['tool']} 放行权限",
                    title_en=f"Revoked {req['tool']} access",
                    body_zh=f"已关闭 {req['requester']} 的临时接入通道。",
                    body_en=f"Closed temporary session for {req['requester_en']}.",
                )
            return dict(req)

    def _apply_todesk_state(self, enabled: bool, client: str | None) -> None:
        # Update virtual desktop & remote collaboration visibility
        self.virtual_desktop["remote_control_active"] = enabled
        self.virtual_desktop["remote_client"] = client if enabled else None
        self.virtual_desktop["remote_since"] = utc_now_iso() if enabled else None
        self.virtual_desktop["session_state"] = "remote_active" if enabled else "headless_ready"
        if enabled:
            self.virtual_desktop["display_ready"] = True

        # Safe allowlisted Windows service control (only when explicitly opted-in on Windows)
        if platform.system() == "Windows" and self.cfg.allow_system_control:
            cmd = ["sc.exe", "start" if enabled else "stop", "ToDesk_Service"]
            try:
                subprocess.run(cmd, capture_output=True, text=True, timeout=6)
            except Exception:
                pass

    def prepare_virtual_desktop(self, resolution: str = "1920x1080@60Hz") -> dict[str, Any]:
        with self.lock:
            self.virtual_desktop["display_ready"] = True
            self.virtual_desktop["resolution"] = resolution
            if not self.virtual_desktop["remote_control_active"]:
                self.virtual_desktop["session_state"] = "headless_ready"
            self.virtual_desktop["checked_at"] = utc_now_iso()
            snap = dict(self.virtual_desktop)
        self.broker.publish("virtual_desktop_updated", snap)
        return snap

    def capture_virtual_desktop_screenshot(self) -> dict[str, Any]:
        """Captures the headless virtual desktop frame and exposes it for Mac/Mobile quick inspection."""
        shot_id = f"shot_{uuid.uuid4().hex[:8]}"
        filename = f"{shot_id}.png"
        out_path = os.path.join(self.screenshots_dir, filename)
        t0 = time.perf_counter()
        source = "virtual_desktop"
        error_msg = None

        if platform.system() == "Windows" and not self.cfg.demo:
            ps = (
                "Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
                "$b = [System.Windows.Forms.SystemInformation]::VirtualScreen; "
                "$bmp = New-Object System.Drawing.Bitmap $b.Width,$b.Height; "
                "$g = [System.Drawing.Graphics]::FromImage($bmp); "
                "$g.CopyFromScreen($b.Left,$b.Top,0,0,$bmp.Size); "
                f"$bmp.Save('{out_path}',[System.Drawing.Imaging.ImageFormat]::Png); "
                "$g.Dispose(); $bmp.Dispose()"
            )
            try:
                proc = subprocess.run(
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
                    capture_output=True,
                    text=True,
                    timeout=8,
                )
                if proc.returncode != 0 or not os.path.exists(out_path):
                    error_msg = (proc.stderr or "Windows desktop session unavailable or locked").strip()
            except Exception as exc:
                error_msg = str(exc)
            if error_msg:
                source = "session_locked_fallback"
                _generate_demo_desktop_png(out_path)
        else:
            source = "demo_virtual_desktop" if self.cfg.demo else "headless_preview"
            _generate_demo_desktop_png(out_path)

        duration_ms = round((time.perf_counter() - t0) * 1000)
        size_bytes = os.path.getsize(out_path) if os.path.exists(out_path) else 0
        meta = {
            "id": shot_id,
            "filename": filename,
            "path": out_path,
            "url": f"/v1/screenshots/{filename}",
            "resolution": self.virtual_desktop.get("resolution", "1920x1080@60Hz"),
            "source": source,
            "size_bytes": size_bytes,
            "duration_ms": duration_ms,
            "error": error_msg,
            "captured_at": utc_now_iso(),
        }
        with self.lock:
            self.screenshots[filename] = meta
            self.virtual_desktop["latest_screenshot"] = {
                "id": shot_id,
                "url": meta["url"],
                "resolution": meta["resolution"],
                "captured_at": meta["captured_at"],
                "source": source,
            }
            # Keep only the latest 12 screenshots on disk
            if len(self.screenshots) > 12:
                oldest = sorted(self.screenshots.values(), key=lambda x: x["captured_at"])[:-12]
                for old in oldest:
                    self.screenshots.pop(old["filename"], None)
                    try:
                        os.remove(old["path"])
                    except OSError:
                        pass
        self.broker.publish("desktop_screenshot", meta)
        return meta

    def expire_access_grants(self) -> None:
        now_dt = datetime.datetime.now(datetime.timezone.utc)
        with self.lock:
            for req in self.access_requests.values():
                if req["status"] in ("approved", "auto_approved") and req.get("expires_at"):
                    exp = datetime.datetime.fromisoformat(req["expires_at"])
                    if now_dt >= exp:
                        req["status"] = "expired"
                        self._apply_todesk_state(enabled=False, client=None)
                        self._save_access_request(req)
                        self.add_notification(
                            level="subtle",
                            kind="access_expired",
                            title_zh=f"{req['tool']} 临时放行已到期收回",
                            title_en=f"{req['tool']} temporary grant expired",
                            body_zh=f"{req['requester']} 的访问窗口已自动关闭。",
                            body_en=f"Temporary access window for {req['requester_en']} auto-closed.",
                        )

    # ------------------------------------------------------------------
    # 3-Tier Task Parsing (Rule Template -> Cloud LLM -> Local LLM Fallback)
    # ------------------------------------------------------------------
    def parse_prompt_to_task(self, prompt: str, template: str | None = None) -> dict[str, Any]:
        p = prompt.strip()
        lower = p.lower()

        # Tier 1: Deterministic rule templates (zero LLM overhead)
        if template == "desktop_screenshot" or any(k in lower for k in ("截屏", "截图", "看桌面", "screenshot", "capture screen", "capture desktop")):
            return {
                "type": "desktop_screenshot",
                "parser_tier": "rule_template",
                "title_zh": "截取虚拟桌面并回传",
                "title_en": "Capture virtual desktop screenshot",
                "conditions": {"format": "png"},
            }

        if template == "virtual_desktop" or any(k in lower for k in ("虚拟桌面", "虚拟屏", "virtual display", "virtual desktop")):
            return {
                "type": "virtual_desktop_prepare",
                "parser_tier": "rule_template",
                "title_zh": "准备无屏虚拟桌面",
                "title_en": "Prepare headless virtual desktop",
                "conditions": {"resolution": "1920x1080@60Hz"},
            }

        if template == "ttft_probe" or any(k in lower for k in ("首字", "ttft", "token", "测速", "探测")):
            return {
                "type": "inference_probe",
                "parser_tier": "rule_template",
                "title_zh": "首字延迟与显存状态检测",
                "title_en": "TTFT & VRAM health probe",
                "conditions": {},
            }

        if template == "media_search" or any(k in lower for k in ("找", "搜索", "视频", "素材", "镜头", "find", "search", "clip", "footage")):
            terms = [w for w in re.split(r"[\s,，。、]+", p) if len(w) >= 2][:5]
            return {
                "type": "media_search",
                "parser_tier": "rule_template",
                "title_zh": p[:22] + ("…" if len(p) > 22 else ""),
                "title_en": p[:28] + ("…" if len(p) > 28 else ""),
                "conditions": {
                    "date_range": "last_30_days" if ("上个月" in p or "last month" in lower) else "all_indexed",
                    "keywords": terms,
                    "refinements": [],
                },
            }

        # Tier 2: Optional Cloud LLM (only if explicitly configured)
        if self.cfg.cloud_api_url and self.cfg.cloud_api_key:
            parsed = self._parse_via_cloud(p)
            if parsed:
                parsed["parser_tier"] = "cloud_llm"
                return parsed

        # Tier 3: On-demand Local LLM Fallback when no cloud model is configured
        parsed_local = self._parse_via_local_fallback(p)
        if parsed_local:
            parsed_local["parser_tier"] = "local_llm_fallback"
            return parsed_local

        # Safe deterministic fallback if neither cloud nor local Ollama is reachable
        return {
            "type": "media_search",
            "parser_tier": "local_llm_fallback",
            "title_zh": p[:22] + ("…" if len(p) > 22 else ""),
            "title_en": p[:28] + ("…" if len(p) > 28 else ""),
            "conditions": {"date_range": "all_indexed", "keywords": [p], "refinements": []},
        }

    def _parse_via_cloud(self, prompt: str) -> dict[str, Any] | None:
        try:
            body = json.dumps(
                {
                    "model": self.cfg.cloud_model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "Return compact JSON with keys: type (media_search|inference_probe|virtual_desktop_prepare), title_zh, title_en, keywords (array).",
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                self.cfg.cloud_api_url,
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.cfg.cloud_api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            return {
                "type": parsed.get("type", "media_search"),
                "title_zh": parsed.get("title_zh") or prompt[:22],
                "title_en": parsed.get("title_en") or prompt[:28],
                "conditions": {"keywords": parsed.get("keywords") or [prompt], "refinements": []},
            }
        except Exception:
            return None

    def _parse_via_local_fallback(self, prompt: str) -> dict[str, Any] | None:
        if self.cfg.demo:
            return {
                "type": "media_search",
                "title_zh": prompt[:22] + ("…" if len(prompt) > 22 else ""),
                "title_en": prompt[:28] + ("…" if len(prompt) > 28 else ""),
                "conditions": {"date_range": "all_indexed", "keywords": [prompt], "refinements": []},
            }
        try:
            t0 = time.perf_counter()
            body = json.dumps(
                {
                    "model": self.cfg.local_model,
                    "prompt": f"Extract JSON with keys title_zh, title_en, keywords (list) for workstation task: {prompt}",
                    "format": "json",
                    "stream": False,
                    "options": {"num_predict": 96, "temperature": 0},
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                f"{self.cfg.ollama_url.rstrip('/')}/api/generate",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with _local_urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            elapsed_ms = round((time.perf_counter() - t0) * 1000)
            with self.lock:
                self.inference["last_ttft_ms"] = elapsed_ms
            parsed = json.loads(data.get("response", "{}"))
            return {
                "type": "media_search",
                "title_zh": parsed.get("title_zh") or prompt[:22],
                "title_en": parsed.get("title_en") or prompt[:28],
                "conditions": {"keywords": parsed.get("keywords") or [prompt], "refinements": []},
            }
        except Exception:
            return None

    def build_command_plan(self, prompt: str, spec: dict[str, Any]) -> dict[str, Any]:
        """Builds the explicit 3-stage pipeline: Natural Language -> Intermediate SSH/CLI Command -> Execution."""
        t_type = spec["type"]
        cond = spec.get("conditions") or {}
        if t_type == "desktop_screenshot":
            cmd = 'ssh rtx-spark "spark-exec capture-desktop --display virtual-0 --format png"'
            risk = "read_only"
        elif t_type == "virtual_desktop_prepare":
            res = cond.get("resolution", "1920x1080@60Hz")
            cmd = f'ssh rtx-spark "spark-exec vdesk-prepare --resolution {res}"'
            risk = "controlled"
        elif t_type == "inference_probe":
            cmd = f'ssh rtx-spark "spark-exec probe-ttft --model {self.cfg.local_model} --max-tokens 8"'
            risk = "read_only"
        else:
            kws = " ".join(cond.get("keywords") or [prompt[:24]])
            roots = ",".join(self.cfg.media_roots) if self.cfg.media_roots else "D:\\Media"
            cmd = f'ssh rtx-spark "spark-exec media-search --roots {roots} --query \\"{kws}\\""'
            risk = "read_only"

        return {
            "natural_language": prompt,
            "parser_tier": spec["parser_tier"],
            "intermediate_command": cmd,
            "risk_level": risk,
            "execution": {
                "status": "planned",
                "exit_code": None,
                "duration_ms": None,
                "artifact_url": None,
            },
        }

    # ------------------------------------------------------------------
    # Task Execution Lifecycle (Idempotent Create -> Progressive Results -> Refine -> Cancel)
    # ------------------------------------------------------------------
    def submit_task(self, payload: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        client_req_id = payload.get("client_request_id")
        with self.lock:
            if client_req_id and client_req_id in self.client_req_index:
                existing = self.tasks[self.client_req_index[client_req_id]]
                return dict(existing), False

        prompt = str(payload.get("prompt") or "").strip()
        if not prompt:
            raise ValueError("prompt is required")
        template = payload.get("template")
        spec = self.parse_prompt_to_task(prompt, template=template)
        plan = self.build_command_plan(prompt, spec)
        plan["execution"]["status"] = "running"

        task = {
            "id": f"tsk_{uuid.uuid4().hex[:8]}",
            "client_request_id": client_req_id,
            "title_zh": spec["title_zh"],
            "title_en": spec["title_en"],
            "prompt": prompt,
            "type": spec["type"],
            "status": "running",
            "parser_tier": spec["parser_tier"],
            "command_plan": plan,
            "step_index": 1,
            "step_total": 3 if spec["type"] != "media_search" else 5,
            "step_label_zh": "已生成中间命令，开始执行",
            "step_label_en": "Intermediate command ready, executing",
            "conditions": spec.get("conditions", {}),
            "offline_roots": [],
            "results": [],
            "created_at": utc_now_iso(),
            "updated_at": utc_now_iso(),
        }

        with self.lock:
            self.tasks[task["id"]] = task
            if client_req_id:
                self.client_req_index[client_req_id] = task["id"]
            self._save_task(task)

        self.broker.publish("task_created", task)
        threading.Thread(target=self._execute_task, args=(task["id"],), daemon=True).start()
        return dict(task), True

    def _execute_task(self, task_id: str) -> None:
        with self.lock:
            task = self.tasks.get(task_id)
            if not task:
                return
            t_type = task["type"]

        if t_type == "desktop_screenshot":
            shot = self.capture_virtual_desktop_screenshot()
            with self.lock:
                task["step_index"] = task["step_total"]
                task["status"] = "completed"
                task["step_label_zh"] = f"已截屏回传（{shot['resolution']}）"
                task["step_label_en"] = f"Screenshot captured ({shot['resolution']})"
                if "command_plan" in task:
                    task["command_plan"]["execution"].update(
                        {
                            "status": "completed",
                            "exit_code": 0,
                            "duration_ms": shot["duration_ms"],
                            "artifact_url": shot["url"],
                        }
                    )
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        if t_type == "virtual_desktop_prepare":
            self.prepare_virtual_desktop()
            with self.lock:
                task["step_index"] = task["step_total"]
                task["status"] = "completed"
                task["step_label_zh"] = "虚拟桌面已就绪（1920x1080）"
                task["step_label_en"] = "Virtual desktop ready (1920x1080)"
                if "command_plan" in task:
                    task["command_plan"]["execution"].update({"status": "completed", "exit_code": 0, "duration_ms": 40})
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        if t_type == "inference_probe":
            probe = self.run_inference_probe()
            with self.lock:
                task["step_index"] = task["step_total"]
                task["status"] = "completed"
                task["step_label_zh"] = probe["diagnosis_zh"]
                task["step_label_en"] = probe["diagnosis_en"]
                if "command_plan" in task:
                    task["command_plan"]["execution"].update(
                        {"status": "completed", "exit_code": 0, "duration_ms": probe.get("last_ttft_ms")}
                    )
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        # Media / file search over authorized roots (progressive first-3 results)
        hits: list[dict[str, Any]] = []
        keywords = [k.lower() for k in task.get("conditions", {}).get("keywords", []) if k]
        roots = [r for r in self.cfg.media_roots if r]

        if roots:
            offline = []
            for root in roots:
                if not os.path.exists(root):
                    offline.append(root)
                    continue
                for dirpath, _, filenames in os.walk(root):
                    with self.lock:
                        if self.tasks[task_id]["status"] == "cancelled":
                            return
                    for fn in filenames:
                        low = fn.lower()
                        if not keywords or any(k in low for k in keywords):
                            full = os.path.join(dirpath, fn)
                            is_orig = not any(tag in low for tag in ("cut", "export", "final", "subtitled", "成片"))
                            hits.append(
                                {
                                    "id": f"res_{len(hits) + 1:02d}",
                                    "filename": fn,
                                    "path": full,
                                    "timecode": "00:00:00 - 00:00:10",
                                    "confidence": 0.92 if is_orig else 0.78,
                                    "is_camera_original": is_orig,
                                    "match_reason_zh": "文件名与授权目录命中" + ("（原始素材）" if is_orig else "（疑似剪辑成片）"),
                                    "match_reason_en": "Matched in authorized root" + (" (camera original)" if is_orig else " (likely edited export)"),
                                }
                            )
                            if len(hits) >= 12:
                                break
                    if len(hits) >= 12:
                        break
            with self.lock:
                if self.tasks[task_id]["status"] == "cancelled":
                    return
                task["offline_roots"] = offline
                task["results"] = hits[:3]
                task["step_index"] = 3
                task["step_label_zh"] = f"已产出首批 {len(task['results'])} 条候选"
                task["step_label_en"] = f"First {len(task['results'])} candidates ready"
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            with self.lock:
                if self.tasks[task_id]["status"] == "cancelled":
                    return
                task["results"] = hits
                task["step_index"] = 5
                task["status"] = "completed"
                task["step_label_zh"] = f"检索完成 · 共 {len(hits)} 条" if hits else "未找到匹配文件（已查完授权目录）"
                task["step_label_en"] = f"Done · {len(hits)} matches" if hits else "No matches in authorized roots"
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        # Demo progressive results when no media_root was configured
        with self.lock:
            task["step_index"] = 3
            task["step_label_zh"] = "已产出首批 2 条候选，等待继续确认"
            task["step_label_en"] = "First 2 candidates ready for quick review"
            task["results"] = [
                {
                    "id": f"res_{uuid.uuid4().hex[:6]}",
                    "filename": "A019_C004_RAW.MOV",
                    "path": "D:\\Media\\2026-12\\A019_C004_RAW.MOV",
                    "timecode": "00:00:42 - 00:00:52",
                    "confidence": 0.91,
                    "is_camera_original": True,
                    "match_reason_zh": "索引命中 · 原始素材候选",
                    "match_reason_en": "Index match · camera original candidate",
                },
                {
                    "id": f"res_{uuid.uuid4().hex[:6]}",
                    "filename": "Preview_Cut_Export.mp4",
                    "path": "D:\\Exports\\2026-12\\Preview_Cut_Export.mp4",
                    "timecode": "00:00:15 - 00:00:25",
                    "confidence": 0.76,
                    "is_camera_original": False,
                    "match_reason_zh": "索引命中 · 疑似剪辑成片",
                    "match_reason_en": "Index match · likely edited export",
                },
            ]
            task["updated_at"] = utc_now_iso()
            self._save_task(task)
        self.broker.publish("task_updated", task)

    def refine_task(self, task_id: str, instruction: str) -> dict[str, Any] | None:
        with self.lock:
            task = self.tasks.get(task_id)
            if not task:
                return None
            low = instruction.lower()
            refs = task.setdefault("conditions", {}).setdefault("refinements", [])
            refs.append(instruction)
            if any(k in low for k in ("原片", "原始", "original", "raw", "排除成片", "exclude edit")):
                task["results"] = [r for r in task.get("results", []) if r.get("is_camera_original", True)]
                task["step_label_zh"] = f"已按原片筛选 · 保留 {len(task['results'])} 条"
                task["step_label_en"] = f"Filtered to originals · {len(task['results'])} kept"
            else:
                task["step_label_zh"] = f"已追加条件：{instruction[:18]}"
                task["step_label_en"] = f"Refined: {instruction[:22]}"
            task["updated_at"] = utc_now_iso()
            self._save_task(task)
            snap = dict(task)
        self.broker.publish("task_updated", snap)
        return snap

    def cancel_task(self, task_id: str) -> dict[str, Any] | None:
        with self.lock:
            task = self.tasks.get(task_id)
            if not task:
                return None
            task["status"] = "cancelled"
            kept = len(task.get("results", []))
            task["step_label_zh"] = f"已停止剩余步骤（保留 {kept} 条结果）"
            task["step_label_en"] = f"Stopped remaining steps ({kept} results kept)"
            task["updated_at"] = utc_now_iso()
            self._save_task(task)
            snap = dict(task)
        self.broker.publish("task_updated", snap)
        return snap

    # ------------------------------------------------------------------
    # Read-Only Model Inventory
    # ------------------------------------------------------------------
    def get_inventory(self) -> dict[str, Any]:
        if self.cfg.demo:
            return {
                "checked_at": utc_now_iso(),
                "windows": [
                    {
                        "name": "qwen4:14b-q4_K_M",
                        "location": "C:\\Users\\Spark\\.ollama\\models",
                        "size_gb": 9.6,
                        "quant": "Q4_K_M",
                        "state": "loaded",
                    },
                    {
                        "name": "whisper-large-v3-turbo",
                        "location": "D:\\Models\\whisper-large-v3-turbo",
                        "size_gb": 1.6,
                        "quant": "FP16",
                        "state": "downloaded",
                    },
                    {
                        "name": "siglip-so400m-patch14",
                        "location": "D:\\Models\\siglip-so400m",
                        "size_gb": 1.7,
                        "quant": "FP16",
                        "state": "downloaded",
                    },
                ],
                "wsl": [
                    {
                        "name": "deepseek-r1:32b-q4",
                        "location": "/home/spark/.cache/ollama",
                        "size_gb": 19.8,
                        "quant": "Q4_K_M",
                        "state": "downloaded",
                    }
                ],
            }

        win_models = []
        models_dir = os.path.join(Path.home(), "models")
        if os.path.isdir(models_dir):
            for entry in sorted(os.listdir(models_dir))[:50]:
                full = os.path.join(models_dir, entry)
                if os.path.isdir(full):
                    win_models.append(
                        {
                            "name": entry,
                            "location": full,
                            "size_gb": None,
                            "quant": "unknown",
                            "state": "downloaded",
                        }
                    )
        return {"checked_at": utc_now_iso(), "windows": win_models, "wsl": []}

    # ------------------------------------------------------------------
    # Unified Widget Summary Snapshot (/v1/summary)
    # ------------------------------------------------------------------
    def build_summary(self) -> dict[str, Any]:
        self.expire_access_grants()
        with self.lock:
            cur = self.samples[-1] if self.samples else None
            valid_w = [s for s in self.samples if s.get("power_w") is not None]
            valid_t = [s for s in self.samples if s.get("temp_c") is not None]
            valid_v = [s for s in self.samples if s.get("vram_used_gb") is not None]

            peak_w_s = max(valid_w, key=lambda x: x["power_w"]) if valid_w else None
            peak_t_s = max(valid_t, key=lambda x: x["temp_c"]) if valid_t else None
            peak_v_s = max(valid_v, key=lambda x: x["vram_used_gb"]) if valid_v else None

            pending_access = [r for r in self.access_requests.values() if r["status"] == "pending"]
            active_access = [r for r in self.access_requests.values() if r["status"] in ("approved", "auto_approved")]
            running_tasks = [t for t in self.tasks.values() if t["status"] == "running"]
            primary_task = running_tasks[0] if running_tasks else (
                sorted(self.tasks.values(), key=lambda x: x["updated_at"], reverse=True)[0]
                if self.tasks
                else None
            )

            # Determine 4-state node status: waiting | running | idle | offline
            if pending_access:
                node_state = "waiting"
                headline_zh = f"{pending_access[0]['tool']} 待放行"
                headline_en = f"{pending_access[0]['tool']} approval"
            elif running_tasks:
                node_state = "running"
                headline_zh = running_tasks[0]["title_zh"]
                headline_en = running_tasks[0]["title_en"]
            elif cur and cur.get("is_peak"):
                node_state = "running"
                headline_zh = "外部高负载峰值"
                headline_en = "External compute peak"
            else:
                node_state = "idle"
                headline_zh = "空闲待命"
                headline_en = "Idle & ready"

            # Compact 36-point waveform for peak-highlighted chart
            waveform = [
                {
                    "hhmm": s["hhmm"],
                    "power_w": s["power_w"],
                    "is_peak": s["is_peak"],
                }
                for s in self.samples[-36:]
            ]

            return {
                "version": VERSION,
                "device_name": "RTX Spark",
                "demo_mode": self.cfg.demo,
                "node_state": node_state,
                "headline_zh": headline_zh,
                "headline_en": headline_en,
                "sample_interval_sec": self.cfg.sample_interval_sec,
                "peak_window_min": self.cfg.peak_window_min,
                "sampled_at": utc_now_iso(),
                "current": cur,
                "peaks": {
                    "power_w": peak_w_s["power_w"] if peak_w_s else None,
                    "power_at": peak_w_s["hhmm"] if peak_w_s else None,
                    "temp_c": peak_t_s["temp_c"] if peak_t_s else None,
                    "temp_at": peak_t_s["hhmm"] if peak_t_s else None,
                    "vram_used_gb": peak_v_s["vram_used_gb"] if peak_v_s else None,
                    "threshold_w": self.cfg.peak_power_threshold_w,
                    "is_peak_active": bool(cur and cur.get("is_peak")),
                },
                "waveform": waveform,
                "primary_task": primary_task,
                "running_task_count": len(running_tasks),
                "pending_access_count": len(pending_access),
                "pending_access": pending_access,
                "active_access": active_access,
                "access_policy": dict(self.access_policy),
                "virtual_desktop": dict(self.virtual_desktop),
                "inference": dict(self.inference),
                "external_processes": list(self.external_processes),
                "recent_notifications": self.notifications[:6],
            }


def make_handler(state: SparkState) -> type[BaseHTTPRequestHandler]:
    pwa_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mobile_pwa.html")
    icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "icons", "AppIcon-1024.png")

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            return  # keep daemon stdout quiet

        def _send_json(self, code: int, data: Any) -> None:
            raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_bytes(self, code: int, body: bytes, content_type: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _check_auth(self) -> bool:
            if not state.cfg.token:
                return True
            auth = self.headers.get("Authorization", "")
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            q_tok = qs.get("token", [""])[0]
            if auth == f"Bearer {state.cfg.token}" or q_tok == state.cfg.token:
                return True
            self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "unauthorized"})
            return False

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            raw = self.rfile.read(min(length, 256 * 1024))
            return json.loads(raw.decode("utf-8"))

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            # Mobile Liquid Glass PWA & manifest (static UI shell; API calls still honor token)
            if path in ("/", "/index.html"):
                if os.path.exists(pwa_path):
                    with open(pwa_path, "rb") as f:
                        self._send_bytes(200, f.read(), "text/html; charset=utf-8")
                else:
                    self._send_bytes(404, b"PWA not found", "text/plain")
                return
            if path == "/manifest.json":
                manifest = {
                    "name": "RTX Spark",
                    "short_name": "RTX Spark",
                    "start_url": "/",
                    "display": "standalone",
                    "background_color": "#0E1117",
                    "theme_color": "#1E293B",
                    "icons": [{"src": "/icon.png", "sizes": "1024x1024", "type": "image/png"}],
                }
                self._send_json(200, manifest)
                return
            if path == "/icon.png" and os.path.exists(icon_path):
                with open(icon_path, "rb") as f:
                    self._send_bytes(200, f.read(), "image/png")
                return

            if not self._check_auth():
                return

            if path == "/v1/health":
                self._send_json(200, {"ok": True, "version": VERSION, "demo": state.cfg.demo})
                return
            if path == "/v1/summary":
                self._send_json(200, state.build_summary())
                return
            if path == "/v1/plan":
                prompt = str(body.get("prompt") or "").strip()
                if not prompt:
                    self._send_json(400, {"error": "prompt is required"})
                    return
                spec = state.parse_prompt_to_task(prompt, template=body.get("template"))
                plan = state.build_command_plan(prompt, spec)
                self._send_json(200, {"spec": spec, "command_plan": plan})
                return

            if path == "/v1/tasks":
                with state.lock:
                    items = sorted(state.tasks.values(), key=lambda x: x["updated_at"], reverse=True)
                self._send_json(200, {"tasks": items})
                return
            if path.startswith("/v1/tasks/") and path.endswith("/results"):
                tid = path.split("/")[3]
                with state.lock:
                    task = state.tasks.get(tid)
                if not task:
                    self._send_json(404, {"error": "task_not_found"})
                    return
                self._send_json(200, {"task_id": tid, "results": task.get("results", [])})
                return
            if path == "/v1/access/requests":
                state.expire_access_grants()
                with state.lock:
                    reqs = sorted(state.access_requests.values(), key=lambda x: x["created_at"], reverse=True)
                    pol = dict(state.access_policy)
                self._send_json(200, {"requests": reqs, "policy": pol})
                return
            if path == "/v1/virtual-desktop":
                with state.lock:
                    snap = dict(state.virtual_desktop)
                self._send_json(200, snap)
                return
            if path.startswith("/v1/screenshots/"):
                fname = os.path.basename(path)
                with state.lock:
                    meta = state.screenshots.get(fname)
                if not meta or not os.path.exists(meta["path"]):
                    self._send_json(404, {"error": "screenshot_not_found"})
                    return
                with open(meta["path"], "rb") as f:
                    self._send_bytes(200, f.read(), "image/png")
                return
            if path == "/v1/inference":
                with state.lock:
                    snap = dict(state.inference)
                self._send_json(200, snap)
                return
            if path == "/v1/inventory":
                self._send_json(200, state.get_inventory())
                return
            if path == "/v1/events":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                q = state.broker.subscribe()
                try:
                    init_msg = f"event: summary\ndata: {json.dumps(state.build_summary(), ensure_ascii=False)}\n\n"
                    self.wfile.write(init_msg.encode("utf-8"))
                    self.wfile.flush()
                    while not state.stop_event.is_set():
                        try:
                            msg = q.get(timeout=25)
                            self.wfile.write(msg.encode("utf-8"))
                            self.wfile.flush()
                        except queue.Empty:
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    pass
                finally:
                    state.broker.unsubscribe(q)
                return

            self._send_json(404, {"error": "not_found"})

        def do_POST(self) -> None:
            if not self._check_auth():
                return
            path = urlparse(self.path).path
            try:
                body = self._read_json()
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid_json"})
                return

            if path == "/v1/plan":
                prompt = str(body.get("prompt") or "").strip()
                if not prompt:
                    self._send_json(400, {"error": "prompt is required"})
                    return
                spec = state.parse_prompt_to_task(prompt, template=body.get("template"))
                plan = state.build_command_plan(prompt, spec)
                self._send_json(200, {"spec": spec, "command_plan": plan})
                return

            if path == "/v1/tasks":
                try:
                    task, created = state.submit_task(body)
                    self._send_json(201 if created else 200, {"task": task, "created": created})
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if path.startswith("/v1/tasks/"):
                parts = path.split("/")
                if len(parts) == 5:
                    tid, action = parts[3], parts[4]
                    if action == "refine":
                        instr = str(body.get("instruction") or "").strip()
                        if not instr:
                            self._send_json(400, {"error": "instruction_required"})
                            return
                        res = state.refine_task(tid, instr)
                        if not res:
                            self._send_json(404, {"error": "task_not_found"})
                            return
                        self._send_json(200, {"task": res})
                        return
                    if action == "cancel":
                        res = state.cancel_task(tid)
                        if not res:
                            self._send_json(404, {"error": "task_not_found"})
                            return
                        self._send_json(200, {"task": res})
                        return

            if path == "/v1/access/request":
                req = state.create_access_request(body)
                self._send_json(201, {"request": req})
                return

            if path.startswith("/v1/access/") and path.endswith("/decide"):
                req_id = path.split("/")[3]
                action = str(body.get("action") or "").strip()
                if action not in ("approve", "reject", "revoke"):
                    self._send_json(400, {"error": "invalid_action"})
                    return
                res = state.decide_access_request(req_id, action, ttl_minutes=body.get("ttl_minutes"))
                if not res:
                    self._send_json(404, {"error": "access_request_not_found"})
                    return
                self._send_json(200, {"request": res})
                return

            if path == "/v1/access/policy":
                with state.lock:
                    if "auto_approve_whitelist" in body and isinstance(body["auto_approve_whitelist"], list):
                        state.access_policy["auto_approve_whitelist"] = [str(x) for x in body["auto_approve_whitelist"]]
                    if "default_ttl_minutes" in body:
                        state.access_policy["default_ttl_minutes"] = max(5, min(240, int(body["default_ttl_minutes"])))
                    if "block_auto_during_high_load" in body:
                        state.access_policy["block_auto_during_high_load"] = bool(body["block_auto_during_high_load"])
                    pol = dict(state.access_policy)
                self._send_json(200, {"policy": pol})
                return

            if path == "/v1/virtual-desktop/prepare":
                res = state.prepare_virtual_desktop(str(body.get("resolution") or "1920x1080@60Hz"))
                self._send_json(200, res)
                return

            if path == "/v1/virtual-desktop/screenshot":
                shot = state.capture_virtual_desktop_screenshot()
                self._send_json(201, {"screenshot": shot})
                return

            if path == "/v1/inference/probe":
                res = state.run_inference_probe(model_override=body.get("model"))
                self._send_json(200, res)
                return

            if path == "/v1/inference/select-model":
                mode = str(body.get("mode") or "auto")
                model_name = body.get("model")
                res = state.select_monitored_model(mode=mode, model_name=str(model_name) if model_name else None)
                self._send_json(200, res)
                return

            if path == "/v1/inference/config":
                with state.lock:
                    if "auto_probe_enabled" in body:
                        state.inference["auto_probe_enabled"] = bool(body["auto_probe_enabled"])
                        if not state.inference["auto_probe_enabled"] and state.inference["last_ttft_ms"] is None:
                            state.inference["diagnosis_zh"] = "未开启自动 Token 探测（按需检测，零额外显存占用）"
                            state.inference["diagnosis_en"] = "Auto token probe off (on-demand only, zero extra VRAM)"
                    if "probe_interval_min" in body:
                        state.inference["probe_interval_min"] = max(5, min(120, int(body["probe_interval_min"])))
                    snap = dict(state.inference)
                self._send_json(200, snap)
                return

            self._send_json(404, {"error": "not_found"})

    return Handler


def start_background_loops(state: SparkState) -> None:
    def sampler() -> None:
        while not state.stop_event.is_set():
            try:
                state.collect_sample()
                state.expire_access_grants()
            except Exception:
                pass
            state.stop_event.wait(state.cfg.sample_interval_sec)

    threading.Thread(target=sampler, daemon=True, name="spark-sampler").start()


def build_server(cfg: DaemonConfig) -> tuple[ThreadingHTTPServer, SparkState]:
    state = SparkState(cfg)
    state.collect_sample()
    start_background_loops(state)
    server = ThreadingHTTPServer((cfg.host, cfg.port), make_handler(state))
    return server, state


def main() -> None:
    parser = argparse.ArgumentParser(description="RTX Spark headless control & peak-aware supervision daemon")
    parser.add_argument("--host", default=os.environ.get("SPARK_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("SPARK_PORT", "7860")))
    parser.add_argument("--token", default=os.environ.get("SPARK_TOKEN", ""))
    parser.add_argument("--interval", type=int, default=int(os.environ.get("SPARK_INTERVAL", "30")))
    parser.add_argument("--peak-window-min", type=int, default=60)
    parser.add_argument("--peak-watts", type=float, default=95.0)
    parser.add_argument("--media-root", action="append", default=[])
    parser.add_argument("--demo", action="store_true", help="Run with realistic peak, ToDesk & TTFT demo data")
    parser.add_argument("--allow-system-control", action="store_true", help="Allow allowlisted ToDesk service start/stop on Windows")
    args = parser.parse_args()

    cfg = DaemonConfig(
        host=args.host,
        port=args.port,
        token=args.token,
        sample_interval_sec=max(5, args.interval),
        peak_window_min=args.peak_window_min,
        peak_power_threshold_w=args.peak_watts,
        demo=args.demo,
        media_roots=tuple(args.media_root),
        cloud_api_url=os.environ.get("SPARK_CLOUD_API_URL", ""),
        cloud_api_key=os.environ.get("SPARK_CLOUD_API_KEY", ""),
        ollama_url=os.environ.get("SPARK_OLLAMA_URL", "http://127.0.0.1:11434"),
        local_model=os.environ.get("SPARK_LOCAL_MODEL", "qwen2.5:7b"),
        allow_system_control=args.allow_system_control,
    )

    server, state = build_server(cfg)
    print(f"RTX Spark Daemon v{VERSION} listening on http://{cfg.host}:{cfg.port} (demo={cfg.demo}, interval={cfg.sample_interval_sec}s)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        state.stop_event.set()
        server.server_close()


if __name__ == "__main__":
    main()
