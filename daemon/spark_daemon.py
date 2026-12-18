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
import base64
import datetime
import hashlib
import hmac
import json
import math
import mimetypes
import os
import platform
import queue
import re
import shutil
import sqlite3
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
import zlib
from contextlib import closing, contextmanager
from dataclasses import dataclass
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, quote, urlparse

try:
    if __package__:
        from . import desktop_win
    else:
        import desktop_win
except ImportError:
    if "--doctor" not in sys.argv:
        raise
    desktop_win = None

try:
    if __package__:
        from .ssh_channel import SSHChannel, SSHResult, ps_single_quote
    else:
        from ssh_channel import SSHChannel, SSHResult, ps_single_quote
except ImportError:
    if "--doctor" not in sys.argv:
        raise
    SSHChannel = None

VERSION = "2.0.0"
ALLOWED_SERVICE_ACTIONS = {"todesk_start", "todesk_stop", "virtual_display_prepare", "desktop_screenshot"}
_SSH_PROBE_MODEL_RE = re.compile(r"\A[A-Za-z0-9._:/@+-]{1,160}\Z")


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
    allow_exec: bool = False
    ssh_monitor_target: str = ""
    ssh_monitor_key: str = ""
    ssh_monitor_command: str = "spark-monitor"
    ssh_monitor_port: int = 22
    ssh_exec_target: str = ""
    ssh_exec_key: str = ""
    ssh_exec_port: int = 22
    ssh_bin: str = ""
    stress_verify_timeout_sec: float = 15.0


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


def _same_ssh_key_path(key_a: str, key_b: str) -> bool:
    """Returns True when two non-empty SSH key paths refer to the same file."""
    a = (key_a or "").strip()
    b = (key_b or "").strip()
    if not a or not b:
        return False
    norm_a = os.path.normcase(os.path.realpath(os.path.expanduser(a)))
    norm_b = os.path.normcase(os.path.realpath(os.path.expanduser(b)))
    return norm_a == norm_b


def _mode_for(cfg: DaemonConfig, has_exec: bool) -> str:
    if cfg.demo:
        return "demo"
    if cfg.ssh_monitor_target:
        if has_exec and cfg.allow_exec:
            return "ssh_exec_bridge"
        return "ssh_readonly"
    if platform.system() == "Windows":
        return "local_windows"
    return "local_non_windows"


