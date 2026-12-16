#!/usr/bin/env python3
"""Automated integration tests for RTX Spark Control Daemon."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "daemon"))

import spark_daemon  # noqa: E402


class TestSparkDaemon(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.media_dir = os.path.join(self.tmpdir.name, "media")
        os.makedirs(self.media_dir, exist_ok=True)
        # Create sample camera original + edited export files
        open(os.path.join(self.media_dir, "A014_robot_hand_RAW.MOV"), "wb").close()
        open(os.path.join(self.media_dir, "robot_hand_cut_export.mp4"), "wb").close()

        self.token = "test-secret-token"
        cfg = spark_daemon.DaemonConfig(
            host="127.0.0.1",
            port=0,  # ephemeral port
            token=self.token,
            sample_interval_sec=30,
            peak_window_min=60,
            peak_power_threshold_w=95.0,
            demo=True,
            media_roots=(self.media_dir,),
            state_db=os.path.join(self.tmpdir.name, "state.db"),
            todesk_auto_whitelist=("Trusted-Studio-Mac",),
        )
        self.server, self.state = spark_daemon.build_server(cfg)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.state.stop_event.set()
        self.server.shutdown()
        self.server.server_close()
        self.tmpdir.cleanup()

    def _req(self, path: str, method: str = "GET", body: dict | None = None, auth: bool = True):
        headers = {}
        if auth:
            headers["Authorization"] = f"Bearer {self.token}"
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, headers=headers, method=method)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_auth_enforced(self) -> None:
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._req("/v1/summary", auth=False)
        self.assertEqual(ctx.exception.code, 401)
        code, body = self._req("/v1/health", auth=True)
        self.assertEqual(code, 200)
        self.assertTrue(body["ok"])

    def test_peak_summary_and_waveform(self) -> None:
        code, s = self._req("/v1/summary")
        self.assertEqual(code, 200)
        self.assertEqual(s["device_name"], "RTX Spark")
        self.assertGreaterEqual(s["peaks"]["power_w"], 130.0)
        self.assertTrue(any(pt["is_peak"] for pt in s["waveform"]))
        self.assertTrue(s["virtual_desktop"]["display_ready"])
        self.assertIn("last_ttft_ms", s["inference"])

    def test_task_idempotency_search_refine_cancel(self) -> None:
        # Submit with idempotency key
        code1, r1 = self._req(
            "/v1/tasks",
            "POST",
            {"prompt": "找 robot 视频", "client_request_id": "idem-001"},
        )
        self.assertEqual(code1, 201)
        self.assertTrue(r1["created"])
        tid = r1["task"]["id"]
        self.assertEqual(r1["task"]["parser_tier"], "rule_template")

        # Re-submitting same client_request_id must not create duplicate
        code2, r2 = self._req(
            "/v1/tasks",
            "POST",
            {"prompt": "找 robot 视频", "client_request_id": "idem-001"},
        )
        self.assertEqual(code2, 200)
        self.assertFalse(r2["created"])
        self.assertEqual(r2["task"]["id"], tid)

        # Wait briefly for file scan thread to populate results
        time.sleep(0.2)
        _, res = self._req(f"/v1/tasks/{tid}/results")
        self.assertEqual(len(res["results"]), 2)

        # Refine to camera originals only
        _, refined = self._req(f"/v1/tasks/{tid}/refine", "POST", {"instruction": "只要原片，排除成片"})
        self.assertEqual(len(refined["task"]["results"]), 1)
        self.assertTrue(refined["task"]["results"][0]["is_camera_original"])

        # Cancel keeps refined results
        _, cancelled = self._req(f"/v1/tasks/{tid}/cancel", "POST", {})
        self.assertEqual(cancelled["task"]["status"], "cancelled")
        self.assertEqual(len(cancelled["task"]["results"]), 1)

    def test_todesk_access_gate_manual_and_whitelist_auto(self) -> None:
        # Manual requester -> pending -> approve -> virtual desktop remote active -> revoke
        code, created = self._req(
            "/v1/access/request",
            "POST",
            {"requester": "Guest-Laptop", "tool": "ToDesk", "ttl_minutes": 15},
        )
        self.assertEqual(code, 201)
        req_id = created["request"]["id"]
        self.assertEqual(created["request"]["status"], "pending")

        _, approved = self._req(f"/v1/access/{req_id}/decide", "POST", {"action": "approve", "ttl_minutes": 20})
        self.assertEqual(approved["request"]["status"], "approved")
        self.assertIsNotNone(approved["request"]["expires_at"])

        _, vdesk = self._req("/v1/virtual-desktop")
        self.assertTrue(vdesk["remote_control_active"])
        self.assertEqual(vdesk["remote_client"], "ToDesk")

        _, revoked = self._req(f"/v1/access/{req_id}/decide", "POST", {"action": "revoke"})
        self.assertEqual(revoked["request"]["status"], "revoked")
        _, vdesk2 = self._req("/v1/virtual-desktop")
        self.assertFalse(vdesk2["remote_control_active"])

        # Whitelisted requester -> auto_approved immediately
        _, auto = self._req(
            "/v1/access/request",
            "POST",
            {"requester": "Trusted-Studio-Mac", "tool": "ToDesk", "ttl_minutes": 30},
        )
        self.assertEqual(auto["request"]["status"], "auto_approved")
        self.assertTrue(auto["request"]["auto_approved"])

    def test_ttft_on_demand_probe_and_config(self) -> None:
        _, cfg = self._req("/v1/inference/config", "POST", {"auto_probe_enabled": False})
        self.assertFalse(cfg["auto_probe_enabled"])

        # Agent auto-selection picks primary installed model (qwen4)
        _, auto_sel = self._req("/v1/inference/select-model", "POST", {"mode": "auto"})
        self.assertEqual(auto_sel["selection_mode"], "auto")
        self.assertEqual(auto_sel["selected_model"], "qwen4:14b-q4_K_M")
        self.assertTrue(auto_sel["within_baseline"])
        self.assertFalse(auto_sel["attention_needed"])

        # Probe records a run and evaluates against historical baseline mean
        _, probe = self._req("/v1/inference/probe", "POST", {})
        self.assertEqual(probe["status"], "within_baseline")
        self.assertGreaterEqual(probe["run_count"], 3)
        self.assertIsNotNone(probe["baseline_mean_ttft_ms"])
        self.assertFalse(probe["attention_needed"])

        # Manual model pick from installed inventory works
        _, man_sel = self._req("/v1/inference/select-model", "POST", {"mode": "manual", "model": "deepseek-r1:32b-q4"})
        self.assertEqual(man_sel["selection_mode"], "manual")
        self.assertEqual(man_sel["selected_model"], "deepseek-r1:32b-q4")

    def test_mobile_pwa_and_manifest(self) -> None:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{self.port}/", timeout=5) as resp:
            html = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 200)
            self.assertIn("RTX Spark", html)
            self.assertIn("backdrop-filter", html)
        with opener.open(f"http://127.0.0.1:{self.port}/manifest.json", timeout=5) as resp:
            manifest = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(manifest["short_name"], "RTX Spark")

    def test_three_stage_command_plan_and_desktop_screenshot(self) -> None:
        # 1. Dry-run NL -> Intermediate SSH Command plan
        code, planned = self._req("/v1/plan", "POST", {"prompt": "截一张当前桌面图"})
        self.assertEqual(code, 200)
        plan = planned["command_plan"]
        self.assertEqual(plan["natural_language"], "截一张当前桌面图")
        self.assertIn("ssh rtx-spark", plan["intermediate_command"])
        self.assertEqual(plan["risk_level"], "read_only")

        # 2. One-click virtual desktop screenshot endpoint returns a valid PNG
        code2, shot_resp = self._req("/v1/virtual-desktop/screenshot", "POST", {})
        self.assertEqual(code2, 201)
        shot = shot_resp["screenshot"]
        self.assertTrue(shot["url"].startswith("/v1/screenshots/shot_"))

        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{shot['url']}",
            headers={"Authorization": f"Bearer {self.token}"},
        )
        with opener.open(req, timeout=5) as img_resp:
            self.assertEqual(img_resp.status, 200)
            self.assertEqual(img_resp.headers.get("Content-Type"), "image/png")
            png_bytes = img_resp.read()
            self.assertTrue(png_bytes.startswith(b"\x89PNG\r\n\x1a\n"))

        # 3. Natural language prompt triggers screenshot task through 3-stage pipeline
        code3, task_resp = self._req("/v1/tasks", "POST", {"prompt": "帮我截屏看看桌面"})
        self.assertEqual(code3, 201)
        self.assertIn("command_plan", task_resp["task"])
        self.assertEqual(task_resp["task"]["type"], "desktop_screenshot")
        time.sleep(0.2)
        _, summary = self._req("/v1/summary")
        self.assertIsNotNone(summary["virtual_desktop"].get("latest_screenshot"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
