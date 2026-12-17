#!/usr/bin/env python3
"""Unit tests for Batch 1: capability honesty, dual stress verification, and security boundaries.

All tests run purely locally with mocks/patches — no real SSH, nvidia-smi, or Ollama required.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "daemon"))

import spark_daemon  # noqa: E402


class _FakeHTTPResponse:
    """Minimal context-manager HTTP response for mocking _local_urlopen."""

    def __init__(self, lines: list[bytes], delay: float = 0.0, gate: threading.Event | None = None) -> None:
        self._lines = lines
        self._delay = delay
        self._gate = gate

    def __enter__(self) -> "_FakeHTTPResponse":
        if self._gate is not None:
            self._gate.wait(timeout=3.0)
        if self._delay > 0:
            time.sleep(self._delay)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def read(self) -> bytes:
        return b"".join(self._lines)

    def __iter__(self):
        for line in self._lines:
            yield line

    def close(self) -> None:
        return None


def _wait_until(predicate, timeout: float = 2.5, step: float = 0.03) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(step)
    return bool(predicate())


def _task_status(state, task):
    # Wait for the worker to finish saving the state before tearing down its DB.
    with state.lock:
        return state.tasks[task["id"]]["status"]


class TestHonestyAndSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.media_dir = os.path.join(self.tmpdir.name, "media")
        os.makedirs(self.media_dir, exist_ok=True)

    def tearDown(self) -> None:
        path = self.tmpdir.name
        for attempt in range(10):
            try:
                self.tmpdir.cleanup()
                if not os.path.exists(path):
                    return
            except OSError:
                if attempt < 9:
                    time.sleep(0.1)
        shutil.rmtree(path, ignore_errors=True)

    def _db(self, name: str) -> str:
        return os.path.join(self.tmpdir.name, f"{name}.db")

    # 1. Mac read-only SSH monitor bridge: dual stress blocked, execution_enabled False
    def test_mac_readonly_capabilities_and_dual_stress_blocked(self) -> None:
        with mock.patch("spark_daemon.platform.system", return_value="Darwin"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    ssh_monitor_target="user@192.168.1.99",
                    allow_exec=True,  # even with --allow-exec, no ssh_exec_target -> must stay False!
                    state_db=self._db("mac_ro"),
                )
            )
            summary = state.build_summary()
            self.assertEqual(summary["runtime_mode"], "ssh_readonly")
            self.assertFalse(summary["execution_enabled"])
            caps = summary["capabilities"]
            for key in ("dual_stress", "tool_launch", "media_search", "desktop_screenshot", "model_pull", "shell_exec", "todesk_service"):
                self.assertFalse(caps[key]["available"], msg=f"{key} should be unavailable in ssh_readonly")
                self.assertTrue(caps[key]["reason_zh"])
                self.assertTrue(caps[key]["reason_en"])

            # discover_local_tools must NOT list builtin_dual_stress off Windows
            self.assertEqual(state.discover_local_tools(), [])

            # Direct launch_local_tool and stop_stress_or_tool must return blocked
            launch_res = state.launch_local_tool("builtin_dual_stress")
            self.assertFalse(launch_res["ok"])
            self.assertEqual(launch_res["status"], "blocked")
            self.assertFalse(state.stress_state["active"])

            stop_res = state.stop_stress_or_tool()
            self.assertFalse(stop_res["ok"])
            self.assertEqual(stop_res["status"], "blocked")

            # Natural language task submission must return blocked with capability reason
            task, _ = state.submit_task({"prompt": "启动无屏双烤"})
            self.assertTrue(_wait_until(lambda: _task_status(state, task) != "running"))
            saved = state.tasks[task["id"]]
            self.assertEqual(saved["status"], "blocked")
            self.assertEqual(saved["reply"], caps["dual_stress"]["reason_zh"])

    # 2. Dual stress fails immediately when no GPU workload source exists (never spins idle)
    def test_dual_stress_no_gpu_source_fails_immediately(self) -> None:
        with mock.patch("spark_daemon.platform.system", return_value="Windows"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    allow_exec=True,
                    stress_verify_timeout_sec=0.5,
                    state_db=self._db("no_gpu_src"),
                )
            )
            with (
                mock.patch.object(state, "get_inventory", return_value={"windows": [], "wsl": []}),
                mock.patch.object(
                    state,
                    "discover_local_tools",
                    return_value=[{"id": "builtin_dual_stress", "name": "内置双烤", "path": "builtin:dual_stress", "status": "installed"}],
                ),
                mock.patch.object(state, "_spawn_cpu_stress_processes") as mock_spawn,
            ):
                res = state.launch_local_tool("builtin_dual_stress")
                self.assertFalse(res["ok"])
                self.assertEqual(res["status"], "failed")
                self.assertEqual(state.stress_state["phase"], "failed")
                self.assertFalse(state.stress_state["active"])
                mock_spawn.assert_not_called()

    # 3. Dual stress: GPU load does NOT rise within timeout -> phase=failed, task=failed, notification sent
    def test_dual_stress_load_not_rising_fails(self) -> None:
        with mock.patch("spark_daemon.platform.system", return_value="Windows"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    allow_exec=True,
                    stress_verify_timeout_sec=0.45,
                    state_db=self._db("stress_fail"),
                )
            )
            idle_sample = {
                "ts": time.time(),
                "hhmm": "12:00",
                "power_w": 18.0,
                "temp_c": 42.0,
                "gpu_util": 2.0,
                "vram_used_gb": 1.2,
                "vram_total_gb": 48.0,
                "is_peak": False,
            }
            fake_inv = {"windows": [{"name": "qwen2.5:7b", "backend": "ollama", "runnable": True}], "wsl": []}
            fake_tools = [{"id": "builtin_dual_stress", "name": "内置双烤", "path": "builtin:dual_stress", "status": "installed"}]

            with (
                mock.patch.object(state, "get_inventory", return_value=fake_inv),
                mock.patch.object(state, "discover_local_tools", return_value=fake_tools),
                mock.patch.object(state, "collect_sample", return_value=idle_sample),
                mock.patch("spark_daemon._local_urlopen", side_effect=lambda req, timeout=5: _FakeHTTPResponse([b'{"done":true}'], delay=0.05)),
            ):
                try:
                    task, _ = state.submit_task({"prompt": "启动无屏双烤"})
                    # Immediately after start, task stays running and phase is starting
                    self.assertTrue(_wait_until(lambda: state.stress_state["phase"] in ("starting", "failed"), timeout=1.0))
                    if state.stress_state["phase"] == "starting":
                        self.assertEqual(state.tasks[task["id"]]["status"], "running")
                        self.assertGreaterEqual(len(state.stress_state["pids"]), 2)

                    # After timeout without load rise -> failed, active=False, pids cleared, notification sent
                    self.assertTrue(_wait_until(lambda: _task_status(state, task) != "running", timeout=2.5))
                    self.assertEqual(state.tasks[task["id"]]["status"], "failed")
                    self.assertEqual(state.stress_state["phase"], "failed")
                    self.assertFalse(state.stress_state["active"])
                    self.assertEqual(state.stress_state["pids"], [])
                    self.assertTrue(any(n.get("kind") == "stress_failed" for n in state.notifications))
                finally:
                    state._stop_local_stress_workers()

    # 4. Dual stress: GPU load rises -> phase=verified, task=completed (with multi-process CPU PIDs)
    def test_dual_stress_load_rising_verified(self) -> None:
        with mock.patch("spark_daemon.platform.system", return_value="Windows"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    allow_exec=True,
                    stress_verify_timeout_sec=0.8,
                    state_db=self._db("stress_ok"),
                )
            )
            call_count = {"n": 0}

            def _sample_seq():
                call_count["n"] += 1
                if call_count["n"] == 1:
                    return {"ts": time.time(), "hhmm": "12:00", "power_w": 19.0, "temp_c": 38.0, "gpu_util": 3.0, "vram_used_gb": 1.2, "vram_total_gb": 48.0, "is_peak": False}
                if call_count["n"] == 2:
                    return {"ts": time.time(), "hhmm": "12:00", "power_w": 28.0, "temp_c": 44.0, "gpu_util": 12.0, "vram_used_gb": 4.0, "vram_total_gb": 48.0, "is_peak": False}
                return {"ts": time.time(), "hhmm": "12:00", "power_w": 146.0, "temp_c": 68.0, "gpu_util": 88.0, "vram_used_gb": 12.0, "vram_total_gb": 48.0, "is_peak": True}

            fake_inv = {"windows": [{"name": "qwen2.5:7b", "backend": "ollama", "runnable": True}], "wsl": []}
            fake_tools = [{"id": "builtin_dual_stress", "name": "内置双烤", "path": "builtin:dual_stress", "status": "installed"}]

            with (
                mock.patch.object(state, "get_inventory", return_value=fake_inv),
                mock.patch.object(state, "discover_local_tools", return_value=fake_tools),
                mock.patch.object(state, "collect_sample", side_effect=_sample_seq),
                mock.patch("spark_daemon._local_urlopen", side_effect=lambda req, timeout=5: _FakeHTTPResponse([b'{"done":true}'], delay=0.05)),
            ):
                try:
                    task, _ = state.submit_task({"prompt": "启动无屏双烤"})
                    self.assertTrue(_wait_until(lambda: state.stress_state["phase"] == "verified", timeout=2.5))
                    self.assertTrue(_wait_until(lambda: _task_status(state, task) == "completed", timeout=1.5))
                    self.assertTrue(state.stress_state["active"])
                    self.assertGreaterEqual(len(state.stress_state["pids"]), 2)
                finally:
                    state._stop_local_stress_workers()

    # 5. Dual stress: 88°C thermal cutoff stops all load and notifies
    def test_dual_stress_thermal_cutoff_88c(self) -> None:
        with mock.patch("spark_daemon.platform.system", return_value="Windows"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    allow_exec=True,
                    stress_verify_timeout_sec=0.6,
                    state_db=self._db("stress_thermal"),
                )
            )
            call_count = {"n": 0}

            def _hot_seq():
                call_count["n"] += 1
                if call_count["n"] == 1:
                    return {"ts": time.time(), "hhmm": "12:00", "power_w": 20.0, "temp_c": 42.0, "gpu_util": 4.0, "vram_used_gb": 1.2, "vram_total_gb": 48.0, "is_peak": False}
                if call_count["n"] == 2:
                    return {"ts": time.time(), "hhmm": "12:00", "power_w": 148.0, "temp_c": 75.0, "gpu_util": 86.0, "vram_used_gb": 12.0, "vram_total_gb": 48.0, "is_peak": True}
                return {"ts": time.time(), "hhmm": "12:00", "power_w": 152.0, "temp_c": 89.0, "gpu_util": 91.0, "vram_used_gb": 12.0, "vram_total_gb": 48.0, "is_peak": True}

            fake_inv = {"windows": [{"name": "qwen2.5:7b", "backend": "ollama", "runnable": True}], "wsl": []}
            fake_tools = [{"id": "builtin_dual_stress", "name": "内置双烤", "path": "builtin:dual_stress", "status": "installed"}]

            with (
                mock.patch.object(state, "get_inventory", return_value=fake_inv),
                mock.patch.object(state, "discover_local_tools", return_value=fake_tools),
                mock.patch.object(state, "collect_sample", side_effect=_hot_seq),
                mock.patch("spark_daemon._local_urlopen", side_effect=lambda req, timeout=5: _FakeHTTPResponse([b'{"done":true}'], delay=0.05)),
            ):
                try:
                    res = state.launch_local_tool("builtin_dual_stress")
                    self.assertTrue(res["ok"])
                    self.assertEqual(res["phase"], "starting")
                    self.assertTrue(_wait_until(lambda: not state.stress_state["active"], timeout=2.5))
                    self.assertEqual(state.stress_state["phase"], "stopped")
                    self.assertEqual(state.stress_state["pids"], [])
                    self.assertTrue(any(n.get("kind") == "thermal_cutoff" for n in state.notifications))
                finally:
                    state._stop_local_stress_workers()

    # 6. Tuba UAC fallback passes through real status & immediate-exit exe returns failed
    def test_tuba_uac_fallback_and_immediate_exit_honesty(self) -> None:
        with mock.patch("spark_daemon.platform.system", return_value="Windows"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    allow_exec=True,
                    stress_verify_timeout_sec=0.5,
                    state_db=self._db("tuba_honesty"),
                )
            )
            fake_tools = [
                {"id": "tuba", "name": "图吧工具箱", "path": "C:\\tuba\\tuba.exe", "status": "installed"},
                {"id": "builtin_dual_stress", "name": "内置双烤", "path": "builtin:dual_stress", "status": "installed"},
            ]

            # A. Immediate exit -> failed
            fake_proc = mock.MagicMock()
            fake_proc.pid = 43210
            fake_proc.poll.return_value = 1
            with (
                mock.patch.object(state, "discover_local_tools", return_value=fake_tools),
                mock.patch("spark_daemon.subprocess.Popen", return_value=fake_proc),
            ):
                res_exit = state.launch_local_tool("tuba")
                self.assertFalse(res_exit["ok"])
                self.assertEqual(res_exit["status"], "failed")
                self.assertFalse(state.stress_state["active"])

            # B. WinError 740 UAC fallback with no GPU source -> passes through failed (NOT hardcoded completed)
            uac_err = OSError("elevation required")
            uac_err.winerror = 740  # type: ignore[attr-defined]
            with (
                mock.patch.object(state, "discover_local_tools", return_value=fake_tools),
                mock.patch.object(state, "get_inventory", return_value={"windows": [], "wsl": []}),
                mock.patch("spark_daemon.subprocess.Popen", side_effect=uac_err),
            ):
                res_uac = state.launch_local_tool("tuba")
                self.assertFalse(res_uac["ok"])
                self.assertEqual(res_uac["status"], "failed")
                self.assertEqual(res_uac["fallback"], "builtin_dual_stress")

    # 7. Workspace alias boundary: outside --media-root rejected & never expands authorized roots
    def test_workspace_alias_outside_media_root_rejected(self) -> None:
        outside_dir = os.path.join(self.tmpdir.name, "outside_secret")
        os.makedirs(outside_dir, exist_ok=True)
        secret_file = os.path.join(outside_dir, "secret.txt")
        with open(secret_file, "w", encoding="utf-8") as f:
            f.write("TOP_SECRET")

        token = "alias-test-token"
        cfg = spark_daemon.DaemonConfig(
            host="127.0.0.1",
            port=0,
            token=token,
            demo=False,
            media_roots=(self.media_dir,),
            state_db=self._db("alias_sec"),
        )
        dummy_sample = {
            "ts": time.time(),
            "hhmm": "12:00",
            "power_w": None,
            "temp_c": None,
            "gpu_util": None,
            "vram_used_gb": None,
            "vram_total_gb": None,
            "is_peak": False,
        }
        with mock.patch.object(spark_daemon.SparkState, "collect_sample", return_value=dummy_sample):
            server, state = spark_daemon.build_server(cfg)
        port = server.server_address[1]
        th = threading.Thread(target=server.serve_forever, daemon=True)
        th.start()
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

            def _call(path: str, method: str = "GET", body: dict | None = None, use_token: str = token):
                headers = {"Authorization": f"Bearer {use_token}"}
                data = None
                if body is not None:
                    headers["Content-Type"] = "application/json"
                    data = json.dumps(body).encode("utf-8")
                req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, headers=headers, method=method)
                with opener.open(req, timeout=5) as resp:
                    return resp.status, json.loads(resp.read().decode("utf-8"))

            # Verify token comparison rejects wrong token with 401 and accepts right token
            with self.assertRaises(urllib.error.HTTPError) as ctx_bad_tok:
                _call("/v1/health", use_token="wrong-token")
            self.assertEqual(ctx_bad_tok.exception.code, 401)
            code_ok, health = _call("/v1/health")
            self.assertEqual(code_ok, 200)
            self.assertTrue(health["ok"])

            # A. POST /v1/memory/alias outside media_root must be rejected with 403
            with self.assertRaises(urllib.error.HTTPError) as ctx_alias:
                _call("/v1/memory/alias", "POST", {"alias": "escape", "path": outside_dir})
            self.assertEqual(ctx_alias.exception.code, 403)
            self.assertNotIn("escape", state.workspace_aliases)

            # B. Natural-language save_alias outside media_root must be blocked
            t_alias, _ = state.submit_task({"prompt": f"记住 escape 在 {outside_dir}"})
            self.assertTrue(_wait_until(lambda: _task_status(state, t_alias) != "running"))
            self.assertEqual(state.tasks[t_alias["id"]]["status"], "blocked")
            self.assertNotIn("escape", state.workspace_aliases)

            # C. Even if a stale DB row existed in workspace_aliases, _effective_media_roots does NOT include it
            state.workspace_aliases["stale_escape"] = outside_dir
            self.assertNotIn(outside_dir, state._effective_media_roots())
            with self.assertRaises(urllib.error.HTTPError) as ctx_prev:
                _call(f"/v1/media/preview?path={quote(secret_file)}")
            self.assertEqual(ctx_prev.exception.code, 403)
            with self.assertRaises(urllib.error.HTTPError) as ctx_dl:
                _call(f"/v1/media/download?path={quote(secret_file)}")
            self.assertEqual(ctx_dl.exception.code, 403)
        finally:
            state.stop_event.set()
            server.shutdown()
            server.server_close()

    # 7b. Windows AppData ancestor in explicit --media-root allowed; child AppData & credential dirs still blocked
    def test_appdata_ancestor_allowed_but_descendant_and_secrets_blocked(self) -> None:
        # Simulate Windows %TEMP% root: <tmp>/Users/runner/AppData/Local/Temp/media
        user_home = os.path.join(self.tmpdir.name, "Users", "runner")
        appdata_temp_media = os.path.join(user_home, "AppData", "Local", "Temp", "media")
        alias_sub = os.path.join(appdata_temp_media, "Studio_TR_Clips")
        nested_appdata = os.path.join(appdata_temp_media, "AppData")
        nested_ssh = os.path.join(appdata_temp_media, ".ssh")
        outside_file = os.path.join(user_home, "AppData", "Local", "Temp", "secret.txt")
        for d in (alias_sub, nested_appdata, nested_ssh):
            os.makedirs(d, exist_ok=True)
        allowed_file = os.path.join(appdata_temp_media, "captions.srt")
        nested_appdata_file = os.path.join(nested_appdata, "token.txt")
        nested_ssh_file = os.path.join(nested_ssh, "id_rsa")
        for fp in (allowed_file, nested_appdata_file, nested_ssh_file, outside_file):
            with open(fp, "w", encoding="utf-8") as f:
                f.write("data")

        # A. Explicit --media-root under AppData/Local/Temp permits files & aliases inside it
        st_temp = spark_daemon.SparkState(
            spark_daemon.DaemonConfig(demo=False, media_roots=(appdata_temp_media,), state_db=self._db("appdata_temp"))
        )
        self.assertEqual(st_temp._is_path_authorized(allowed_file), os.path.realpath(allowed_file))
        self.assertTrue(st_temp._is_dir_within_authorized_roots(alias_sub)[0])
        self.assertIsNone(st_temp._is_path_authorized(outside_file))
        # Descending into nested AppData or .ssh beneath media_root is still rejected
        self.assertIsNone(st_temp._is_path_authorized(nested_appdata_file))
        self.assertFalse(st_temp._is_dir_within_authorized_roots(nested_appdata)[0])
        self.assertIsNone(st_temp._is_path_authorized(nested_ssh_file))
        self.assertFalse(st_temp._is_dir_within_authorized_roots(nested_ssh)[0])

        # B. Broad --media-root (e.g. user profile) still blocks descending into AppData
        st_home = spark_daemon.SparkState(
            spark_daemon.DaemonConfig(demo=False, media_roots=(user_home,), state_db=self._db("appdata_home"))
        )
        self.assertIsNone(st_home._is_path_authorized(allowed_file))
        self.assertFalse(st_home._is_dir_within_authorized_roots(alias_sub)[0])

    # 8. Non-loopback host without --token refused at startup
    def test_non_loopback_without_token_refused(self) -> None:
        for bad_host in ("0.0.0.0", "192.168.1.50", "100.64.0.1", "::"):
            with self.assertRaises(ValueError, msg=f"{bad_host} without token must be refused"):
                spark_daemon.build_server(
                    spark_daemon.DaemonConfig(
                        host=bad_host,
                        port=0,
                        token="",
                        demo=True,
                        state_db=self._db("bad_host"),
                    )
                )

        # Loopback hosts without token are permitted
        for ok_host in ("127.0.0.1", "::1", "localhost"):
            self.assertTrue(spark_daemon.is_loopback_host(ok_host))
            spark_daemon.validate_startup_config(spark_daemon.DaemonConfig(host=ok_host, token=""))

        # Non-loopback host WITH token passes startup config validation
        spark_daemon.validate_startup_config(spark_daemon.DaemonConfig(host="0.0.0.0", token="strong-token"))

    # 9. inference_probe unreachable / read-only must NOT be completed
    def test_inference_probe_unreachable_not_completed(self) -> None:
        # A. Mac read-only SSH mode -> blocked
        with mock.patch("spark_daemon.platform.system", return_value="Darwin"):
            ro_state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    ssh_monitor_target="user@192.168.1.99",
                    ollama_url="http://127.0.0.1:11434",
                    state_db=self._db("probe_ro"),
                )
            )
            t_ro, _ = ro_state.submit_task({"prompt": "测一下首字延迟"})
            self.assertTrue(_wait_until(lambda: _task_status(ro_state, t_ro) != "running"))
            self.assertEqual(ro_state.tasks[t_ro["id"]]["status"], "blocked")

        # B. Local mode with unreachable Ollama -> failed (never completed)
        local_state = spark_daemon.SparkState(
            spark_daemon.DaemonConfig(
                demo=False,
                ollama_url="http://127.0.0.1:11434",
                state_db=self._db("probe_offline"),
            )
        )
        with (
            mock.patch.object(local_state, "_find_model_entry", return_value={"name": "qwen2.5:7b", "backend": "ollama", "size_gb": 4.7}),
            mock.patch("spark_daemon._local_urlopen", side_effect=ConnectionRefusedError("connection refused")),
        ):
            t_off, _ = local_state.submit_task({"prompt": "测一下首字延迟"})
            self.assertTrue(_wait_until(lambda: _task_status(local_state, t_off) != "running"))
            saved = local_state.tasks[t_off["id"]]
            self.assertEqual(saved["status"], "failed")
            self.assertNotEqual(saved["status"], "completed")
            self.assertEqual(saved["command_plan"]["execution"]["exit_code"], 1)

    # 10. Chat system prompt contains unavailable capabilities and their reasons, without hardcoded dual-stress prompt
    def test_chat_system_prompt_contains_unavailable_reasons(self) -> None:
        with mock.patch("spark_daemon.platform.system", return_value="Darwin"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    ssh_monitor_target="user@192.168.1.99",
                    ollama_url="http://192.168.1.99:11434",  # remote Ollama reachable, but dual_stress/tool_launch unavailable
                    state_db=self._db("chat_prompt"),
                )
            )
            caps = state.current_capabilities()
            self.assertTrue(caps["llm_chat"]["available"])
            self.assertFalse(caps["dual_stress"]["available"])

            captured: dict = {}

            def _fake_urlopen(req, timeout=5):
                if req.full_url.endswith("/api/chat"):
                    captured["payload"] = json.loads(req.data.decode("utf-8"))
                    return _FakeHTTPResponse([b'{"message":{"content":"\xe6\x94\xb6\xe5\x88\xb0"},"done":true,"eval_count":2,"eval_duration":100000000}\n'])
                return _FakeHTTPResponse([b"{}"])

            fake_inv = {"windows": [{"name": "qwen2.5:7b", "backend": "ollama", "runnable": True, "size_gb": 4.7, "supports_vision": False}], "wsl": []}
            with (
                mock.patch.object(state, "get_inventory", return_value=fake_inv),
                mock.patch("spark_daemon._local_urlopen", side_effect=_fake_urlopen),
            ):
                task, _ = state.submit_task({"prompt": "帮我看看现在能不能压测"})
                self.assertTrue(_wait_until(lambda: _task_status(state, task) != "running", timeout=2.5))
                self.assertEqual(state.tasks[task["id"]]["status"], "completed")

            self.assertIn("payload", captured)
            sys_prompt = captured["payload"]["messages"][0]["content"]
            self.assertIn("当前不可用功能及原因", sys_prompt)
            self.assertIn("dual_stress", sys_prompt)
            self.assertIn(caps["dual_stress"]["reason_zh"], sys_prompt)
            self.assertIn("不可用的功能直接告诉用户做不到和原因，不要答应", sys_prompt)
            self.assertNotIn("打开图吧工具箱", sys_prompt)
            self.assertNotIn("启动无屏双烤", sys_prompt)

    # 11. model_pull and model_self_check(live) stay running while active, then record real terminal status
    def test_model_pull_and_self_check_live_async_honesty(self) -> None:
        with mock.patch("spark_daemon.platform.system", return_value="Windows"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    allow_exec=True,
                    state_db=self._db("async_tasks"),
                )
            )
            # A. model_pull stays running until worker finishes with real failure
            pull_gate = threading.Event()

            def _failing_pull_open(req, timeout=5):
                pull_gate.wait(timeout=3.0)
                raise RuntimeError("ollama daemon unreachable")

            with mock.patch("spark_daemon._local_urlopen", side_effect=_failing_pull_open):
                t_pull, _ = state.submit_task({"prompt": "拉取 qwen3:4b"})
                self.assertTrue(_wait_until(lambda: state.model_pull_state.get("running"), timeout=1.5))
                self.assertEqual(state.tasks[t_pull["id"]]["status"], "running")
                pull_gate.set()
                self.assertTrue(_wait_until(lambda: _task_status(state, t_pull) != "running", timeout=2.0))
                self.assertEqual(state.tasks[t_pull["id"]]["status"], "failed")

            # B. model_self_check(live) stays running until probes finish with real failure
            sc_gate = threading.Event()
            fake_inv = {"windows": [{"name": "qwen2.5:7b", "backend": "ollama", "runnable": True, "size_gb": 4.7, "supports_vision": False}], "wsl": []}

            def _slow_failed_probe(model_override=None):
                sc_gate.wait(timeout=3.0)
                return {"status": "offline", "last_ttft_ms": None, "diagnosis_zh": "端点离线", "diagnosis_en": "Offline"}

            with (
                mock.patch.object(state, "get_inventory", return_value=fake_inv),
                mock.patch.object(state, "run_inference_probe", side_effect=_slow_failed_probe),
            ):
                t_sc, _ = state.submit_task({"prompt": "全部模型自检并实测"})
                self.assertTrue(_wait_until(lambda: state.self_check_state.get("running"), timeout=1.5))
                self.assertEqual(state.tasks[t_sc["id"]]["status"], "running")
                sc_gate.set()
                self.assertTrue(_wait_until(lambda: _task_status(state, t_sc) != "running", timeout=2.0))
                self.assertEqual(state.tasks[t_sc["id"]]["status"], "failed")

        # C. Mac read-only SSH mode: model_pull must be blocked (never calls local Ollama)
        with mock.patch("spark_daemon.platform.system", return_value="Darwin"):
            ro_state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    ssh_monitor_target="user@192.168.1.99",
                    allow_exec=True,
                    state_db=self._db("pull_ro"),
                )
            )
            with mock.patch("spark_daemon._local_urlopen") as mock_open:
                t_ro_pull, _ = ro_state.submit_task({"prompt": "拉取 qwen3:4b"})
                self.assertTrue(_wait_until(lambda: _task_status(ro_state, t_ro_pull) != "running", timeout=2.0))
                self.assertEqual(ro_state.tasks[t_ro_pull["id"]]["status"], "blocked")
                mock_open.assert_not_called()

    # 12. _apply_todesk_state records real returncode and never claims approved on failure
    def test_todesk_service_failure_not_reported_as_approved(self) -> None:
        # A. Windows with --allow-system-control, sc.exe returns exit 5 (Access Denied)
        with mock.patch("spark_daemon.platform.system", return_value="Windows"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    allow_system_control=True,
                    state_db=self._db("todesk_fail"),
                )
            )
            req = state.create_access_request({"requester": "Guest-Mac", "tool": "ToDesk", "ttl_minutes": 15})
            denied_proc = subprocess.CompletedProcess(
                args=["sc.exe", "start", "ToDesk_Service"],
                returncode=5,
                stdout="[SC] StartService FAILED 5: Access is denied.",
                stderr="",
            )
            with mock.patch("spark_daemon.subprocess.run", return_value=denied_proc):
                decided = state.decide_access_request(req["id"], "approve")
                assert decided is not None
                self.assertEqual(decided["status"], "failed")
                self.assertFalse(decided["service_applied"])
                self.assertEqual(decided["service_returncode"], 5)
                self.assertIn("权限", decided["service_message_zh"])
                self.assertFalse(state.virtual_desktop["remote_control_active"])
                self.assertFalse(any("已放行" in n.get("title_zh", "") for n in state.notifications))

        # B. Non-Windows / macOS without Windows service -> also fails honestly
        with mock.patch("spark_daemon.platform.system", return_value="Darwin"):
            mac_state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    allow_system_control=True,
                    state_db=self._db("todesk_mac"),
                )
            )
            req2 = mac_state.create_access_request({"requester": "Guest-Mac", "tool": "ToDesk", "ttl_minutes": 15})
            decided2 = mac_state.decide_access_request(req2["id"], "approve")
            assert decided2 is not None
            self.assertEqual(decided2["status"], "failed")
            self.assertFalse(decided2["service_applied"])
            self.assertFalse(mac_state.virtual_desktop["remote_control_active"])


class DoctorTests(unittest.TestCase):
    def test_demo_cli_offline(self):
        import io
        with mock.patch.object(sys, "argv", ["spark_daemon.py", "--doctor", "--demo", "--ssh-target", "fake",
                                             "--ssh-exec-target", "fake", "--allow-exec"]), \
                mock.patch.object(sys, "stdout", new_callable=io.StringIO) as output, \
                mock.patch.object(spark_daemon, "build_server") as server, \
                mock.patch.object(spark_daemon, "SSHChannel") as channel, \
                mock.patch.object(spark_daemon, "_local_urlopen") as url, \
                mock.patch.object(subprocess, "run") as run, \
                mock.patch.object(spark_daemon.desktop_win, "probe_desktop") as desktop:
            spark_daemon.main()
            for external in (server, channel, url, run, desktop):
                external.assert_not_called()
            self.assertEqual(json.loads(output.getvalue().splitlines()[-1])["mode"], "demo")

    def test_cli_failed_check_has_distinct_exit_code(self):
        import io
        args = ["spark_daemon.py", "--doctor", "--demo", "--host", "0.0.0.0", "--token", ""]
        with mock.patch.object(sys, "argv", args), mock.patch.object(sys, "stdout", new_callable=io.StringIO) as out:
            with self.assertRaises(SystemExit) as stopped:
                spark_daemon.main()
            self.assertEqual(stopped.exception.code, 3)
            self.assertFalse(json.loads(out.getvalue().splitlines()[-1])["ok"])

    def test_windows_and_both_channels(self):
        cfg = spark_daemon.DaemonConfig(ssh_monitor_target="a", ssh_exec_target="b", allow_exec=True,
                                         ssh_monitor_key="ro", ssh_exec_key="rw", token="private-secret")
        report = {"checks": {"capture": {"status": "pass", "message_zh": "成功"},
                             "input_permission": {"status": "unknown", "message_zh": "待确认"}},
                  "frame": b"private"}
        with mock.patch("spark_daemon.platform.system", return_value="Windows"), \
                mock.patch("spark_daemon._admin_token", return_value=True), \
                mock.patch.object(subprocess, "run", return_value=mock.Mock(stdout="RTX\n")), \
                mock.patch("spark_daemon._local_urlopen", return_value=_FakeHTTPResponse([b'{"models":[{},{}]}'])), \
                mock.patch.object(spark_daemon.desktop_win, "probe_desktop", return_value=report) as desktop, \
                mock.patch("spark_daemon.SSHChannel") as channel:
            ch = channel.return_value
            ch.run_raw.return_value = mock.Mock(ok=True, stdout='{"g":0}', stderr="")
            ch.run_powershell.return_value = mock.Mock(ok=True, stdout="spark-doctor-ok\n")
            result = spark_daemon.run_doctor(cfg)
            self.assertTrue(result["ok"], result)
            self.assertNotIn("private", json.dumps(result))
            self.assertEqual(result["mode"], "ssh_exec_bridge")
            self.assertIn("2 个模型", result["checks"]["ollama"]["reason"])
            self.assertEqual(result["checks"]["desktop.input_permission"]["status"], "unknown")
            desktop.assert_called_once_with(verify_capture=True)
            ch.run_raw.assert_called_once()
            ch.run_powershell.assert_called_once()
            self.assertEqual([call.kwargs["key"] for call in channel.call_args_list], ["ro", "rw"])

    def test_failed_probes_and_policy(self):
        cfg = spark_daemon.DaemonConfig(host="0.0.0.0", ssh_exec_target="b", allow_exec=True,
                                         ssh_monitor_key="same", ssh_exec_key="same")
        with mock.patch("spark_daemon.platform.system", return_value="Darwin"), \
                mock.patch.object(subprocess, "run", side_effect=FileNotFoundError), \
                mock.patch("spark_daemon._local_urlopen", side_effect=OSError("private")), \
                mock.patch("spark_daemon.Path.is_file", return_value=False), \
                mock.patch("spark_daemon.SSHChannel") as channel:
            result = spark_daemon.run_doctor(cfg)
            self.assertFalse(result["ok"])
            self.assertNotIn("private", json.dumps(result))
            channel.assert_not_called()
            for key in ("gpu", "ollama", "auth", "files", "ssh_exec"):
                self.assertEqual(result["checks"][key]["status"], "fail")


if __name__ == "__main__":
    unittest.main(verbosity=2)