class SparkState:
    def __init__(self, cfg: DaemonConfig) -> None:
        self.cfg = cfg
        self.lock = threading.RLock()
        self.broker = EventBroker()
        self.stop_event = threading.Event()

        default_db = "state_demo.db" if cfg.demo else "state.db"
        db_path = cfg.state_db or os.path.join(Path.home(), ".rtx-spark", default_db)
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._init_db()

        # SSH transport channels (read-only monitor key must NEVER be reused for execution)
        self.ssh_monitor_ch: SSHChannel | None = None
        self.ssh_exec_ch: SSHChannel | None = None
        self.ssh_exec_rejected_reason_zh: str = ""
        self.ssh_exec_rejected_reason_en: str = ""
        if not cfg.demo and cfg.ssh_monitor_target:
            self.ssh_monitor_ch = SSHChannel(
                target=cfg.ssh_monitor_target,
                key=cfg.ssh_monitor_key,
                port=cfg.ssh_monitor_port,
                ssh_bin=cfg.ssh_bin,
                connect_timeout=5,
            )
        if not cfg.demo and cfg.ssh_exec_target:
            if _same_ssh_key_path(cfg.ssh_monitor_key, cfg.ssh_exec_key):
                self.ssh_exec_rejected_reason_zh = (
                    "已拒绝启动 SSH 执行通道：执行密钥（--ssh-exec-key）与只读监控密钥（--ssh-key）相同，"
                    "只读监控密钥绝不用于执行，请为执行通道配置独立密钥。"
                )
                self.ssh_exec_rejected_reason_en = (
                    "Refused to start SSH execution channel: --ssh-exec-key matches the read-only monitor key (--ssh-key). "
                    "Read-only keys must never be used for execution; configure a separate key."
                )
            elif cfg.allow_exec:
                self.ssh_exec_ch = SSHChannel(
                    target=cfg.ssh_exec_target,
                    key=cfg.ssh_exec_key,
                    port=cfg.ssh_exec_port,
                    ssh_bin=cfg.ssh_bin,
                    connect_timeout=6,
                )

        # Telemetry & peak window state
        if cfg.demo:
            self.collector_mode: str = "demo"
        elif cfg.ssh_monitor_target and self.ssh_exec_ch is not None and cfg.allow_exec:
            self.collector_mode = "ssh_exec_bridge"
        elif cfg.ssh_monitor_target:
            self.collector_mode = "ssh_monitor"
        else:
            self.collector_mode = "local"
        self.collector_online: bool = bool(cfg.demo)
        self.collector_error: str | None = None
        self.collector_error_kind: str | None = None
        self.last_successful_sample_ts: float | None = time.time() if cfg.demo else None
        self.samples: list[dict[str, Any]] = []
        self.external_processes: list[dict[str, Any]] = []
        self.ssh_models: list[str] = []
        self.last_peak_notified_ts: float = 0.0

        # Virtual desktop & headless session state
        if cfg.demo:
            vd_ready, vd_driver, vd_res, vd_state = True, "Parsec VDD (Headless)", "1920x1080@60Hz", "headless_ready"
        elif self.collector_mode == "ssh_exec_bridge":
            vd_ready, vd_driver, vd_res, vd_state = False, "SSH Exec Bridge (No Desktop)", "Headless (SSH)", "ssh_exec_bridge"
        elif cfg.ssh_monitor_target:
            vd_ready, vd_driver, vd_res, vd_state = False, "SSH Read-Only Monitor", "Headless (SSH)", "ssh_monitor"
        else:
            vd_ready, vd_driver, vd_res, vd_state = False, "Pending Probe", "Unknown", "headless"
        self._desktop_lock = threading.RLock()
        self.virtual_desktop: dict[str, Any] = {
            "capture_ready": True if cfg.demo else None,
            "input_ready": True if cfg.demo else None,
            "checks": {},
            "frame_id": None,
            "captured_at": None,
            "display_ready": vd_ready,
            "driver": vd_driver,
            "resolution": vd_res,
            "session_state": vd_state,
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
        self.workspace_aliases: dict[str, str] = {}
        self.chat_memory: list[dict[str, Any]] = []
        self.notifications: list[dict[str, Any]] = []
        self.screenshots_dir = os.path.join(os.path.dirname(self.db_path), "screenshots")
        os.makedirs(self.screenshots_dir, exist_ok=True)
        self.screenshots: dict[str, dict[str, Any]] = {}

        # Multi-backend runtime (Ollama capabilities + on-demand llama-server for local GGUF e.g. Qwen4)
        self._ollama_caps_cache: dict[str, dict[str, Any]] = {}
        self._llama_lock = threading.Lock()
        self._llama_proc: subprocess.Popen | None = None
        self._llama_model_name: str | None = None
        self._llama_port: int = 11435
        self._llama_last_used_ts: float = 0.0

        # Unified model self-check & controlled stress/tool runtime state
        self.self_check_state: dict[str, Any] = {
            "running": False,
            "mode": None,
            "checked_at": None,
            "total": 0,
            "done": 0,
            "current_model": None,
            "summary_zh": "尚未执行模型自检",
            "summary_en": "Model self-check not run yet",
            "results": [],
        }
        self._stress_stop_event: threading.Event | None = None
        self._stress_procs: list[subprocess.Popen] = []
        self.stress_state: dict[str, Any] = {
            "active": False,
            "phase": "idle",  # idle | starting | verified | failed | stopped
            "mode": None,
            "target_name": None,
            "started_at": None,
            "pids": [],
            "max_temp_c": 88.0,
            "baseline_gpu_util": None,
            "baseline_power_w": None,
            "verify_note_zh": "",
            "verify_note_en": "",
            "last_error": None,
        }
        self.model_pull_state: dict[str, Any] = {
            "running": False,
            "model": None,
            "status": "idle",
            "percent": 0,
            "message_zh": "",
            "message_en": "",
            "updated_at": None,
        }
        self._pull_cancel_event = threading.Event()
        self._pull_resp_lock = threading.Lock()
        self._pull_resp: Any = None
        self.role_overrides: dict[str, str] = {}
        self._inventory_cache: tuple[float, dict[str, Any]] | None = None
        self._cloud_models_cache: tuple[float, list[dict[str, Any]]] | None = None
        self.architecture_test_state: dict[str, Any] = {
            "running": False,
            "ok": None,
            "tested_at": None,
            "summary_zh": "尚未执行分层架构连通测试",
            "summary_en": "Model architecture pipeline test not run yet",
            "stages": [],
        }

        self._load_persisted_state()
        if self.ssh_exec_rejected_reason_zh:
            self.add_notification(
                level="alert",
                kind="ssh_exec_key_rejected",
                title_zh="已拒绝启动 SSH 执行通道",
                title_en="SSH execution channel refused",
                body_zh=self.ssh_exec_rejected_reason_zh,
                body_en=self.ssh_exec_rejected_reason_en,
            )
        if cfg.demo:
            self._seed_demo_state()

    # ------------------------------------------------------------------
    # SQLite persistence
    # ------------------------------------------------------------------
    @contextmanager
    def _conn(self):
        # A SQLite transaction alone leaves the file open until GC on Windows.
        with closing(sqlite3.connect(self.db_path)) as conn, conn:
            yield conn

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
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS workspace_aliases (
                    alias TEXT PRIMARY KEY,
                    path TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS model_roles (
                    role TEXT PRIMARY KEY,
                    model_name TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    model_name TEXT,
                    ttft_ms INTEGER,
                    tokens_per_sec REAL,
                    attachments_json TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            for col_sql in (
                "ALTER TABLE chat_memory ADD COLUMN ttft_ms INTEGER",
                "ALTER TABLE chat_memory ADD COLUMN tokens_per_sec REAL",
                "ALTER TABLE chat_memory ADD COLUMN attachments_json TEXT",
                "ALTER TABLE chat_memory ADD COLUMN route_trace TEXT",
            ):
                try:
                    conn.execute(col_sql)
                except sqlite3.OperationalError:
                    pass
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
            for row in conn.execute("SELECT alias, path FROM workspace_aliases"):
                self.workspace_aliases[row[0]] = row[1]
            for row in conn.execute("SELECT role, model_name FROM model_roles"):
                if row[0] in ("router_search", "main_reasoning", "vision") and row[1]:
                    self.role_overrides[row[0]] = row[1]
            if self.role_overrides.get("main_reasoning"):
                self.inference["selection_mode"] = "manual"
                self.inference["selected_model"] = self.role_overrides["main_reasoning"]
            rows = list(
                conn.execute(
                    "SELECT id, role, content, model_name, ttft_ms, tokens_per_sec, attachments_json, created_at, route_trace "
                    "FROM chat_memory ORDER BY id DESC LIMIT 120"
                )
            )
            rows.reverse()
            loaded_chat: list[dict[str, Any]] = []
            for r in rows:
                atts = []
                if r[6]:
                    try:
                        atts = json.loads(r[6])
                    except Exception:
                        atts = []
                loaded_chat.append(
                    {
                        "id": f"msg_{r[0]}",
                        "role": r[1],
                        "content": r[2],
                        "model_name": r[3],
                        "ttft_ms": r[4],
                        "tokens_per_sec": r[5],
                        "attachments": atts,
                        "created_at": r[7],
                        "route_trace": r[8],
                    }
                )
            self.chat_memory = loaded_chat

    def set_workspace_alias(self, alias: str, path: str) -> dict[str, Any]:
        key = alias.strip()
        val = path.strip().strip('"').strip("'")
        if not key or not val:
            raise ValueError("alias and path are required")
        allowed, err_zh, _ = self._is_dir_within_authorized_roots(val)
        if not allowed:
            raise PermissionError(err_zh)
        with self.lock:
            self.workspace_aliases[key] = val
            with self._conn() as conn:
                conn.execute(
                    "INSERT OR REPLACE INTO workspace_aliases (alias, path, updated_at) VALUES (?, ?, ?)",
                    (key, val, utc_now_iso()),
                )
                conn.commit()
            snap = dict(self.workspace_aliases)
        return {"aliases": snap}

    def delete_workspace_alias(self, alias: str) -> dict[str, Any]:
        key = alias.strip()
        with self.lock:
            self.workspace_aliases.pop(key, None)
            with self._conn() as conn:
                conn.execute("DELETE FROM workspace_aliases WHERE alias = ?", (key,))
                conn.commit()
            snap = dict(self.workspace_aliases)
        return {"aliases": snap}

    def append_chat_memory(
        self,
        role: str,
        content: str,
        model_name: str | None = None,
        ttft_ms: int | None = None,
        tokens_per_sec: float | None = None,
        attachments: list[dict[str, Any]] | None = None,
        route_trace: str | None = None,
    ) -> dict[str, Any] | None:
        text = content.strip()
        atts = attachments or []
        if not text and not atts:
            return None
        created_at = utc_now_iso()
        att_json = json.dumps(atts, ensure_ascii=False) if atts else None
        with self.lock:
            with self._conn() as conn:
                cur = conn.execute(
                    "INSERT INTO chat_memory (role, content, model_name, ttft_ms, tokens_per_sec, attachments_json, created_at, route_trace) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (role, text, model_name, ttft_ms, tokens_per_sec, att_json, created_at, route_trace),
                )
                row_id = cur.lastrowid
                conn.commit()
            entry: dict[str, Any] = {
                "id": f"msg_{row_id}",
                "role": role,
                "content": text,
                "model_name": model_name,
                "ttft_ms": ttft_ms,
                "tokens_per_sec": tokens_per_sec,
                "attachments": atts,
                "created_at": created_at,
                "route_trace": route_trace,
            }
            self.chat_memory.append(entry)
            self.chat_memory = self.chat_memory[-120:]
            return entry

    def clear_chat_memory(self) -> None:
        with self.lock:
            self.chat_memory = []
            with self._conn() as conn:
                conn.execute("DELETE FROM chat_memory")
                conn.commit()

    def get_memory_snapshot(self) -> dict[str, Any]:
        with self.lock:
            aliases = dict(self.workspace_aliases)
            turns = len(self.chat_memory) // 2
            recent = list(self.chat_memory[-16:])
        return {
            "aliases": aliases,
            "chat_turns": turns,
            "recent_messages": recent,
            "authorized_roots": self._effective_media_roots(),
        }

    def _effective_media_roots(self) -> list[str]:
        roots: list[str] = []
        seen: set[str] = set()

        def _add(p: str) -> None:
            cleaned = str(p or "").strip()
            if not cleaned:
                return
            norm = os.path.normcase(os.path.abspath(os.path.expanduser(cleaned)))
            if norm not in seen:
                seen.add(norm)
                roots.append(os.path.expanduser(cleaned))

        for r in self.cfg.media_roots:
            _add(r)

        if not self.cfg.media_roots and not self.cfg.demo and not self.cfg.ssh_monitor_target and platform.system() == "Windows":
            home = Path.home()
            for sub in ("Desktop", "Documents", "Videos", "Downloads", "Pictures"):
                cand = home / sub
                try:
                    if cand.is_dir():
                        _add(str(cand))
                except OSError:
                    continue
        return roots

    _ALWAYS_BLOCKED_PATH_SEGMENTS = frozenset({
        ".ssh", ".rtx-spark", ".gnupg", ".aws", ".kube", "credentials", "sam", "ntuser.dat",
    })
    _RELATIVE_BLOCKED_PATH_SEGMENTS = _ALWAYS_BLOCKED_PATH_SEGMENTS | frozenset({"appdata"})

    def _is_dir_within_authorized_roots(self, raw_path: str) -> tuple[bool, str, str]:
        if not raw_path or not isinstance(raw_path, str):
            return False, "目录路径为空", "Directory path is empty"
        try:
            expanded = os.path.expanduser(raw_path.strip())
            real_target = os.path.realpath(expanded)
        except OSError as exc:
            return False, f"无法解析目录路径：{exc}", f"Invalid directory path: {exc}"

        parts = [p.lower() for p in Path(real_target).parts]
        if any(seg in self._ALWAYS_BLOCKED_PATH_SEGMENTS for seg in parts):
            return (
                False,
                f"拒绝保存目录别名：路径 {raw_path} 包含受保护敏感目录",
                f"Alias path '{raw_path}' contains a protected directory segment",
            )

        roots = self._effective_media_roots()
        if not roots:
            return (
                False,
                "拒绝保存目录别名：尚未配置授权目录（--media-root）",
                "Cannot save alias: no authorized --media-root configured",
            )

        target_cmp = os.path.normcase(real_target)
        hit_protected = False
        for root in roots:
            try:
                real_root = os.path.realpath(root)
                root_cmp = os.path.normcase(real_root)
                if os.path.commonpath([target_cmp, root_cmp]) != root_cmp:
                    continue
                rel = os.path.relpath(target_cmp, root_cmp)
                rel_parts = [] if rel == "." else [p.lower() for p in Path(rel).parts]
                if any(seg in self._RELATIVE_BLOCKED_PATH_SEGMENTS for seg in rel_parts):
                    hit_protected = True
                    continue
                return True, "", ""
            except (ValueError, OSError):
                continue
        if hit_protected:
            return (
                False,
                f"拒绝保存目录别名：路径 {raw_path} 包含受保护敏感目录",
                f"Alias path '{raw_path}' contains a protected directory segment",
            )
        return (
            False,
            f"拒绝保存目录别名：路径 {raw_path} 不在已授权目录（--media-root）范围内",
            f"Alias path '{raw_path}' is outside authorized --media-root directories",
        )

    def _is_path_authorized(self, raw_path: str) -> str | None:
        if not raw_path or not isinstance(raw_path, str):
            return None
        try:
            expanded = os.path.expanduser(raw_path.strip())
            real_target = os.path.realpath(expanded)
        except OSError:
            return None
        if not os.path.isfile(real_target):
            return None

        parts = [p.lower() for p in Path(real_target).parts]
        if any(seg in self._ALWAYS_BLOCKED_PATH_SEGMENTS for seg in parts):
            return None

        target_cmp = os.path.normcase(real_target)
        for root in self._effective_media_roots():
            try:
                real_root = os.path.realpath(root)
                root_cmp = os.path.normcase(real_root)
                if os.path.commonpath([target_cmp, root_cmp]) != root_cmp:
                    continue
                rel = os.path.relpath(target_cmp, root_cmp)
                rel_parts = [] if rel == "." else [p.lower() for p in Path(rel).parts]
                if any(seg in self._RELATIVE_BLOCKED_PATH_SEGMENTS for seg in rel_parts):
                    continue
                return real_target
            except (ValueError, OSError):
                continue
        return None

    def build_media_preview(self, raw_path: str) -> tuple[int, str, bytes | dict[str, Any]]:
        """Returns (http_status, content_type, bytes_or_json_dict) for an authorized file."""
        if self.cfg.demo and raw_path.startswith("D:\\") and not os.path.exists(raw_path):
            demo_png = os.path.join(self.screenshots_dir, "demo_preview.png")
            if not os.path.exists(demo_png):
                _generate_demo_desktop_png(demo_png, width=480, height=270)
            with open(demo_png, "rb") as f:
                return 200, "image/png", f.read()

        real_path = self._is_path_authorized(raw_path)
        if not real_path:
            return 403, "application/json", {"error": "forbidden_path", "message_zh": "路径不在已授权目录范围内或文件不存在", "message_en": "Path is outside authorized roots or does not exist"}

        ext = Path(real_path).suffix.lower()
        st = os.stat(real_path)
        filename = os.path.basename(real_path)
        mime, _ = mimetypes.guess_type(real_path)
        mime = mime or "application/octet-stream"

        image_exts = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
        video_exts = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".mts", ".ts"}
        text_exts = {".txt", ".md", ".srt", ".vtt", ".json", ".csv", ".log", ".py", ".swift", ".yaml", ".yml", ".xml", ".ini", ".toml"}

        if ext in image_exts and st.st_size <= 12 * 1024 * 1024:
            with open(real_path, "rb") as f:
                return 200, mime if mime.startswith("image/") else "image/png", f.read()

        if ext in video_exts:
            ffmpeg_bin = shutil.which("ffmpeg")
            if ffmpeg_bin:
                cache_key = hashlib.sha1(f"{real_path}:{st.st_mtime_ns}:{st.st_size}".encode("utf-8")).hexdigest()[:16]
                thumb_path = os.path.join(self.screenshots_dir, f"thumb_{cache_key}.jpg")
                if not os.path.exists(thumb_path):
                    for seek in ("1", "0"):
                        try:
                            proc = subprocess.run(
                                [ffmpeg_bin, "-y", "-ss", seek, "-i", real_path, "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "4", thumb_path],
                                capture_output=True,
                                timeout=10,
                            )
                            if proc.returncode == 0 and os.path.exists(thumb_path) and os.path.getsize(thumb_path) > 0:
                                break
                        except Exception:
                            continue
                if os.path.exists(thumb_path) and os.path.getsize(thumb_path) > 0:
                    with open(thumb_path, "rb") as f:
                        return 200, "image/jpeg", f.read()
            return 200, "application/json", {
                "kind": "metadata",
                "filename": filename,
                "path": real_path,
                "size_bytes": st.st_size,
                "mime": mime,
                "note_zh": "未检测到 ffmpeg，暂返回视频元信息，可直接点击「取回原片」下载到 Mac 播放。",
                "note_en": "ffmpeg not found on RTX; returning metadata. Click Fetch to download to Mac.",
            }

        if ext in text_exts:
            try:
                with open(real_path, "rb") as f:
                    raw = f.read(16384)
                snippet = raw.decode("utf-8", errors="replace")[:4000]
            except OSError:
                snippet = ""
            return 200, "application/json", {
                "kind": "text",
                "filename": filename,
                "path": real_path,
                "size_bytes": st.st_size,
                "mime": mime,
                "snippet": snippet,
            }

        return 200, "application/json", {
            "kind": "metadata",
            "filename": filename,
            "path": real_path,
            "size_bytes": st.st_size,
            "mime": mime,
            "note_zh": "该文件类型不支持直接内嵌缩略图，可点击「取回原片」下载到 Mac 打开。",
            "note_en": "Inline preview unavailable for this type; click Fetch to download to Mac.",
        }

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
        """Auto agent selects runnable Ollama model first (fastest/vision-ready), then llama.cpp; manual honors user pick."""
        inv = self.get_inventory()
        all_models = (inv.get("windows") or []) + (inv.get("wsl") or [])
        ollama_names = [str(m["name"]) for m in all_models if m.get("backend") == "ollama" or m.get("location") == "ollama"]
        other_runnable = [str(m["name"]) for m in all_models if m.get("runnable") and str(m["name"]) not in ollama_names]

        with self.lock:
            if self.inference.get("selection_mode") == "manual" and self.inference.get("selected_model"):
                return str(self.inference["selected_model"])
            pinned_main = self.role_overrides.get("main_reasoning")
            if pinned_main and (pinned_main in ollama_names or pinned_main in other_runnable):
                return str(pinned_main)
            loaded = self.inference.get("loaded_models") or []
            if loaded:
                return str(loaded[0]["name"])

        for pool in (ollama_names, other_runnable):
            for prefix in ("qwen4", "qwen3.8", "qwen3:", "qwen2.5", "deepseek", "llama", "gemma"):
                for name in pool:
                    if prefix in name.lower():
                        return name
            if pool:
                return pool[0]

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
        clean_task = {k: v for k, v in task.items() if not str(k).startswith("_")}
        with self._conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO tasks (id, client_request_id, payload, updated_at) VALUES (?, ?, ?, ?)",
                (
                    clean_task["id"],
                    clean_task.get("client_request_id"),
                    json.dumps(clean_task, ensure_ascii=False),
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
                    "intermediate_command": "演示模式素材检索：[D:\\Media\\2026-11]（关键词：11月 演讲视频）",
                    "channel": "local",
                    "executable": True,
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

    @staticmethod
    def _parse_ssh_monitor_payload(raw_text: str) -> dict[str, Any] | None:
        """Parses the JSON line emitted by a read-only forced-command SSH monitor, ignoring PowerShell CLIXML noise."""
        for line in reversed(raw_text.splitlines()):
            s = line.strip()
            if not (s.startswith("{") and s.endswith("}")):
                continue
            try:
                obj = json.loads(s)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict) and any(k in obj for k in ("w", "t", "g", "mem", "total")):
                return obj
        return None

    @staticmethod
    def _parse_job_lines(jobs: Any) -> list[dict[str, Any]]:
        if not isinstance(jobs, list):
            return []
        parsed: list[dict[str, Any]] = []
        for entry in jobs:
            if isinstance(entry, dict):
                parsed.append(
                    {
                        "name": str(entry.get("name") or ""),
                        "pid": int(entry.get("pid") or 0),
                        "ram_mb": int(entry.get("ram_mb") or 0),
                    }
                )
                continue
            text = str(entry).strip()
            if not text:
                continue
            m = re.match(r"^(.+?)\s+PID\s+(\d+)\s+(\d+)\s*MB$", text, flags=re.IGNORECASE)
            if m:
                parsed.append({"name": m.group(1).strip(), "pid": int(m.group(2)), "ram_mb": int(m.group(3))})
            else:
                parsed.append({"name": text, "pid": 0, "ram_mb": 0})
        return parsed

    def _collect_ssh_monitor_sample(self) -> dict[str, Any]:
        ts = time.time()
        ch = self.ssh_monitor_ch or SSHChannel(
            target=self.cfg.ssh_monitor_target,
            key=self.cfg.ssh_monitor_key,
            port=self.cfg.ssh_monitor_port,
            ssh_bin=self.cfg.ssh_bin,
            connect_timeout=5,
        )
        w = t = g = mem_used = mem_total = None
        err_msg: str | None = None
        err_kind: str | None = None
        res = ch.run_raw(
            self.cfg.ssh_monitor_command or "spark-monitor",
            timeout=12,
            max_output=65536,
        )
        combined = (res.stdout or "") + "\n" + (res.stderr or "")
        obj = self._parse_ssh_monitor_payload(combined)
        if obj is not None:
            w = safe_float(obj.get("w"))
            raw_t = safe_float(obj.get("t"))
            t = round(raw_t, 1) if raw_t is not None else None
            g = safe_float(obj.get("g"))
            mu = safe_float(obj.get("mem"))
            mt = safe_float(obj.get("total"))
            mem_used = round(mu / 1024.0, 1) if mu is not None else None
            mem_total = round(mt / 1024.0, 1) if mt is not None else None
            jobs = self._parse_job_lines(obj.get("jobs"))
            models = [str(m).strip() for m in (obj.get("models") or []) if str(m).strip()]
            with self.lock:
                self.collector_online = True
                self.collector_error = None
                self.collector_error_kind = None
                self.last_successful_sample_ts = ts
                self.external_processes = jobs
                self.ssh_models = models
                self.virtual_desktop["checked_at"] = utc_now_iso()
                if models and not self.inference.get("selected_model"):
                    self.inference["selected_model"] = models[0]
                if models and self.inference.get("run_count", 0) == 0:
                    sel = self.inference.get("selected_model") or models[0]
                    if self.ssh_exec_ch is not None and self.cfg.allow_exec:
                        self.inference["diagnosis_zh"] = f"{sel} · SSH 执行桥接在线（已发现 {len(models)} 个模型目录，可经 SSH 测速）"
                        self.inference["diagnosis_en"] = f"{sel} · SSH exec bridge live ({len(models)} model folder(s); TTFT probe via SSH available)"
                        self.inference["recommendation_zh"] = "可通过独立 SSH 执行通道在 RTX 上测速 Ollama、检索素材或执行受控命令。"
                        self.inference["recommendation_en"] = "Use dedicated SSH execution channel for RTX Ollama TTFT probes, media search, or commands."
                    else:
                        self.inference["diagnosis_zh"] = f"{sel} · 只读 SSH 监测在线（已发现 {len(models)} 个本地模型目录）"
                        self.inference["diagnosis_en"] = f"{sel} · Read-only SSH live ({len(models)} model folder(s) detected)"
                        self.inference["recommendation_zh"] = "当前通过只读密钥安全采集硬件与进程；如需远程首字探测，可在 RTX 端启动服务或配置独立 SSH 执行通道。"
                        self.inference["recommendation_en"] = "Hardware & process telemetry via read-only SSH key; start daemon on RTX or configure SSH exec channel for live TTFT probes."
        else:
            err_kind = res.error_kind
            err_msg = res.hint_zh if res.hint_zh else "Invalid monitor payload"

        if err_msg is not None:
            with self.lock:
                self.collector_online = False
                self.collector_error = err_msg
                self.collector_error_kind = err_kind
                self.external_processes = []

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

    def _collect_real_sample(self) -> dict[str, Any]:
        if self.cfg.ssh_monitor_target:
            return self._collect_ssh_monitor_sample()

        ts = time.time()
        w = t = g = mem_used = mem_total = None
        err_msg: str | None = None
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
            else:
                err_msg = "nvidia-smi unavailable"
        except Exception as exc:
            err_msg = type(exc).__name__

        ok = any(v is not None for v in (w, t, g, mem_used))
        with self.lock:
            self.collector_online = ok
            self.collector_error = None if ok else (err_msg or "No GPU sample")
            if ok:
                self.last_successful_sample_ts = ts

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

    def _record_desktop_probe(self, report, frame=None):
        with self.lock:
            self.virtual_desktop.update(
                error=None, geometry_id=None, frame_id=frame.frame_id if frame else None,
                captured_at=frame.captured_at if frame else None, checked_at=utc_now_iso(),
            )
            self.virtual_desktop.update(report)
            if not self.virtual_desktop.get("resolution"):
                self.virtual_desktop["resolution"] = "Unknown"

    def _refresh_virtual_desktop_real(self) -> None:
        if self._runtime_mode() != "local_windows":
            return
        with self._desktop_lock:
            self._record_desktop_probe(desktop_win.probe_desktop())
        # Service and listener observations are independent of desktop readiness.
        try:
            ps = (
                "$td = @(Get-Process -Name '*ToDesk*' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Name); "
                "$rdp = (Get-NetTCPConnection -LocalPort 3389 -State Listen -ErrorAction SilentlyContinue | Measure-Object).Count; "
                "[ordered]@{todesk=$td; rdp=$rdp} | ConvertTo-Json -Compress"
            )
            proc = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
                capture_output=True,
                text=True,
                timeout=4,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                info = json.loads(proc.stdout.strip())
                with self.lock:
                    self.virtual_desktop.update(
                        todesk_standby=bool(info.get("todesk")),
                        rdp_ready=int(info.get("rdp") or 0) > 0,
                        arch=platform.machine(),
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
                if not self.inference.get("selected_model"):
                    resolved = self.resolve_target_model()
                    if resolved:
                        self.inference["selected_model"] = resolved
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Multi-Backend Runtime (Ollama + On-Demand llama-server for Local GGUF e.g. Qwen4)
    # ------------------------------------------------------------------
    def _query_ollama_capabilities(self, model_name: str) -> dict[str, Any]:
        cached = self._ollama_caps_cache.get(model_name)
        if cached is not None:
            return cached
        info: dict[str, Any] = {"capabilities": ["completion"], "supports_vision": False, "families": []}
        try:
            body = json.dumps({"name": model_name}).encode("utf-8")
            req = urllib.request.Request(
                f"{self.cfg.ollama_url.rstrip('/')}/api/show",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with _local_urlopen(req, timeout=2.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            caps = [str(c).lower() for c in (data.get("capabilities") or []) if c]
            fams = [str(f).lower() for f in ((data.get("details") or {}).get("families") or []) if f]
            has_vision = ("vision" in caps) or any(v in model_name.lower() for v in ("-vl", "vl:", "llava", "minicpm-v"))
            info = {
                "capabilities": caps or ["completion"],
                "supports_vision": has_vision,
                "families": fams,
            }
            self._ollama_caps_cache[model_name] = info
        except Exception:
            pass
        return info

    @staticmethod
    def _find_llama_server_bin(folder: str) -> str | None:
        exe_name = "llama-server.exe" if platform.system() == "Windows" else "llama-server"
        arch = platform.machine().lower()
        want_arm = arch in ("arm64", "aarch64")
        candidates: list[tuple[int, str]] = []
        if os.path.isdir(folder):
            for dirpath, _, filenames in os.walk(folder):
                for fn in filenames:
                    if fn.lower() == exe_name.lower():
                        full = os.path.join(dirpath, fn)
                        low = full.lower()
                        score = 0
                        if want_arm and ("arm64" in low or "aarch64" in low):
                            score += 10
                        elif not want_arm and ("x64" in low or "amd64" in low):
                            score += 10
                        if "cuda" in low:
                            score += 5
                        candidates.append((score, full))
        if candidates:
            candidates.sort(key=lambda x: x[0], reverse=True)
            return candidates[0][1]
        return shutil.which(exe_name)

    def _resolve_cloud_gateway(self) -> tuple[str, str] | None:
        """Resolves an OpenAI-compatible Cloud API gateway (explicit CLI/env or local desktop gateway config; key stays strictly in memory)."""
        if self.cfg.cloud_api_url and self.cfg.cloud_api_key:
            base = self.cfg.cloud_api_url.rstrip("/")
            if base.endswith("/chat/completions"):
                base = base[: -len("/chat/completions")]
            if base.endswith("/v1"):
                base = base[:-3]
            return (base, self.cfg.cloud_api_key)
        cfg_candidates: list[str] = []
        env_cfg = os.environ.get("SPARK_CLOUD_CONFIG_FILE", "").strip()
        if env_cfg:
            cfg_candidates.append(os.path.expanduser(env_cfg))
        if platform.system() == "Windows":
            appdata = os.environ.get("APPDATA", "")
            if appdata:
                cfg_candidates.append(os.path.join(appdata, "TokenRouterDesktop", "account.json"))
        for path in cfg_candidates:
            if not path or not os.path.isfile(path):
                continue
            try:
                with open(path, "r", encoding="utf-8-sig") as f:
                    d = json.loads(f.read())
                site = str(d.get("site") or d.get("base_url") or d.get("api_url") or "").strip().rstrip("/")
                key = str(d.get("api_key") or d.get("key") or "").strip()
                if site.startswith("http") and key:
                    if site.endswith("/v1"):
                        site = site[:-3]
                    return (site, key)
            except Exception:
                continue
        return None

    def _discover_cloud_models(self) -> list[dict[str, Any]]:
        """Discovers top cloud models from the configured OpenAI-compatible gateway (cached 60s, 0 GB local VRAM)."""
        if self.cfg.demo:
            return [
                {
                    "name": "cloud:qwen4-max",
                    "cloud_model_id": "qwen4-max",
                    "backend": "cloud_api",
                    "location": "cloud",
                    "size_gb": 0.0,
                    "quant": "Cloud API",
                    "state": "ready",
                    "runnable": True,
                    "capabilities": ["completion", "tools", "thinking"],
                    "supports_vision": False,
                },
                {
                    "name": "cloud:deepseek-v4.1-flash",
                    "cloud_model_id": "deepseek-v4.1-flash",
                    "backend": "cloud_api",
                    "location": "cloud",
                    "size_gb": 0.0,
                    "quant": "Cloud API",
                    "state": "ready",
                    "runnable": True,
                    "capabilities": ["completion", "tools"],
                    "supports_vision": False,
                },
            ]
        if self.cfg.ssh_monitor_target:
            return []
        now = time.time()
        if self._cloud_models_cache is not None and (now - self._cloud_models_cache[0]) < 60.0:
            return list(self._cloud_models_cache[1])
        gw = self._resolve_cloud_gateway()
        if not gw:
            self._cloud_models_cache = (now, [])
            return []
        site, api_key = gw
        out: list[dict[str, Any]] = []
        try:
            req = urllib.request.Request(
                f"{site}/v1/models",
                headers={"Authorization": f"Bearer {api_key}", "User-Agent": f"RTXSpark/{VERSION}"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            raw_ids = [str(m.get("id") or "").strip() for m in (data.get("data") or []) if m.get("id")]
            priority = ("qwen4-max", "hy4", "deepseek-v4.1-flash", "kimi-k3.1-pro", "glm-5.3", "qwen3.8-max", "hy4-flash")
            picked: list[str] = [p for p in priority if p in raw_ids]
            for rid in raw_ids:
                if rid not in picked and len(picked) < 6:
                    picked.append(rid)
            for rid in picked[:6]:
                out.append(
                    {
                        "name": f"cloud:{rid}",
                        "cloud_model_id": rid,
                        "backend": "cloud_api",
                        "location": "cloud",
                        "size_gb": 0.0,
                        "quant": "Cloud API",
                        "state": "ready",
                        "runnable": True,
                        "capabilities": ["completion", "tools"],
                        "supports_vision": False,
                    }
                )
        except Exception:
            out = []
        self._cloud_models_cache = (now, out)
        return list(out)

    def _discover_local_gguf_models(self) -> list[dict[str, Any]]:
        """Scans ~/models/* for standalone or split GGUF weights paired with llama-server."""
        models_dir = os.path.join(Path.home(), "models")
        if not os.path.isdir(models_dir):
            return []
        found: list[dict[str, Any]] = []
        shard_re = re.compile(r"^(.*)-(\d{5})-of-(\d{5})\.gguf$", re.IGNORECASE)
        quant_re = re.compile(r"(IQ\d_[A-Z0-9]+|Q\d_[A-Z0-9_]+|BF16|F16|F32|MXFP4)", re.IGNORECASE)

        for entry in sorted(os.listdir(models_dir))[:40]:
            sub_dir = os.path.join(models_dir, entry)
            if not os.path.isdir(sub_dir):
                continue
            server_bin = self._find_llama_server_bin(sub_dir)
            gguf_files: list[str] = []
            mmproj_path: str | None = None
            for dirpath, dirnames, filenames in os.walk(sub_dir):
                dirnames[:] = [d for d in dirnames if not d.startswith(".") and d.lower() != "node_modules"]
                for fn in filenames:
                    if not fn.lower().endswith(".gguf"):
                        continue
                    full = os.path.join(dirpath, fn)
                    if "mmproj" in fn.lower():
                        mmproj_path = full
                    else:
                        gguf_files.append(full)

            if not gguf_files:
                found.append(
                    {
                        "name": entry,
                        "backend": "folder",
                        "location": sub_dir,
                        "size_gb": None,
                        "quant": "folder",
                        "state": "downloaded",
                        "runnable": False,
                        "capabilities": [],
                        "supports_vision": False,
                        "shards_complete": False,
                    }
                )
                continue

            # Group split shards together by stem
            groups: dict[str, dict[str, Any]] = {}
            for path in sorted(gguf_files):
                fn = os.path.basename(path)
                try:
                    sz = os.path.getsize(path)
                except OSError:
                    sz = 0
                m = shard_re.match(fn)
                if m:
                    stem, idx_s, total_s = m.group(1), int(m.group(2)), int(m.group(3))
                    g = groups.setdefault(
                        stem,
                        {"stem": stem, "first_path": path, "total_bytes": 0, "expected": total_s, "seen": set()},
                    )
                    g["total_bytes"] += sz
                    g["seen"].add(idx_s)
                    if idx_s == 1:
                        g["first_path"] = path
                else:
                    stem = Path(fn).stem
                    groups[stem] = {
                        "stem": stem,
                        "first_path": path,
                        "total_bytes": sz,
                        "expected": 1,
                        "seen": {1},
                    }

            # Ignore tiny < 100 MB smoke GGUFs when real model weights exist in the same folder
            real_groups = [g for g in groups.values() if g["total_bytes"] >= 100 * 1024 * 1024]
            chosen_groups = real_groups if real_groups else list(groups.values())
            for g in chosen_groups:
                stem = g["stem"]
                qm = quant_re.search(stem)
                quant = qm.group(1).upper() if qm else "GGUF"
                size_gb = round(g["total_bytes"] / (1024**3), 1)
                complete = len(g["seen"]) >= g["expected"]
                # Clean human tag like qwen4:35b-a3b-iq2m
                clean_tag = stem.lower()
                if clean_tag.startswith(entry.lower() + "-"):
                    suffix = clean_tag[len(entry) + 1 :].replace("-ud-", "-").replace("_", "")
                    model_tag = f"{entry.lower()}:{suffix}"
                else:
                    model_tag = f"{entry.lower()}:{clean_tag}"
                caps = ["completion"] + (["vision"] if mmproj_path else [])
                found.append(
                    {
                        "name": model_tag,
                        "backend": "llama_cpp",
                        "location": f"llama.cpp ({os.path.basename(os.path.dirname(server_bin))})" if server_bin else sub_dir,
                        "size_gb": size_gb,
                        "quant": quant,
                        "state": "loaded" if self._llama_model_name == model_tag and self._llama_proc and self._llama_proc.poll() is None else "downloaded",
                        "runnable": bool(server_bin and complete),
                        "capabilities": caps,
                        "supports_vision": bool(mmproj_path),
                        "shards_complete": complete,
                        "model_path": g["first_path"],
                        "server_bin": server_bin,
                        "mmproj_path": mmproj_path,
                    }
                )
        return found

    def _find_model_entry(self, model_name: str) -> dict[str, Any] | None:
        inv = self.get_inventory()
        all_models = (inv.get("windows") or []) + (inv.get("wsl") or [])
        for m in all_models:
            if m.get("name") == model_name:
                return m
        low = model_name.lower()
        for m in all_models:
            if m.get("runnable") and low in str(m.get("name", "")).lower():
                return m
        return None

    def _unload_ollama_models(self, keep_models: set[str] | None = None) -> None:
        """Gently releases heavy warm Ollama models before starting llama-server; keeps small router resident when VRAM permits."""
        keep_low = {str(x).lower() for x in (keep_models or set()) if x}
        try:
            req = urllib.request.Request(f"{self.cfg.ollama_url.rstrip('/')}/api/ps", method="GET")
            with _local_urlopen(req, timeout=2) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for m in data.get("models") or []:
                name = str(m.get("name") or "")
                if not name or name.lower() in keep_low:
                    continue
                body = json.dumps({"model": name, "keep_alive": 0}).encode("utf-8")
                u_req = urllib.request.Request(
                    f"{self.cfg.ollama_url.rstrip('/')}/api/generate",
                    data=body,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    with _local_urlopen(u_req, timeout=5):
                        pass
                except Exception:
                    pass
        except Exception:
            pass

    def _stop_llama_server(self) -> None:
        with self._llama_lock:
            proc = self._llama_proc
            self._llama_proc = None
            self._llama_model_name = None
            if proc and proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(timeout=5)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            elif platform.system() == "Windows":
                # Also reap any orphaned llama-server from a previous daemon lifecycle on our managed port
                try:
                    ps = (
                        f"Get-CimInstance Win32_Process -Filter \"Name='llama-server.exe'\" -ErrorAction SilentlyContinue | "
                        f"Where-Object {{ $_.CommandLine -like '*--port {self._llama_port}*' }} | "
                        "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
                    )
                    subprocess.run(
                        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
                        stdin=subprocess.DEVNULL,
                        capture_output=True,
                        timeout=4,
                    )
                except Exception:
                    pass

    def _maybe_reap_idle_llama_server(self) -> None:
        with self._llama_lock:
            if self._llama_proc and self._llama_proc.poll() is None:
                if (time.time() - self._llama_last_used_ts) > 300:
                    proc = self._llama_proc
                    self._llama_proc = None
                    self._llama_model_name = None
                else:
                    return
            else:
                return
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

    def _ensure_llama_server(self, model_entry: dict[str, Any]) -> str:
        """Starts local llama-server on demand for GGUF models (e.g. Qwen4) and waits until /health is OK."""
        server_bin = model_entry.get("server_bin")
        model_path = model_entry.get("model_path")
        model_name = str(model_entry.get("name") or "gguf")
        if not server_bin or not model_path or not os.path.exists(server_bin) or not os.path.exists(model_path):
            raise RuntimeError("llama-server binary or GGUF model file missing")

        base_url = f"http://127.0.0.1:{self._llama_port}"
        with self._llama_lock:
            if self._llama_proc and self._llama_proc.poll() is None and self._llama_model_name == model_name:
                self._llama_last_used_ts = time.time()
                return base_url

        # Stop any previous llama-server and free heavy Ollama models (keep small <=6GB router co-resident when 48GB VRAM fits both)
        self._stop_llama_server()
        keep_set: set[str] = set()
        try:
            org = self.get_model_architecture(cached=True)
            router_info = (org.get("roles") or {}).get("router_search") or {}
            router_name = router_info.get("model")
            router_gb = float(router_info.get("size_gb") or 0.0)
            target_gb = float(model_entry.get("size_gb") or 25.0)
            total_vram_gb = float((org.get("vram_budget") or {}).get("total_gb") or 48.0)
            if router_name and router_gb > 0 and router_gb <= 6.0 and (router_gb + target_gb) <= (total_vram_gb - 6.0):
                keep_set.add(str(router_name))
        except Exception:
            pass
        self._unload_ollama_models(keep_models=keep_set)
        time.sleep(0.6)

        cmd = [
            server_bin,
            "-m", model_path,
            "-ngl", "99",
            "-c", "8192",
            "--host", "127.0.0.1",
            "--port", str(self._llama_port),
        ]
        if model_entry.get("mmproj_path") and os.path.exists(str(model_entry["mmproj_path"])):
            cmd.extend(["--mmproj", str(model_entry["mmproj_path"])])

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if platform.system() == "Windows" else 0
        log_path = os.path.join(os.path.dirname(self.db_path), "llama_server.log")
        log_f = open(log_path, "ab")
        proc = subprocess.Popen(
            cmd,
            cwd=os.path.dirname(server_bin),
            stdin=subprocess.DEVNULL,
            stdout=log_f,
            stderr=log_f,
            creationflags=creationflags,
        )
        log_f.close()

        with self._llama_lock:
            self._llama_proc = proc
            self._llama_model_name = model_name
            self._llama_last_used_ts = time.time()

        # Poll /health up to 90s while model shards load onto GPU
        deadline = time.time() + 90
        while time.time() < deadline:
            if proc.poll() is not None:
                raise RuntimeError(f"llama-server exited early (code {proc.returncode}); check llama_server.log")
            try:
                req = urllib.request.Request(f"{base_url}/health", method="GET")
                with _local_urlopen(req, timeout=2) as resp:
                    if resp.status == 200:
                        self._llama_last_used_ts = time.time()
                        return base_url
            except Exception:
                pass
            time.sleep(0.8)
        self._stop_llama_server()
        raise RuntimeError("llama-server startup timed out (90s)")

    # ------------------------------------------------------------------
    # Unified Model Self-Check (All Backends Together: Ollama + llama.cpp GGUF)
    # ------------------------------------------------------------------
    @staticmethod
    def _short_model_name(name: str | None) -> str:
        raw = str(name or "").strip()
        if not raw:
            return "—"
        if raw.startswith("cloud:"):
            return f"☁ {raw[6:]}"
        low = raw.lower()
        if "wepocketmodel" in low or "wepocket" in low:
            return "WePocket-2B"
        if "hunyuan-1.8b" in low:
            return "Hunyuan-1.8B"
        if "hunyuan-4b" in low:
            return "Hunyuan-4B"
        if "hunyuan" in low:
            m = re.search(r"hunyuan[-_]?([0-9.]+b)", low)
            return f"Hunyuan-{m.group(1).upper()}" if m else "Hunyuan"
        tail = raw.split("/")[-1]
        tail = re.sub(r"^(?:tencent|bartowski|qwen)_", "", tail, flags=re.IGNORECASE)
        tail = re.sub(r"-Instruct-GGUF.*$", "", tail, flags=re.IGNORECASE)
        tail = re.sub(r"-GGUF.*$", "", tail, flags=re.IGNORECASE)
        if tail.lower().startswith("qwen4:35b"):
            return "Qwen4-35B"
        return tail

    def _static_check_one_model(self, m: dict[str, Any], total_vram_gb: float) -> dict[str, Any]:
        name = str(m.get("name") or "")
        backend = str(m.get("backend") or ("ollama" if m.get("location") == "ollama" else "folder"))
        size_gb = safe_float(m.get("size_gb"))
        runnable = bool(m.get("runnable"))
        supports_vision = bool(m.get("supports_vision"))
        caps = list(m.get("capabilities") or [])
        runs = self.model_runs.get(name, [])
        last_run = runs[-1] if runs else None

        if not runnable:
            status = "warning"
            note_zh = "未检测到可执行权重或推理引擎，仅作为本地目录展示"
            note_en = "No runnable weights or backend found; folder only"
        elif size_gb is not None and total_vram_gb > 0 and size_gb > total_vram_gb * 0.92:
            status = "warning"
            note_zh = f"权重约 {size_gb:.1f} GB，接近/超过 {total_vram_gb:.0f} GB 显存，可能溢出到内存"
            note_en = f"Weights {size_gb:.1f} GB exceed 92% of {total_vram_gb:.0f} GB VRAM; may spill to RAM"
        elif last_run:
            status = "ok"
            note_zh = f"实测通过 · 首字 {last_run['ttft_ms']} ms · {last_run['tokens_per_sec']} tok/s"
            note_en = f"Verified · TTFT {last_run['ttft_ms']} ms · {last_run['tokens_per_sec']} tok/s"
        elif backend == "cloud_api":
            status = "ready"
            note_zh = "云端 API 就绪 · 0G 本地显存"
            note_en = "Cloud API ready · 0G local VRAM"
        else:
            status = "ready"
            fit_str = f"{size_gb:.1f}/{total_vram_gb:.0f} GB 显存可装下" if (size_gb and total_vram_gb > 0) else "后端就绪"
            v_str = " · 支持看图" if supports_vision else ""
            note_zh = f"{backend} 就绪（{fit_str}{v_str}）"
            note_en = f"{backend} ready ({'vision' if supports_vision else 'text'})"

        return {
            "name": name,
            "backend": backend,
            "size_gb": size_gb,
            "quant": m.get("quant"),
            "runnable": runnable,
            "supports_vision": supports_vision,
            "capabilities": caps,
            "status": status,
            "last_ttft_ms": last_run["ttft_ms"] if last_run else None,
            "last_tokens_per_sec": last_run["tokens_per_sec"] if last_run else None,
            "note_zh": note_zh,
            "note_en": note_en,
        }

    def run_models_self_check(
        self,
        mode: str = "static",
        target_models: list[str] | None = None,
        on_done: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """Inspects all local models (Ollama + llama.cpp GGUF) together: static health + optional live benchmark."""
        inv = self.get_inventory()
        all_models = (inv.get("windows") or []) + (inv.get("wsl") or [])
        with self.lock:
            cur = self.samples[-1] if self.samples else None
            total_vram_gb = float((cur or {}).get("vram_total_gb") or 48.0)

        static_results = [self._static_check_one_model(m, total_vram_gb) for m in all_models]
        runnable_cnt = sum(1 for r in static_results if r["runnable"])
        vision_cnt = sum(1 for r in static_results if r["supports_vision"])

        summary_zh = f"共检测到 {len(static_results)} 个模型：{runnable_cnt} 个可运行，{vision_cnt} 个支持看图"
        summary_en = f"Detected {len(static_results)} model(s): {runnable_cnt} runnable, {vision_cnt} vision-capable"

        if mode != "live":
            with self.lock:
                self.self_check_state = {
                    "running": False,
                    "mode": "static",
                    "status": "completed",
                    "checked_at": utc_now_iso(),
                    "total": len(static_results),
                    "done": len(static_results),
                    "current_model": None,
                    "summary_zh": summary_zh,
                    "summary_en": summary_en,
                    "results": static_results,
                }
                snap = dict(self.self_check_state)
            self.broker.publish("models_self_check", snap)
            return snap

        probe_cap = self.current_capabilities()["inference_probe"]
        if not probe_cap["available"]:
            snap = {
                "running": False,
                "mode": "live",
                "status": "blocked",
                "checked_at": utc_now_iso(),
                "total": 0,
                "done": 0,
                "current_model": None,
                "summary_zh": probe_cap["reason_zh"],
                "summary_en": probe_cap["reason_en"],
                "results": static_results,
            }
            with self.lock:
                self.self_check_state = dict(snap)
            self.broker.publish("models_self_check", snap)
            return snap

        # Live benchmark mode runs asynchronously across runnable targets
        targets = [
            m for m in all_models
            if m.get("runnable") and (not target_models or m["name"] in target_models)
        ]
        if not targets:
            snap = {
                "running": False,
                "mode": "live",
                "status": "failed",
                "checked_at": utc_now_iso(),
                "total": 0,
                "done": 0,
                "current_model": None,
                "summary_zh": "未检测到可运行的模型，无法执行实测自检",
                "summary_en": "No runnable models found for live self-check",
                "results": static_results,
            }
            with self.lock:
                self.self_check_state = dict(snap)
            self.broker.publish("models_self_check", snap)
            if on_done:
                on_done(snap)
            return snap

        with self.lock:
            if self.self_check_state.get("running"):
                snap = dict(self.self_check_state)
                snap["already_running"] = True
                return snap
            self.self_check_state = {
                "running": True,
                "mode": "live",
                "status": "running",
                "checked_at": utc_now_iso(),
                "total": len(targets),
                "done": 0,
                "current_model": targets[0]["name"] if targets else None,
                "summary_zh": f"正在逐个实跑自检 {len(targets)} 个可运行模型…",
                "summary_en": f"Live-testing {len(targets)} runnable model(s)…",
                "results": static_results,
            }
            snap = dict(self.self_check_state)

        def _worker() -> None:
            results_map = {r["name"]: dict(r) for r in static_results}
            passed = 0
            for idx, m in enumerate(targets):
                m_name = m["name"]
                with self.lock:
                    self.self_check_state["current_model"] = m_name
                    self.self_check_state["summary_zh"] = f"正在实测（{idx + 1}/{len(targets)}）：{m_name}…"
                    self.self_check_state["summary_en"] = f"Probing ({idx + 1}/{len(targets)}): {m_name}…"
                probe = self.run_inference_probe(model_override=m_name)
                ok = probe.get("status") not in ("offline", "error", "blocked") and probe.get("last_ttft_ms") is not None
                if ok:
                    passed += 1
                    results_map[m_name].update(
                        {
                            "status": "ok",
                            "last_ttft_ms": probe.get("last_ttft_ms"),
                            "last_tokens_per_sec": probe.get("last_tokens_per_sec"),
                            "note_zh": f"实测通过 · 首字 {probe.get('last_ttft_ms')} ms · {probe.get('last_tokens_per_sec')} tok/s",
                            "note_en": f"Passed · TTFT {probe.get('last_ttft_ms')} ms · {probe.get('last_tokens_per_sec')} tok/s",
                        }
                    )
                else:
                    results_map[m_name].update(
                        {
                            "status": "error",
                            "note_zh": str(probe.get("diagnosis_zh") or "实测未通过"),
                            "note_en": str(probe.get("diagnosis_en") or "Probe failed"),
                        }
                    )
                with self.lock:
                    self.self_check_state["done"] = idx + 1
                    self.self_check_state["results"] = list(results_map.values())
                self.broker.publish("models_self_check", dict(self.self_check_state))

            final_status = "completed" if passed > 0 else "failed"
            with self.lock:
                self.self_check_state["running"] = False
                self.self_check_state["status"] = final_status
                self.self_check_state["current_model"] = None
                self.self_check_state["checked_at"] = utc_now_iso()
                self.self_check_state["summary_zh"] = f"全部实测完成：{passed}/{len(targets)} 个模型通过（{vision_cnt} 个支持看图）"
                self.self_check_state["summary_en"] = f"Live self-check complete: {passed}/{len(targets)} passed ({vision_cnt} vision)"
                final_snap = dict(self.self_check_state)
            self.broker.publish("models_self_check", final_snap)
            if on_done:
                try:
                    on_done(final_snap)
                except Exception:
                    pass

        threading.Thread(target=_worker, daemon=True, name="spark-model-selfcheck").start()
        return snap

    def start_model_pull(
        self,
        model_name: str,
        on_done: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """Pulls an Ollama or HuggingFace GGUF model (small/fast/vision) on RTX in background with real streaming progress."""
        tag = str(model_name or "").strip()
        if not tag or not re.match(r"^[a-zA-Z0-9._:/-]{2,140}$", tag):
            raise ValueError("invalid model tag")

        cap = self.current_capabilities()["model_pull"]
        if not cap["available"]:
            return {
                "ok": False,
                "running": False,
                "model": tag,
                "status": "blocked",
                "percent": 0,
                "message_zh": cap["reason_zh"],
                "message_en": cap["reason_en"],
                "updated_at": utc_now_iso(),
            }

        with self.lock:
            if self.model_pull_state.get("running"):
                snap = dict(self.model_pull_state)
                snap["already_running"] = True
                return snap
            self._pull_cancel_event.clear()
            self.model_pull_state = {
                "running": True,
                "model": tag,
                "status": "starting",
                "percent": 0,
                "message_zh": f"正在通过 Ollama 拉取 {tag}…",
                "message_en": f"Pulling {tag} via Ollama…",
                "updated_at": utc_now_iso(),
            }
            snap = dict(self.model_pull_state)

        if self.cfg.demo:
            def _demo_pull() -> None:
                for pct in (25, 65, 100):
                    if self._pull_cancel_event.is_set():
                        with self.lock:
                            final_snap = dict(self.model_pull_state)
                        if on_done:
                            on_done(final_snap)
                        return
                    time.sleep(0.1)
                    if self._pull_cancel_event.is_set():
                        with self.lock:
                            final_snap = dict(self.model_pull_state)
                        if on_done:
                            on_done(final_snap)
                        return
                    with self.lock:
                        self.model_pull_state.update(
                            {
                                "running": pct < 100,
                                "status": "completed" if pct == 100 else "downloading",
                                "percent": pct,
                                "message_zh": f"[演示] {tag} 拉取完成" if pct == 100 else f"[演示] 正在下载 {tag} ({pct}%)",
                                "message_en": f"[Demo] Pulled {tag}" if pct == 100 else f"[Demo] Downloading {tag} ({pct}%)",
                                "updated_at": utc_now_iso(),
                            }
                        )
                        final_snap = dict(self.model_pull_state)
                self.broker.publish("model_pull_updated", final_snap)
                if on_done:
                    try:
                        on_done(final_snap)
                    except Exception:
                        pass
            threading.Thread(target=_demo_pull, daemon=True, name="spark-demo-pull").start()
            return snap

        def _pull_worker() -> None:
            resp_obj = None
            try:
                body = json.dumps({"name": tag, "stream": True}).encode("utf-8")
                req = urllib.request.Request(
                    f"{self.cfg.ollama_url.rstrip('/')}/api/pull",
                    data=body,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                resp_obj = _local_urlopen(req, timeout=1800)
                with self._pull_resp_lock:
                    self._pull_resp = resp_obj
                for raw_line in resp_obj:
                    if self._pull_cancel_event.is_set():
                        break
                    if not raw_line.strip():
                        continue
                    ev = json.loads(raw_line.decode("utf-8"))
                    if ev.get("error"):
                        raise RuntimeError(str(ev["error"]))
                    st = str(ev.get("status") or "downloading")
                    comp = safe_float(ev.get("completed")) or 0.0
                    tot = safe_float(ev.get("total")) or 0.0
                    pct = int(round((comp / tot) * 100)) if tot > 0 else (100 if st == "success" else self.model_pull_state.get("percent", 0))
                    pct = max(0, min(100, pct))
                    with self.lock:
                        if self._pull_cancel_event.is_set():
                            break
                        self.model_pull_state.update(
                            {
                                "status": st,
                                "percent": pct,
                                "message_zh": f"拉取 {tag}：{st}" + (f" ({pct}%)" if tot > 0 else ""),
                                "message_en": f"Pulling {tag}: {st}" + (f" ({pct}%)" if tot > 0 else ""),
                                "updated_at": utc_now_iso(),
                            }
                        )
                if self._pull_cancel_event.is_set():
                    with self.lock:
                        self.model_pull_state.update(
                            {
                                "running": False,
                                "status": "cancelled",
                                "message_zh": f"已取消拉取 {tag}",
                                "message_en": f"Cancelled pull for {tag}",
                                "updated_at": utc_now_iso(),
                            }
                        )
                else:
                    self._ollama_caps_cache.pop(tag, None)
                    self._inventory_cache = None
                    with self.lock:
                        self.model_pull_state.update(
                            {
                                "running": False,
                                "status": "completed",
                                "percent": 100,
                                "message_zh": f"已安装 {tag}，现在可以直接切换选用或做模型自检。",
                                "message_en": f"Installed {tag}; ready to select and use.",
                                "updated_at": utc_now_iso(),
                            }
                        )
            except Exception as exc:
                with self.lock:
                    if self._pull_cancel_event.is_set():
                        self.model_pull_state.update(
                            {
                                "running": False,
                                "status": "cancelled",
                                "message_zh": f"已取消拉取 {tag}",
                                "message_en": f"Cancelled pull for {tag}",
                                "updated_at": utc_now_iso(),
                            }
                        )
                    else:
                        self.model_pull_state.update(
                            {
                                "running": False,
                                "status": "failed",
                                "message_zh": f"拉取 {tag} 失败：{str(exc)[:120]}",
                                "message_en": f"Pull {tag} failed: {str(exc)[:120]}",
                                "updated_at": utc_now_iso(),
                            }
                        )
            finally:
                with self._pull_resp_lock:
                    if self._pull_resp is resp_obj:
                        self._pull_resp = None
                if resp_obj is not None:
                    try:
                        resp_obj.close()
                    except Exception:
                        pass
            with self.lock:
                final_snap = dict(self.model_pull_state)
            self.broker.publish("model_pull_updated", final_snap)
            if on_done:
                try:
                    on_done(final_snap)
                except Exception:
                    pass

        threading.Thread(target=_pull_worker, daemon=True, name="spark-model-pull").start()
        return snap

    def cancel_model_pull(self) -> dict[str, Any]:
        """Immediately interrupts an in-progress Ollama / HF GGUF pull by closing the streaming HTTP response."""
        self._pull_cancel_event.set()
        with self._pull_resp_lock:
            resp = self._pull_resp
            self._pull_resp = None
        if resp is not None:
            try:
                raw_fp = getattr(resp, "fp", None)
                sock = getattr(raw_fp, "raw", None)
                if sock and hasattr(sock, "_sock") and sock._sock:
                    sock._sock.close()
            except Exception:
                pass
            try:
                resp.close()
            except Exception:
                pass
        with self.lock:
            tag = str(self.model_pull_state.get("model") or "")
            self.model_pull_state.update(
                {
                    "running": False,
                    "status": "cancelled",
                    "message_zh": f"已取消拉取 {tag}" if tag else "当前没有正在进行的拉取任务",
                    "message_en": f"Cancelled pull for {tag}" if tag else "No active pull",
                    "updated_at": utc_now_iso(),
                }
            )
            snap = dict(self.model_pull_state)
        self.broker.publish("model_pull_updated", snap)
        return snap

    # ------------------------------------------------------------------
    # Tiered Multi-Model Organization Architecture (Small Router/Search + Main Reasoning + Vision)
    # ------------------------------------------------------------------
    def _small_router_score(self, entry: dict[str, Any]) -> tuple[int, float]:
        """Ranks runnable Ollama models for the lightweight search/router/pull coordinator tier."""
        name = str(entry.get("name") or "").lower()
        size_gb = float(entry.get("size_gb") or 99.0)
        if entry.get("backend") != "ollama" and entry.get("location") != "ollama":
            return (99, size_gb)
        # Prefer Tencent WePocketModel / Hunyuan / Youtu ultra-light agent models first, then compact <=5GB models
        if any(k in name for k in ("wepocket", "hunyuan", "youtu")) and size_gb <= 6.0:
            return (0, size_gb)
        if any(k in name for k in ("0.5b", "1.5b", "1.7b", "1.8b", "2b", "3b", "4b")) and size_gb <= 5.5:
            return (1, size_gb)
        if size_gb <= 6.0:
            return (2, size_gb)
        return (3, size_gb)

    def get_model_architecture(self, cached: bool = False) -> dict[str, Any]:
        """Computes the 3-tier local model organization topology & VRAM co-residency budget."""
        inv = self.get_inventory(use_cache=cached)
        all_models = (inv.get("windows") or []) + (inv.get("wsl") or [])
        runnable = [m for m in all_models if m.get("runnable") or m.get("location") == "ollama"]
        ollama_runnable = [m for m in runnable if (m.get("backend") == "ollama" or m.get("location") == "ollama")]

        with self.lock:
            overrides = dict(self.role_overrides)
            selected = self.inference.get("selected_model")
            cur = self.samples[-1] if self.samples else None
            total_vram_gb = float((cur or {}).get("vram_total_gb") or 48.0)
            last_test = dict(self.architecture_test_state)

        def _by_name(n: str | None) -> dict[str, Any] | None:
            if not n:
                return None
            return next((m for m in runnable if m.get("name") == n), None)

        # Tier 1: Lightweight Search / Router / Pull Assistant (prefer Tencent Hunyuan 1.8B/4B or <=5GB small Ollama)
        router_entry = _by_name(overrides.get("router_search"))
        if not router_entry and ollama_runnable:
            router_entry = sorted(ollama_runnable, key=self._small_router_score)[0]

        # Tier 2: Main Deep Reasoning Model (prefer Qwen4 / dedicated reasoning model; honor explicit manual selection)
        main_entry = _by_name(overrides.get("main_reasoning"))
        if not main_entry:
            if self.inference.get("selection_mode") == "manual":
                sel_e = _by_name(selected)
                if sel_e and (float(sel_e.get("size_gb") or 0) >= 8.0 or sel_e.get("backend") in ("llama_cpp", "cloud_api")):
                    main_entry = sel_e
        if not main_entry and runnable:
            qwen4 = next((m for m in runnable if "qwen4" in str(m.get("name", "")).lower() and m.get("backend") != "cloud_api"), None)
            if qwen4:
                main_entry = qwen4
            else:
                local_non_router = [m for m in runnable if m.get("backend") != "cloud_api" and (not router_entry or m.get("name") != router_entry.get("name"))]
                pool = local_non_router or runnable
                main_entry = sorted(pool, key=lambda m: float(m.get("size_gb") or 0.0), reverse=True)[0]

        # Tier 3: Multimodal Vision Model
        vision_entry = _by_name(overrides.get("vision"))
        if not vision_entry:
            vision_entry = next((m for m in runnable if m.get("supports_vision")), None)

        router_gb = float((router_entry or {}).get("size_gb") or 0.0)
        main_gb = float((main_entry or {}).get("size_gb") or 0.0)
        vision_gb = float((vision_entry or {}).get("size_gb") or 0.0)
        same_router_main = bool(router_entry and main_entry and router_entry.get("name") == main_entry.get("name"))
        combined_gb = round(main_gb if same_router_main else (router_gb + main_gb), 1)
        unique_three = {
            e["name"]: float(e.get("size_gb") or 0.0)
            for e in (router_entry, main_entry, vision_entry)
            if e and e.get("name")
        }
        all_three_gb = round(sum(unique_three.values()), 1)
        headroom_gb = round(max(0.0, total_vram_gb - combined_gb), 1)
        co_resident_ok = bool(router_entry and main_entry and (combined_gb <= total_vram_gb - 4.0))
        has_dedicated_small = bool(router_entry and float(router_entry.get("size_gb") or 99.0) <= 5.5)

        cloud_runnable = [m for m in runnable if m.get("backend") == "cloud_api"]
        main_is_cloud = bool(main_entry and main_entry.get("backend") == "cloud_api")

        if main_is_cloud:
            vram_strategy = "cloud_hybrid"
            vram_strategy_zh = "优势布局 · 云端主力"
            vram_strategy_en = "Advantage · Cloud Main"
            local_used = round(router_gb + 0.4 + vision_gb, 1)
            vram_policy_zh = f"云端主力 0G 显存；本地小模型（{round(router_gb + 0.4, 1)}G）+ 视觉（{vision_gb}G）仅占 {local_used}/{total_vram_gb:.0f}G，剩余 {round(max(0.0, total_vram_gb - local_used), 1)}G。"
            vram_policy_en = f"Cloud main uses 0G VRAM; local small + vision use {local_used}/{total_vram_gb:.0f}G."
        elif all_three_gb > 0 and all_three_gb <= (total_vram_gb - 7.5):
            vram_strategy = "all_resident"
            vram_strategy_zh = "三层可同驻"
            vram_strategy_en = "All 3 Resident"
            vram_policy_zh = f"三层合计 {all_three_gb}/{total_vram_gb:.0f}G，48G 显存可同驻免切换。"
            vram_policy_en = f"All 3 tiers fit in {all_three_gb}/{total_vram_gb:.0f}G."
        elif co_resident_ok:
            vram_strategy = "router_pinned_mutex_swap"
            vram_strategy_zh = "小模常驻 · 视觉热切"
            vram_strategy_en = "Router Pinned · Swap Vision"
            vram_policy_zh = f"小模型 + 主力共占 {combined_gb}/{total_vram_gb:.0f}G；看图时自动释放主力切视觉。"
            vram_policy_en = f"Router + Main ({combined_gb}G); Vision swaps cleanly on image."
        else:
            vram_strategy = "sequential_swap"
            vram_strategy_zh = "单模轮换"
            vram_strategy_en = "Sequential Swap"
            vram_policy_zh = "按需加载单模型，空闲 5 分钟自动释放。"
            vram_policy_en = "Loads on demand; auto-releases after 5m idle."

        # Build 3 concise parallel architecture presets: 混编主力 | 三层同驻 | 优势布局 (Cloud+Local)
        small_cand = sorted(ollama_runnable, key=self._small_router_score)[0] if ollama_runnable else router_entry
        qwen4_cand = next((m for m in runnable if "qwen4" in str(m.get("name", "")).lower() and m.get("backend") != "cloud_api"), None)
        fast_ollama_main = next(
            (m for m in ollama_runnable if "30b-a3b" in str(m.get("name", "")).lower() or "32b" in str(m.get("name", "")).lower()),
            next((m for m in ollama_runnable if float(m.get("size_gb") or 0) >= 8.0 and not m.get("supports_vision")), None),
        )
        cloud_main = next((m for m in cloud_runnable if "qwen4" in m["name"].lower() or "hy4" in m["name"].lower()), cloud_runnable[0] if cloud_runnable else None)
        vis_cand = next((m for m in runnable if m.get("supports_vision")), vision_entry)

        presets: list[dict[str, Any]] = []
        if small_cand and qwen4_cand:
            p_a_peak = round(float(small_cand.get("size_gb") or 0) + float(qwen4_cand.get("size_gb") or 0), 1)
            presets.append(
                {
                    "id": "hybrid_qwen4",
                    "title_zh": "混编主力",
                    "title_en": "Hybrid Qwen4",
                    "router": small_cand["name"],
                    "main": qwen4_cand["name"],
                    "vision": vis_cand["name"] if vis_cand else None,
                    "peak_vram_gb": p_a_peak,
                    "strategy_zh": f"本地 Qwen4 · {p_a_peak:.0f}G",
                    "strategy_en": f"Local Qwen4 · {p_a_peak:.0f}G",
                    "active": bool(
                        router_entry and main_entry
                        and router_entry.get("name") == small_cand["name"]
                        and main_entry.get("name") == qwen4_cand["name"]
                    ),
                }
            )
        if small_cand and fast_ollama_main:
            p_b_all = round(
                sum(
                    {
                        e["name"]: float(e.get("size_gb") or 0)
                        for e in (small_cand, fast_ollama_main, vis_cand)
                        if e
                    }.values()
                ),
                1,
            )
            presets.append(
                {
                    "id": "ollama_co_resident",
                    "title_zh": "三层同驻",
                    "title_en": "All Resident",
                    "router": small_cand["name"],
                    "main": fast_ollama_main["name"],
                    "vision": vis_cand["name"] if vis_cand else None,
                    "peak_vram_gb": p_b_all,
                    "strategy_zh": f"89t/s 极速 · {p_b_all:.0f}G",
                    "strategy_en": f"89t/s Fast · {p_b_all:.0f}G",
                    "active": bool(
                        router_entry and main_entry
                        and router_entry.get("name") == small_cand["name"]
                        and main_entry.get("name") == fast_ollama_main["name"]
                    ),
                }
            )
        if small_cand and cloud_main:
            p_c_local = round(float(small_cand.get("size_gb") or 0) + float((vis_cand or {}).get("size_gb") or 0), 1)
            presets.append(
                {
                    "id": "advantage_hybrid",
                    "title_zh": "优势布局",
                    "title_en": "Advantage",
                    "router": small_cand["name"],
                    "main": cloud_main["name"],
                    "vision": vis_cand["name"] if vis_cand else None,
                    "peak_vram_gb": p_c_local,
                    "strategy_zh": f"云端 0G + 本地 {p_c_local:.0f}G",
                    "strategy_en": f"Cloud 0G + Local {p_c_local:.0f}G",
                    "active": bool(
                        router_entry and main_entry
                        and router_entry.get("name") == small_cand["name"]
                        and main_entry.get("name") == cloud_main["name"]
                    ),
                }
            )

        def _role_payload(role_key: str, entry: dict[str, Any] | None, role_zh: str, role_en: str, desc_zh: str, desc_en: str) -> dict[str, Any]:
            is_pinned = role_key in overrides
            if not entry:
                return {
                    "model": None,
                    "backend": None,
                    "size_gb": None,
                    "ready": False,
                    "pinned": is_pinned,
                    "supports_vision": False,
                    "label_zh": role_zh,
                    "label_en": role_en,
                    "desc_zh": desc_zh,
                    "desc_en": desc_en,
                }
            return {
                "model": entry.get("name"),
                "backend": entry.get("backend") or "ollama",
                "size_gb": entry.get("size_gb"),
                "ready": bool(entry.get("runnable")),
                "pinned": is_pinned,
                "supports_vision": bool(entry.get("supports_vision")),
                "last_ttft_ms": entry.get("last_ttft_ms"),
                "last_tokens_per_sec": entry.get("last_tokens_per_sec"),
                "label_zh": role_zh,
                "label_en": role_en,
                "desc_zh": desc_zh,
                "desc_en": desc_en,
            }

        return {
            "co_resident_ok": co_resident_ok,
            "has_dedicated_small_router": has_dedicated_small,
            "vram_strategy": vram_strategy,
            "vram_strategy_zh": vram_strategy_zh,
            "vram_strategy_en": vram_strategy_en,
            "vram_policy_zh": vram_policy_zh,
            "vram_policy_en": vram_policy_en,
            "presets": presets,
            "vram_budget": {
                "router_gb": router_gb,
                "main_gb": main_gb,
                "vision_gb": vision_gb,
                "combined_gb": combined_gb,
                "all_three_gb": all_three_gb,
                "total_gb": total_vram_gb,
                "headroom_gb": headroom_gb,
            },
            "roles": {
                "router_search": _role_payload(
                    "router_search",
                    router_entry,
                    "检索 / 调度 / 拉取小模型",
                    "Small Search & Router",
                    "常驻显存：意图路由、素材检索扩词、拉取模型解析",
                    "Warm resident: intent routing, search query expansion & model pull",
                ),
                "main_reasoning": _role_payload(
                    "main_reasoning",
                    main_entry,
                    "主力推理模型",
                    "Main Reasoning Model",
                    "按需承担深度问答、代码排错与多轮任务总结",
                    "Deep Q&A, debugging & multi-turn reasoning on demand",
                ),
                "vision": _role_payload(
                    "vision",
                    vision_entry,
                    "视觉看图模型",
                    "Vision Model",
                    "附带 Mac 框选截图或图片时自动接管分析",
                    "Auto-engaged whenever screenshots or images are attached",
                ),
            },
            "last_test": last_test,
        }

    def set_model_role(self, role: str, model: str | None) -> dict[str, Any]:
        if role == "reset_all":
            with self.lock:
                self.role_overrides.clear()
                self.inference["selection_mode"] = "auto"
                with self._conn() as conn:
                    conn.execute("DELETE FROM model_roles")
                    conn.commit()
            res = self.get_model_architecture(cached=False)
            res["message_zh"] = "已恢复三层模型组织架构为自动规划"
            res["message_en"] = "Reset all model organization tiers to Auto"
            return res

        if role not in ("router_search", "main_reasoning", "vision"):
            raise ValueError("invalid role")
        cleaned = str(model or "").strip()
        warning_zh: str | None = None
        warning_en: str | None = None
        if cleaned and cleaned != "auto":
            entry = self._find_model_entry(cleaned)
            if role == "vision" and entry and not entry.get("supports_vision"):
                warning_zh = f"提示：{cleaned} 未声明看图能力，建议拖入带「看图」标签的模型"
                warning_en = f"Note: {cleaned} does not advertise vision capability"
            if role == "router_search" and entry and entry.get("backend") == "llama_cpp":
                warning_zh = f"提示：检索调度层推荐轻量 Ollama 小模型（如腾讯混元 1.8B），llama.cpp 模型响应会偏慢"
                warning_en = f"Note: Small Ollama models are recommended for fast search/router tier"

        with self.lock:
            if not cleaned or cleaned == "auto":
                self.role_overrides.pop(role, None)
                with self._conn() as conn:
                    conn.execute("DELETE FROM model_roles WHERE role = ?", (role,))
                    conn.commit()
                if role == "main_reasoning":
                    self.inference["selection_mode"] = "auto"
            else:
                self.role_overrides[role] = cleaned
                with self._conn() as conn:
                    conn.execute(
                        "INSERT OR REPLACE INTO model_roles (role, model_name, updated_at) VALUES (?, ?, ?)",
                        (role, cleaned, utc_now_iso()),
                    )
                    conn.commit()
                if role == "main_reasoning":
                    self.inference["selection_mode"] = "manual"
                    self.inference["selected_model"] = cleaned

        res = self.get_model_architecture(cached=False)
        role_titles = {
            "router_search": ("检索/调度层", "Router/Search tier"),
            "main_reasoning": ("主力推理层", "Main Reasoning tier"),
            "vision": ("视觉看图层", "Vision tier"),
        }
        rz, re_title = role_titles[role]
        if not cleaned or cleaned == "auto":
            res["message_zh"] = f"已将「{rz}」恢复为自动分配"
            res["message_en"] = f"Reset {re_title} to Auto"
        else:
            res["message_zh"] = warning_zh or f"已将 {cleaned} 编排到「{rz}」（已持久化保存）"
            res["message_en"] = warning_en or f"Assigned {cleaned} to {re_title}"
        if warning_zh:
            res["warning_zh"] = warning_zh
            res["warning_en"] = warning_en
        return res

    def apply_architecture_preset(self, preset_id: str) -> dict[str, Any]:
        arch = self.get_model_architecture(cached=False)
        target = next((p for p in (arch.get("presets") or []) if p.get("id") == preset_id), None)
        if not target:
            raise ValueError("unknown preset")
        for role_key, field in (("router_search", "router"), ("main_reasoning", "main"), ("vision", "vision")):
            val = target.get(field)
            if val:
                self.set_model_role(role_key, str(val))
        updated = self.get_model_architecture(cached=False)
        updated["message_zh"] = f"已套用「{target['title_zh']}」并持久化保存"
        updated["message_en"] = f"Applied {target['title_en']}"
        return updated

    def _call_small_router_json(self, system_msg: str, user_msg: str, timeout: int = 35) -> tuple[dict[str, Any] | None, str | None, int]:
        """Calls the lightweight router_search small model with fast no-think JSON mode and 15m co-resident keep_alive."""
        if self.cfg.demo:
            return ({"intent": "media_search", "keywords": ["演讲", "keynote"], "reason": "demo small router"}, "hunyuan-1.8b-demo", 85)
        if self.cfg.ssh_monitor_target:
            return (None, None, 0)
        org = self.get_model_architecture(cached=True)
        router_info = (org.get("roles") or {}).get("router_search") or {}
        model = str(router_info.get("model") or "").strip()
        if not model:
            return (None, None, 0)

        low_name = model.lower()
        # Append /no_think for Hunyuan / Qwen3 hybrid-reasoning small models so JSON routing returns sub-second
        effective_user = user_msg
        if any(k in low_name for k in ("hunyuan", "qwen3")) and "/no_think" not in effective_user:
            effective_user = f"/no_think\n{effective_user}"

        t0 = time.perf_counter()
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": effective_user},
            ],
            "format": "json",
            "stream": False,
            "keep_alive": "15m",
            # Cap num_ctx to 4096 so 256K-capable small models (e.g. Tencent Hunyuan 1.8B) stay ~1.8 GB VRAM instead of allocating 18 GB KV cache
            "options": {"num_ctx": 4096, "num_predict": 160, "temperature": 0.1},
        }
        if "qwen3" in low_name or "hunyuan" in low_name:
            payload["think"] = False
        try:
            req = urllib.request.Request(
                f"{self.cfg.ollama_url.rstrip('/')}/api/chat",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with _local_urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            dur_ms = round((time.perf_counter() - t0) * 1000)
            raw = str((data.get("message") or {}).get("content") or "")
            raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL)
            raw = re.sub(r"<answer>|</answer>", "", raw).strip()
            m_obj = re.search(r"\{.*\}", raw, flags=re.DOTALL)
            if m_obj:
                raw = m_obj.group(0)
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return (parsed, model, dur_ms)
        except Exception:
            pass
        return (None, model, round((time.perf_counter() - t0) * 1000))

    def run_architecture_pipeline_test(self) -> dict[str, Any]:
        """Runs a live 3-stage verification of Small Router/Search -> Main Reasoning -> Vision & VRAM Co-Residency."""
        with self.lock:
            if self.architecture_test_state.get("running"):
                return dict(self.architecture_test_state)
            self.architecture_test_state = {
                "running": True,
                "ok": None,
                "tested_at": utc_now_iso(),
                "summary_zh": "正在执行三层模型组织架构全链路实测…",
                "summary_en": "Running 3-tier model architecture pipeline test…",
                "stages": [],
            }
            snap = dict(self.architecture_test_state)

        def _worker() -> None:
            org = self.get_model_architecture(cached=False)
            roles = org.get("roles") or {}
            router_m = (roles.get("router_search") or {}).get("model")
            main_m = (roles.get("main_reasoning") or {}).get("model")
            vision_m = (roles.get("vision") or {}).get("model")
            vb = org.get("vram_budget") or {}
            stages: list[dict[str, Any]] = []

            # Stage 1: Small Router / Search Model JSON routing & keyword extraction
            s1_ok = False
            s1_note_zh = "未检出可用的小模型"
            s1_ms = 0
            if router_m:
                sys_p = (
                    "你是 RTX 工作站的检索与调度小模型。请仅输出严格 JSON："
                    "{\"intent\":\"media_search\",\"keywords\":[\"词1\",\"词2\",\"词3\"],\"pull_suggest\":\"\"}。"
                )
                parsed, used_m, ms = self._call_small_router_json(
                    sys_p,
                    "用户想找上个月演讲活动的相机原始视频片段，请提取3个中英文检索关键词。",
                    timeout=45,
                )
                s1_ms = ms
                if parsed and isinstance(parsed.get("keywords"), list) and len(parsed["keywords"]) >= 1:
                    s1_ok = True
                    kws = ", ".join(str(k) for k in parsed["keywords"][:4])
                    s1_note_zh = f"{self._short_model_name(used_m)} 通过 · {ms} ms · [{kws}]"
                else:
                    s1_note_zh = f"{self._short_model_name(router_m)} 未返回有效 JSON（{ms} ms）"
            stages.append(
                {
                    "id": "router_search",
                    "title_zh": "① 小模型检索与调度",
                    "model": router_m,
                    "ok": s1_ok,
                    "latency_ms": s1_ms,
                    "note_zh": s1_note_zh,
                }
            )
            with self.lock:
                self.architecture_test_state["stages"] = list(stages)
                self.architecture_test_state["summary_zh"] = f"1/3 完成，测试主力 {self._short_model_name(main_m)}…"

            # Stage 2: Main Reasoning Model Handoff (while keeping small router co-resident when VRAM fits)
            s2_ok = False
            s2_note_zh = "未检出主力推理模型"
            s2_ms = 0
            if main_m:
                probe = self.run_inference_probe(model_override=main_m)
                s2_ok = probe.get("status") not in ("offline", "error") and probe.get("last_ttft_ms") is not None
                s2_ms = int(probe.get("last_ttft_ms") or 0)
                if s2_ok:
                    s2_note_zh = f"{self._short_model_name(main_m)} 通过 · 首字 {s2_ms} ms · {probe.get('last_tokens_per_sec')} tok/s"
                else:
                    s2_note_zh = f"{self._short_model_name(main_m)} 异常：{probe.get('diagnosis_zh') or '无响应'}"
            stages.append(
                {
                    "id": "main_reasoning",
                    "title_zh": "② 主力推理模型交接",
                    "model": main_m,
                    "ok": s2_ok,
                    "latency_ms": s2_ms,
                    "note_zh": s2_note_zh,
                }
            )
            with self.lock:
                self.architecture_test_state["stages"] = list(stages)
                self.architecture_test_state["summary_zh"] = "2/3 完成，核验视觉与显存余量…"

            # Stage 3: Vision Capability + Co-Residency VRAM Budget Verification
            is_cloud_hybrid = org.get("vram_strategy") == "cloud_hybrid"
            tot_v = float(vb.get("total_gb") or 48.0)
            if is_cloud_hybrid:
                local_used = round(float(vb.get("router_gb") or 0) + 0.4 + float(vb.get("vision_gb") or 0), 1)
                free_v = round(max(0.0, tot_v - local_used), 1)
                s3_ok = bool(vision_m) and local_used <= (tot_v - 4.0)
                s3_note_zh = f"视觉 {self._short_model_name(vision_m)} 就绪 · 云端主力 0G · 本地共占 {local_used}/{tot_v:.0f}G（剩 {free_v}G）"
            else:
                s3_ok = bool(vision_m) and bool(org.get("co_resident_ok"))
                s3_note_zh = (
                    f"视觉 {self._short_model_name(vision_m)} 就绪 · 本地共占 {vb.get('combined_gb', 0)}/{tot_v:.0f}G"
                    + (f"（剩 {vb.get('headroom_gb', 0)}G，可并存）" if org.get("co_resident_ok") else "（按需轮换）")
                )
            stages.append(
                {
                    "id": "vision_co_residency",
                    "title_zh": "③ 视觉就绪与显存并存",
                    "model": vision_m,
                    "ok": s3_ok,
                    "latency_ms": 0,
                    "note_zh": s3_note_zh,
                }
            )

            all_ok = s1_ok and s2_ok and bool(vision_m)
            rm_s = self._short_model_name(router_m)
            mm_s = self._short_model_name(main_m)
            vm_s = self._short_model_name(vision_m)
            summary_zh = (
                f"全链路通过：{rm_s}（{s1_ms}ms）→ {mm_s}（{s2_ms}ms）· 视觉 {vm_s}"
                if all_ok
                else f"联调完成：{sum(1 for x in stages if x['ok'])}/3 通过"
            )
            summary_en = (
                f"Verified: {rm_s} ({s1_ms}ms) -> {mm_s} ({s2_ms}ms) + {vm_s}"
                if all_ok
                else f"Pipeline check: {sum(1 for x in stages if x['ok'])}/3 passed"
            )
            with self.lock:
                self.architecture_test_state = {
                    "running": False,
                    "ok": all_ok,
                    "tested_at": utc_now_iso(),
                    "summary_zh": summary_zh,
                    "summary_en": summary_en,
                    "stages": stages,
                }
                final_snap = dict(self.architecture_test_state)
            self.broker.publish("architecture_test_updated", final_snap)

        threading.Thread(target=_worker, daemon=True, name="spark-arch-test").start()
        return snap

    # ------------------------------------------------------------------
    # Controlled Local Tool Discovery & Dual Stress Test (e.g. 图吧工具箱 / Geekbench / Burn-in)
    # ------------------------------------------------------------------
    def discover_local_tools(self) -> list[dict[str, Any]]:
        if self.cfg.demo:
            return [
                {"id": "tuba", "name": "图吧工具箱", "path": "C:\\图吧工具箱\\图吧工具箱202608\\图吧工具箱2026.exe", "status": "installed", "category": "stress_benchmark"},
                {"id": "geekbench", "name": "Geekbench 7", "path": "C:\\Program Files\\Geekbench 7\\Geekbench 7.exe", "status": "installed", "category": "benchmark"},
                {"id": "builtin_dual_stress", "name": "RTX Spark 无屏双烤压测（88°C 温控保护）", "path": "builtin:dual_stress", "status": "installed", "category": "stress_benchmark"},
            ]

        tools: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        if platform.system() == "Windows":
            # 1. Check 图吧工具箱 installed exe / lnk vs installer
            tuba_candidates = [
                "C:\\图吧工具箱",
                "D:\\图吧工具箱",
                "C:\\Program Files\\图吧工具箱",
                "C:\\Program Files (x86)\\图吧工具箱",
                "C:\\ProgramData\\Microsoft\\Windows\\Start Menu\\Programs",
                os.path.join(Path.home(), "Desktop"),
            ]
            tuba_installed: str | None = None
            for base in tuba_candidates:
                if not os.path.exists(base):
                    continue
                for dirpath, dirnames, filenames in os.walk(base):
                    depth = len(Path(dirpath).relative_to(base).parts) if dirpath != base else 0
                    if depth >= 2:
                        dirnames[:] = []
                    for fn in filenames:
                        low = fn.lower()
                        if ("图吧" in fn or "tuba" in low) and low.endswith((".exe", ".lnk")):
                            if any(k in low for k in ("安装", "setup", "install")):
                                continue
                            full = os.path.join(dirpath, fn)
                            if low.endswith(".exe") or tuba_installed is None:
                                tuba_installed = full
                                if low.endswith(".exe"):
                                    break
                    if tuba_installed and tuba_installed.lower().endswith(".exe"):
                        break
                if tuba_installed and tuba_installed.lower().endswith(".exe"):
                    break

            if tuba_installed:
                seen_ids.add("tuba")
                tools.append({"id": "tuba", "name": "图吧工具箱", "path": tuba_installed, "status": "installed", "category": "stress_benchmark"})

            # 2. Check Geekbench 7
            for gb in ("C:\\Program Files\\Geekbench 7\\Geekbench 7.exe", "C:\\Program Files\\Geekbench 7\\geekbench_aarch64.exe"):
                if os.path.exists(gb) and "geekbench" not in seen_ids:
                    seen_ids.add("geekbench")
                    tools.append({"id": "geekbench", "name": "Geekbench 7", "path": gb, "status": "installed", "category": "benchmark"})

            # 3. Check llama-bench
            models_dir = os.path.join(Path.home(), "models")
            if os.path.isdir(models_dir):
                for dirpath, _, filenames in os.walk(models_dir):
                    for fn in filenames:
                        if fn.lower() == "llama-bench.exe" and "llama_bench" not in seen_ids:
                            seen_ids.add("llama_bench")
                            tools.append({"id": "llama_bench", "name": "llama-bench (GPU 算力测速)", "path": os.path.join(dirpath, fn), "status": "installed", "category": "benchmark"})

        if platform.system() == "Windows":
            # Include built-in safe headless dual stress option only on Windows RTX
            tools.append(
                {
                    "id": "builtin_dual_stress",
                    "name": "RTX Spark 无屏双烤压测（88°C 温控保护）",
                    "path": "builtin:dual_stress",
                    "status": "installed",
                    "category": "stress_benchmark",
                }
            )
        return tools

    def _spawn_cpu_stress_processes(self, duration_sec: int) -> list[subprocess.Popen]:
        """Spawns multi-process CPU stress workers (bypasses Python GIL unlike threads)."""
        worker_count = max(2, min(8, (os.cpu_count() or 4) // 2))
        burn_code = (
            "import math, sys, time\n"
            "dl = time.time() + float(sys.argv[1])\n"
            "x = 1.0001\n"
            "while time.time() < dl:\n"
            "    for _ in range(20000):\n"
            "        x = math.sin(x) * math.cos(x) + 1.0001\n"
        )
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if platform.system() == "Windows" else 0
        procs: list[subprocess.Popen] = []
        for _ in range(worker_count):
            proc = subprocess.Popen(
                [sys.executable, "-c", burn_code, str(max(1, int(duration_sec)))],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=flags,
            )
            procs.append(proc)
        return procs

    @staticmethod
    def _terminate_procs(procs: list[subprocess.Popen]) -> None:
        for p in procs:
            try:
                if p.poll() is None:
                    p.terminate()
            except Exception:
                pass
        for p in procs:
            try:
                if p.poll() is None:
                    p.wait(timeout=1.5)
            except Exception:
                try:
                    p.kill()
                    p.wait(timeout=1.0)
                except Exception:
                    pass

    def _stop_local_stress_workers(self) -> bool:
        """Stops in-process stress event and terminates spawned CPU worker subprocesses."""
        with self.lock:
            had_active = bool(self.stress_state.get("active") or self._stress_procs)
            ev = self._stress_stop_event
            self._stress_stop_event = None
            procs = list(self._stress_procs)
            self._stress_procs = []
        if ev is not None:
            ev.set()
        if procs:
            self._terminate_procs(procs)
        return had_active

    def launch_local_tool(self, tool_id: str, duration_sec: int = 120, task_id: str | None = None) -> dict[str, Any]:
        caps = self.current_capabilities()
        cap_key = "dual_stress" if tool_id == "builtin_dual_stress" else "tool_launch"
        cap = caps[cap_key]
        if not cap["available"]:
            return {
                "ok": False,
                "status": "blocked",
                "message_zh": cap["reason_zh"],
                "message_en": cap["reason_en"],
            }

        tools = self.discover_local_tools()
        tool = next((t for t in tools if t["id"] == tool_id), None)
        if not tool:
            return {"ok": False, "status": "failed", "message_zh": f"未在 RTX 上找到工具：{tool_id}", "message_en": f"Tool not found on RTX: {tool_id}"}

        if self.cfg.demo:
            with self.lock:
                self.stress_state.update(
                    {
                        "active": True,
                        "phase": "verified",
                        "mode": tool_id,
                        "target_name": tool["name"],
                        "started_at": utc_now_iso(),
                        "pids": [40210],
                        "verify_note_zh": f"[演示] {tool['name']} 已运行",
                        "verify_note_en": f"[Demo] {tool['name']} running",
                        "last_error": None,
                    }
                )
            return {
                "ok": True,
                "status": "completed",
                "phase": "verified",
                "tool": tool,
                "pid": 40210,
                "message_zh": f"[演示] 已启动 {tool['name']}（PID 40210），可随时说「停止双烤」或「关闭 {tool['name']}」。",
                "message_en": f"[Demo] Launched {tool['name']} (PID 40210).",
            }

        if tool_id == "builtin_dual_stress":
            return self._start_builtin_dual_stress(duration_sec=max(15, min(300, duration_sec)), task_id=task_id)

        if platform.system() != "Windows":
            return {"ok": False, "status": "blocked", "message_zh": cap["reason_zh"], "message_en": cap["reason_en"]}

        exe_path = tool["path"]
        work_dir = os.path.dirname(exe_path) or str(Path.home())
        try:
            pid = 0
            if exe_path.lower().endswith(".lnk"):
                os.startfile(exe_path)  # type: ignore[attr-defined]
                phase = "starting"
            else:
                flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                proc = subprocess.Popen(
                    [exe_path],
                    cwd=work_dir,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=flags,
                )
                pid = int(proc.pid or 0)
                # Verify process does not exit immediately after launch
                time.sleep(0.3)
                rc = proc.poll()
                if rc is not None:
                    err_zh = f"启动 {tool['name']} 失败：进程启动后立即退出（exit {rc}）"
                    err_en = f"Launch {tool['name']} failed: process exited immediately (exit {rc})"
                    with self.lock:
                        self.stress_state.update(
                            {
                                "active": False,
                                "phase": "failed",
                                "mode": tool_id,
                                "target_name": tool["name"],
                                "pids": [],
                                "verify_note_zh": err_zh,
                                "verify_note_en": err_en,
                                "last_error": err_zh,
                            }
                        )
                    self.broker.publish("stress_updated", dict(self.stress_state))
                    return {
                        "ok": False,
                        "status": "failed",
                        "phase": "failed",
                        "tool": tool,
                        "pid": pid,
                        "exit_code": rc,
                        "message_zh": err_zh,
                        "message_en": err_en,
                    }
                phase = "verified"

            with self.lock:
                self.stress_state.update(
                    {
                        "active": True,
                        "phase": phase,
                        "mode": tool_id,
                        "target_name": tool["name"],
                        "started_at": utc_now_iso(),
                        "pids": [pid] if pid else [],
                        "verify_note_zh": f"已启动 {tool['name']}" + (f"（PID {pid} 存活）" if pid else "（快捷方式已调用）"),
                        "verify_note_en": f"Launched {tool['name']}" + (f" (PID {pid} alive)" if pid else " (shortcut invoked)"),
                        "last_error": None,
                    }
                )
            self.broker.publish("stress_updated", dict(self.stress_state))
            extra_hint = (
                "（若当前无显示器锁屏看不到界面，也可直接说「启动无屏双烤」运行带 88°C 温控保护的 GPU+CPU 压测，或说「关闭图吧工具箱」随时结束。）"
                if tool_id == "tuba"
                else "（可随时说「停止」结束。）"
            )
            return {
                "ok": True,
                "status": "completed",
                "phase": phase,
                "tool": tool,
                "pid": pid,
                "message_zh": f"已启动 {tool['name']}（PID {pid} · {exe_path}）{extra_hint}",
                "message_en": f"Launched {tool['name']} (PID {pid})",
            }
        except OSError as exc:
            # WinError 740 = executable manifest requires UAC elevation (cannot be clicked headlessly)
            if getattr(exc, "winerror", None) == 740 and tool_id == "tuba":
                fallback = self._start_builtin_dual_stress(
                    duration_sec=max(15, min(300, duration_sec)),
                    task_id=task_id,
                )
                fb_ok = bool(fallback.get("ok"))
                fb_status = str(fallback.get("status") or ("running" if fb_ok else "failed"))
                prefix_zh = f"检测到 {tool['name']}（{os.path.basename(exe_path)}）要求 Windows 管理员 UAC 弹窗确认，无屏状态下无法自动点击授权；"
                prefix_en = f"{tool['name']} requires UAC elevation; "
                return {
                    "ok": fb_ok,
                    "status": fb_status,
                    "phase": fallback.get("phase"),
                    "tool": tool,
                    "fallback": "builtin_dual_stress",
                    "message_zh": (
                        prefix_zh + f"已切换启动「RTX Spark 无屏双烤压测」：{fallback.get('message_zh', '')}"
                        if fb_ok
                        else prefix_zh + f"尝试切换无屏双烤也失败：{fallback.get('message_zh', '')}"
                    ),
                    "message_en": prefix_en + str(fallback.get("message_en") or ""),
                }
            return {"ok": False, "status": "failed", "message_zh": f"启动 {tool['name']} 失败：{exc}", "message_en": f"Launch failed: {exc}"}
        except Exception as exc:
            return {"ok": False, "status": "failed", "message_zh": f"启动 {tool['name']} 异常：{exc}", "message_en": f"Launch error: {exc}"}

    def _start_builtin_dual_stress(self, duration_sec: int = 120, task_id: str | None = None) -> dict[str, Any]:
        """Controlled GPU (Ollama/llama-bench) + multi-process CPU dual stress with load verification & 88°C cutoff."""
        cap = self.current_capabilities()["dual_stress"]
        if not cap["available"]:
            return {
                "ok": False,
                "status": "blocked",
                "message_zh": cap["reason_zh"],
                "message_en": cap["reason_en"],
            }

        self._stop_local_stress_workers()

        # Check available GPU workload source BEFORE spawning any load (never spin idle)
        inv = self.get_inventory()
        all_models = (inv.get("windows") or []) + (inv.get("wsl") or [])
        ollama_models = [m["name"] for m in all_models if m.get("backend") == "ollama" and m.get("runnable")]
        stress_model = next((n for n in ollama_models if "7b" in n.lower()), ollama_models[0] if ollama_models else None)

        llama_bench_path: str | None = None
        gguf_path: str | None = None
        if not stress_model:
            lb_tool = next((t for t in self.discover_local_tools() if t["id"] == "llama_bench"), None)
            gguf_entry = next((m for m in all_models if m.get("backend") == "llama_cpp" and m.get("runnable") and m.get("path")), None)
            if lb_tool and gguf_entry:
                llama_bench_path = str(lb_tool["path"])
                gguf_path = str(gguf_entry["path"])

        if not stress_model and not (llama_bench_path and gguf_path):
            err_zh = "无法启动双烤：未检测到可用的 GPU 负载源（本地无可运行的 Ollama 模型或 llama-bench）"
            err_en = "Cannot start dual stress: no runnable GPU workload source (Ollama model or llama-bench) found"
            with self.lock:
                self.stress_state.update(
                    {
                        "active": False,
                        "phase": "failed",
                        "mode": "builtin_dual_stress",
                        "target_name": "RTX Spark 无屏双烤压测",
                        "pids": [],
                        "verify_note_zh": err_zh,
                        "verify_note_en": err_en,
                        "last_error": err_zh,
                    }
                )
            self.broker.publish("stress_updated", dict(self.stress_state))
            return {
                "ok": False,
                "status": "failed",
                "phase": "failed",
                "message_zh": err_zh,
                "message_en": err_en,
            }

        # Sample baseline telemetry before starting load
        try:
            baseline = self.collect_sample() or {}
        except Exception:
            baseline = {}
        baseline_gpu = safe_float(baseline.get("gpu_util"))
        baseline_power = safe_float(baseline.get("power_w"))

        # Spawn multi-process CPU stress workers
        try:
            cpu_procs = self._spawn_cpu_stress_processes(duration_sec)
        except Exception as exc:
            err_zh = f"无法启动 CPU 多进程压测：{exc}"
            err_en = f"Failed to spawn CPU stress processes: {exc}"
            with self.lock:
                self.stress_state.update(
                    {
                        "active": False,
                        "phase": "failed",
                        "mode": "builtin_dual_stress",
                        "target_name": "RTX Spark 无屏双烤压测",
                        "pids": [],
                        "verify_note_zh": err_zh,
                        "verify_note_en": err_en,
                        "last_error": err_zh,
                    }
                )
            self.broker.publish("stress_updated", dict(self.stress_state))
            return {"ok": False, "status": "failed", "phase": "failed", "message_zh": err_zh, "message_en": err_en}

        stop_ev = threading.Event()
        max_temp = 88.0
        verify_timeout = max(0.1, float(self.cfg.stress_verify_timeout_sec))
        poll_sec = min(1.5, max(0.05, verify_timeout / 4.0))
        pids = [int(p.pid) for p in cpu_procs if p.pid]

        start_note_zh = f"已发出双烤指令，正在 {verify_timeout:g} 秒内核验 GPU 负载上升（最长 {duration_sec} 秒，{max_temp:.0f}°C 自动熔断）。"
        start_note_en = f"Dual stress started; verifying GPU load within {verify_timeout:g}s (max {duration_sec}s, {max_temp:.0f}°C cutoff)."

        with self.lock:
            self._stress_stop_event = stop_ev
            self._stress_procs = list(cpu_procs)
            self.stress_state = {
                "active": True,
                "phase": "starting",
                "mode": "builtin_dual_stress",
                "target_name": "RTX Spark 无屏双烤压测",
                "started_at": utc_now_iso(),
                "pids": pids,
                "max_temp_c": max_temp,
                "baseline_gpu_util": baseline_gpu,
                "baseline_power_w": baseline_power,
                "verify_note_zh": start_note_zh,
                "verify_note_en": start_note_en,
                "last_error": None,
            }
        self.broker.publish("stress_updated", dict(self.stress_state))

        gpu_err_state: dict[str, Any] = {"consecutive": 0, "last_error": None}
        gpu_err_lock = threading.Lock()
        deadline = time.time() + duration_sec

        def _update_stress_task(status: str, note_zh: str, note_en: str, exit_code: int) -> None:
            if not task_id:
                return
            snap = None
            with self.lock:
                t = self.tasks.get(task_id)
                if not t or t.get("status") == "cancelled":
                    return
                t["status"] = status
                t["step_index"] = t["step_total"] if status == "completed" else 1
                t["reply"] = note_zh
                t["reply_model"] = "rtx-exec"
                t["step_label_zh"] = note_zh
                t["step_label_en"] = note_en
                if "command_plan" in t:
                    t["command_plan"]["execution"].update(
                        {"status": status, "exit_code": exit_code, "output": note_zh}
                    )
                t["updated_at"] = utc_now_iso()
                self._save_task(t)
                snap = dict(t)
            self.append_chat_memory("assistant", note_zh, model_name="rtx-exec")
            if snap:
                self.broker.publish("task_updated", snap)

        def _gpu_burn() -> None:
            while not stop_ev.is_set() and time.time() < deadline:
                try:
                    if stress_model:
                        body = json.dumps(
                            {
                                "model": stress_model,
                                "prompt": "Write a detailed technical analysis of GPU thermal throttling and power delivery in 120 words.",
                                "stream": False,
                                "keep_alive": "2m",
                                "options": {"num_predict": 140, "temperature": 0.2},
                            }
                        ).encode("utf-8")
                        req = urllib.request.Request(
                            f"{self.cfg.ollama_url.rstrip('/')}/api/generate",
                            data=body,
                            headers={"Content-Type": "application/json"},
                            method="POST",
                        )
                        with _local_urlopen(req, timeout=min(25, max(2, duration_sec))):
                            pass
                    elif llama_bench_path and gguf_path:
                        proc = subprocess.run(
                            [llama_bench_path, "-m", gguf_path, "-p", "256", "-n", "128", "-r", "1"],
                            stdin=subprocess.DEVNULL,
                            capture_output=True,
                            text=True,
                            timeout=min(30, max(3, duration_sec)),
                        )
                        if proc.returncode != 0:
                            raise RuntimeError(f"llama-bench exit {proc.returncode}")
                    with gpu_err_lock:
                        gpu_err_state["consecutive"] = 0
                except Exception as exc:
                    with gpu_err_lock:
                        gpu_err_state["consecutive"] += 1
                        gpu_err_state["last_error"] = str(exc)[:140]
                    stop_ev.wait(min(1.0, poll_sec))

        def _stress_watchdog() -> None:
            verify_deadline = time.time() + verify_timeout
            verified = False
            thermal_triggered = False
            thermal_temp: float | None = None
            fail_reason_zh: str | None = None
            fail_reason_en: str | None = None
            last_gpu: float | None = baseline_gpu
            last_power: float | None = baseline_power

            util_threshold = max(35.0, (baseline_gpu if baseline_gpu is not None else 0.0) + 25.0)
            power_threshold = max(60.0, (baseline_power if baseline_power is not None else 0.0) + 30.0)

            while not stop_ev.is_set() and time.time() < deadline:
                if stop_ev.wait(poll_sec):
                    break
                try:
                    sample = self.collect_sample() or {}
                except Exception:
                    sample = {}

                temp_c = safe_float(sample.get("temp_c"))
                gpu_util = safe_float(sample.get("gpu_util"))
                power_w = safe_float(sample.get("power_w"))
                if gpu_util is not None:
                    last_gpu = gpu_util
                if power_w is not None:
                    last_power = power_w

                # Hard 88°C thermal cutoff (active both during starting and verified)
                if temp_c is not None and temp_c >= max_temp:
                    thermal_triggered = True
                    thermal_temp = temp_c
                    self.add_notification(
                        level="alert",
                        kind="thermal_cutoff",
                        title_zh=f"双烤温控熔断（{temp_c:.0f}°C）",
                        title_en=f"Stress thermal cutoff ({temp_c:.0f}°C)",
                        body_zh=f"GPU 温度达到安全阈值 {max_temp:.0f}°C，已自动停止双烤压测。",
                        body_en=f"GPU reached {max_temp:.0f}°C safety limit; dual stress stopped automatically.",
                    )
                    break

                if not verified:
                    util_ok = gpu_util is not None and gpu_util >= util_threshold
                    power_ok = power_w is not None and power_w >= power_threshold
                    if util_ok or power_ok:
                        verified = True
                        note_zh = (
                            f"双烤负载已核验生效（GPU {gpu_util if gpu_util is not None else '?'}% · "
                            f"{power_w if power_w is not None else '?'} W · "
                            f"{temp_c if temp_c is not None else '?'}°C，88°C 温控保护运行中）。"
                        )
                        note_en = (
                            f"Dual stress verified (GPU {gpu_util if gpu_util is not None else '?'}% · "
                            f"{power_w if power_w is not None else '?'} W · "
                            f"{temp_c if temp_c is not None else '?'}°C; 88°C cutoff active)."
                        )
                        with self.lock:
                            if self._stress_stop_event is stop_ev:
                                self.stress_state["phase"] = "verified"
                                self.stress_state["verify_note_zh"] = note_zh
                                self.stress_state["verify_note_en"] = note_en
                                self.stress_state["last_error"] = None
                        self.broker.publish("stress_updated", dict(self.stress_state))
                        _update_stress_task("completed", note_zh, note_en, exit_code=0)
                    else:
                        with gpu_err_lock:
                            consec = gpu_err_state["consecutive"]
                            last_err = gpu_err_state["last_error"]
                        if consec >= 3:
                            fail_reason_zh = f"双烤核验失败：GPU 负载请求连续出错（{last_err}），已停止所有压测负载。"
                            fail_reason_en = f"Dual stress failed: GPU workload errored repeatedly ({last_err}); all workers stopped."
                            break
                        if time.time() >= verify_deadline:
                            err_part = f"（最近错误：{last_err}）" if last_err else ""
                            fail_reason_zh = (
                                f"双烤核验失败：{verify_timeout:g} 秒内 GPU 利用率/功耗未明显上升"
                                f"（当前 GPU {last_gpu if last_gpu is not None else '未知'}% · "
                                f"{last_power if last_power is not None else '未知'} W）{err_part}，已停止所有压测负载。"
                            )
                            fail_reason_en = (
                                f"Dual stress verification failed: GPU util/power did not rise within {verify_timeout:g}s; "
                                "all workers stopped."
                            )
                            break

            stop_ev.set()
            self._terminate_procs(cpu_procs)
            with self.lock:
                is_current = self._stress_stop_event is stop_ev
                if is_current:
                    self._stress_stop_event = None
                    self._stress_procs = []
                    self.stress_state["active"] = False
                    self.stress_state["pids"] = []
                    if fail_reason_zh:
                        self.stress_state["phase"] = "failed"
                        self.stress_state["verify_note_zh"] = fail_reason_zh
                        self.stress_state["verify_note_en"] = fail_reason_en or fail_reason_zh
                        self.stress_state["last_error"] = fail_reason_zh
                    elif thermal_triggered:
                        t_zh = f"GPU 温度达到 {thermal_temp:.0f}°C 熔断阈值，已自动停止双烤压测。"
                        t_en = f"GPU reached {thermal_temp:.0f}°C thermal cutoff; dual stress stopped."
                        self.stress_state["phase"] = "stopped"
                        self.stress_state["verify_note_zh"] = t_zh
                        self.stress_state["verify_note_en"] = t_en
                    elif self.stress_state.get("phase") != "failed":
                        self.stress_state["phase"] = "stopped"
                snap = dict(self.stress_state)

            if fail_reason_zh:
                self.add_notification(
                    level="alert",
                    kind="stress_failed",
                    title_zh="无屏双烤核验失败",
                    title_en="Dual stress verification failed",
                    body_zh=fail_reason_zh,
                    body_en=fail_reason_en or fail_reason_zh,
                )
                _update_stress_task("failed", fail_reason_zh, fail_reason_en or fail_reason_zh, exit_code=1)
            elif thermal_triggered and not verified:
                t_zh = f"GPU 温度达到 {thermal_temp:.0f}°C 熔断阈值，已自动停止双烤压测。"
                t_en = f"GPU reached {thermal_temp:.0f}°C thermal cutoff; dual stress stopped."
                _update_stress_task("failed", t_zh, t_en, exit_code=1)

            self.broker.publish("stress_updated", snap)

        threading.Thread(target=_gpu_burn, daemon=True, name="spark-dual-stress-gpu").start()
        threading.Thread(target=_stress_watchdog, daemon=True, name="spark-dual-stress").start()
        return {
            "ok": True,
            "status": "running",
            "phase": "starting",
            "message_zh": start_note_zh,
            "message_en": start_note_en,
        }

    def stop_stress_or_tool(self) -> dict[str, Any]:
        caps = self.current_capabilities()
        had_local = self._stop_local_stress_workers()
        stopped_items: list[str] = []
        with self.lock:
            pids = list(self.stress_state.get("pids") or [])
            target_name = self.stress_state.get("target_name")
            was_active = bool(self.stress_state.get("active") or had_local or pids)
            self.stress_state["active"] = False
            self.stress_state["pids"] = []
            if was_active:
                self.stress_state["phase"] = "stopped"

        if not self.cfg.demo and platform.system() != "Windows" and not was_active:
            cap = caps["dual_stress"]
            return {
                "ok": False,
                "status": "blocked",
                "message_zh": cap["reason_zh"],
                "message_en": cap["reason_en"],
            }

        if platform.system() == "Windows" and not self.cfg.demo:
            ps = (
                "$names = @('*图吧*','*FurMark*','*Prime95*','*llama-bench*'); "
                "$killed = @(); "
                "foreach ($n in $names) { "
                "  Get-Process -Name $n -ErrorAction SilentlyContinue | ForEach-Object { "
                "    $killed += \"$($_.Name)($($_.Id))\"; Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue "
                "  } "
                "}; "
                f"$extra = @({','.join(str(p) for p in pids if p > 0)}); "
                "foreach ($id in $extra) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue }; "
                "Write-Output ($killed -join ', ')"
            )
            try:
                proc = subprocess.run(
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=8,
                )
                out = (proc.stdout or "").strip()
                if out:
                    stopped_items.append(out)
            except Exception:
                pass

        with self.lock:
            snap = dict(self.stress_state)
        self.broker.publish("stress_updated", snap)
        detail = f"（已结束：{', '.join(stopped_items)}）" if stopped_items else (f"（已停止 {target_name}）" if target_name else "")
        return {
            "ok": True,
            "status": "completed",
            "message_zh": f"已停止双烤与受控工具进程{detail}，GPU 将回落至待命状态。",
            "message_en": "Stopped stress test & managed tools.",
        }

    # ------------------------------------------------------------------
    # On-Demand Token / TTFT Probe (Supports both Ollama & llama.cpp GGUF)
    # ------------------------------------------------------------------
    def _probe_inference_via_ssh(self, model: str, *, model_overridden: bool = False) -> dict[str, Any]:
        """Probes RTX local Ollama (http://127.0.0.1:11434) over the dedicated SSH execution channel."""
        assert self.ssh_exec_ch is not None
        clean_model = str(model or "").strip()
        if not clean_model or not _SSH_PROBE_MODEL_RE.match(clean_model):
            dz = "拒绝测速：模型名称包含不允许的字符（仅允许 [A-Za-z0-9._:/@+-]）"
            de = "Refused to probe: model name contains disallowed characters (allowed: [A-Za-z0-9._:/@+-])"
            with self.lock:
                self.inference.update(
                    {
                        "last_probe_at": utc_now_iso(),
                        "last_probe_mode": "on_demand",
                        "probe_via": "ssh_exec",
                        "status": "error",
                        "error_kind": "invalid_model",
                        "diagnosis_zh": dz,
                        "diagnosis_en": de,
                        "recommendation_zh": "请使用仅包含字母、数字及 ._:/@+- 的合法模型名后重试。",
                        "recommendation_en": "Provide a valid model identifier containing only [A-Za-z0-9._:/@+-].",
                    }
                )
                result = dict(self.inference)
            self.broker.publish("inference_probe", result)
            return result

        quoted_model = ps_single_quote(clean_model)
        override_flag = "$true" if model_overridden else "$false"
        ps = (
            "$ErrorActionPreference = 'Stop'; "
            f"$reqModel = {quoted_model}; "
            f"$override = {override_flag}; "
            "if (-not $override) { "
            "  try { "
            "    $tags = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -Method Get -TimeoutSec 5; "
            "    $names = @($tags.models | ForEach-Object { $_.name } | Where-Object { $_ }); "
            "    if ($names.Count -gt 0 -and ($names -notcontains $reqModel)) { $reqModel = [string]$names[0] } "
            "  } catch {} "
            "}; "
            "$payload = ([ordered]@{ "
            "  model = $reqModel; "
            "  prompt = 'Reply with OK.'; "
            "  stream = $false; "
            "  keep_alive = '5m'; "
            "  options = [ordered]@{ num_predict = 12; temperature = 0 } "
            "} | ConvertTo-Json -Compress); "
            "$sw = [System.Diagnostics.Stopwatch]::StartNew(); "
            "$resp = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/generate' -Method Post -ContentType 'application/json' -Body $payload -TimeoutSec 45; "
            "$sw.Stop(); "
            "$evalCount = if ($resp.eval_count) { [int]$resp.eval_count } else { 1 }; "
            "$evalNs = if ($resp.eval_duration) { [double]$resp.eval_duration } else { 0.0 }; "
            "$loadNs = if ($resp.load_duration) { [double]$resp.load_duration } else { 0.0 }; "
            "$promptNs = if ($resp.prompt_eval_duration) { [double]$resp.prompt_eval_duration } else { 0.0 }; "
            "$ttftMs = if (($loadNs + $promptNs) -gt 0) { [int][math]::Round(($loadNs + $promptNs) / 1000000.0) } else { [int]$sw.ElapsedMilliseconds }; "
            "$tps = if ($evalNs -gt 0) { [math]::Round($evalCount / ($evalNs / 1000000000.0), 1) } else { [math]::Round($evalCount / [math]::Max(0.05, $sw.Elapsed.TotalSeconds), 1) }; "
            "[ordered]@{ ok = $true; model = $reqModel; ttft_ms = $ttftMs; tokens_per_sec = $tps; elapsed_ms = [int]$sw.ElapsedMilliseconds } | ConvertTo-Json -Compress"
        )
        obj, res = self.ssh_exec_ch.run_powershell_json(ps, timeout=50)
        if res.ok and isinstance(obj, dict) and obj.get("ttft_ms") is not None:
            probed_model = str(obj.get("model") or model)
            ttft_ms = int(round(float(obj["ttft_ms"])))
            tps = round(float(obj.get("tokens_per_sec") or 0.0), 1)
            with self.lock:
                eval_res = self._record_model_run(probed_model, ttft_ms=ttft_ms, tps=tps)
                self.inference.update(
                    {
                        "last_probe_at": utc_now_iso(),
                        "last_probe_mode": "on_demand",
                        "probe_via": "ssh_exec",
                        "error_kind": None,
                        **eval_res,
                    }
                )
                result = dict(self.inference)
            self.broker.publish("inference_probe", result)
            return result

        detail = ""
        if isinstance(obj, dict) and obj.get("error"):
            detail = str(obj["error"])[:140]
        elif res.stderr.strip():
            detail = res.stderr.strip()[:140]
        if res.error_kind and res.error_kind != "exec_failed" and res.hint_zh:
            dz = res.hint_zh
            de = res.hint_en or res.hint_zh
        else:
            suffix = f"：{detail}" if detail else ""
            dz = f"经 SSH 测速 RTX 本机 Ollama 失败（{model}）{suffix}"
            de = f"SSH probe of RTX local Ollama failed ({model})" + (f": {detail}" if detail else "")
        with self.lock:
            self.inference.update(
                {
                    "last_probe_at": utc_now_iso(),
                    "last_probe_mode": "on_demand",
                    "probe_via": "ssh_exec",
                    "status": "offline",
                    "error_kind": res.error_kind,
                    "diagnosis_zh": dz,
                    "diagnosis_en": de,
                    "recommendation_zh": "请确认 RTX 本机 Ollama 正在监听 127.0.0.1:11434，且 SSH 执行通道可达。",
                    "recommendation_en": "Ensure Ollama is listening on 127.0.0.1:11434 on RTX and SSH exec channel is reachable.",
                }
            )
            result = dict(self.inference)
        self.broker.publish("inference_probe", result)
        return result

    def run_inference_probe(self, model_override: str | None = None) -> dict[str, Any]:
        target_model = model_override or self.resolve_target_model()
        if self.cfg.demo:
            time.sleep(0.12)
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

        probe_cap = self.current_capabilities()["inference_probe"]
        if not probe_cap["available"]:
            with self.lock:
                self.inference.update(
                    {
                        "last_probe_at": utc_now_iso(),
                        "last_probe_mode": "on_demand",
                        "status": "blocked",
                        "diagnosis_zh": probe_cap["reason_zh"],
                        "diagnosis_en": probe_cap["reason_en"],
                    }
                )
                result = dict(self.inference)
            self.broker.publish("inference_probe", result)
            return result

        entry = self._find_model_entry(target_model)
        backend = str((entry or {}).get("backend") or "ollama")
        model = str((entry or {}).get("name") or target_model)

        if backend != "cloud_api" and probe_cap.get("via") == "ssh_exec" and self.ssh_exec_ch is not None:
            return self._probe_inference_via_ssh(model, model_overridden=bool(model_override))

        self._refresh_passive_inference_real()
        t0 = time.perf_counter()
        ttft_ms = None
        token_count = 0
        tps: float | None = None
        try:
            if backend == "cloud_api" and entry:
                gw = self._resolve_cloud_gateway()
                if not gw:
                    raise RuntimeError("cloud gateway not configured")
                site, api_key = gw
                cloud_id = str(entry.get("cloud_model_id") or model.removeprefix("cloud:"))
                t0 = time.perf_counter()
                body = json.dumps(
                    {
                        "model": cloud_id,
                        "messages": [{"role": "user", "content": "Reply with OK."}],
                        "stream": True,
                        "max_tokens": 12,
                        "temperature": 0,
                    }
                ).encode("utf-8")
                req = urllib.request.Request(
                    f"{site}/v1/chat/completions",
                    data=body,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {api_key}",
                        "User-Agent": f"RTXSpark/{VERSION}",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=30) as resp:
                    for raw_line in resp:
                        line = raw_line.decode("utf-8", errors="ignore").strip()
                        if not line.startswith("data:"):
                            continue
                        data_part = line[5:].strip()
                        if data_part == "[DONE]":
                            break
                        chunk = json.loads(data_part)
                        delta = ((chunk.get("choices") or [{}])[0].get("delta") or {})
                        if delta.get("content") or delta.get("reasoning_content"):
                            if ttft_ms is None:
                                ttft_ms = round((time.perf_counter() - t0) * 1000)
                            token_count += 1
            elif backend == "llama_cpp" and entry:
                llama_url = self._ensure_llama_server(entry)
                t0 = time.perf_counter()
                body = json.dumps(
                    {
                        "model": model,
                        "messages": [{"role": "user", "content": "Reply with OK."}],
                        "stream": True,
                        "max_tokens": 12,
                        "temperature": 0,
                    }
                ).encode("utf-8")
                req = urllib.request.Request(
                    f"{llama_url}/v1/chat/completions",
                    data=body,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with _local_urlopen(req, timeout=60) as resp:
                    for raw_line in resp:
                        line = raw_line.decode("utf-8", errors="ignore").strip()
                        if not line.startswith("data:"):
                            continue
                        data_part = line[5:].strip()
                        if data_part == "[DONE]":
                            break
                        chunk = json.loads(data_part)
                        delta = ((chunk.get("choices") or [{}])[0].get("delta") or {})
                        if delta.get("content") or delta.get("reasoning_content"):
                            if ttft_ms is None:
                                ttft_ms = round((time.perf_counter() - t0) * 1000)
                            token_count += 1
                        timings = chunk.get("timings") or {}
                        if timings.get("predicted_per_second"):
                            tps = round(float(timings["predicted_per_second"]), 1)
            else:
                size_gb = float((entry or {}).get("size_gb") or 99.0)
                if size_gb >= 10.0:
                    self._stop_llama_server()
                probe_opts: dict[str, Any] = {"num_predict": 12, "temperature": 0}
                if size_gb <= 6.0:
                    probe_opts["num_ctx"] = 4096
                body = json.dumps(
                    {
                        "model": model,
                        "prompt": "Reply with OK.",
                        "stream": True,
                        "keep_alive": "15m" if size_gb <= 6.0 else "5m",
                        "options": probe_opts,
                    }
                ).encode("utf-8")
                req = urllib.request.Request(
                    f"{self.cfg.ollama_url.rstrip('/')}/api/generate",
                    data=body,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with _local_urlopen(req, timeout=60) as resp:
                    for raw_line in resp:
                        if not raw_line.strip():
                            continue
                        chunk = json.loads(raw_line.decode("utf-8"))
                        if chunk.get("response") or chunk.get("thinking"):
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
            tps = tps if tps is not None else round(max(1, token_count) / max(0.05, (elapsed_ms - ttft_ms) / 1000.0), 1)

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
                if self.cfg.ssh_monitor_target and "127.0.0.1" in self.cfg.ollama_url:
                    dz = "当前为只读 SSH 桥接模式，未直连 RTX Ollama 端口"
                    de = "Read-only SSH bridge mode; RTX Ollama port not directly exposed"
                    rz = "硬件、显存与进程已实时在线；如需远程首字测速，请在 RTX 端启动服务或开放内网 Ollama。"
                    re_msg = "Hardware/VRAM/process monitoring is live; run daemon on RTX for remote TTFT probes."
                else:
                    dz = f"本地推理端点未响应（{model} · {type(exc).__name__}）"
                    de = f"Local inference endpoint unreachable ({model} · {type(exc).__name__})"
                    rz = "请确认 Ollama 或 llama-server 可正常启动，或切换其他已装模型。"
                    re_msg = "Ensure Ollama or llama-server is available on RTX."
                self.inference.update(
                    {
                        "last_probe_at": utc_now_iso(),
                        "last_probe_mode": "on_demand",
                        "status": "offline",
                        "diagnosis_zh": dz,
                        "diagnosis_en": de,
                        "recommendation_zh": rz,
                        "recommendation_en": re_msg,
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
                svc = self._apply_todesk_state(enabled=True, client=tool)
                req["decided_at"] = now_dt.isoformat(timespec="seconds")
                req["service_applied"] = svc["applied"]
                req["service_returncode"] = svc["returncode"]
                req["service_message_zh"] = svc["message_zh"]
                req["service_message_en"] = svc["message_en"]
                if svc["ok"]:
                    req["status"] = "auto_approved"
                    req["auto_approved"] = True
                    req["expires_at"] = (now_dt + datetime.timedelta(minutes=ttl)).isoformat(timespec="seconds")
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
                    req["status"] = "failed"
                    req["auto_approved"] = False
                    req["error"] = svc.get("error")
                    self.access_requests[req["id"]] = req
                    self._save_access_request(req)
                    self.add_notification(
                        level="alert",
                        kind="access_failed",
                        title_zh=f"{tool} 自动放行失败",
                        title_en=f"Auto-approve {tool} failed",
                        body_zh=svc["message_zh"],
                        body_en=svc["message_en"],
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
                req["decided_at"] = now_dt.isoformat(timespec="seconds")
                svc = self._apply_todesk_state(enabled=True, client=req["tool"])
                req["service_applied"] = svc["applied"]
                req["service_returncode"] = svc["returncode"]
                req["service_message_zh"] = svc["message_zh"]
                req["service_message_en"] = svc["message_en"]
                if svc["ok"]:
                    req["status"] = "approved"
                    req["expires_at"] = (now_dt + datetime.timedelta(minutes=ttl)).isoformat(timespec="seconds")
                    req.pop("error", None)
                    self._save_access_request(req)
                    self.add_notification(
                        level="subtle",
                        kind="access_approved",
                        title_zh=f"已放行 {req['tool']}（{ttl} 分钟）",
                        title_en=f"Approved {req['tool']} ({ttl}m)",
                        body_zh=f"{svc['message_zh']}；已放行 {req['requester']}，到期自动收回。",
                        body_en=f"{svc['message_en']}; granted {req['requester_en']} for {ttl}m.",
                    )
                else:
                    req["status"] = "failed"
                    req["expires_at"] = None
                    req["error"] = svc.get("error")
                    self._save_access_request(req)
                    self.add_notification(
                        level="alert",
                        kind="access_failed",
                        title_zh=f"{req['tool']} 放行失败",
                        title_en=f"Failed to approve {req['tool']}",
                        body_zh=svc["message_zh"],
                        body_en=svc["message_en"],
                    )
            elif action == "reject":
                req["status"] = "rejected"
                req["decided_at"] = now_dt.isoformat(timespec="seconds")
                self._save_access_request(req)
                self.broker.publish("access_rejected", req)
            elif action == "revoke":
                req["decided_at"] = now_dt.isoformat(timespec="seconds")
                svc = self._apply_todesk_state(enabled=False, client=None)
                req["service_applied"] = svc["applied"]
                req["service_returncode"] = svc["returncode"]
                req["service_message_zh"] = svc["message_zh"]
                req["service_message_en"] = svc["message_en"]
                if svc["ok"]:
                    req["status"] = "revoked"
                    req.pop("error", None)
                    self._save_access_request(req)
                    self.add_notification(
                        level="subtle",
                        kind="access_revoked",
                        title_zh=f"已收回 {req['tool']} 放行权限",
                        title_en=f"Revoked {req['tool']} access",
                        body_zh=f"已关闭 {req['requester']} 的临时接入通道（{svc['message_zh']}）。",
                        body_en=f"Closed temporary session for {req['requester_en']} ({svc['message_en']}).",
                    )
                else:
                    req["status"] = "failed"
                    req["error"] = svc.get("error")
                    self._save_access_request(req)
                    self.add_notification(
                        level="alert",
                        kind="access_revoke_failed",
                        title_zh=f"{req['tool']} 停止服务失败",
                        title_en=f"Failed to stop {req['tool']} service",
                        body_zh=svc["message_zh"],
                        body_en=svc["message_en"],
                    )
            return dict(req)

    def _apply_todesk_state(self, enabled: bool, client: str | None) -> dict[str, Any]:
        """Applies ToDesk service state and returns the real execution result (never fakes success)."""
        if self.cfg.demo:
            self.virtual_desktop["remote_control_active"] = enabled
            self.virtual_desktop["remote_client"] = client if enabled else None
            self.virtual_desktop["remote_since"] = utc_now_iso() if enabled else None
            self.virtual_desktop["session_state"] = "remote_active" if enabled else "headless_ready"
            res: dict[str, Any] = {
                "ok": True,
                "applied": True,
                "returncode": 0,
                "error": None,
                "message_zh": f"[演示] 已{'启动' if enabled else '停止'} ToDesk 临时放行通道",
                "message_en": f"[Demo] ToDesk access {'enabled' if enabled else 'disabled'}",
            }
            self.virtual_desktop["todesk_service_result"] = res
            return res

        cap = self.current_capabilities()["todesk_service"]
        if not cap["available"]:
            res = {
                "ok": False,
                "applied": False,
                "returncode": None,
                "error": "todesk_control_unavailable",
                "message_zh": cap["reason_zh"],
                "message_en": cap["reason_en"],
            }
            self.virtual_desktop["todesk_service_result"] = res
            return res

        cmd = ["sc.exe", "start" if enabled else "stop", "ToDesk_Service"]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=6)
            rc = proc.returncode
            out = ((proc.stdout or "") + " " + (proc.stderr or "")).strip()
            # Windows sc.exe: 0=ok, 1056=service already running (start), 1062=service not started (stop)
            ok = rc == 0 or (enabled and rc == 1056) or ((not enabled) and rc == 1062)
            if ok:
                # Service startup does not confirm a remote connection.
                self.virtual_desktop["remote_control_active"] = None
                res = {
                    "ok": True,
                    "applied": True,
                    "returncode": rc,
                    "error": None,
                    "message_zh": f"ToDesk_Service 已{'启动' if enabled else '停止'}（exit {rc}）",
                    "message_en": f"ToDesk_Service {'started' if enabled else 'stopped'} (exit {rc})",
                }
            else:
                detail = out[:160] or f"sc.exe exit {rc}"
                admin_hint = (
                    "（权限不足，请以管理员权限运行守护进程）"
                    if rc == 5 or "Access is denied" in out or "拒绝访问" in out
                    else ""
                )
                res = {
                    "ok": False,
                    "applied": False,
                    "returncode": rc,
                    "error": "service_control_failed",
                    "message_zh": f"ToDesk_Service {'启动' if enabled else '停止'}失败（exit {rc}）：{detail}{admin_hint}",
                    "message_en": f"ToDesk_Service {'start' if enabled else 'stop'} failed (exit {rc}): {detail}",
                }
        except Exception as exc:
            res = {
                "ok": False,
                "applied": False,
                "returncode": -1,
                "error": type(exc).__name__,
                "message_zh": f"ToDesk_Service {'启动' if enabled else '停止'}异常：{exc}",
                "message_en": f"ToDesk_Service {'start' if enabled else 'stop'} error: {exc}",
            }
        self.virtual_desktop["todesk_service_result"] = res
        return res

    def _desktop_blocked(self, capability="virtual_desktop"):
        cap = self.current_capabilities()[capability]
        return dict(ok=False, status="blocked", error="needs_rtx_deploy",
                    message_zh=cap["reason_zh"], message_en=cap["reason_en"])

    def prepare_virtual_desktop(self, resolution: str = "1920x1080@60Hz") -> dict[str, Any]:
        started = time.perf_counter()
        if not self.cfg.demo:
            if self._runtime_mode() != "local_windows":
                with self.lock:
                    return dict(self.virtual_desktop, **self._desktop_blocked())
            with self._desktop_lock:
                report = desktop_win.probe_desktop(verify_capture=True)
                frame = report.pop("frame", None)
                self._record_desktop_probe(report, frame)
                shot = self._register_screenshot(frame, started) if frame else None
                with self.lock:
                    snap = dict(self.virtual_desktop, frame=shot)
                if shot and not shot["ok"]:
                    snap.update(shot)
            snap["duration_ms"] = round((time.perf_counter() - started) * 1000)
            self.broker.publish("virtual_desktop_updated", snap)
            return snap

        with self.lock:
            self.virtual_desktop["display_ready"] = True
            self.virtual_desktop["resolution"] = resolution
            if not self.virtual_desktop["remote_control_active"]:
                self.virtual_desktop["session_state"] = "headless_ready"
            self.virtual_desktop["checked_at"] = utc_now_iso()
            snap = dict(self.virtual_desktop)
            snap.update(ok=True, duration_ms=round((time.perf_counter() - started) * 1000))
        self.broker.publish("virtual_desktop_updated", snap)
        return snap

    def capture_virtual_desktop_screenshot(self) -> dict[str, Any]:
        started = time.perf_counter()
        with self._desktop_lock:
            if self.cfg.demo:
                return self._register_screenshot(None, started)
            if self._runtime_mode() != "local_windows":
                return dict(self._desktop_blocked("desktop_screenshot"), url=None, duration_ms=0)
            try:
                frame = desktop_win.capture_frame()
            except desktop_win.DesktopError as exc:
                return dict(self._capture_error(exc), url=None,
                            duration_ms=round((time.perf_counter() - started) * 1000))
            self._record_frame(frame)
            return self._register_screenshot(frame, started)

    def _capture_error(self, exc):
        result = dict(ok=False, status=exc.code, error=exc.code, message_zh=str(exc))
        # A failed refresh must not retain a previous session's readiness.
        report = desktop_win.probe_desktop()
        report.update(result, capture_ready=None if exc.code == "session_unknown" else False)
        report["checks"]["capture"] = {
            "status": "unknown" if exc.code == "session_unknown" else "fail",
            "message_zh": str(exc),
        }
        self._record_desktop_probe(report)
        return result

    def _record_frame(self, frame):
        with self.lock:
            self.virtual_desktop.update(
                ok=True, status="verified", error=None, message_zh="已获取桌面画面",
                display_ready=True, capture_ready=True, input_ready=None,
                frame_id=frame.frame_id, captured_at=frame.captured_at,
                geometry_id=frame.geometry_id, session_id=frame.session_id,
                session_state="active", session_locked=False, checked_at=utc_now_iso(),
                resolution=f"{frame.bounds.width}x{frame.bounds.height}",
                checks={
                    "interactive_session": {"status": "pass", "message_zh": "当前用户会话处于活动状态"},
                    "input_desktop": {"status": "pass", "message_zh": "可以访问当前桌面"},
                    "dpi": {"status": "pass", "message_zh": "已使用物理像素坐标"},
                    "display": {"status": "pass", "message_zh": "检测到有效显示区域"},
                    "capture": {"status": "pass", "message_zh": "已获取桌面画面"},
                    "input_permission": {"status": "unknown", "message_zh": "点击前检查权限"},
                },
            )

    def _register_screenshot(self, frame, t0):
        shot_id = f"shot_{uuid.uuid4().hex[:8]}"
        filename = f"{shot_id}.png"
        out_path = os.path.join(self.screenshots_dir, filename)
        source = "demo_virtual_desktop" if frame is None else "virtual_desktop"
        try:
            if frame is None:
                _generate_demo_desktop_png(out_path)
            else:
                Path(out_path).write_bytes(frame.data)
        except OSError as exc:
            return dict(ok=False, error="save_failed", message_zh="无法保存截图", message_en=str(exc),
                        duration_ms=round((time.perf_counter() - t0) * 1000), url=None)

        duration_ms = round((time.perf_counter() - t0) * 1000)
        size_bytes = os.path.getsize(out_path) if os.path.exists(out_path) else 0
        meta = {
            "ok": True,
            "id": shot_id,
            "filename": filename,
            "path": out_path,
            "url": f"/v1/screenshots/{filename}",
            "resolution": self.virtual_desktop.get("resolution", "1920x1080@60Hz"),
            "source": source,
            "size_bytes": size_bytes,
            "duration_ms": duration_ms,
            "error": None,
            "frame_id": frame.frame_id if frame else shot_id,
            "captured_at": frame.captured_at if frame else utc_now_iso(),
        }
        with self.lock:
            self.screenshots[filename] = meta
            self.virtual_desktop["latest_screenshot"] = {
                "id": shot_id,
                "frame_id": meta["frame_id"],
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

    def capture_live_frame_png(self, max_width: int = 960):
        with self._desktop_lock:
            if self.cfg.demo:
                path = os.path.join(self.screenshots_dir, "demo_live_frame.png")
                _generate_demo_desktop_png(path, width=640, height=360)
                info = dict(frame_id=uuid.uuid4().hex, captured_at=utc_now_iso())
                with self.lock:
                    self.virtual_desktop.update(info)
                return Path(path).read_bytes(), info
            if self._runtime_mode() != "local_windows":
                return None, self._desktop_blocked("desktop_screenshot")
            try:
                frame = desktop_win.capture_frame(max_width=max(320, min(1920, max_width)))
            except desktop_win.DesktopError as exc:
                return None, self._capture_error(exc)
            self._record_frame(frame)
            return frame.data, dict(frame_id=frame.frame_id, captured_at=frame.captured_at)


    def inject_virtual_desktop_input(self, payload: dict[str, Any]) -> dict[str, Any]:
        action = str(payload.get("action") or "").strip().lower()
        allowed_actions = {"click", "double_click", "right_click", "type", "key", "scroll", "wake"}
        if action not in allowed_actions:
            return {"ok": False, "error": "invalid_action", "message_zh": f"不支持的操控动作：{action}", "message_en": f"Unsupported action: {action}"}

        if action in {"type", "key", "scroll", "wake"}:
            return dict(ok=False, status="blocked", error="experimental_action",
                        message_zh="这一版暂不支持，已收进实验功能",
                        message_en="This action is experimental and currently disabled.")
        if self._runtime_mode() not in ("demo", "local_windows"):
            return self._desktop_blocked()
        if not self.cfg.allow_exec and not self.cfg.demo:
            return dict(ok=False, status="blocked", error="exec_disabled",
                        message_zh="未开启受控执行权限（--allow-exec）", message_en="Controlled execution disabled")

        if self.cfg.demo:
            detail_zh = f"[演示] 已向虚拟桌面发送 {action}"
            if action in ("click", "double_click", "right_click"):
                x = float(payload.get("x") or 0.5)
                y = float(payload.get("y") or 0.5)
                detail_zh = f"[演示] 已在虚拟桌面 ({int(x * 100)}%, {int(y * 100)}%) 执行 {action}"
            return {"ok": True, "action": action, "message_zh": detail_zh, "message_en": f"[Demo] Sent {action}"}

        return desktop_win.inject_input(
            {"action": action, "x": payload.get("x"), "y": payload.get("y")},
            expected_frame_id=payload.get("frame_id"),
        )

    def expire_access_grants(self) -> None:
        now_dt = datetime.datetime.now(datetime.timezone.utc)
        with self.lock:
            for req in self.access_requests.values():
                if req["status"] in ("approved", "auto_approved") and req.get("expires_at"):
                    exp = datetime.datetime.fromisoformat(req["expires_at"])
                    if now_dt >= exp:
                        req["status"] = "expired"
                        svc = self._apply_todesk_state(enabled=False, client=None)
                        req["service_applied"] = svc["applied"]
                        req["service_returncode"] = svc["returncode"]
                        req["service_message_zh"] = svc["message_zh"]
                        req["service_message_en"] = svc["message_en"]
                        self._save_access_request(req)
                        if svc["ok"]:
                            self.add_notification(
                                level="subtle",
                                kind="access_expired",
                                title_zh=f"{req['tool']} 临时放行已到期收回",
                                title_en=f"{req['tool']} temporary grant expired",
                                body_zh=f"{req['requester']} 的访问窗口已自动关闭。",
                                body_en=f"Temporary access window for {req['requester_en']} auto-closed.",
                            )
                        else:
                            self.add_notification(
                                level="alert",
                                kind="access_expire_stop_failed",
                                title_zh=f"{req['tool']} 放行已到期，但停止服务失败",
                                title_en=f"{req['tool']} grant expired, but service stop failed",
                                body_zh=svc["message_zh"],
                                body_en=svc["message_en"],
                            )

    # ------------------------------------------------------------------
    # 3-Tier Task Parsing (Rule Template -> Cloud LLM -> Local LLM Fallback)
    # ------------------------------------------------------------------
    @staticmethod
    def _extract_search_keywords(prompt: str) -> list[str]:
        """Extracts meaningful target keywords from Chinese/English natural-language file/media prompts."""
        cleaned = prompt.strip()
        stop_phrases = (
            "帮我看一下", "帮我找一下", "帮我查一下", "帮我看看", "帮我找", "帮我查", "帮我列出", "帮我",
            "看一下", "看下", "看看", "查一下", "找一下", "搜索一下", "检索一下", "列一下", "列出",
            "那边", "那里", "里面", "里的", "有什么", "有哪些", "有没有", "所有", "全部",
            "素材", "视频", "文件", "片段", "镜头", "目录", "文件夹", "内容", "东西",
            "桌面", "下载", "文档", "图片", "照片", "或者", "或", "和",
            "上个月", "这个月", "最近", "那段", "那个", "一下",
            "please", "check", "find", "search", "list", "show", "what", "clips", "files", "media", "folder", "footage",
            "desktop", "downloads", "documents", "videos", "pictures",
        )
        for sp in stop_phrases:
            cleaned = re.sub(re.escape(sp), " ", cleaned, flags=re.IGNORECASE)
        raw_tokens = re.split(r"[\s,，。、？！?!:：;；/\\|]+", cleaned)
        terms: list[str] = []
        seen: set[str] = set()
        for tok in raw_tokens:
            t = tok.strip()
            if len(t) < 2:
                continue
            low = t.lower()
            if low in seen:
                continue
            seen.add(low)
            terms.append(t)
            if len(terms) >= 6:
                break
        return terms

    @staticmethod
    def _parse_alias_instruction(prompt: str) -> tuple[str, str] | None:
        p = prompt.strip()
        patterns = (
            r"^alias\s+([^\s=]+)\s*=\s*(.+)$",
            r"^记住\s*([^\s，,。：:]+?)\s*(?:目录|文件夹|路径)?\s*(?:在|是|为|指向)\s*(.+)$",
            r"^(?:把|将)\s*([^\s，,。：:]+?)\s*(?:绑定|映射|设为|记住)(?:到|为)?\s*(.+)$",
        )
        for pat in patterns:
            m = re.match(pat, p, flags=re.IGNORECASE)
            if not m:
                continue
            alias = m.group(1).strip().strip('"').strip("'")
            raw_path = m.group(2).strip().rstrip("。.;；").strip('"').strip("'")
            if alias and raw_path and any(ch in raw_path for ch in ("/", "\\", ":", "~")):
                return alias, raw_path
        return None

    def _match_workspace_aliases(self, prompt: str) -> list[tuple[str, str]]:
        low = prompt.lower()
        with self.lock:
            items = list(self.workspace_aliases.items())
        return [(k, v) for k, v in items if k and k.lower() in low]

    @classmethod
    def _model_match_aliases(cls, model_name: str) -> list[str]:
        """Builds lowercase match aliases for local & cloud models (most specific first)."""
        raw = str(model_name or "").strip()
        low = raw.lower()
        aliases: list[str] = [low]
        if low.startswith("cloud:"):
            cid = low[6:]
            aliases.append(cid)
            if "deepseek-v4.1" in cid:
                aliases.extend(["deepseek v4.1", "v4.1", "4.1"])
            elif "qwen4-max" in cid:
                aliases.extend(["云端qwen4", "云qwen4", "qwen4 max"])
            elif cid == "hy4":
                aliases.extend(["云端混元", "云混元", "hy4"])
            elif cid == "hy4-flash":
                aliases.extend(["hy4-flash", "hy4 flash"])
            elif "kimi" in cid:
                aliases.extend(["kimi", "k3.1", "kimi-k3.1"])
            elif "glm-5.3" in cid:
                aliases.extend(["glm-5.3", "glm5.3", "glm", "5.3"])
            elif "qwen3.8-max" in cid:
                aliases.extend(["qwen3.8-max", "云端3.8"])
        else:
            if "hunyuan-1.8b" in low:
                aliases.extend(["hunyuan-1.8b", "混元1.8b", "混元 1.8b", "1.8b"])
            elif "hunyuan-4b" in low:
                aliases.extend(["hunyuan-4b", "混元4b", "混元 4b", "4b"])
            elif "wepocket" in low:
                aliases.extend(["wepocket", "wepocket-2b", "口袋模型"])
            elif "qwen4:35b" in low:
                aliases.extend(["qwen4-35b", "本地qwen4", "qwen4 35b", "35b"])
            elif "qwen3.8:27b" in low:
                aliases.extend(["qwen3.8-27b", "qwen3.8", "27b"])
            elif "qwen3:30b" in low:
                aliases.extend(["qwen3-30b", "30b-a3b", "30b"])
            elif "qwen3:32b" in low:
                aliases.extend(["qwen3-32b", "32b"])
            elif "qwen2.5:7b" in low:
                aliases.extend(["qwen2.5-7b", "qwen2.5", "7b"])
        short_clean = cls._short_model_name(raw).replace("☁", "").strip().lower()
        if short_clean and short_clean not in aliases:
            aliases.append(short_clean)
        # Deduplicate while preserving order; sort longer aliases first for specificity
        uniq = list(dict.fromkeys(a for a in aliases if len(a) >= 3))
        uniq.sort(key=len, reverse=True)
        return uniq

    @classmethod
    def _resolve_explicit_target_model(cls, prompt: str, runnable_models: list[dict[str, Any]]) -> tuple[str | None, str]:
        """Detects explicit cross-model dispatch like '把问题发给 v4.1 问题 今天什么安排' or '@kimi ...'."""
        p = prompt.strip()
        if not p or not runnable_models:
            return (None, p)
        low = p.lower()
        dispatch_pat = re.compile(
            r"^(?:请|帮我)?(?:把(?:这个|该|上面|这条)?问题|把(?:这|这句)话)?\s*"
            r"(?:发给|转给|交给|转发给|问一下|问下|让|请|用|调用|切到|切换(?:到|为)?|@)\s*(.+)$",
            flags=re.IGNORECASE,
        )
        m_disp = dispatch_pat.match(p)
        has_dispatch = bool(m_disp) or any(k in low for k in ("发给", "转给", "交给", "转发给", "问一下", "问下", "切到", "调用", "@"))
        if not has_dispatch:
            return (None, p)

        # Build (alias, model_name) pairs sorted by alias length descending so 'qwen4-max' beats 'qwen4'
        candidates: list[tuple[str, str]] = []
        for m in runnable_models:
            mname = str(m.get("name") or "")
            for al in cls._model_match_aliases(mname):
                candidates.append((al, mname))
        candidates.sort(key=lambda x: len(x[0]), reverse=True)

        matched_model: str | None = None
        matched_alias: str | None = None
        for al, mname in candidates:
            # Avoid matching partial digits inside another number (e.g. '4.1' inside '14.12')
            if re.search(rf"(?<![a-z0-9.]){re.escape(al)}(?![a-z0-9.])", low):
                matched_model = mname
                matched_alias = al
                break
            if any(ord(ch) > 127 for ch in al) and al in low:
                matched_model = mname
                matched_alias = al
                break

        if not matched_model or not matched_alias:
            return (None, p)

        # Clean wrapper prefix if prompt starts with dispatch phrase (e.g. '把问题发给 v4.1 问题 今天什么安排' -> '今天什么安排')
        clean_p = p
        if m_disp:
            strip_re = re.compile(
                r"^(?:请|帮我)?(?:把(?:这个|该|上面|这条)?问题|把(?:这|这句)话)?\s*"
                r"(?:发给|转给|交给|转发给|问一下|问下|让|请|用|调用|切到|切换(?:到|为)?|@)\s*"
                rf"(?:云端|本地)?\s*{re.escape(matched_alias)}"
                r"(?:模型)?[\s,，。:：\-]*(?:问题|帮我|回答|答一下|看看|分析一下|分析|说一下|说说)?[\s,，:：\-]*",
                flags=re.IGNORECASE,
            )
            stripped = strip_re.sub("", p, count=1).strip()
            if stripped:
                clean_p = stripped
        return (matched_model, clean_p)

    def _select_chat_model(self, prompt: str = "") -> str:
        """Selects the best runnable model; honors explicit cross-model dispatch (e.g. '发给 v4.1') and org main role."""
        inv = self.get_inventory()
        all_models = (inv.get("windows") or []) + (inv.get("wsl") or [])
        runnable_entries = [m for m in all_models if m.get("runnable") or m.get("location") == "ollama"]
        runnable = [str(m["name"]) for m in runnable_entries]
        if prompt and runnable_entries:
            explicit_m, _ = self._resolve_explicit_target_model(prompt, runnable_entries)
            if explicit_m:
                return explicit_m
        target = self.resolve_target_model()
        if runnable and target not in runnable:
            return runnable[0]
        return target

    def parse_prompt_to_task(self, prompt: str, template: str | None = None, has_images: bool = False) -> dict[str, Any]:
        p = prompt.strip()
        lower = p.lower()

        # Tier 0: Structured local memory alias registration (zero VRAM)
        alias_pair = self._parse_alias_instruction(p)
        if template == "save_alias" or alias_pair:
            alias, target_path = alias_pair if alias_pair else ("workspace", p)
            return {
                "type": "save_alias",
                "parser_tier": "rule_template",
                "title_zh": f"记住目录别名：{alias}",
                "title_en": f"Save alias: {alias}",
                "conditions": {"alias": alias, "path": target_path},
            }

        # Tier 1: Deterministic rule templates (zero LLM overhead)
        cmd_match = re.match(r"^(?:cmd|ps|run|exec)\s*[:：]\s*(.+)$", p, flags=re.IGNORECASE)
        if template == "shell_exec" or cmd_match:
            raw_cmd = cmd_match.group(1).strip() if cmd_match else p
            return {
                "type": "shell_exec",
                "parser_tier": "rule_template",
                "title_zh": f"执行命令：{raw_cmd[:18]}" + ("…" if len(raw_cmd) > 18 else ""),
                "title_en": f"Run: {raw_cmd[:24]}" + ("…" if len(raw_cmd) > 24 else ""),
                "conditions": {"command": raw_cmd},
            }

        # Multimodal image/screenshot prompt always routes to vision-capable local LLM chat
        if has_images:
            target_model = self._select_chat_model(p)
            return {
                "type": "llm_chat",
                "parser_tier": "local_llm_vision",
                "title_zh": (p[:22] + ("…" if len(p) > 22 else "")) if p else "分析附带截图",
                "title_en": (p[:28] + ("…" if len(p) > 28 else "")) if p else "Analyze attached image",
                "conditions": {"model": target_model, "keep_alive": "5m", "requires_vision": True},
            }

        # Model architecture live test command
        if template == "architecture_test" or any(
            k in lower for k in ("跑通模型架构", "测试模型架构", "模型组织架构", "架构联调", "全链路测试", "test architecture", "pipeline test")
        ):
            return {
                "type": "architecture_test",
                "parser_tier": "rule_template",
                "title_zh": "三层模型组织架构联调",
                "title_en": "Model Architecture Pipeline Test",
                "conditions": {},
            }

        # Natural-language model pull (supports Ollama library + Tencent Hunyuan HuggingFace GGUF tags)
        pull_verb = any(k in lower for k in ("拉取", "下载模型", "安装模型", "装一个", "拉一个", "ollama pull", "pull "))
        if template == "model_pull" or (
            pull_verb
            and any(k in lower for k in ("模型", "hunyuan", "混元", "腾讯", "youtu", "优图", "qwen", "gemma", "deepseek", "llama", "hf.co/", ":"))
        ):
            resolved_tag = ""
            m_tag = re.search(r"(hf\.co/[a-zA-Z0-9._:/-]+|[a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+)", p)
            if m_tag:
                resolved_tag = m_tag.group(1)
            elif any(k in lower for k in ("wepocket", "wepm", "webb", "微信口袋")):
                resolved_tag = "hf.co/tencent/WePocketModel1.0-2B-GGUF:Q4_K_M"
            elif any(k in lower for k in ("腾讯", "混元", "hunyuan")):
                if "4b" in lower:
                    resolved_tag = "hf.co/bartowski/tencent_Hunyuan-4B-Instruct-GGUF:Q4_K_M"
                else:
                    resolved_tag = "hf.co/bartowski/tencent_Hunyuan-1.8B-Instruct-GGUF:Q4_K_M"
            elif "看图" in lower or "视觉" in lower or "vl" in lower:
                resolved_tag = "qwen2.5vl:7b"
            elif "4b" in lower:
                resolved_tag = "qwen3:4b"
            elif "1.7b" in lower or "小模型" in lower:
                resolved_tag = "hf.co/bartowski/tencent_Hunyuan-1.8B-Instruct-GGUF:Q4_K_M"
            if resolved_tag:
                return {
                    "type": "model_pull",
                    "parser_tier": "rule_template",
                    "title_zh": f"拉取模型：{resolved_tag.split('/')[-1]}",
                    "title_en": f"Pull model: {resolved_tag.split('/')[-1]}",
                    "conditions": {"model": resolved_tag},
                }

        # Unified model self-check command
        if template == "model_self_check" or any(
            k in lower for k in ("模型自检", "自检模型", "检查所有模型", "全部模型自检", "模型巡检", "self-check model", "check all models")
        ):
            live_mode = any(k in lower for k in ("实测", "实跑", "测速", "压测", "live", "benchmark"))
            return {
                "type": "model_self_check",
                "parser_tier": "rule_template",
                "title_zh": "统一模型自检" + ("（实跑测速）" if live_mode else "（全量扫描）"),
                "title_en": "Model Self-Check" + (" (Live)" if live_mode else " (Static)"),
                "conditions": {"mode": "live" if live_mode else "static"},
            }

        # Controlled natural-language tool launcher & dual stress test (e.g. 图吧工具箱 / 双烤 / Geekbench)
        is_stop_tool = any(k in lower for k in ("停止双烤", "关闭双烤", "停止烤机", "关闭烤机", "关闭图吧", "停止图吧", "停止压测", "stop stress", "close tuba"))
        if is_stop_tool:
            return {
                "type": "app_action",
                "parser_tier": "rule_template",
                "title_zh": "停止双烤与受控工具",
                "title_en": "Stop stress test & tools",
                "conditions": {"action": "stop"},
            }

        wants_action = any(k in lower for k in ("启动", "打开", "运行", "开始", "跑一下", "测一下", "执行", "命令", "launch", "start", "open", "run"))
        mentions_headless_stress = any(k in lower for k in ("无屏双烤", "内置双烤", "命令行双烤", "headless stress"))
        mentions_tuba = any(k in lower for k in ("图吧工具箱", "图吧", "tuba"))
        mentions_stress = any(k in lower for k in ("双烤", "烤机", "压测", "stress test", "burn-in"))
        mentions_geekbench = "geekbench" in lower
        if template == "app_action" or mentions_headless_stress or mentions_tuba or (wants_action and (mentions_stress or mentions_geekbench)):
            if mentions_headless_stress:
                tool_id, t_zh, t_en = "builtin_dual_stress", "启动 RTX 无屏双烤压测", "Start headless dual stress"
            elif mentions_tuba or mentions_stress:
                tool_id, t_zh, t_en = "tuba", "受控启动图吧工具箱（双烤）", "Launch Tuba Toolbox (Stress)"
            else:
                tool_id, t_zh, t_en = "geekbench", "受控启动 Geekbench 7", "Launch Geekbench 7"
            return {
                "type": "app_action",
                "parser_tier": "rule_template",
                "title_zh": t_zh,
                "title_en": t_en,
                "conditions": {"action": "launch", "tool_id": tool_id, "requested_stress": mentions_stress},
            }

        if any(k in lower for k in ("磁盘空间", "硬盘空间", "disk space", "df -h")):
            return {
                "type": "shell_exec",
                "parser_tier": "rule_template",
                "title_zh": "查看 RTX 磁盘空间",
                "title_en": "Check RTX disk space",
                "conditions": {
                    "command": (
                        "Get-PSDrive -PSProvider FileSystem | Select-Object Name,"
                        "@{N='UsedGB';E={[math]::Round($_.Used/1GB,1)}},"
                        "@{N='FreeGB';E={[math]::Round($_.Free/1GB,1)}} | Format-Table -AutoSize"
                        if platform.system() == "Windows" or self.cfg.ssh_exec_target
                        else "df -h"
                    )
                },
            }

        is_desktop_view = (
            any(k in lower for k in ("截屏", "截图", "看桌面", "screenshot", "capture screen", "capture desktop"))
            or (
                any(k in lower for k in ("桌面", "屏幕", "desktop", "screen"))
                and any(k in lower for k in ("看", "怎么样", "什么样", "啥样", "画面", "状态", "截", "图", "show", "check", "how"))
            )
        )
        if template == "desktop_screenshot" or is_desktop_view:
            return {
                "type": "desktop_screenshot",
                "parser_tier": "rule_template",
                "title_zh": "截取虚拟桌面并回传",
                "title_en": "Capture virtual desktop screenshot",
                "conditions": {"format": "png"},
            }

        if template == "virtual_desktop" or any(k in lower for k in ("检查桌面", "虚拟桌面", "虚拟屏", "virtual display", "virtual desktop")):
            return {
                "type": "virtual_desktop_prepare",
                "parser_tier": "rule_template",
                "title_zh": "检查桌面",
                "title_en": "Check desktop",
                "conditions": {"resolution": "1920x1080@60Hz"},
            }

        if template == "ttft_probe" or any(k in lower for k in ("首字", "ttft", "测速", "探测")):
            return {
                "type": "inference_probe",
                "parser_tier": "rule_template",
                "title_zh": "首字延迟与显存状态检测",
                "title_en": "TTFT & VRAM health probe",
                "conditions": {},
            }

        matched_aliases = self._match_workspace_aliases(p)
        has_file_noun = any(
            k in lower
            for k in (
                "素材", "视频", "原片", "片段", "镜头", "目录", "文件夹", "文件", "照片", "图片", "录音", "字幕",
                "footage", "clip", "video", "file", "folder", "directory", "media",
            )
        )
        has_explicit_search_verb = any(
            k in lower for k in ("找一下", "帮我找", "搜一下", "搜索", "检索", "列出", "查文件", "find ", "search ", "locate ")
        )
        has_chat_question_cue = any(
            k in lower for k in ("适合跑", "推荐", "为什么", "怎么用", "区别", "解释", "介绍", "帮我写", "翻译", "总结一下", "聊")
        )

        if template == "media_search" or (
            (matched_aliases and not has_chat_question_cue)
            or has_explicit_search_verb
            or (has_file_noun and not has_chat_question_cue)
        ):
            terms = self._extract_search_keywords(p)
            # Remove alias names from literal filename keywords when scoped to alias folder
            alias_names = [a for a, _ in matched_aliases]
            filtered_terms = [t for t in terms if t.lower() not in {a.lower() for a in alias_names}]
            return {
                "type": "media_search",
                "parser_tier": "rule_template",
                "title_zh": p[:22] + ("…" if len(p) > 22 else ""),
                "title_en": p[:28] + ("…" if len(p) > 28 else ""),
                "conditions": {
                    "date_range": "last_30_days" if ("上个月" in p or "last month" in lower) else "all_indexed",
                    "keywords": filtered_terms if matched_aliases else terms,
                    "matched_aliases": alias_names,
                    "refinements": [],
                },
            }

        # Tier 2 / Tier 3: Natural conversation & fuzzy intent -> On-demand local LLM chat
        target_model = self._select_chat_model(p)
        return {
            "type": "llm_chat",
            "parser_tier": "local_llm_chat",
            "title_zh": p[:22] + ("…" if len(p) > 22 else ""),
            "title_en": p[:28] + ("…" if len(p) > 28 else ""),
            "conditions": {"model": target_model, "keep_alive": "5m"},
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
        """Builds an honest 3-stage plan reflecting the real execution channel and capability status."""
        t_type = spec["type"]
        cond = spec.get("conditions") or {}
        mode = self._runtime_mode()
        caps = self.current_capabilities()

        channel = "local"
        if t_type == "save_alias":
            alias = str(cond.get("alias") or "")
            path = str(cond.get("path") or "")
            cmd = f"本机记忆库保存目录别名：{alias} -> {path}"
            channel = "local"
            risk = "controlled"
        elif t_type == "model_self_check":
            sc_mode = str(cond.get("mode") or "static")
            risk = "read_only"
            if sc_mode == "live" and not caps["inference_probe"]["available"]:
                channel = "blocked"
                cmd = f"做不到：{caps['inference_probe']['reason_zh']}"
            elif mode == "local_windows":
                channel = "local_windows"
                cmd = f"RTX 本机模型自检（{sc_mode} · ollama / llama.cpp）"
            elif mode == "ssh_exec_bridge" and sc_mode == "live" and self.ssh_exec_ch is not None:
                channel = "ssh_exec"
                cmd = self.ssh_exec_ch.format_audit_command(f"RTX Ollama 模型实测自检（{sc_mode}）")
            else:
                channel = "local"
                cmd = f"本机模型自检（{sc_mode} · ollama / llama.cpp）"
        elif t_type == "architecture_test":
            risk = "read_only"
            channel = "local_windows" if mode == "local_windows" else "local"
            cmd = "三层模型架构连通测试（router / main / vision）"
        elif t_type == "model_pull":
            mtag = str(cond.get("model") or "")
            risk = "controlled"
            cap = caps["model_pull"]
            if not cap["available"]:
                channel = "blocked"
                cmd = f"做不到：{cap['reason_zh']}"
            elif mode == "local_windows":
                channel = "local_windows"
                cmd = f"RTX 本机 Ollama API：POST /api/pull ({mtag})"
            else:
                channel = "local"
                cmd = f"ollama pull {mtag}"
        elif t_type == "app_action":
            act = str(cond.get("action") or "launch")
            tid = str(cond.get("tool_id") or "tuba")
            risk = "controlled"
            cap_key = "dual_stress" if (act == "stop" or tid == "builtin_dual_stress") else "tool_launch"
            cap = caps[cap_key]
            if not cap["available"]:
                channel = "blocked"
                cmd = f"做不到：{cap['reason_zh']}"
            elif mode == "local_windows":
                channel = "local_windows"
                if act == "stop":
                    cmd = "RTX 本机 PowerShell：停止双烤与受控工具进程"
                elif tid == "builtin_dual_stress":
                    cmd = "RTX 本机进程：启动无屏双烤压测（多进程 CPU + GPU 负载，88°C 熔断）"
                else:
                    cmd = f"RTX 本机启动受控工具：{tid}"
            else:
                channel = "local"
                cmd = f"演示模式：{'停止双烤与受控工具' if act == 'stop' else f'模拟启动 {tid}'}"
        elif t_type == "llm_chat":
            model = str(cond.get("model") or self._select_chat_model(prompt))
            keep_alive = str(cond.get("keep_alive") or "5m")
            entry = self._find_model_entry(model)
            backend = str((entry or {}).get("backend") or "ollama")
            vis_flag = " --vision" if cond.get("requires_vision") else ""
            risk = "read_only"
            cap = caps["llm_chat"]
            if not cap["available"]:
                channel = "blocked"
                cmd = f"做不到：{cap['reason_zh']}"
            else:
                channel = "local_windows" if (mode == "local_windows" and backend != "cloud_api") else "local"
                if backend == "cloud_api":
                    cmd = f"cloud-api chat --model {model}{vis_flag}"
                elif backend == "llama_cpp":
                    cmd = f"llama-server chat --model {model} --keep-alive {keep_alive}{vis_flag}"
                else:
                    cmd = f"ollama chat --model {model} --keep-alive {keep_alive}{vis_flag}"
        elif t_type == "shell_exec":
            raw_cmd = str(cond.get("command") or prompt)
            risk = "controlled"
            cap = caps["shell_exec"]
            if not cap["available"]:
                channel = "blocked"
                cmd = f"做不到：{cap['reason_zh']}"
            elif mode == "demo":
                channel = "local"
                cmd = f"演示模式模拟命令：{raw_cmd}"
            elif self.ssh_exec_ch is not None:
                channel = "ssh_exec"
                cmd = self.ssh_exec_ch.format_audit_command(f"PowerShell：{raw_cmd}")
            elif mode == "local_windows":
                channel = "local_windows"
                cmd = f"RTX 本机 PowerShell：{raw_cmd}"
            else:
                channel = "local"
                cmd = f"本机 Shell（/bin/sh）：{raw_cmd}"
        elif t_type == "desktop_screenshot":
            risk = "read_only"
            cap = caps["desktop_screenshot"]
            if not cap["available"]:
                channel = "blocked"
                cmd = f"做不到：{cap['reason_zh']}"
            elif mode == "local_windows":
                channel = "local_windows"
                cmd = "RTX 本机桌面截屏（PNG）"
            else:
                channel = "local"
                cmd = "演示模式：生成示例虚拟桌面截图（PNG）"
        elif t_type == "virtual_desktop_prepare":
            res = cond.get("resolution", "1920x1080@60Hz")
            risk = "controlled"
            cap = caps["virtual_desktop"]
            if not cap["available"] and mode != "local_windows":
                channel = "blocked"
                cmd = f"做不到：{cap['reason_zh']}"
            elif mode == "local_windows":
                channel = "local_windows"
                cmd = "检查桌面显示、会话并验证截屏"
            else:
                channel = "local"
                cmd = f"演示模式：模拟虚拟桌面就绪（{res}）"
        elif t_type == "inference_probe":
            model = self.resolve_target_model()
            risk = "read_only"
            cap = caps["inference_probe"]
            if not cap["available"]:
                channel = "blocked"
                cmd = f"做不到：{cap['reason_zh']}"
            elif mode == "ssh_exec_bridge" and cap.get("via") == "ssh_exec" and self.ssh_exec_ch is not None:
                channel = "ssh_exec"
                cmd = self.ssh_exec_ch.format_audit_command(
                    f"PowerShell Invoke-RestMethod http://127.0.0.1:11434/api/generate（模型：{model}）"
                )
            elif mode == "local_windows":
                channel = "local_windows"
                cmd = f"RTX 本机推理测速：{self.cfg.ollama_url.rstrip('/')}/api/generate（模型：{model}）"
            elif mode == "demo":
                channel = "local"
                cmd = f"演示模式推理测速（模型：{model}）"
            else:
                channel = "local"
                cmd = f"推理端点测速：{self.cfg.ollama_url.rstrip('/')}/api/generate（模型：{model}）"
        else:
            kws = " ".join(cond.get("keywords") or [prompt[:24]])
            matched_aliases = cond.get("matched_aliases") or []
            risk = "read_only"
            cap = caps["media_search"]
            if not cap["available"]:
                channel = "blocked"
                cmd = f"做不到：{cap['reason_zh']}"
            else:
                if matched_aliases:
                    roots = ",".join(f"@{a}" for a in matched_aliases)
                elif self.cfg.media_roots:
                    roots = ",".join(self.cfg.media_roots)
                else:
                    roots = "RTX 用户常用目录" if mode in ("local_windows", "ssh_exec_bridge") else "授权目录"
                if mode == "ssh_exec_bridge" and self.ssh_exec_ch is not None:
                    channel = "ssh_exec"
                    cmd = self.ssh_exec_ch.format_audit_command(
                        f"PowerShell 检索授权目录 [{roots}]（关键词：{kws}）"
                    )
                elif mode == "local_windows":
                    channel = "local_windows"
                    cmd = f"RTX 本机目录检索：[{roots}]（关键词：{kws}）"
                elif mode == "demo":
                    channel = "local"
                    cmd = f"演示模式素材检索：[{roots}]（关键词：{kws}）"
                else:
                    channel = "local"
                    cmd = f"本机目录检索：[{roots}]（关键词：{kws}）"

        return {
            "natural_language": prompt,
            "parser_tier": spec["parser_tier"],
            "intermediate_command": cmd,
            "channel": channel,
            "executable": channel != "blocked",
            "risk_level": risk,
            "execution": {
                "status": "planned",
                "exit_code": None,
                "duration_ms": None,
                "artifact_url": None,
                "output": None,
            },
        }

    # ------------------------------------------------------------------
    # Task Execution Lifecycle (Idempotent Create -> Progressive Results -> Refine -> Cancel)
    # ------------------------------------------------------------------
    def _save_uploaded_images(self, raw_images: list[Any]) -> tuple[list[str], list[dict[str, Any]]]:
        """Normalizes base64 images and persists thumbnails for UI conversation playback."""
        b64_list: list[str] = []
        attachments: list[dict[str, Any]] = []
        for raw in raw_images[:4]:
            if not isinstance(raw, str) or not raw.strip():
                continue
            s = raw.strip()
            if s.startswith("data:") and "," in s:
                s = s.split(",", 1)[1].strip()
            try:
                blob = base64.b64decode(s, validate=False)
            except Exception:
                continue
            if not blob or len(blob) > 10 * 1024 * 1024:
                continue
            is_png = blob.startswith(b"\x89PNG\r\n\x1a\n")
            ext = "png" if is_png else "jpg"
            mime = "image/png" if is_png else "image/jpeg"
            fname = f"att_{uuid.uuid4().hex[:10]}.{ext}"
            fpath = os.path.join(self.screenshots_dir, fname)
            with open(fpath, "wb") as f:
                f.write(blob)
            with self.lock:
                self.screenshots[fname] = {"filename": fname, "path": fpath, "mime": mime, "captured_at": utc_now_iso()}
            b64_list.append(s)
            attachments.append({"url": f"/v1/screenshots/{fname}", "mime": mime, "size_bytes": len(blob)})
        return b64_list, attachments

    def submit_task(self, payload: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        client_req_id = payload.get("client_request_id")
        with self.lock:
            if client_req_id and client_req_id in self.client_req_index:
                existing = self.tasks[self.client_req_index[client_req_id]]
                return dict(existing), False

        raw_images = payload.get("images") if isinstance(payload.get("images"), list) else []
        images_b64, attachments = self._save_uploaded_images(raw_images)
        prompt = str(payload.get("prompt") or "").strip()
        if not prompt and images_b64:
            prompt = "请查看并分析这张截图的内容。"
        if not prompt:
            raise ValueError("prompt is required")
        template = payload.get("template")
        spec = self.parse_prompt_to_task(prompt, template=template, has_images=bool(images_b64))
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
            "step_label_zh": "已生成受控计划，开始执行",
            "step_label_en": "Plan ready, executing",
            "conditions": spec.get("conditions", {}),
            "attachments": attachments,
            "offline_roots": [],
            "results": [],
            "created_at": utc_now_iso(),
            "updated_at": utc_now_iso(),
        }
        # Keep raw base64 in memory only for execution (do not persist multi-MB base64 inside SQLite tasks table)
        if images_b64:
            task["_images_b64"] = images_b64

        with self.lock:
            self.tasks[task["id"]] = task
            if client_req_id:
                self.client_req_index[client_req_id] = task["id"]
            self._save_task({k: v for k, v in task.items() if k != "_images_b64"})

        pub_task = {k: v for k, v in task.items() if k != "_images_b64"}
        self.broker.publish("task_created", pub_task)
        threading.Thread(target=self._execute_task, args=(task["id"],), daemon=True).start()
        return pub_task, True

    def _execute_llm_chat(self, task_id: str) -> None:
        with self.lock:
            task = self.tasks.get(task_id)
            if not task:
                return
            prompt = str(task.get("prompt") or "").strip()
            cond = task.get("conditions") or {}
            model = str(cond.get("model") or self._select_chat_model(prompt))
            keep_alive = str(cond.get("keep_alive") or "5m")
            images_b64 = list(task.pop("_images_b64", None) or [])
            attachments = list(task.get("attachments") or [])
            cur = dict(self.samples[-1]) if self.samples else None
            aliases = dict(self.workspace_aliases)
            history = list(self.chat_memory[-8:])
            roots = self._effective_media_roots()

        inv = self.get_inventory()
        all_models = (inv.get("windows") or []) + (inv.get("wsl") or [])
        runnable_models = [m for m in all_models if m.get("runnable") or m.get("location") == "ollama"]

        t0 = time.perf_counter()
        # Immediately persist user turn (+ screenshot thumbnails) so UI shows it within 100ms
        self.append_chat_memory("user", prompt, model_name=model, attachments=attachments)

        if self.cfg.demo:
            explicit_m, clean_prompt = self._resolve_explicit_target_model(prompt, runnable_models)
            if explicit_m:
                model = explicit_m
            effective_prompt = clean_prompt or prompt
            route_trace = (
                f"① 组织调度 → {self._short_model_name(model)}（定向转发）"
                if explicit_m
                else f"① 组织调度 → ② {self._short_model_name(model)}"
            )
            time.sleep(0.08)
            img_note = f"（已收到 {len(images_b64)} 张截图并启用视觉分析）" if images_b64 else ""
            reply = (
                f"当前演示模式（{model}）{img_note}：已收到「{effective_prompt}」。"
                f"RTX 显存 {cur['vram_used_gb'] if cur else 1.4}/{cur['vram_total_gb'] if cur else 48.0} GB，"
                f"已记住 {len(aliases)} 个目录别名。如需绑定目录，可直接输入「记住 别名 在 路径」。"
            )
            dur_ms = round((time.perf_counter() - t0) * 1000)
            self.append_chat_memory("assistant", reply, model_name=model, ttft_ms=dur_ms, tokens_per_sec=68.0, route_trace=route_trace)
            with self.lock:
                task["step_index"] = task["step_total"]
                task["status"] = "completed"
                task["reply"] = reply
                task["reply_model"] = model
                task["route_trace"] = route_trace
                task["reply_metrics"] = {"ttft_ms": dur_ms, "tokens_per_sec": 68.0, "duration_ms": dur_ms}
                task["step_label_zh"] = f"{self._short_model_name(model)} 已回复（{dur_ms} ms）"
                task["step_label_en"] = f"{self._short_model_name(model)} replied ({dur_ms} ms)"
                if "command_plan" in task:
                    task["command_plan"]["execution"].update(
                        {"status": "completed", "exit_code": 0, "duration_ms": dur_ms, "output": reply}
                    )
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        chat_cap = self.current_capabilities()["llm_chat"]
        if not chat_cap["available"]:
            with self.lock:
                task["status"] = "blocked"
                task["step_index"] = 1
                task["reply"] = chat_cap["reason_zh"]
                task["step_label_zh"] = chat_cap["reason_zh"]
                task["step_label_en"] = chat_cap["reason_en"]
                if "command_plan" in task:
                    task["command_plan"]["execution"].update(
                        {"status": "blocked", "exit_code": 1, "output": chat_cap["reason_zh"]}
                    )
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        if not runnable_models:
            with self.lock:
                task["status"] = "blocked"
                task["step_index"] = 1
                task["step_label_zh"] = "未检测到可运行的本地模型（Ollama / llama.cpp），请先在 RTX 端拉取或配置模型"
                task["step_label_en"] = "No runnable local model (Ollama / llama.cpp) found on RTX"
                if "command_plan" in task:
                    task["command_plan"]["execution"].update({"status": "blocked", "exit_code": 1})
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        # Live 3-Tier Organization Architecture Dispatch (① Small Router -> ② Main / Explicit Target / ③ Vision)
        org = self.get_model_architecture(cached=True)
        org_roles = org.get("roles") or {}
        router_m = str((org_roles.get("router_search") or {}).get("model") or "")
        org_main_m = str((org_roles.get("main_reasoning") or {}).get("model") or "")
        org_vision_m = str((org_roles.get("vision") or {}).get("model") or "")

        explicit_m, clean_prompt = self._resolve_explicit_target_model(prompt, runnable_models)
        effective_prompt = clean_prompt or prompt
        route_trace: str | None = None

        if explicit_m:
            model = explicit_m

        model_entry = next((m for m in runnable_models if m["name"] == model), runnable_models[0])
        model = str(model_entry["name"])
        vision_auto_switched = False
        if images_b64 and not model_entry.get("supports_vision"):
            vision_entry = next((m for m in runnable_models if m["name"] == org_vision_m and m.get("supports_vision")), None)
            if not vision_entry:
                vision_entry = next((m for m in runnable_models if m.get("supports_vision")), None)
            if not vision_entry:
                with self.lock:
                    task["status"] = "blocked"
                    task["step_index"] = 1
                    task["step_label_zh"] = "当前 RTX 已装模型暂不支持看图，请在 RTX 端拉取视觉模型（如 ollama pull qwen2.5vl:7b）"
                    task["step_label_en"] = "No vision-capable model found on RTX; pull one (e.g. ollama pull qwen2.5vl:7b)"
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update({"status": "blocked", "exit_code": 1})
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
                self.broker.publish("task_updated", task)
                return
            model_entry = vision_entry
            model = str(vision_entry["name"])
            vision_auto_switched = True
            route_trace = f"① 组织分流 → ③ 视觉 {self._short_model_name(model)}"
        elif images_b64:
            route_trace = f"① 组织分流 → ③ 视觉 {self._short_model_name(model)}"
        elif explicit_m:
            route_trace = f"① 组织调度 → {self._short_model_name(model)}（定向转发）"
        elif org.get("has_dedicated_small_router") and router_m and router_m != model:
            # Active Tier ① Small Router (1.5G co-resident) classifies intent & optional model handoff before Tier ②
            short_r = self._short_model_name(router_m)
            with self.lock:
                task["step_index"] = 1
                task["step_label_zh"] = f"① {short_r} 正在调度分流…"
                task["step_label_en"] = f"1. {short_r} routing…"
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)

            avail_tags = ", ".join(m["name"] for m in runnable_models)
            router_sys = (
                "你是 RTX Spark 的 ① 调度小模型。判断用户是否在指定某个具体模型回答，或交给 ② 主力模型。\n"
                f"可用模型列表：{avail_tags}\n"
                "仅输出严格 JSON：{\"route\":\"main\"|\"target\",\"model\":\"若指定具体模型填列表中精确名称，否则留空\",\"clean_prompt\":\"若含转发指令则保留纯问题，否则留空\"}。"
            )
            parsed_r, _, r_ms = self._call_small_router_json(router_sys, prompt, timeout=12)
            routed_to_target = False
            if parsed_r:
                cand_m = str(parsed_r.get("model") or "").strip()
                if parsed_r.get("route") == "target" and cand_m:
                    hit = next((m for m in runnable_models if m["name"].lower() == cand_m.lower()), None)
                    if hit:
                        model_entry = hit
                        model = str(hit["name"])
                        routed_to_target = True
                        cp = str(parsed_r.get("clean_prompt") or "").strip()
                        if cp:
                            effective_prompt = cp
                route_trace = (
                    f"① {short_r} {r_ms}ms → {self._short_model_name(model)}"
                    if routed_to_target
                    else f"① {short_r} {r_ms}ms → ② {self._short_model_name(model)}"
                )
            else:
                route_trace = f"① 组织分流 → ② {self._short_model_name(model)}"
        else:
            route_trace = f"② {self._short_model_name(model)}"

        backend = str(model_entry.get("backend") or "ollama")
        short_target = self._short_model_name(model)
        with self.lock:
            task["step_index"] = 2
            task["route_trace"] = route_trace
            vis_note = "（自动切至看图模型）" if vision_auto_switched else ("（视觉看图）" if images_b64 else "")
            task["step_label_zh"] = f"{route_trace or short_target}{vis_note} · 生成中…"
            task["step_label_en"] = f"{route_trace or short_target} · generating…"
            if "command_plan" in task:
                cmd_prefix = "cloud-api chat" if backend == "cloud_api" else ("llama-server chat" if backend == "llama_cpp" else "ollama chat")
                task["command_plan"]["intermediate_command"] = f"{cmd_prefix} --model {model} --keep-alive {keep_alive}" + (" --vision" if images_b64 else "")
            task["updated_at"] = utc_now_iso()
            self._save_task(task)
        self.broker.publish("task_updated", task)

        gpu_line = (
            f"GPU 利用率 {cur.get('gpu_util')}% · 显存 {cur.get('vram_used_gb')}/{cur.get('vram_total_gb')} GB · "
            f"温度 {cur.get('temp_c')}°C · 功耗 {cur.get('power_w')} W"
            if cur
            else "暂无实时硬件采样"
        )
        models_line = ", ".join(
            f"{self._short_model_name(m['name'])}[{m['name']}] ({'云端0G' if m.get('backend') == 'cloud_api' else str(m.get('size_gb') or '?') + 'GB ' + str(m.get('backend', 'ollama'))}{', 看图' if m.get('supports_vision') else ''})"
            for m in runnable_models
        )
        org_line = (
            f"①调度={self._short_model_name(router_m)} | "
            f"②主力={self._short_model_name(org_main_m)} | "
            f"③视觉={self._short_model_name(org_vision_m)} | "
            f"当前由 {self._short_model_name(model)}（{model}）执行"
        )
        aliases_line = ", ".join(f"{k}={v}" for k, v in aliases.items()) if aliases else "暂无"
        roots_line = ", ".join(roots[:6]) if roots else "暂无"

        sys_prompt = self._build_chat_system_prompt(
            gpu_line=gpu_line,
            org_line=org_line,
            models_line=models_line,
            aliases_line=aliases_line,
            roots_line=roots_line,
        )

        messages: list[dict[str, Any]] = [{"role": "system", "content": sys_prompt}]
        for m in history:
            if m.get("role") in ("user", "assistant") and m.get("content"):
                messages.append({"role": m["role"], "content": m["content"]})

        ttft_ms: int | None = None
        content_parts: list[str] = []
        thinking_parts: list[str] = []
        token_count = 0
        tps: float | None = None
        err_text: str | None = None
        last_stream_push = time.perf_counter()

        def _maybe_push_partial() -> None:
            nonlocal last_stream_push
            now_p = time.perf_counter()
            if now_p - last_stream_push < 0.45:
                return
            last_stream_push = now_p
            raw_now = "".join(content_parts)
            clean_now = re.sub(r"<think>.*?</think>", "", raw_now, flags=re.DOTALL)
            if "<think>" in clean_now:
                clean_now = clean_now.split("<think>", 1)[0]
            clean_now = clean_now.strip()
            with self.lock:
                if clean_now:
                    task["reply_partial"] = clean_now
                    task["step_label_zh"] = f"{model} 正在输出回复…"
                    task["step_label_en"] = f"{model} streaming reply…"
                elif thinking_parts:
                    task["step_label_zh"] = f"{model} 正在分析与整理回答…"
                    task["step_label_en"] = f"{model} analyzing…"
                task["updated_at"] = utc_now_iso()

        try:
            if backend == "cloud_api":
                gw = self._resolve_cloud_gateway()
                if not gw:
                    raise RuntimeError("云端 API 网关未配置")
                site, api_key = gw
                cloud_id = str(model_entry.get("cloud_model_id") or model.removeprefix("cloud:"))
                messages.append({"role": "user", "content": effective_prompt})
                payload = {
                    "model": cloud_id,
                    "messages": messages,
                    "stream": True,
                    "max_tokens": 1024,
                    "temperature": 0.4,
                }
                t_req = time.perf_counter()
                req = urllib.request.Request(
                    f"{site}/v1/chat/completions",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {api_key}",
                        "User-Agent": f"RTXSpark/{VERSION}",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=90) as resp:
                    for raw_line in resp:
                        line = raw_line.decode("utf-8", errors="ignore").strip()
                        if not line or not line.startswith("data:"):
                            continue
                        with self.lock:
                            if self.tasks[task_id]["status"] == "cancelled":
                                return
                        data_part = line[5:].strip()
                        if data_part == "[DONE]":
                            break
                        chunk = json.loads(data_part)
                        delta = ((chunk.get("choices") or [{}])[0].get("delta") or {})
                        piece = delta.get("content") or ""
                        think_piece = delta.get("reasoning_content") or ""
                        if piece:
                            if ttft_ms is None:
                                ttft_ms = round((time.perf_counter() - t_req) * 1000)
                            content_parts.append(piece)
                            token_count += 1
                            _maybe_push_partial()
                        elif think_piece:
                            if ttft_ms is None:
                                ttft_ms = round((time.perf_counter() - t_req) * 1000)
                            thinking_parts.append(think_piece)
                            _maybe_push_partial()
            elif backend == "llama_cpp":
                llama_url = self._ensure_llama_server(model_entry)
                if images_b64:
                    user_parts: list[dict[str, Any]] = [{"type": "text", "text": effective_prompt}]
                    for b64_img in images_b64:
                        user_parts.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64_img}"}})
                    messages.append({"role": "user", "content": user_parts})
                else:
                    messages.append({"role": "user", "content": effective_prompt})

                payload = {
                    "model": model,
                    "messages": messages,
                    "stream": True,
                    "max_tokens": 1024,
                    "temperature": 0.4,
                }
                t_req = time.perf_counter()
                req = urllib.request.Request(
                    f"{llama_url}/v1/chat/completions",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with _local_urlopen(req, timeout=120) as resp:
                    for raw_line in resp:
                        line = raw_line.decode("utf-8", errors="ignore").strip()
                        if not line or not line.startswith("data:"):
                            continue
                        with self.lock:
                            if self.tasks[task_id]["status"] == "cancelled":
                                return
                        data_part = line[5:].strip()
                        if data_part == "[DONE]":
                            break
                        chunk = json.loads(data_part)
                        delta = ((chunk.get("choices") or [{}])[0].get("delta") or {})
                        piece = delta.get("content") or ""
                        think_piece = delta.get("reasoning_content") or ""
                        if piece:
                            if ttft_ms is None:
                                ttft_ms = round((time.perf_counter() - t_req) * 1000)
                            content_parts.append(piece)
                            token_count += 1
                            _maybe_push_partial()
                        elif think_piece:
                            if ttft_ms is None:
                                ttft_ms = round((time.perf_counter() - t_req) * 1000)
                            thinking_parts.append(think_piece)
                            _maybe_push_partial()
                        timings = chunk.get("timings") or {}
                        if timings.get("predicted_per_second"):
                            tps = round(float(timings["predicted_per_second"]), 1)
                self._llama_last_used_ts = time.time()
            else:
                # Auto VRAM mutex protection: only release llama-server (25GB Qwen4) before loading heavy >=10GB Ollama model (e.g. 16.5GB Vision),
                # keeping small <=6GB router co-resident alongside Qwen4!
                if float(model_entry.get("size_gb") or 99.0) >= 10.0:
                    self._stop_llama_server()
                user_msg: dict[str, Any] = {"role": "user", "content": effective_prompt}
                if images_b64:
                    user_msg["images"] = images_b64
                messages.append(user_msg)
                chat_opts: dict[str, Any] = {"num_predict": 1024, "temperature": 0.4}
                if float(model_entry.get("size_gb") or 99.0) <= 6.0:
                    chat_opts["num_ctx"] = 8192
                payload = {
                    "model": model,
                    "messages": messages,
                    "stream": True,
                    "keep_alive": keep_alive,
                    "options": chat_opts,
                }
                req = urllib.request.Request(
                    f"{self.cfg.ollama_url.rstrip('/')}/api/chat",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with _local_urlopen(req, timeout=120) as resp:
                    for raw_line in resp:
                        if not raw_line.strip():
                            continue
                        with self.lock:
                            if self.tasks[task_id]["status"] == "cancelled":
                                return
                        chunk = json.loads(raw_line.decode("utf-8"))
                        msg = chunk.get("message") or {}
                        piece = msg.get("content") or ""
                        think_piece = msg.get("thinking") or ""
                        if piece:
                            if ttft_ms is None:
                                ttft_ms = round((time.perf_counter() - t0) * 1000)
                            content_parts.append(piece)
                            token_count += 1
                            _maybe_push_partial()
                        elif think_piece:
                            if ttft_ms is None:
                                ttft_ms = round((time.perf_counter() - t0) * 1000)
                            thinking_parts.append(think_piece)
                            _maybe_push_partial()
                        if chunk.get("done"):
                            eval_count = chunk.get("eval_count") or token_count
                            eval_ns = chunk.get("eval_duration") or 0
                            if eval_ns > 0 and eval_count > 0:
                                tps = round(eval_count / (eval_ns / 1e9), 1)
                            break
        except Exception as exc:
            err_text = f"{type(exc).__name__}: {exc}"

        dur_ms = round((time.perf_counter() - t0) * 1000)
        if err_text:
            self.append_chat_memory("assistant", f"调用本地模型 {model} 失败：{err_text[:160]}", model_name=model)
            with self.lock:
                task["status"] = "failed"
                task["step_index"] = 2
                task["step_label_zh"] = f"本地模型调用失败（{model}）：{err_text[:100]}"
                task["step_label_en"] = f"Local LLM failed ({model}): {err_text[:100]}"
                if "command_plan" in task:
                    task["command_plan"]["execution"].update(
                        {"status": "failed", "exit_code": 1, "duration_ms": dur_ms, "output": err_text}
                    )
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        raw_reply = "".join(content_parts)
        cleaned = re.sub(r"<think>.*?</think>", "", raw_reply, flags=re.DOTALL).strip()
        if "<think>" in cleaned:
            cleaned = cleaned.split("<think>", 1)[0].strip()
        if not cleaned and thinking_parts:
            think_text = "".join(thinking_parts).strip()
            cleaned = think_text.splitlines()[-1].strip()[:600] if think_text else ""
        if not cleaned:
            cleaned = "模型已响应但未返回可见正文，请尝试换一种问法或切换模型。"

        ttft_final = ttft_ms if ttft_ms is not None else dur_ms
        tps_final = tps if tps is not None else round(max(1, token_count) / max(0.1, (dur_ms - ttft_final) / 1000.0), 1)

        self.append_chat_memory("assistant", cleaned, model_name=model, ttft_ms=ttft_final, tokens_per_sec=tps_final, route_trace=route_trace)
        self._refresh_passive_inference_real()

        with self.lock:
            prev_sel = self.inference.get("selected_model")
            eval_res = self._record_model_run(model, ttft_ms=ttft_final, tps=tps_final)
            if (explicit_m or vision_auto_switched) and prev_sel:
                eval_res["selected_model"] = prev_sel
            self.inference.update(
                {
                    "last_probe_at": utc_now_iso(),
                    "last_probe_mode": "chat_turn",
                    **eval_res,
                }
            )
            task["step_index"] = task["step_total"]
            task["status"] = "completed"
            task.pop("reply_partial", None)
            task["reply"] = cleaned
            task["reply_model"] = model
            task["reply_metrics"] = {"ttft_ms": ttft_final, "tokens_per_sec": tps_final, "duration_ms": dur_ms}
            vis_suffix = " · 视觉看图" if images_b64 else ""
            task["step_label_zh"] = f"{model}{vis_suffix} · 首字 {ttft_final} ms · {tps_final} tok/s"
            task["step_label_en"] = f"{model}{' · Vision' if images_b64 else ''} · TTFT {ttft_final} ms · {tps_final} tok/s"
            if "command_plan" in task:
                task["command_plan"]["execution"].update(
                    {"status": "completed", "exit_code": 0, "duration_ms": dur_ms, "output": cleaned}
                )
            task["updated_at"] = utc_now_iso()
            self._save_task(task)
        self.broker.publish("task_updated", task)

    def _expand_fuzzy_keywords_via_ollama(self, prompt: str, roots: list[str]) -> list[str]:
        """Uses the lightweight router_search small model (e.g. Tencent Hunyuan 1.8B/4B or smallest Ollama) to expand fuzzy search terms."""
        if self.cfg.demo or self.cfg.ssh_monitor_target:
            return []

        sample_entries: list[str] = []
        skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv", "$recycle.bin", "appdata"}
        for root in roots[:6]:
            if not os.path.isdir(root):
                continue
            try:
                for entry in sorted(os.listdir(root))[:20]:
                    if entry.startswith(".") or entry.lower() in skip_dirs:
                        continue
                    sample_entries.append(f"{os.path.basename(root)}/{entry}")
                    if len(sample_entries) >= 50:
                        break
            except OSError:
                continue
            if len(sample_entries) >= 50:
                break

        sys_msg = (
            "你是本地文件检索关键词联想小模型。根据用户口语描述和现有目录列表，"
            "输出严格 JSON：{\"keywords\": [\"词1\", \"词2\", ...]}，最多返回 6 个可能出现在文件名或文件夹名中的中英文关键词/缩写。"
        )
        user_msg = f"用户请求：{prompt}\n现有顶层目录与文件样本：{', '.join(sample_entries) if sample_entries else '未知'}"
        parsed, _, _ = self._call_small_router_json(sys_msg, user_msg, timeout=30)
        if not parsed:
            return []
        kws = parsed.get("keywords") or []
        out: list[str] = []
        seen: set[str] = set()
        for item in kws:
            s = str(item).strip()
            if len(s) >= 2 and s.lower() not in seen:
                seen.add(s.lower())
                out.append(s)
        return out[:6]

    def _search_media_via_ssh(
        self,
        roots: list[str],
        keywords: list[str],
        matched_aliases: list[str],
    ) -> tuple[list[dict[str, Any]], list[str], SSHResult]:
        """Searches authorized RTX directories via PowerShell over SSHChannel and returns up to 12 matches."""
        assert self.ssh_exec_ch is not None
        roots_ps = ps_single_quote(json.dumps(roots, ensure_ascii=True))
        kws_ps = ps_single_quote(json.dumps(keywords, ensure_ascii=True))
        ps = (
            "$ErrorActionPreference = 'SilentlyContinue'; "
            f"$roots = ConvertFrom-Json {roots_ps}; "
            f"$kws = ConvertFrom-Json {kws_ps}; "
            "if (-not $roots -or @($roots).Count -eq 0) { "
            "  $roots = @(\"$env:USERPROFILE\\Desktop\",\"$env:USERPROFILE\\Documents\",\"$env:USERPROFILE\\Videos\",\"$env:USERPROFILE\\Downloads\",\"$env:USERPROFILE\\Pictures\") "
            "}; "
            "$skip = @('.git','node_modules','__pycache__','.venv','venv','$recycle.bin','system volume information','appdata'); "
            "$offline = @(); "
            "$hits = New-Object System.Collections.ArrayList; "
            "foreach ($r in @($roots)) { "
            "  if (-not (Test-Path -LiteralPath $r)) { $offline += [string]$r; continue }; "
            "  $files = Get-ChildItem -LiteralPath $r -File -Recurse -ErrorAction SilentlyContinue; "
            "  foreach ($f in $files) { "
            "    if ($f.Name.StartsWith('.') -or $f.Name.ToLowerInvariant() -eq 'desktop.ini') { continue }; "
            "    $fullLow = $f.FullName.ToLowerInvariant(); "
            "    $blocked = $false; "
            "    foreach ($s in $skip) { if ($fullLow -like \"*\\$s\\*\") { $blocked = $true; break } }; "
            "    if ($blocked) { continue }; "
            "    $matched = @(); "
            "    if ($kws -and @($kws).Count -gt 0) { "
            "      foreach ($k in @($kws)) { "
            "        if ($fullLow.Contains(([string]$k).ToLowerInvariant())) { $matched += [string]$k } "
            "      }; "
            "      if ($matched.Count -eq 0) { continue }; "
            "      $ratio = [double]$matched.Count / [double]@($kws).Count "
            "    } else { "
            "      $ratio = 1.0 "
            "    }; "
            "    [void]$hits.Add([ordered]@{ "
            "      filename = $f.Name; "
            "      path = $f.FullName; "
            "      size_bytes = [int64]$f.Length; "
            "      mtime = [int64]([DateTimeOffset]$f.LastWriteTimeUtc).ToUnixTimeSeconds(); "
            "      match_ratio = [math]::Round($ratio, 3); "
            "      matched = $matched "
            "    }); "
            "    if ($hits.Count -ge 40) { break } "
            "  }; "
            "  if ($hits.Count -ge 40) { break } "
            "}; "
            "$top = @($hits | Sort-Object -Property @{Expression='match_ratio';Descending=$true}, @{Expression='mtime';Descending=$true} | Select-Object -First 12); "
            "[ordered]@{ items = $top; offline = $offline } | ConvertTo-Json -Depth 4 -Compress"
        )
        obj, res = self.ssh_exec_ch.run_powershell_json(ps, timeout=25)
        if not res.ok:
            return [], [], res
        if not isinstance(obj, dict):
            bad_res = SSHResult(
                ok=False,
                exit_code=res.exit_code or 1,
                stdout=res.stdout,
                stderr=res.stderr,
                duration_ms=res.duration_ms,
                error_kind="exec_failed",
                hint_zh="经 SSH 检索 RTX 目录返回了无法解析的结果",
                hint_en="SSH media search on RTX returned invalid JSON payload",
                truncated=res.truncated,
            )
            return [], [], bad_res

        raw_items = obj.get("items") or []
        if isinstance(raw_items, dict):
            raw_items = [raw_items]
        raw_offline = obj.get("offline") or []
        if isinstance(raw_offline, str):
            raw_offline = [raw_offline]
        offline_list = [str(x) for x in raw_offline if str(x).strip()]

        results: list[dict[str, Any]] = []
        for idx, item in enumerate(raw_items[:12], start=1):
            if not isinstance(item, dict):
                continue
            fn = str(item.get("filename") or "").strip()
            full_path = str(item.get("path") or "").strip()
            if not fn and full_path:
                fn = os.path.basename(full_path.replace("\\", "/"))
            if not fn:
                continue
            low_fn = fn.lower()
            size_b = int(item.get("size_bytes") or 0)
            mtime = float(item.get("mtime") or 0.0)
            size_mb = size_b / (1024 * 1024)
            size_str = (
                f"{size_mb / 1024:.1f} GB"
                if size_mb >= 1024
                else (f"{size_mb:.1f} MB" if size_mb >= 1 else f"{max(1, round(size_b / 1024))} KB")
            )
            mtime_str = datetime.datetime.fromtimestamp(mtime).strftime("%m-%d %H:%M") if mtime > 0 else "—"
            meta_tag = f"{size_str} · {mtime_str}" if size_b > 0 or mtime > 0 else "—"
            matched_raw = item.get("matched") or []
            if isinstance(matched_raw, str):
                matched_terms = [matched_raw]
            else:
                matched_terms = [str(m) for m in matched_raw if str(m).strip()]
            ratio = float(item.get("match_ratio") if item.get("match_ratio") is not None else 1.0)
            is_orig = not any(tag in low_fn for tag in ("cut", "export", "final", "subtitled", "成片"))
            if matched_aliases and not matched_terms:
                reason_zh = f"SSH 检索别名目录命中（@{', @'.join(matched_aliases)}）" + ("（原始素材）" if is_orig else "（疑似剪辑成片）")
                reason_en = f"SSH alias folder match (@{', @'.join(matched_aliases)})" + (" (original)" if is_orig else " (edited cut)")
            else:
                kw_label = " ".join(matched_terms) if matched_terms else "授权目录"
                reason_zh = f"经 SSH 检索命中：{kw_label}" + ("（原始素材）" if is_orig else "（疑似剪辑成片）")
                reason_en = f"SSH search match: {kw_label}" + (" (original)" if is_orig else " (edited cut)")
            results.append(
                {
                    "id": f"res_{idx:02d}",
                    "filename": fn,
                    "path": full_path,
                    "timecode": meta_tag,
                    "confidence": round(0.75 + 0.2 * max(0.0, min(1.0, ratio)), 2),
                    "is_camera_original": is_orig,
                    "match_reason_zh": reason_zh,
                    "match_reason_en": reason_en,
                }
            )
        return results, offline_list, res

    def _execute_task(self, task_id: str) -> None:
        with self.lock:
            task = self.tasks.get(task_id)
            if not task:
                return
            t_type = task["type"]

        if t_type == "save_alias":
            cond = task.get("conditions") or {}
            alias = str(cond.get("alias") or "").strip()
            target_path = str(cond.get("path") or "").strip()
            try:
                self.set_workspace_alias(alias, target_path)
                exists_now = os.path.exists(os.path.expanduser(target_path))
                reply_zh = (
                    f"已记住目录别名「{alias}」→ {target_path}"
                    + ("（目录已存在，后续可直接说别名查素材）" if exists_now else "（已写入记忆，当前未检测到该路径，接入磁盘后自动生效）")
                )
                reply_en = f"Saved workspace alias '{alias}' -> {target_path}"
                with self.lock:
                    task["step_index"] = task["step_total"]
                    task["status"] = "completed"
                    task["reply"] = reply_zh
                    task["reply_model"] = "memory"
                    task["step_label_zh"] = reply_zh
                    task["step_label_en"] = reply_en
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update(
                            {"status": "completed", "exit_code": 0, "duration_ms": 5, "output": reply_zh}
                        )
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
            except PermissionError as exc:
                with self.lock:
                    task["status"] = "blocked"
                    task["step_index"] = 1
                    task["reply"] = str(exc)
                    task["reply_model"] = "memory"
                    task["step_label_zh"] = str(exc)
                    task["step_label_en"] = str(exc)
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update(
                            {"status": "blocked", "exit_code": 1, "output": str(exc)}
                        )
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
            except Exception as exc:
                with self.lock:
                    task["status"] = "failed"
                    task["step_index"] = 1
                    task["reply"] = f"保存目录别名失败：{exc}"
                    task["step_label_zh"] = f"保存目录别名失败：{exc}"
                    task["step_label_en"] = f"Failed to save alias: {exc}"
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update(
                            {"status": "failed", "exit_code": 1, "output": str(exc)}
                        )
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        if t_type == "architecture_test":
            self.run_architecture_pipeline_test()
            for _ in range(90):
                with self.lock:
                    st_snap = dict(self.architecture_test_state)
                if not st_snap.get("running"):
                    break
                time.sleep(1.0)
            lines = [str(st_snap.get("summary_zh") or "架构联调完成")]
            for stg in st_snap.get("stages") or []:
                mark = "✓" if stg.get("ok") else "✗"
                lines.append(f"{mark} {stg.get('title_zh')}：{stg.get('note_zh')}")
            reply_zh = "\n".join(lines)
            self.append_chat_memory("user", str(task.get("prompt") or "测试模型组织架构"))
            self.append_chat_memory("assistant", reply_zh, model_name="model-org")
            with self.lock:
                task["step_index"] = task["step_total"]
                task["status"] = "completed" if st_snap.get("ok") else "failed"
                task["reply"] = reply_zh
                task["reply_model"] = "model-org"
                task["step_label_zh"] = st_snap.get("summary_zh") or "联调完成"
                task["step_label_en"] = st_snap.get("summary_en") or "Pipeline test done"
                if "command_plan" in task:
                    task["command_plan"]["execution"].update(
                        {"status": task["status"], "exit_code": 0 if st_snap.get("ok") else 1, "duration_ms": 200, "output": reply_zh}
                    )
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        if t_type == "model_pull":
            mtag = str((task.get("conditions") or {}).get("model") or "").strip()
            self.append_chat_memory("user", str(task.get("prompt") or f"拉取 {mtag}"))

            def _finalize_pull(final_snap: dict[str, Any]) -> None:
                st = str(final_snap.get("status") or "failed")
                if st == "completed":
                    t_status, ec = "completed", 0
                elif st == "cancelled":
                    t_status, ec = "cancelled", 1
                elif st == "blocked":
                    t_status, ec = "blocked", 1
                else:
                    t_status, ec = "failed", 1
                msg_zh = str(final_snap.get("message_zh") or f"拉取 {mtag} 状态：{st}")
                msg_en = str(final_snap.get("message_en") or f"Pull {mtag}: {st}")
                snap_task = None
                with self.lock:
                    t = self.tasks.get(task_id)
                    if not t or t.get("status") == "cancelled":
                        return
                    t["step_index"] = t["step_total"] if t_status == "completed" else 1
                    t["status"] = t_status
                    t["reply"] = msg_zh
                    t["reply_model"] = "model-pull"
                    t["step_label_zh"] = msg_zh
                    t["step_label_en"] = msg_en
                    if "command_plan" in t:
                        t["command_plan"]["execution"].update(
                            {"status": t_status, "exit_code": ec, "output": msg_zh}
                        )
                    t["updated_at"] = utc_now_iso()
                    self._save_task(t)
                    snap_task = dict(t)
                self.append_chat_memory("assistant", msg_zh, model_name="model-pull")
                if snap_task:
                    self.broker.publish("task_updated", snap_task)

            try:
                mp = self.start_model_pull(mtag, on_done=_finalize_pull)
            except Exception as exc:
                err_zh = f"拉取模型 {mtag} 失败：{exc}"
                self.append_chat_memory("assistant", err_zh, model_name="model-pull")
                with self.lock:
                    task["step_index"] = 1
                    task["status"] = "failed"
                    task["reply"] = err_zh
                    task["reply_model"] = "model-pull"
                    task["step_label_zh"] = err_zh
                    task["step_label_en"] = f"Pull failed: {mtag}"
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update(
                            {"status": "failed", "exit_code": 1, "duration_ms": 50, "output": err_zh}
                        )
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
                self.broker.publish("task_updated", task)
                return

            if mp.get("status") == "blocked":
                msg_zh = str(mp.get("message_zh") or "当前模式不支持拉取模型")
                msg_en = str(mp.get("message_en") or "Model pull unavailable in current mode")
                self.append_chat_memory("assistant", msg_zh, model_name="model-pull")
                with self.lock:
                    task["step_index"] = 1
                    task["status"] = "blocked"
                    task["reply"] = msg_zh
                    task["reply_model"] = "model-pull"
                    task["step_label_zh"] = msg_zh
                    task["step_label_en"] = msg_en
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update(
                            {"status": "blocked", "exit_code": 1, "output": msg_zh}
                        )
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
                self.broker.publish("task_updated", task)
                return

            if mp.get("already_running"):
                busy_zh = f"当前已有模型拉取任务在进行中（{mp.get('model')}），请等待完成或先取消后再拉取 {mtag}。"
                busy_en = f"Another model pull is already running ({mp.get('model')}); wait or cancel before pulling {mtag}."
                self.append_chat_memory("assistant", busy_zh, model_name="model-pull")
                with self.lock:
                    task["step_index"] = 1
                    task["status"] = "blocked"
                    task["reply"] = busy_zh
                    task["reply_model"] = "model-pull"
                    task["step_label_zh"] = busy_zh
                    task["step_label_en"] = busy_en
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update(
                            {"status": "blocked", "exit_code": 1, "output": busy_zh}
                        )
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
                self.broker.publish("task_updated", task)
                return

            # Background pull thread started; keep task running until _finalize_pull writes real terminal state
            running_zh = f"正在后台拉取 {mtag}（{mp.get('message_zh')}）…"
            with self.lock:
                if task["status"] in ("completed", "failed", "blocked", "cancelled"):
                    return
                task["step_index"] = 2
                task["status"] = "running"
                task["reply_model"] = "model-pull"
                task["step_label_zh"] = running_zh
                task["step_label_en"] = f"Pulling {mtag} in background…"
                if "command_plan" in task:
                    task["command_plan"]["execution"].update({"status": "running", "output": running_zh})
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        if t_type == "model_self_check":
            mode = str((task.get("conditions") or {}).get("mode") or "static")
            self.append_chat_memory("user", str(task.get("prompt") or "模型自检"))

            def _format_sc_reply(sc_snap: dict[str, Any]) -> str:
                lines = [sc_snap.get("summary_zh", "")]
                for item in sc_snap.get("results") or []:
                    vis = " [看图]" if item.get("supports_vision") else ""
                    sz = f" {item['size_gb']}GB" if item.get("size_gb") else ""
                    lines.append(f"- {item['name']} ({item.get('backend', '')}{sz}{vis})：{item.get('note_zh', '')}")
                return "\n".join(lines)

            def _finalize_self_check(sc_snap: dict[str, Any]) -> None:
                sc_st = str(sc_snap.get("status") or "completed")
                t_status = sc_st if sc_st in ("completed", "failed", "blocked") else "completed"
                reply_zh = _format_sc_reply(sc_snap)
                snap_task = None
                with self.lock:
                    t = self.tasks.get(task_id)
                    if not t or t.get("status") == "cancelled":
                        return
                    t["step_index"] = t["step_total"] if t_status == "completed" else 1
                    t["status"] = t_status
                    t["reply"] = reply_zh
                    t["reply_model"] = "self-check"
                    t["step_label_zh"] = sc_snap.get("summary_zh") or "模型自检完成"
                    t["step_label_en"] = sc_snap.get("summary_en") or "Model self-check complete"
                    if "command_plan" in t:
                        t["command_plan"]["execution"].update(
                            {"status": t_status, "exit_code": 0 if t_status == "completed" else 1, "duration_ms": 120, "output": reply_zh}
                        )
                    t["updated_at"] = utc_now_iso()
                    self._save_task(t)
                    snap_task = dict(t)
                self.append_chat_memory("assistant", reply_zh, model_name="self-check")
                if snap_task:
                    self.broker.publish("task_updated", snap_task)

            if mode != "live":
                sc = self.run_models_self_check(mode=mode)
                _finalize_self_check(sc)
                return

            sc = self.run_models_self_check(mode="live", on_done=_finalize_self_check)
            if sc.get("status") == "blocked":
                _finalize_self_check(sc)
                return
            if sc.get("already_running"):
                busy_zh = "当前已有模型实测自检正在运行，请等待其完成。"
                busy_en = "A live model self-check is already running; please wait for completion."
                self.append_chat_memory("assistant", busy_zh, model_name="self-check")
                with self.lock:
                    task["step_index"] = 1
                    task["status"] = "blocked"
                    task["reply"] = busy_zh
                    task["reply_model"] = "self-check"
                    task["step_label_zh"] = busy_zh
                    task["step_label_en"] = busy_en
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update({"status": "blocked", "exit_code": 1, "output": busy_zh})
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
                self.broker.publish("task_updated", task)
                return
            if sc.get("running"):
                with self.lock:
                    if task["status"] in ("completed", "failed", "blocked", "cancelled"):
                        return
                    task["step_index"] = 2
                    task["status"] = "running"
                    task["reply_model"] = "self-check"
                    task["step_label_zh"] = sc.get("summary_zh") or "正在逐个实测模型…"
                    task["step_label_en"] = sc.get("summary_en") or "Live-testing models…"
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update({"status": "running", "output": task["step_label_zh"]})
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
                self.broker.publish("task_updated", task)
            return

        if t_type == "app_action":
            cond = task.get("conditions") or {}
            act = str(cond.get("action") or "launch")
            self.append_chat_memory("user", str(task.get("prompt") or ""))
            if act == "stop":
                res = self.stop_stress_or_tool()
            else:
                res = self.launch_local_tool(str(cond.get("tool_id") or "tuba"), task_id=task_id)
            ok = bool(res.get("ok"))
            res_status = str(res.get("status") or ("completed" if ok else "failed"))
            msg_zh = str(res.get("message_zh") or "")
            msg_en = str(res.get("message_en") or msg_zh)

            if res_status == "running":
                # Keep task running until background load verification transitions it to completed/failed
                with self.lock:
                    if task["status"] in ("completed", "failed", "blocked", "cancelled"):
                        return
                    task["step_index"] = 2
                    task["status"] = "running"
                    task["reply"] = msg_zh
                    task["reply_model"] = "rtx-exec"
                    task["step_label_zh"] = msg_zh
                    task["step_label_en"] = msg_en
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update({"status": "running", "output": msg_zh})
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
                self.broker.publish("task_updated", task)
                return

            final_status = res_status if res_status in ("completed", "failed", "blocked", "cancelled") else ("completed" if ok else "failed")
            self.append_chat_memory("assistant", msg_zh, model_name="rtx-exec")
            with self.lock:
                task["step_index"] = task["step_total"] if final_status == "completed" else 1
                task["status"] = final_status
                task["reply"] = msg_zh
                task["reply_model"] = "rtx-exec"
                task["step_label_zh"] = msg_zh
                task["step_label_en"] = msg_en
                if "command_plan" in task:
                    task["command_plan"]["execution"].update(
                        {"status": final_status, "exit_code": 0 if final_status == "completed" else 1, "duration_ms": 80, "output": msg_zh}
                    )
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        if t_type == "llm_chat":
            self._execute_llm_chat(task_id)
            return

        if t_type == "shell_exec":
            raw_cmd = str(task.get("conditions", {}).get("command") or "").strip()
            shell_cap = self.current_capabilities()["shell_exec"]
            if not shell_cap["available"]:
                with self.lock:
                    task["status"] = "blocked"
                    task["step_index"] = 1
                    task["step_label_zh"] = shell_cap["reason_zh"]
                    task["step_label_en"] = shell_cap["reason_en"]
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update(
                            {"status": "blocked", "exit_code": 1, "output": shell_cap["reason_zh"]}
                        )
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
                self.broker.publish("task_updated", task)
                return

            t0 = time.perf_counter()
            err_kind: str | None = None
            hint_zh = ""
            hint_en = ""
            if self.cfg.demo:
                exit_code = 0
                out_text = f"[demo] simulated execution of: {raw_cmd}"
            elif self.ssh_exec_ch is not None:
                ssh_res = self.ssh_exec_ch.run_powershell(raw_cmd, timeout=20, max_output=1200)
                exit_code = ssh_res.exit_code
                err_kind = ssh_res.error_kind
                hint_zh = ssh_res.hint_zh
                hint_en = ssh_res.hint_en
                combined = ((ssh_res.stdout or "") + ("\n" + ssh_res.stderr if ssh_res.stderr else "")).strip()
                if not ssh_res.ok and hint_zh:
                    out_text = f"{hint_zh}\n{combined}".strip() if combined else hint_zh
                else:
                    out_text = combined
            else:
                try:
                    if platform.system() == "Windows":
                        proc = subprocess.run(
                            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", raw_cmd],
                            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20,
                        )
                    else:
                        proc = subprocess.run(
                            ["/bin/sh", "-c", raw_cmd],
                            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20,
                        )
                    exit_code = proc.returncode
                    out_text = ((proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")).strip()
                    if len(out_text) > 1200:
                        out_text = out_text[:1200] + "\n…(truncated)"
                except subprocess.TimeoutExpired:
                    exit_code = 124
                    err_kind = "timeout"
                    out_text = "Execution timed out (20s limit)"
                except Exception as exc:
                    exit_code = 1
                    err_kind = "exec_failed"
                    out_text = str(exc)

            dur_ms = round((time.perf_counter() - t0) * 1000)
            ok = exit_code == 0
            if ok:
                lbl_zh = f"执行完成（exit 0 · {dur_ms} ms）"
                lbl_en = f"Executed (exit 0 · {dur_ms} ms)"
            elif hint_zh:
                lbl_zh = hint_zh
                lbl_en = hint_en or f"Failed (exit {exit_code})"
            else:
                lbl_zh = f"执行失败（exit {exit_code}）"
                lbl_en = f"Failed (exit {exit_code})"
            with self.lock:
                task["step_index"] = task["step_total"]
                task["status"] = "completed" if ok else "failed"
                task["step_label_zh"] = lbl_zh
                task["step_label_en"] = lbl_en
                if "command_plan" in task:
                    exec_meta: dict[str, Any] = {
                        "status": "completed" if ok else "failed",
                        "exit_code": exit_code,
                        "duration_ms": dur_ms,
                        "output": out_text,
                    }
                    if err_kind:
                        exec_meta["error_kind"] = err_kind
                    task["command_plan"]["execution"].update(exec_meta)
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        if t_type == "desktop_screenshot":
            cap = self.current_capabilities()["desktop_screenshot"]
            if not cap["available"]:
                with self.lock:
                    task["step_index"] = 1
                    task["status"] = "blocked"
                    task["step_label_zh"] = cap["reason_zh"]
                    task["step_label_en"] = cap["reason_en"]
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update(
                            {"status": "blocked", "exit_code": 1, "output": cap["reason_zh"]}
                        )
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
                self.broker.publish("task_updated", task)
                return
            shot = self.capture_virtual_desktop_screenshot()
            ok = bool(shot.get("ok", True)) and bool(shot.get("url"))
            with self.lock:
                task["step_index"] = task["step_total"] if ok else 1
                task["status"] = "completed" if ok else ("blocked" if shot.get("error") in ("needs_rtx_deploy", "screen_locked_or_blank") else "failed")
                task["step_label_zh"] = f"已截屏回传（{shot['resolution']}）" if ok else str(shot.get("message_zh") or "截屏失败")
                task["step_label_en"] = f"Screenshot captured ({shot['resolution']})" if ok else str(shot.get("message_en") or "Screenshot failed")
                if "command_plan" in task:
                    task["command_plan"]["execution"].update(
                        {
                            "status": task["status"],
                            "exit_code": 0 if ok else 1,
                            "duration_ms": shot["duration_ms"],
                            "artifact_url": shot.get("url"),
                        }
                    )
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        if t_type == "virtual_desktop_prepare":
            cap = self.current_capabilities()["virtual_desktop"]
            if not cap["available"] and self._runtime_mode() != "local_windows":
                with self.lock:
                    task["step_index"] = 1
                    task["status"] = "blocked"
                    task["step_label_zh"] = cap["reason_zh"]
                    task["step_label_en"] = cap["reason_en"]
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update(
                            {"status": "blocked", "exit_code": 1, "output": cap["reason_zh"]}
                        )
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
                self.broker.publish("task_updated", task)
                return
            res = self.prepare_virtual_desktop()
            ok = bool(res.get("ok", True))
            with self.lock:
                task["step_index"] = task["step_total"] if ok else 1
                task["status"] = "completed" if ok else ("blocked" if res.get("error") == "needs_rtx_deploy" else "failed")
                task["step_label_zh"] = res.get("message_zh") or ("演示桌面可用" if ok else "桌面检查失败")
                task["step_label_en"] = "Desktop captured" if ok else str(res.get("error") or "Desktop check failed")
                if "command_plan" in task:
                    task["command_plan"]["execution"].update({"status": task["status"], "exit_code": 0 if ok else 1, "duration_ms": res["duration_ms"], "artifact_url": (res.get("frame") or {}).get("url")})
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        if t_type == "inference_probe":
            cap = self.current_capabilities()["inference_probe"]
            if not cap["available"]:
                with self.lock:
                    task["step_index"] = 1
                    task["status"] = "blocked"
                    task["step_label_zh"] = cap["reason_zh"]
                    task["step_label_en"] = cap["reason_en"]
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update(
                            {"status": "blocked", "exit_code": 1, "output": cap["reason_zh"]}
                        )
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
                self.broker.publish("task_updated", task)
                return
            probe = self.run_inference_probe()
            p_status = str(probe.get("status") or "")
            if p_status == "blocked":
                t_status, ec = "blocked", 1
            elif p_status in ("offline", "error") or probe.get("last_ttft_ms") is None:
                t_status, ec = "failed", 1
            else:
                t_status, ec = "completed", 0
            with self.lock:
                task["step_index"] = task["step_total"] if t_status == "completed" else 1
                task["status"] = t_status
                task["step_label_zh"] = probe["diagnosis_zh"]
                task["step_label_en"] = probe["diagnosis_en"]
                if "command_plan" in task:
                    probe_exec: dict[str, Any] = {
                        "status": t_status,
                        "exit_code": ec,
                        "duration_ms": probe.get("last_ttft_ms"),
                        "output": probe.get("diagnosis_zh"),
                    }
                    if probe.get("error_kind"):
                        probe_exec["error_kind"] = probe["error_kind"]
                    task["command_plan"]["execution"].update(probe_exec)
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        # Media / file search over authorized roots (alias-first, literal match, then on-demand Ollama fuzzy expansion)
        media_cap = self.current_capabilities()["media_search"]
        if not media_cap["available"]:
            with self.lock:
                task["status"] = "blocked"
                task["step_index"] = 1
                task["results"] = []
                task["step_label_zh"] = media_cap["reason_zh"]
                task["step_label_en"] = media_cap["reason_en"]
                if "command_plan" in task:
                    task["command_plan"]["execution"].update(
                        {"status": "blocked", "exit_code": 1, "output": media_cap["reason_zh"]}
                    )
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        hits: list[dict[str, Any]] = []
        cond = task.get("conditions", {})
        keywords = [k.lower() for k in cond.get("keywords", []) if k]
        matched_aliases = [str(a) for a in (cond.get("matched_aliases") or []) if a]
        with self.lock:
            alias_map = dict(self.workspace_aliases)

        if self._runtime_mode() == "ssh_exec_bridge" and self.ssh_exec_ch is not None:
            remote_roots: list[str] = []
            if matched_aliases:
                for a in matched_aliases:
                    if a in alias_map and self._is_dir_within_authorized_roots(alias_map[a])[0]:
                        remote_roots.append(alias_map[a])
            else:
                remote_roots = [str(r).strip() for r in self.cfg.media_roots if str(r).strip()]

            ssh_hits, ssh_offline, ssh_res = self._search_media_via_ssh(remote_roots, keywords, matched_aliases)
            with self.lock:
                if self.tasks[task_id]["status"] == "cancelled":
                    return
                if not ssh_res.ok:
                    err_zh = ssh_res.hint_zh or f"SSH 素材检索失败（exit {ssh_res.exit_code}）"
                    err_en = ssh_res.hint_en or f"SSH media search failed (exit {ssh_res.exit_code})"
                    task["status"] = "failed"
                    task["step_index"] = 1
                    task["results"] = []
                    task["offline_roots"] = ssh_offline
                    task["step_label_zh"] = err_zh
                    task["step_label_en"] = err_en
                    if "command_plan" in task:
                        exec_meta = {
                            "status": "failed",
                            "exit_code": ssh_res.exit_code,
                            "duration_ms": ssh_res.duration_ms,
                            "output": err_zh,
                        }
                        if ssh_res.error_kind:
                            exec_meta["error_kind"] = ssh_res.error_kind
                        task["command_plan"]["execution"].update(exec_meta)
                else:
                    task["offline_roots"] = ssh_offline
                    task["results"] = ssh_hits[:12]
                    task["step_index"] = 5
                    task["status"] = "completed"
                    if ssh_hits:
                        task["step_label_zh"] = f"已通过 SSH 执行通道检索完成 · 共 {len(ssh_hits)} 条"
                        task["step_label_en"] = f"SSH media search done · {len(ssh_hits)} matches"
                    else:
                        task["step_label_zh"] = "经 SSH 检索未找到匹配文件"
                        task["step_label_en"] = "No matching files found on RTX via SSH"
                    if "command_plan" in task:
                        task["command_plan"]["execution"].update(
                            {
                                "status": "completed",
                                "exit_code": 0,
                                "duration_ms": ssh_res.duration_ms,
                                "output": task["step_label_zh"],
                            }
                        )
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        if matched_aliases:
            roots = [
                os.path.expanduser(alias_map[a])
                for a in matched_aliases
                if a in alias_map and self._is_dir_within_authorized_roots(alias_map[a])[0]
            ]
        else:
            all_roots = self._effective_media_roots()
            prompt_low = str(task.get("prompt") or "").lower()
            root_hints = {
                "desktop": ("桌面", "desktop"),
                "downloads": ("下载", "download"),
                "documents": ("文档", "document"),
            }
            hinted = [k for k, cues in root_hints.items() if any(c in prompt_low for c in cues)]
            if hinted:
                narrowed = [r for r in all_roots if os.path.basename(r).lower() in hinted]
                roots = narrowed or all_roots
            else:
                roots = all_roots

        skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv", "$recycle.bin", "system volume information", "appdata"}

        def _scan_roots(scan_roots: list[str], scan_kws: list[str], fuzzy_tag: bool = False) -> tuple[list[dict[str, Any]], list[str]]:
            offline_list: list[str] = []
            scored: list[tuple[float, float, dict[str, Any]]] = []
            for root in scan_roots:
                if not os.path.exists(root):
                    offline_list.append(root)
                    continue
                root_base_low = os.path.basename(root.rstrip("/\\")).lower()
                for dirpath, dirnames, filenames in os.walk(root):
                    dirnames[:] = [d for d in dirnames if d.lower() not in skip_dirs and not d.startswith(".")]
                    with self.lock:
                        if self.tasks[task_id]["status"] == "cancelled":
                            return [], offline_list
                    rel_dir = os.path.relpath(dirpath, root)
                    dir_low = ("" if rel_dir == "." else rel_dir).lower()
                    for fn in filenames:
                        if fn.startswith(".") or fn.lower() == "desktop.ini":
                            continue
                        low_fn = fn.lower()
                        combined_low = f"{root_base_low}/{dir_low}/{low_fn}"
                        if scan_kws:
                            matched = [k for k in scan_kws if k in combined_low]
                            if not matched:
                                continue
                            match_ratio = len(matched) / len(scan_kws)
                        else:
                            matched = []
                            match_ratio = 1.0
                        full = os.path.join(dirpath, fn)
                        try:
                            st = os.stat(full)
                            size_mb = st.st_size / (1024 * 1024)
                            mtime = st.st_mtime
                            mtime_str = datetime.datetime.fromtimestamp(mtime).strftime("%m-%d %H:%M")
                            size_str = f"{size_mb / 1024:.1f} GB" if size_mb >= 1024 else (f"{size_mb:.1f} MB" if size_mb >= 1 else f"{max(1, round(st.st_size / 1024))} KB")
                            meta_tag = f"{size_str} · {mtime_str}"
                        except OSError:
                            mtime = 0.0
                            meta_tag = "—"
                        is_orig = not any(tag in low_fn for tag in ("cut", "export", "final", "subtitled", "成片"))
                        in_folder = bool(matched) and all(k in dir_low for k in matched)
                        if fuzzy_tag:
                            reason_zh = f"本地模型模糊联想命中：{' '.join(matched)}" + ("（原始素材）" if is_orig else "（疑似剪辑成片）")
                            reason_en = f"Local LLM fuzzy match: {' '.join(matched)}" + (" (original)" if is_orig else " (edited cut)")
                        elif matched_aliases and not matched:
                            reason_zh = f"别名目录命中（@{', @'.join(matched_aliases)}）" + ("（原始素材）" if is_orig else "（疑似剪辑成片）")
                            reason_en = f"Alias folder match (@{', @'.join(matched_aliases)})" + (" (original)" if is_orig else " (edited cut)")
                        else:
                            reason_zh = ("目录命中：" + " ".join(matched) if in_folder else "路径/文件名命中：" + (" ".join(matched) if matched else "授权目录")) + ("（原始素材）" if is_orig else "（疑似剪辑成片）")
                            reason_en = ("Folder match: " + " ".join(matched) if in_folder else "Path match: " + (" ".join(matched) if matched else "authorized root")) + (" (original)" if is_orig else " (edited cut)")
                        scored.append(
                            (
                                match_ratio,
                                mtime,
                                {
                                    "id": f"res_{len(scored) + 1:02d}",
                                    "filename": fn,
                                    "path": full,
                                    "timecode": meta_tag,
                                    "confidence": round((0.68 if fuzzy_tag else 0.75) + 0.2 * match_ratio, 2),
                                    "is_camera_original": is_orig,
                                    "match_reason_zh": reason_zh,
                                    "match_reason_en": reason_en,
                                },
                            )
                        )
                        if len(scored) >= 40:
                            break
                    if len(scored) >= 40:
                        break
            scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
            return [item for _, _, item in scored[:12]], offline_list

        if roots:
            hits, offline = _scan_roots(roots, keywords, fuzzy_tag=False)
            with self.lock:
                if self.tasks[task_id]["status"] == "cancelled":
                    return

            fuzzy_used: list[str] = []
            if not hits and keywords and not self.cfg.demo and not self.cfg.ssh_monitor_target:
                with self.lock:
                    task["step_index"] = 2
                    task["step_label_zh"] = "字面未命中，正在用本地模型做模糊语义联想…"
                    task["step_label_en"] = "No exact match; expanding fuzzy terms via local LLM…"
                    task["updated_at"] = utc_now_iso()
                    self._save_task(task)
                self.broker.publish("task_updated", task)
                fuzzy_kws = self._expand_fuzzy_keywords_via_ollama(str(task.get("prompt") or ""), roots)
                if fuzzy_kws:
                    fuzzy_used = fuzzy_kws
                    hits, offline = _scan_roots(roots, [k.lower() for k in fuzzy_kws], fuzzy_tag=True)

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
                if hits and fuzzy_used:
                    task["step_label_zh"] = f"本地模型模糊检索完成 · 共 {len(hits)} 条（联想：{'/'.join(fuzzy_used[:3])}）"
                    task["step_label_en"] = f"Fuzzy search done · {len(hits)} matches ({'/'.join(fuzzy_used[:3])})"
                elif hits:
                    task["step_label_zh"] = f"检索完成 · 共 {len(hits)} 条"
                    task["step_label_en"] = f"Done · {len(hits)} matches"
                else:
                    task["step_label_zh"] = "未找到匹配文件（可先输入「记住 别名 在 路径」绑定素材目录）"
                    task["step_label_en"] = "No matches in authorized roots (use 'alias name=path' to bind a folder)"
                if "command_plan" in task:
                    task["command_plan"]["execution"].update({"status": "completed", "exit_code": 0})
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        if not self.cfg.demo:
            # Never fabricate demo hits in real mode; report the exact operational constraint truthfully.
            if self.cfg.ssh_monitor_target:
                msg_zh = "未执行：当前为 Mac 只读 SSH 监测模式，需在 RTX 端启动服务才能查素材"
                msg_en = "Not executed: Mac read-only SSH monitor mode; run daemon on RTX to search files"
            else:
                msg_zh = "未执行：尚未配置授权素材目录（--media-root）"
                msg_en = "Not executed: no authorized --media-root configured"
            with self.lock:
                task["status"] = "blocked"
                task["step_index"] = 1
                task["results"] = []
                task["step_label_zh"] = msg_zh
                task["step_label_en"] = msg_en
                if "command_plan" in task:
                    task["command_plan"]["execution"].update({"status": "blocked", "exit_code": 1})
                task["updated_at"] = utc_now_iso()
                self._save_task(task)
            self.broker.publish("task_updated", task)
            return

        # Demo progressive results when running explicitly in --demo mode without --media-root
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
    def get_inventory(self, use_cache: bool = False) -> dict[str, Any]:
        if use_cache and self._inventory_cache is not None:
            ts, cached_val = self._inventory_cache
            if (time.time() - ts) < 12.0:
                return cached_val
        with self.lock:
            sc_map = {r["name"]: r for r in (self.self_check_state.get("results") or [])}
            runs_snap = {k: (v[-1] if v else None, len(v)) for k, v in self.model_runs.items()}

        def _enrich(entry: dict[str, Any]) -> dict[str, Any]:
            name = str(entry.get("name") or "")
            last_run, run_cnt = runs_snap.get(name, (None, 0))
            sc = sc_map.get(name)
            entry.setdefault("backend", "ollama" if entry.get("location") == "ollama" else "folder")
            entry.setdefault("capabilities", ["completion"] if entry.get("runnable") else [])
            entry.setdefault("supports_vision", "vision" in entry["capabilities"])
            entry["run_count"] = run_cnt
            entry["last_ttft_ms"] = last_run["ttft_ms"] if last_run else None
            entry["last_tokens_per_sec"] = last_run["tokens_per_sec"] if last_run else None
            entry["self_check_status"] = sc["status"] if sc else ("ok" if last_run else ("ready" if entry.get("runnable") else "warning"))
            entry["self_check_note_zh"] = sc["note_zh"] if sc else None
            entry["self_check_note_en"] = sc["note_en"] if sc else None
            return entry

        if self.cfg.demo:
            win = [
                _enrich({
                    "name": "qwen4:14b-q4_K_M",
                    "backend": "ollama",
                    "location": "ollama",
                    "size_gb": 9.6,
                    "quant": "Q4_K_M",
                    "state": "loaded",
                    "runnable": True,
                    "capabilities": ["completion", "vision", "tools"],
                    "supports_vision": True,
                }),
                _enrich({
                    "name": "whisper-large-v3-turbo",
                    "backend": "folder",
                    "location": "D:\\Models\\whisper-large-v3-turbo",
                    "size_gb": 1.6,
                    "quant": "FP16",
                    "state": "downloaded",
                    "runnable": False,
                    "capabilities": [],
                    "supports_vision": False,
                }),
                _enrich({
                    "name": "siglip-so400m-patch14",
                    "backend": "folder",
                    "location": "D:\\Models\\siglip-so400m",
                    "size_gb": 1.7,
                    "quant": "FP16",
                    "state": "downloaded",
                    "runnable": False,
                    "capabilities": [],
                    "supports_vision": False,
                }),
            ] + [_enrich(cm) for cm in self._discover_cloud_models()]
            wsl = [
                _enrich({
                    "name": "deepseek-r1:32b-q4",
                    "backend": "ollama",
                    "location": "/home/spark/.cache/ollama",
                    "size_gb": 19.8,
                    "quant": "Q4_K_M",
                    "state": "downloaded",
                    "runnable": True,
                    "capabilities": ["completion", "thinking"],
                    "supports_vision": False,
                })
            ]
            return {"checked_at": utc_now_iso(), "windows": win, "wsl": wsl}

        if self.cfg.ssh_monitor_target:
            with self.lock:
                models = list(self.ssh_models)
                procs = [str(p.get("name", "")).lower() for p in self.external_processes]
            ollama_up = any("ollama" in p or "llama" in p or "vllm" in p for p in procs)
            win_models = [
                _enrich({
                    "name": entry,
                    "backend": "folder",
                    "location": f"%USERPROFILE%\\models\\{entry}",
                    "size_gb": None,
                    "quant": "local",
                    "state": "loaded" if ollama_up else "downloaded",
                    "runnable": False,
                })
                for entry in models
            ]
            return {"checked_at": utc_now_iso(), "windows": win_models, "wsl": []}

        win_models: list[dict[str, Any]] = []
        seen_names: set[str] = set()
        # 1. Query runnable Ollama models (with cached /api/show vision & tool capabilities)
        try:
            req = urllib.request.Request(f"{self.cfg.ollama_url.rstrip('/')}/api/tags", method="GET")
            with _local_urlopen(req, timeout=2) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for m in data.get("models") or []:
                name = str(m.get("name") or "").strip()
                if not name or name in seen_names:
                    continue
                seen_names.add(name)
                size_bytes = safe_float(m.get("size"))
                cap_info = self._query_ollama_capabilities(name)
                win_models.append(
                    _enrich({
                        "name": name,
                        "backend": "ollama",
                        "location": "ollama",
                        "size_gb": round(size_bytes / (1024**3), 1) if size_bytes else None,
                        "quant": str((m.get("details") or {}).get("quantization_level") or "ollama"),
                        "state": "downloaded",
                        "runnable": True,
                        "capabilities": cap_info.get("capabilities") or ["completion"],
                        "supports_vision": bool(cap_info.get("supports_vision")),
                    })
                )
        except Exception:
            pass

        # 2. Discover local GGUF + llama.cpp models (e.g. ~/models/qwen4 + llama-server.exe)
        for gm in self._discover_local_gguf_models():
            if gm["name"] not in seen_names:
                seen_names.add(gm["name"])
                win_models.append(_enrich(gm))

        # 3. Discover optional OpenAI-compatible Cloud API models (0 GB local VRAM for Advantage Hybrid Layout)
        for cm in self._discover_cloud_models():
            if cm["name"] not in seen_names:
                seen_names.add(cm["name"])
                win_models.append(_enrich(cm))

        res_inv = {"checked_at": utc_now_iso(), "windows": win_models, "wsl": []}
        self._inventory_cache = (time.time(), res_inv)
        return res_inv

    # ------------------------------------------------------------------
    # Runtime Mode & Unified Capability Table (Single Source of Truth)
    # ------------------------------------------------------------------
    def _runtime_mode(self) -> str:
        """Returns active runtime mode: demo | local_windows | ssh_exec_bridge | ssh_readonly | local_non_windows."""
        return _mode_for(self.cfg, self.ssh_exec_ch is not None)

    def current_capabilities(self) -> dict[str, dict[str, Any]]:
        """Single source of truth for which capabilities are available in the current runtime mode."""
        mode = self._runtime_mode()
        allow_exec = bool(self.cfg.allow_exec)
        allow_sys = bool(self.cfg.allow_system_control)
        has_roots = bool(self._effective_media_roots())
        ollama_url = str(self.cfg.ollama_url or "")
        ollama_is_loopback = ("127.0.0.1" in ollama_url) or ("localhost" in ollama_url) or ("[::1]" in ollama_url)
        with self.lock:
            vd_ready = self.virtual_desktop.get("capture_ready") is True
            vd_reason = self.virtual_desktop.get("message_zh") or "尚未验证截屏，请先检查桌面"
            vd_en = "Desktop capture verified" if vd_ready else "Desktop capture unverified or unavailable"

        def _cap(available: bool, via: str, reason_zh: str, reason_en: str) -> dict[str, Any]:
            return {
                "available": available,
                "via": via,
                "reason_zh": reason_zh,
                "reason_en": reason_en,
            }

        if mode == "demo":
            return {
                "dual_stress": _cap(True, "demo", "演示模式可模拟无屏双烤压测", "Demo mode simulates dual stress"),
                "tool_launch": _cap(True, "demo", "演示模式可模拟启动本机工具", "Demo mode simulates local tool launch"),
                "media_search": _cap(True, "demo", "演示模式支持素材目录检索", "Demo mode supports media search"),
                "desktop_screenshot": _cap(True, "demo", "演示模式可生成示例虚拟桌面截图", "Demo mode generates sample desktop screenshot"),
                "virtual_desktop": _cap(True, "demo", "演示模式虚拟桌面已就绪", "Demo mode virtual desktop is ready"),
                "inference_probe": _cap(True, "demo", "演示模式可模拟首字延迟与吞吐测速", "Demo mode simulates TTFT/throughput probe"),
                "llm_chat": _cap(True, "demo", "演示模式可模拟大模型对话", "Demo mode simulates LLM chat"),
                "model_pull": _cap(True, "demo", "演示模式可模拟后台拉取模型", "Demo mode simulates background model pull"),
                "shell_exec": _cap(True, "demo", "演示模式可模拟受控命令执行", "Demo mode simulates shell execution"),
                "todesk_service": _cap(True, "demo", "演示模式可模拟 ToDesk 放行与收回", "Demo mode simulates ToDesk service control"),
            }

        if mode == "local_windows":
            return {
                "dual_stress": _cap(
                    allow_exec,
                    "local_windows" if allow_exec else "none",
                    "Windows RTX 本机已开启 --allow-exec，可启动带 88°C 温控保护的无屏双烤" if allow_exec else "未开启受控执行权限（需在 Windows RTX 端加 --allow-exec 启动）",
                    "Enabled on local Windows RTX with --allow-exec (88°C cutoff)" if allow_exec else "Controlled execution disabled (start Windows RTX daemon with --allow-exec)",
                ),
                "tool_launch": _cap(
                    allow_exec,
                    "local_windows" if allow_exec else "none",
                    "Windows RTX 本机已开启 --allow-exec，可受控启动本机工具" if allow_exec else "未开启受控执行权限（需在 Windows RTX 端加 --allow-exec 启动）",
                    "Enabled on local Windows RTX with --allow-exec" if allow_exec else "Controlled execution disabled (start Windows RTX daemon with --allow-exec)",
                ),
                "media_search": _cap(
                    has_roots,
                    "local_fs" if has_roots else "none",
                    "可在已授权的 --media-root 或本机用户目录内检索素材" if has_roots else "尚未配置授权素材目录（--media-root）",
                    "Can search files within authorized --media-root directories" if has_roots else "No authorized --media-root configured",
                ),
                "desktop_screenshot": _cap(vd_ready, "local_windows", vd_reason, vd_en),
                "virtual_desktop": _cap(vd_ready, "local_windows", vd_reason, vd_en),
                "inference_probe": _cap(
                    True,
                    "local_inference",
                    "可探测本机推理端点（Ollama / llama.cpp / 云端网关）",
                    "Can probe local inference endpoint (Ollama / llama.cpp / cloud gateway)",
                ),
                "llm_chat": _cap(
                    True,
                    "local_inference",
                    "可调用本机已安装模型或云端网关进行对话",
                    "Can chat via local models or configured cloud gateway",
                ),
                "model_pull": _cap(
                    allow_exec,
                    "local_ollama" if allow_exec else "none",
                    "Windows RTX 本机已开启 --allow-exec，可通过本机 Ollama 拉取模型" if allow_exec else "未开启受控执行权限（需加 --allow-exec 才允许拉取模型）",
                    "Enabled on local Windows RTX with --allow-exec" if allow_exec else "Controlled execution disabled (--allow-exec required to pull models)",
                ),
                "shell_exec": _cap(
                    allow_exec,
                    "local_powershell" if allow_exec else "none",
                    "Windows RTX 本机已开启 --allow-exec，可执行受控 PowerShell 命令" if allow_exec else "未开启受控执行权限（需加 --allow-exec 启动）",
                    "Enabled on local Windows RTX with --allow-exec" if allow_exec else "Controlled execution disabled (--allow-exec required)",
                ),
                "todesk_service": _cap(
                    allow_sys,
                    "windows_sc" if allow_sys else "none",
                    "已开启 --allow-system-control，可尝试启停 ToDesk_Service（需要管理员权限）" if allow_sys else "未开启 --allow-system-control，无法启停 Windows ToDesk_Service 服务",
                    "Enabled via --allow-system-control (requires admin rights for sc.exe)" if allow_sys else "System service control disabled (--allow-system-control required)",
                ),
            }

        if mode == "ssh_exec_bridge":
            assert self.ssh_exec_ch is not None
            exec_ep = f"{self.ssh_exec_ch.target}:{self.ssh_exec_ch.port}"
            no_desktop_zh = "通过 SSH 执行通道做不到：SSH 会话没有用户桌面。需要 RTX 上登录时启动的服务（部署后通过 SSH 隧道连接）"
            no_desktop_en = (
                "Not available over SSH execution channel: SSH sessions have no user desktop. "
                "Requires the logon service on RTX (connected via SSH tunnel after deployment)."
            )
            remote_ollama_ok = not ollama_is_loopback
            roots_desc_zh = (
                f"可通过 SSH 执行通道（{exec_ep}）在 RTX 授权目录内检索素材"
                if has_roots
                else f"可通过 SSH 执行通道（{exec_ep}）在 RTX 用户常用目录内检索素材（可配置 --media-root 缩小范围）"
            )
            roots_desc_en = (
                f"Can search authorized RTX directories via SSH execution channel ({exec_ep})"
                if has_roots
                else f"Can search RTX default user directories via SSH execution channel ({exec_ep})"
            )
            return {
                "dual_stress": _cap(False, "none", no_desktop_zh, no_desktop_en),
                "tool_launch": _cap(False, "none", no_desktop_zh, no_desktop_en),
                "media_search": _cap(True, "ssh_exec", roots_desc_zh, roots_desc_en),
                "desktop_screenshot": _cap(False, "none", no_desktop_zh, no_desktop_en),
                "virtual_desktop": _cap(False, "none", no_desktop_zh, no_desktop_en),
                "inference_probe": _cap(
                    True,
                    "remote_ollama" if remote_ollama_ok else "ssh_exec",
                    (
                        f"可通过已配置的远端推理端点（{ollama_url}）测速"
                        if remote_ollama_ok
                        else f"可通过 SSH 执行通道（{exec_ep}）在 RTX 本机请求 Ollama（127.0.0.1:11434）测速"
                    ),
                    (
                        f"Can probe configured remote Ollama endpoint ({ollama_url})"
                        if remote_ollama_ok
                        else f"Can probe RTX local Ollama (127.0.0.1:11434) via SSH execution channel ({exec_ep})"
                    ),
                ),
                "llm_chat": _cap(
                    remote_ollama_ok,
                    "remote_ollama" if remote_ollama_ok else "none",
                    (
                        f"可通过已配置的远端推理端点（{ollama_url}）进行对话"
                        if remote_ollama_ok
                        else "当前为 SSH 执行桥接模式，未直连 RTX 推理 HTTP 端口（部署后通过 SSH 隧道连接即可对话）"
                    ),
                    (
                        f"Can chat via configured remote Ollama endpoint ({ollama_url})"
                        if remote_ollama_ok
                        else "SSH execution bridge mode; RTX HTTP inference endpoint not connected directly (connect via SSH tunnel after deployment)"
                    ),
                ),
                "model_pull": _cap(
                    False,
                    "none",
                    "当前为 SSH 执行桥接模式，不支持直接拉取模型；请部署 RTX 登录服务并通过 SSH 隧道连接",
                    "SSH execution bridge mode; model pull requires the RTX daemon connected via SSH tunnel",
                ),
                "shell_exec": _cap(
                    True,
                    "ssh_exec",
                    f"已配置独立 SSH 执行通道（{exec_ep}）并开启 --allow-exec，可执行受控命令与磁盘查询",
                    f"Dedicated SSH execution channel ({exec_ep}) enabled with --allow-exec for commands and disk checks",
                ),
                "todesk_service": _cap(False, "none", no_desktop_zh, no_desktop_en),
            }

        if mode == "ssh_readonly":
            remote_ollama_ok = not ollama_is_loopback
            shell_reason_zh = (
                self.ssh_exec_rejected_reason_zh
                if self.ssh_exec_rejected_reason_zh
                else "当前为只读 SSH 监控桥接模式，未配置独立 SSH 执行通道（--ssh-exec-target）或未开启 --allow-exec"
            )
            shell_reason_en = (
                self.ssh_exec_rejected_reason_en
                if self.ssh_exec_rejected_reason_en
                else "Read-only SSH monitor bridge; requires --ssh-exec-target and --allow-exec"
            )
            return {
                "dual_stress": _cap(
                    False,
                    "none",
                    "当前为只读 SSH 监控桥接模式，未直接运行在 Windows RTX 上，无法在 RTX 启动双烤",
                    "Read-only SSH monitor bridge mode; not running on Windows RTX, cannot start dual stress",
                ),
                "tool_launch": _cap(
                    False,
                    "none",
                    "当前为只读 SSH 监控桥接模式，无法在 Windows RTX 上启动本机工具",
                    "Read-only SSH monitor bridge mode; cannot launch tools on Windows RTX",
                ),
                "media_search": _cap(
                    False,
                    "none",
                    "当前为只读 SSH 监控桥接模式，无 RTX 文件检索通道，无法检索 RTX 素材目录",
                    "Read-only SSH monitor bridge mode; cannot search files on RTX",
                ),
                "desktop_screenshot": _cap(
                    False,
                    "none",
                    "当前为只读 SSH 监控桥接模式，无法截取 Windows RTX 虚拟桌面",
                    "Read-only SSH monitor bridge mode; cannot capture Windows RTX desktop",
                ),
                "virtual_desktop": _cap(
                    False,
                    "none",
                    "当前为只读 SSH 监控桥接模式，无法操作 Windows RTX 虚拟桌面",
                    "Read-only SSH monitor bridge mode; cannot manage Windows RTX virtual desktop",
                ),
                "inference_probe": _cap(
                    remote_ollama_ok,
                    "remote_ollama" if remote_ollama_ok else "none",
                    f"可通过已配置的远端推理端点（{ollama_url}）测速" if remote_ollama_ok else "当前为只读 SSH 监控桥接模式，未直连 RTX Ollama 端口，无法测速 RTX 模型",
                    f"Can probe configured remote Ollama endpoint ({ollama_url})" if remote_ollama_ok else "Read-only SSH monitor bridge; RTX Ollama endpoint is not directly connected",
                ),
                "llm_chat": _cap(
                    remote_ollama_ok,
                    "remote_ollama" if remote_ollama_ok else "none",
                    f"可通过已配置的远端推理端点（{ollama_url}）进行对话" if remote_ollama_ok else "当前为只读 SSH 监控桥接模式，未直连 RTX 推理端点，无法调用 RTX 本地大模型对话",
                    f"Can chat via configured remote Ollama endpoint ({ollama_url})" if remote_ollama_ok else "Read-only SSH monitor bridge; deploy & connect to Windows RTX for local LLM chat",
                ),
                "model_pull": _cap(
                    False,
                    "none",
                    "当前为只读 SSH 监控桥接模式，不能在本机代替 RTX 拉取模型",
                    "Read-only SSH monitor bridge mode; cannot pull models onto RTX",
                ),
                "shell_exec": _cap(
                    False,
                    "none",
                    shell_reason_zh,
                    shell_reason_en,
                ),
                "todesk_service": _cap(
                    False,
                    "none",
                    "当前为只读 SSH 监控桥接模式，无法启停 Windows RTX 上的 ToDesk 服务",
                    "Read-only SSH monitor bridge mode; cannot control ToDesk service on Windows RTX",
                ),
            }

        # local_non_windows (e.g., running directly on macOS/Linux without --demo and without --ssh-target)
        return {
            "dual_stress": _cap(
                False,
                "none",
                "当前守护进程未运行在 Windows RTX 上，无法启动 RTX 无屏双烤压测",
                "Daemon is not running on Windows RTX; dual stress unavailable",
            ),
            "tool_launch": _cap(
                False,
                "none",
                "当前守护进程未运行在 Windows RTX 上，无法启动 Windows 工具",
                "Daemon is not running on Windows RTX; Windows tool launch unavailable",
            ),
            "media_search": _cap(
                has_roots,
                "local_fs" if has_roots else "none",
                "可在已授权的 --media-root 本机目录内检索文件" if has_roots else "尚未配置授权素材目录（--media-root）",
                "Can search files within authorized local --media-root directories" if has_roots else "No authorized --media-root configured",
            ),
            "desktop_screenshot": _cap(
                False,
                "none",
                "当前守护进程未运行在 Windows RTX 上，无法截取 Windows 虚拟桌面",
                "Daemon is not running on Windows RTX; Windows desktop screenshot unavailable",
            ),
            "virtual_desktop": _cap(
                False,
                "none",
                "当前守护进程未运行在 Windows RTX 上，无法控制 Windows 虚拟桌面",
                "Daemon is not running on Windows RTX; virtual desktop control unavailable",
            ),
            "inference_probe": _cap(
                True,
                "local_inference",
                "可探测当前配置的推理端点（Ollama / llama.cpp / 云端网关）",
                "Can probe configured inference endpoint (Ollama / llama.cpp / cloud gateway)",
            ),
            "llm_chat": _cap(
                True,
                "local_inference",
                "可调用当前配置的本地或云端模型进行对话",
                "Can chat via configured local or cloud models",
            ),
            "model_pull": _cap(
                allow_exec,
                "local_ollama" if allow_exec else "none",
                "本机已开启 --allow-exec，可通过当前配置的 Ollama 端点拉取模型" if allow_exec else "未开启受控执行权限（需加 --allow-exec 才允许拉取模型）",
                "Enabled locally with --allow-exec" if allow_exec else "Controlled execution disabled (--allow-exec required to pull models)",
            ),
            "shell_exec": _cap(
                allow_exec and not bool(self.ssh_exec_rejected_reason_zh),
                "ssh_exec" if (allow_exec and self.ssh_exec_ch is not None) else ("local_shell" if (allow_exec and not self.ssh_exec_rejected_reason_zh) else "none"),
                (
                    self.ssh_exec_rejected_reason_zh
                    if self.ssh_exec_rejected_reason_zh
                    else (
                        f"已配置独立 SSH 执行通道（{self.ssh_exec_ch.target}:{self.ssh_exec_ch.port}）并开启 --allow-exec"
                        if (allow_exec and self.ssh_exec_ch is not None)
                        else ("本机已开启 --allow-exec，可执行本机 Shell 命令（非 Windows RTX 节点）" if allow_exec else "未开启受控执行权限（需加 --allow-exec 启动）")
                    )
                ),
                (
                    self.ssh_exec_rejected_reason_en
                    if self.ssh_exec_rejected_reason_en
                    else (
                        f"Dedicated SSH execution channel ({self.ssh_exec_ch.target}:{self.ssh_exec_ch.port}) enabled with --allow-exec"
                        if (allow_exec and self.ssh_exec_ch is not None)
                        else ("Enabled locally with --allow-exec (non-Windows host)" if allow_exec else "Controlled execution disabled (--allow-exec required)")
                    )
                ),
            ),
            "todesk_service": _cap(
                False,
                "none",
                "当前守护进程未运行在 Windows 上，无法启停 ToDesk_Service 系统服务",
                "Not running on Windows; cannot control Windows ToDesk_Service",
            ),
        }

    def _build_chat_system_prompt(
        self,
        gpu_line: str,
        org_line: str,
        models_line: str,
        aliases_line: str,
        roots_line: str,
    ) -> str:
        mode = self._runtime_mode()
        caps = self.current_capabilities()
        mode_intro = {
            "demo": "你是运行在演示模式下的 RTX Spark 助手。",
            "local_windows": "你是运行在用户无屏 Windows RTX 工作站上的本地与云端协同助手 RTX Spark。",
            "ssh_exec_bridge": "你是运行在 Mac 端的 RTX Spark SSH 执行桥接助手（可通过独立 SSH 执行通道在 RTX 上执行命令行、素材检索、磁盘查询和 Ollama 测速，但无法操作用户桌面与图形工具）。",
            "ssh_readonly": "你是运行在 Mac 端的 RTX Spark 只读 SSH 监控桥接助手（仅采集 RTX 状态，不直接控制 RTX 本机）。",
            "local_non_windows": "你是运行在非 Windows 主机上的 RTX Spark 助手（当前未直接运行在 Windows RTX 工作站上）。",
        }.get(mode, "你是 RTX Spark 助手。")

        labels_zh = {
            "dual_stress": "无屏双烤压测",
            "tool_launch": "启动本机工具",
            "media_search": "素材目录检索",
            "desktop_screenshot": "虚拟桌面截屏",
            "virtual_desktop": "虚拟桌面控制",
            "inference_probe": "模型首字测速",
            "llm_chat": "大模型对话",
            "model_pull": "模型拉取",
            "shell_exec": "受控命令执行",
            "todesk_service": "ToDesk 服务启停",
        }
        avail_items = [
            f"{labels_zh.get(k, k)}({k})：{v['reason_zh']}"
            for k, v in caps.items()
            if v.get("available")
        ]
        unavail_items = [
            f"- {labels_zh.get(k, k)}({k})：{v['reason_zh']}"
            for k, v in caps.items()
            if not v.get("available")
        ]
        avail_block = "；".join(avail_items) if avail_items else "无"
        unavail_block = "\n".join(unavail_items) if unavail_items else "无"

        return (
            f"{mode_intro}\n"
            f"当前运行模式：{mode}\n"
            f"当前实时硬件状态：{gpu_line}\n"
            f"当前三层模型组织架构：{org_line}\n"
            f"当前全部可用模型（本地+云端）：{models_line}\n"
            f"已记住的目录别名：{aliases_line}\n"
            f"已授权可检索目录：{roots_line}\n"
            f"当前可用功能：{avail_block}\n"
            f"当前不可用功能及原因：\n{unavail_block}\n"
            "要求：请用自然、平实、简洁的中文（若用户用英文则用英文）直接给出事实和建议，不要编造不存在的文件、状态或数据；"
            "不要输出思考过程标签；"
            "不可用的功能直接告诉用户做不到和原因，不要答应，也不要引导用户去执行当前模式下不可用的操作。"
        )

    # ------------------------------------------------------------------
    # Unified Widget Summary Snapshot (/v1/summary)
    # ------------------------------------------------------------------
    def build_summary(self) -> dict[str, Any]:
        self.expire_access_grants()
        model_org = self.get_model_architecture(cached=True)
        caps = self.current_capabilities()
        runtime_mode = self._runtime_mode()
        execution_enabled = any(
            bool(caps[k]["available"])
            for k in ("dual_stress", "tool_launch", "media_search", "shell_exec")
        )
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
            running_tasks = sorted(
                [t for t in self.tasks.values() if t["status"] == "running"],
                key=lambda x: x["updated_at"],
                reverse=True,
            )
            primary_task = running_tasks[0] if running_tasks else (
                sorted(self.tasks.values(), key=lambda x: x["updated_at"], reverse=True)[0]
                if self.tasks
                else None
            )

            # Determine 4-state node status: offline | waiting | running | idle
            gpu_active = bool(
                cur
                and (
                    cur.get("is_peak")
                    or (cur.get("gpu_util") is not None and cur["gpu_util"] >= 35)
                    or (cur.get("vram_used_gb") is not None and cur["vram_used_gb"] >= 6.0)
                )
            )
            non_tray = [
                p["name"]
                for p in self.external_processes
                if "todesk" not in str(p.get("name", "")).lower() and int(p.get("pid") or 0) != os.getpid()
            ]
            ollama_first = [n for n in non_tray if "ollama" in str(n).lower()]
            top_proc = ollama_first[0] if ollama_first else (non_tray[0] if non_tray else (self.external_processes[0]["name"] if self.external_processes else None))

            if not self.cfg.demo and not self.collector_online:
                node_state = "offline"
                err = self.collector_error or "未连接"
                headline_zh = f"工作站离线（{err}）"
                headline_en = f"Workstation offline ({self.collector_error or 'unreachable'})"
            elif pending_access:
                node_state = "waiting"
                headline_zh = f"{pending_access[0]['tool']} 待放行"
                headline_en = f"{pending_access[0]['tool']} approval"
            elif running_tasks:
                node_state = "running"
                headline_zh = running_tasks[0]["title_zh"]
                headline_en = running_tasks[0]["title_en"]
            elif gpu_active:
                node_state = "running"
                headline_zh = f"运行中 · {top_proc}" if top_proc else "外部高负载峰值"
                headline_en = f"Active · {top_proc}" if top_proc else "External compute peak"
            else:
                node_state = "idle"
                headline_zh = f"空闲待命 · {top_proc} 就绪" if top_proc else "空闲待命"
                headline_en = f"Idle & ready · {top_proc}" if top_proc else "Idle & ready"

            # Compact 36-point waveform for peak-highlighted chart
            waveform = [
                {
                    "hhmm": s["hhmm"],
                    "power_w": s["power_w"],
                    "is_peak": s["is_peak"],
                }
                for s in self.samples[-36:]
            ]

            clean_primary = {k: v for k, v in primary_task.items() if not str(k).startswith("_")} if primary_task else None
            return {
                "version": VERSION,
                "device_name": "RTX Spark",
                "demo_mode": self.cfg.demo,
                "collector_mode": self.collector_mode,
                "runtime_mode": runtime_mode,
                "collector_online": self.collector_online,
                "collector_error": self.collector_error,
                "collector_error_kind": self.collector_error_kind,
                "ssh_target": self.cfg.ssh_monitor_target or None,
                "ssh_exec_target": self.cfg.ssh_exec_target or None,
                "ssh_exec_error": self.ssh_exec_rejected_reason_zh or None,
                "execution_enabled": execution_enabled,
                "capabilities": caps,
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
                "primary_task": clean_primary,
                "running_task_count": len(running_tasks),
                "pending_access_count": len(pending_access),
                "pending_access": pending_access,
                "active_access": active_access,
                "access_policy": dict(self.access_policy),
                "virtual_desktop": dict(self.virtual_desktop),
                "inference": dict(self.inference),
                "self_check": dict(self.self_check_state),
                "model_pull": dict(self.model_pull_state),
                "model_org": model_org,
                "stress_state": dict(self.stress_state),
                "memory": {
                    "alias_count": len(self.workspace_aliases),
                    "chat_turns": len(self.chat_memory) // 2,
                    "aliases": dict(self.workspace_aliases),
                },
                "chat_history": list(self.chat_memory[-120:]),
                "external_processes": list(self.external_processes),
                "recent_notifications": self.notifications[:6],
            }


def make_handler(state: SparkState) -> type[BaseHTTPRequestHandler]:
    pwa_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mobile_pwa.html")
    icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "icons", "AppIcon-1024.png")
    favicon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "icons", "brand", "rtx-spark-favicon.svg")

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

        def _send_bytes(self, code: int, body: bytes, content_type: str, frame=None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            if frame:
                self.send_header("X-Frame-Id", frame["frame_id"])
                self.send_header("X-Captured-At", frame["captured_at"])
                self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _check_auth(self) -> bool:
            if not state.cfg.token:
                return True
            auth = self.headers.get("Authorization", "")
            parsed = urlparse(self.path)
            qs = parse_qs(parsed.query)
            q_tok = qs.get("token", [""])[0]
            expected_bearer = f"Bearer {state.cfg.token}"
            if hmac.compare_digest(auth, expected_bearer) or hmac.compare_digest(q_tok, state.cfg.token):
                return True
            self._send_json(HTTPStatus.UNAUTHORIZED, {"error": "unauthorized"})
            return False

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            raw = self.rfile.read(min(length, 12 * 1024 * 1024))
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
            if path == "/favicon.svg" and os.path.exists(favicon_path):
                with open(favicon_path, "rb") as f:
                    self._send_bytes(200, f.read(), "image/svg+xml; charset=utf-8")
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
                qs = parse_qs(parsed.query)
                prompt = str((qs.get("prompt") or [""])[0]).strip()
                if not prompt:
                    self._send_json(400, {"error": "prompt is required"})
                    return
                tmpl = (qs.get("template") or [None])[0]
                spec = state.parse_prompt_to_task(prompt, template=tmpl)
                plan = state.build_command_plan(prompt, spec)
                self._send_json(200, {"spec": spec, "command_plan": plan})
                return

            if path == "/v1/tasks":
                with state.lock:
                    items = [
                        {k: v for k, v in t.items() if not str(k).startswith("_")}
                        for t in sorted(state.tasks.values(), key=lambda x: x["updated_at"], reverse=True)
                    ]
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
            if path == "/v1/virtual-desktop/frame":
                qs = parse_qs(parsed.query)
                try:
                    w = int((qs.get("w") or ["960"])[0])
                except ValueError:
                    self._send_json(400, {"error": "invalid_width"})
                    return
                data, info = state.capture_live_frame_png(max_width=w)
                if data is not None:
                    self._send_bytes(200, data, "image/png", info)
                else:
                    self._send_json(409, info)
                return
            if path.startswith("/v1/screenshots/"):
                fname = os.path.basename(path)
                with state.lock:
                    meta = state.screenshots.get(fname)
                fpath = meta["path"] if meta else os.path.join(state.screenshots_dir, fname)
                if not re.match(r"^(shot|att|thumb)_[a-zA-Z0-9_]+\.(png|jpg|jpeg)$", fname) or not os.path.exists(fpath):
                    self._send_json(404, {"error": "screenshot_not_found"})
                    return
                mime = (meta.get("mime") if meta else None) or ("image/jpeg" if fname.lower().endswith((".jpg", ".jpeg")) else "image/png")
                with open(fpath, "rb") as f:
                    self._send_bytes(200, f.read(), mime)
                return
            if path == "/v1/inference":
                with state.lock:
                    snap = dict(state.inference)
                self._send_json(200, snap)
                return
            if path == "/v1/inventory":
                self._send_json(200, state.get_inventory())
                return
            if path == "/v1/models/self-check":
                with state.lock:
                    snap = dict(state.self_check_state)
                self._send_json(200, snap)
                return
            if path == "/v1/models/pull":
                with state.lock:
                    snap = dict(state.model_pull_state)
                self._send_json(200, snap)
                return
            if path == "/v1/models/architecture":
                self._send_json(200, state.get_model_architecture(cached=False))
                return
            if path == "/v1/tools":
                with state.lock:
                    st = dict(state.stress_state)
                self._send_json(200, {"tools": state.discover_local_tools(), "stress_state": st})
                return
            if path == "/v1/memory":
                self._send_json(200, state.get_memory_snapshot())
                return
            if path == "/v1/media/preview":
                qs = parse_qs(parsed.query)
                target_path = str((qs.get("path") or [""])[0]).strip()
                if not target_path:
                    self._send_json(400, {"error": "path_required"})
                    return
                status_code, ctype, payload_data = state.build_media_preview(target_path)
                if isinstance(payload_data, bytes):
                    self._send_bytes(status_code, payload_data, ctype)
                else:
                    self._send_json(status_code, payload_data)
                return
            if path == "/v1/media/download":
                qs = parse_qs(parsed.query)
                target_path = str((qs.get("path") or [""])[0]).strip()
                if not target_path:
                    self._send_json(400, {"error": "path_required"})
                    return
                if state.cfg.demo and target_path.startswith("D:\\") and not os.path.exists(target_path):
                    demo_body = f"RTX Spark demo file placeholder for {target_path}\n".encode("utf-8")
                    fname = os.path.basename(target_path.replace("\\", "/")) or "demo_clip.txt"
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(fname)}")
                    self.send_header("Content-Length", str(len(demo_body)))
                    self.end_headers()
                    self.wfile.write(demo_body)
                    return
                real_path = state._is_path_authorized(target_path)
                if not real_path:
                    self._send_json(403, {"error": "forbidden_path", "message_zh": "路径不在已授权目录范围内或文件不存在", "message_en": "Path is outside authorized roots or missing"})
                    return
                try:
                    file_size = os.path.getsize(real_path)
                    fname = os.path.basename(real_path)
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(fname)}")
                    self.send_header("Content-Length", str(file_size))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    with open(real_path, "rb") as f:
                        while True:
                            chunk = f.read(256 * 1024)
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    pass
                except OSError as exc:
                    self._send_json(500, {"error": str(exc)})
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
                code = 200 if res.get("service_applied", True) else 409
                self._send_json(code, {"request": res})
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
                self._send_json(200 if res.get("ok", True) else 409, res)
                return

            if path == "/v1/virtual-desktop/screenshot":
                shot = state.capture_virtual_desktop_screenshot()
                self._send_json(201 if shot.get("ok", True) else 409, {"screenshot": shot})
                return

            if path == "/v1/virtual-desktop/input":
                res = state.inject_virtual_desktop_input(body)
                self._send_json(200 if res.get("ok") else 409, res)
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

            if path == "/v1/memory/alias":
                action = str(body.get("action") or "set").strip()
                alias = str(body.get("alias") or "").strip()
                if action == "delete":
                    if not alias:
                        self._send_json(400, {"error": "alias_required"})
                        return
                    self._send_json(200, state.delete_workspace_alias(alias))
                    return
                target_path = str(body.get("path") or "").strip()
                try:
                    self._send_json(200, state.set_workspace_alias(alias, target_path))
                except PermissionError as exc:
                    self._send_json(403, {"error": "forbidden_alias_path", "message_zh": str(exc), "message_en": str(exc)})
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if path == "/v1/memory/clear":
                state.clear_chat_memory()
                self._send_json(200, state.get_memory_snapshot())
                return

            if path == "/v1/models/self-check":
                mode = str(body.get("mode") or "static").strip()
                targets = body.get("models") if isinstance(body.get("models"), list) else None
                res = state.run_models_self_check(mode=mode, target_models=targets)
                self._send_json(200, res)
                return

            if path == "/v1/models/pull":
                model_tag = str(body.get("model") or "").strip()
                try:
                    res = state.start_model_pull(model_tag)
                    self._send_json(409 if res.get("status") == "blocked" else 202, res)
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if path == "/v1/models/pull/cancel":
                res = state.cancel_model_pull()
                self._send_json(200, res)
                return

            if path == "/v1/models/architecture/apply":
                preset_id = str(body.get("preset_id") or "").strip()
                try:
                    res = state.apply_architecture_preset(preset_id)
                    self._send_json(200, res)
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if path == "/v1/models/role":
                role = str(body.get("role") or "").strip()
                model = body.get("model")
                try:
                    res = state.set_model_role(role, str(model) if model is not None else None)
                    self._send_json(200, res)
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                return

            if path == "/v1/models/architecture/test":
                res = state.run_architecture_pipeline_test()
                self._send_json(202, res)
                return

            if path == "/v1/tools/launch":
                tid = str(body.get("tool_id") or "tuba").strip()
                dur = int(body.get("duration_sec") or 120)
                res = state.launch_local_tool(tid, duration_sec=dur)
                self._send_json(200 if res.get("ok") else 409, res)
                return

            if path == "/v1/tools/stop":
                res = state.stop_stress_or_tool()
                self._send_json(200 if res.get("ok") else 409, res)
                return

            self._send_json(404, {"error": "not_found"})

    return Handler


def start_background_loops(state: SparkState) -> None:
    def sampler() -> None:
        while not state.stop_event.wait(state.cfg.sample_interval_sec):
            try:
                state.collect_sample()
                state.expire_access_grants()
                state._maybe_reap_idle_llama_server()
            except Exception:
                pass

    threading.Thread(target=sampler, daemon=True, name="spark-sampler").start()


def is_loopback_host(host: str) -> bool:
    norm = (host or "").strip().lower().strip("[]")
    return norm in ("127.0.0.1", "::1", "localhost")


def validate_startup_config(cfg: DaemonConfig) -> None:
    if not is_loopback_host(cfg.host) and not (cfg.token or "").strip():
        raise ValueError(
            f"Refusing to bind non-loopback host '{cfg.host}' without --token (SPARK_TOKEN). "
            "Set --token or bind to 127.0.0.1 / ::1 / localhost."
        )


def build_server(cfg: DaemonConfig) -> tuple[ThreadingHTTPServer, SparkState]:
    validate_startup_config(cfg)
    state = SparkState(cfg)
    state.collect_sample()
    start_background_loops(state)
    server = ThreadingHTTPServer((cfg.host, cfg.port), make_handler(state))
    return server, state


def _admin_token() -> bool:
    if sys.platform == "win32":
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    return os.geteuid() == 0


def _doctor_gpu() -> str:
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
        capture_output=True, text=True, timeout=5, check=True,
    )
    names = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if not names or any(line.lower().startswith(("no devices", "n/a", "[not supported")) for line in names):
        raise ValueError
    return "、".join(names)


def _doctor_ollama(cfg: DaemonConfig) -> str:
    req = urllib.request.Request(cfg.ollama_url.rstrip("/") + "/api/tags")
    with _local_urlopen(req, timeout=4) as response:
        models = json.loads(response.read())["models"]
    if not isinstance(models, list):
        raise ValueError
    return f"可达，{len(models)} 个模型"


def _doctor_ssh(cfg: DaemonConfig, monitor: bool) -> str:
    if monitor:
        ch = SSHChannel(target=cfg.ssh_monitor_target, key=cfg.ssh_monitor_key,
                        port=cfg.ssh_monitor_port, ssh_bin=cfg.ssh_bin)
        res = ch.run_raw(cfg.ssh_monitor_command, timeout=10, max_output=65536)
        if res.ok and SparkState._parse_ssh_monitor_payload(res.stdout + "\n" + res.stderr):
            return "已读取监控数据"
    else:
        ch = SSHChannel(target=cfg.ssh_exec_target, key=cfg.ssh_exec_key,
                        port=cfg.ssh_exec_port, ssh_bin=cfg.ssh_bin)
        res = ch.run_powershell("Write-Output 'spark-doctor-ok'", timeout=10)
        if res.ok and res.stdout.strip() == "spark-doctor-ok":
            return "PowerShell 返回预期标记"
    raise ValueError


def run_doctor(cfg: DaemonConfig) -> dict[str, Any]:
    """Inspect this invocation without constructing SparkState or persisting a frame."""
    checks = {}

    def add(key, label, status, reason):
        checks[key] = dict(label=label, status=status, reason=reason)

    def probe(key, label, fn, failure):
        if cfg.demo:
            add(key, label, "skip", "演示模式不连接外部服务")
            return
        try:
            add(key, label, "pass", fn())
        except Exception as exc:
            # Exceptions can contain URLs, credentials or command output.
            add(key, label, "fail", f"{failure}（{type(exc).__name__}）")

    system = platform.system()
    same_key = _same_ssh_key_path(cfg.ssh_monitor_key, cfg.ssh_exec_key)
    bridge = bool(cfg.ssh_exec_target and cfg.allow_exec and not same_key)
    mode = _mode_for(cfg, bridge)
    add("python", "Python", "pass" if sys.version_info >= (3, 9) else "fail",
        platform.python_version() + "，要求 3.9 或以上")
    add("platform", "平台与模式", "pass", f"{system} / {mode}")
    probe("gpu", "本机 GPU", _doctor_gpu, "nvidia-smi 未读到 GPU")
    probe("ollama", "Ollama", lambda: _doctor_ollama(cfg), "无法读取模型列表")

    if system == "Windows" and not cfg.demo:
        labels = dict(interactive_session="用户会话", input_desktop="桌面访问", dpi="DPI",
                      display="显示区域", capture="截屏", input_permission="点击权限")
        try:
            report = desktop_win.probe_desktop(verify_capture=True)
            for name, item in report["checks"].items():
                add("desktop." + name, labels.get(name, name), item["status"], item["message_zh"])
            if report.get("error") and not any(c["status"] == "fail" for c in report["checks"].values()):
                add("desktop", "桌面", "fail", report["message_zh"])
        except Exception:
            add("desktop", "桌面", "fail", "无法执行 Windows 桌面检查")
    else:
        add("desktop", "桌面", "skip", "仅在 Windows 非演示模式检查")

    if cfg.ssh_monitor_target:
        probe("ssh_monitor", "SSH 监控", lambda: _doctor_ssh(cfg, True), "未取得有效监控数据")
    else:
        add("ssh_monitor", "SSH 监控", "skip", "未配置监控目标")
    if not cfg.ssh_exec_target:
        add("ssh_exec", "SSH 执行", "skip", "未配置执行目标")
    elif same_key:
        add("ssh_exec", "SSH 执行", "fail", "执行密钥与监控密钥相同，已拒绝")
    elif not cfg.allow_exec:
        add("ssh_exec", "SSH 执行", "skip", "未启用 --allow-exec")
    else:
        probe("ssh_exec", "SSH 执行", lambda: _doctor_ssh(cfg, False), "执行通道未返回预期标记")
    try:
        admin = _admin_token()
        add("admin", "当前权限", "pass" if admin else "skip",
            "管理员权限" if admin else "普通权限，控制系统服务需要管理员权限")
    except (OSError, AttributeError):
        add("admin", "当前权限", "unknown", "无法确认管理员权限")
    local = is_loopback_host(cfg.host)
    token = bool(cfg.token.strip())
    add("auth", "监听与认证", "pass" if local or token else "fail",
        ("仅本机监听" if local else "非回环监听，HTTP 明文传输") +
        ("，已设置 token" if token else "，未设置 token"))
    folder = Path(__file__).resolve().parent
    missing = [name for name in ("spark_daemon.py", "ssh_channel.py", "desktop_win.py", "mobile_pwa.html")
               if not (folder / name).is_file()]
    for module, filename in ((desktop_win, "desktop_win.py"), (SSHChannel, "ssh_channel.py")):
        if module is None and filename not in missing:
            missing.append(filename)
    add("files", "部署文件", "fail" if missing else "pass",
        "缺少或无法导入 " + "、".join(missing) if missing else "三个 Python 模块和手机页面齐全")
    return dict(version=VERSION, mode=mode, ok=all(c["status"] != "fail" for c in checks.values()), checks=checks)


def print_doctor(report: dict[str, Any]) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print("结果 | 检查项 | 说明")
    for item in report["checks"].values():
        mark = {"pass": "✓", "fail": "✗"}.get(item["status"], "○")
        print(f"{mark} | {item['label']} | {item['reason']}")
    print("\nJSON")
    print(json.dumps(report, ensure_ascii=False, separators=(",", ":")))


def main() -> None:
    parser = argparse.ArgumentParser(description="RTX Spark headless control & peak-aware supervision daemon")
    parser.add_argument("--doctor", action="store_true", help="Print diagnostics without starting HTTP (exit 3 if checks fail)")
    parser.add_argument("--host", default=os.environ.get("SPARK_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("SPARK_PORT", "7860")))
    parser.add_argument("--token", default=os.environ.get("SPARK_TOKEN", ""))
    parser.add_argument("--interval", type=int, default=int(os.environ.get("SPARK_INTERVAL", "30")))
    parser.add_argument("--peak-window-min", type=int, default=60)
    parser.add_argument("--peak-watts", type=float, default=95.0)
    parser.add_argument("--media-root", action="append", default=[])
    parser.add_argument("--demo", action="store_true", help="Run with realistic peak, ToDesk & TTFT demo data")
    parser.add_argument("--allow-system-control", action="store_true", help="Allow allowlisted ToDesk service start/stop on Windows")
    parser.add_argument("--allow-exec", action="store_true", default=os.environ.get("SPARK_ALLOW_EXEC") == "1", help="Enable authenticated controlled command execution (cmd:/ps:/disk checks)")
    parser.add_argument("--state-db", default=os.environ.get("SPARK_STATE_DB", ""), help="Custom SQLite state DB path")
    parser.add_argument("--ssh-target", default=os.environ.get("SPARK_SSH_TARGET", ""), help="Optional read-only SSH monitor target (user@host)")
    parser.add_argument("--ssh-key", default=os.environ.get("SPARK_SSH_KEY", ""), help="Optional SSH identity key for read-only monitor")
    parser.add_argument("--ssh-command", default=os.environ.get("SPARK_SSH_COMMAND", "spark-monitor"), help="Forced command passed to read-only SSH monitor")
    parser.add_argument("--ssh-port", type=int, default=int(os.environ.get("SPARK_SSH_PORT", "22")), help="SSH port for read-only monitor")
    parser.add_argument("--ssh-exec-target", default=os.environ.get("SPARK_SSH_EXEC_TARGET", ""), help="Optional separate SSH target for controlled execution (never reuses read-only key)")
    parser.add_argument("--ssh-exec-key", default=os.environ.get("SPARK_SSH_EXEC_KEY", ""), help="Optional separate SSH identity key for controlled execution")
    parser.add_argument("--ssh-exec-port", type=int, default=int(os.environ.get("SPARK_SSH_EXEC_PORT", "22")), help="SSH port for controlled execution channel")
    parser.add_argument("--ssh-bin", default=os.environ.get("SPARK_SSH_BIN", ""), help="Optional explicit path to ssh client binary")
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
        state_db=args.state_db,
        cloud_api_url=os.environ.get("SPARK_CLOUD_API_URL", ""),
        cloud_api_key=os.environ.get("SPARK_CLOUD_API_KEY", ""),
        ollama_url=os.environ.get("SPARK_OLLAMA_URL", "http://127.0.0.1:11434"),
        local_model=os.environ.get("SPARK_LOCAL_MODEL", "qwen2.5:7b"),
        allow_system_control=args.allow_system_control,
        allow_exec=args.allow_exec,
        ssh_monitor_target=args.ssh_target.strip(),
        ssh_monitor_key=args.ssh_key.strip(),
        ssh_monitor_command=args.ssh_command.strip() or "spark-monitor",
        ssh_monitor_port=args.ssh_port,
        ssh_exec_target=args.ssh_exec_target.strip(),
        ssh_exec_key=args.ssh_exec_key.strip(),
        ssh_exec_port=args.ssh_exec_port,
        ssh_bin=args.ssh_bin.strip(),
    )

    if args.doctor:
        report = run_doctor(cfg)
        print_doctor(report)
        if not report["ok"]:
            sys.exit(3)
        return

    try:
        server, state = build_server(cfg)
    except ValueError as exc:
        print(f"RTX Spark Daemon refused to start: {exc}", file=sys.stderr)
        sys.exit(2)
    if cfg.demo:
        mode_desc = "demo"
    elif state.collector_mode == "ssh_exec_bridge":
        mode_desc = f"ssh-exec-bridge:{cfg.ssh_monitor_target}->{cfg.ssh_exec_target}:{cfg.ssh_exec_port}"
    elif cfg.ssh_monitor_target:
        mode_desc = f"ssh-monitor:{cfg.ssh_monitor_target}"
    else:
        mode_desc = "local"
    print(f"RTX Spark Daemon v{VERSION} listening on http://{cfg.host}:{cfg.port} (mode={mode_desc}, interval={cfg.sample_interval_sec}s)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        state.stop_event.set()
        state._stop_llama_server()
        state.stop_stress_or_tool()
        server.server_close()


if __name__ == "__main__":
    main()
