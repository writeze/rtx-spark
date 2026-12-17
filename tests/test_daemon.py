#!/usr/bin/env python3
"""Automated integration tests for RTX Spark Control Daemon."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "daemon"))

import spark_daemon  # noqa: E402


def _wait_until(predicate, timeout: float = 4.0, step: float = 0.03) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(step)
    return bool(predicate())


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

    @staticmethod
    def _task_status(state: spark_daemon.SparkState, task_id: str) -> str:
        with state.lock:
            return str(state.tasks[task_id]["status"])

    def _wait_task(self, state: spark_daemon.SparkState, task_id: str, timeout: float = 4.0) -> dict:
        self.assertTrue(
            _wait_until(lambda: self._task_status(state, task_id) != "running", timeout=timeout),
            msg=f"Task {task_id} did not finish within {timeout}s",
        )
        with state.lock:
            return dict(state.tasks[task_id])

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

        # Wait for file scan thread to populate results
        self._wait_task(self.state, tid)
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
        # 1. Dry-run NL -> Honest command plan (no fake ssh rtx-spark / spark-exec placeholder)
        code, planned = self._req("/v1/plan", "POST", {"prompt": "截一张当前桌面图"})
        self.assertEqual(code, 200)
        plan = planned["command_plan"]
        self.assertEqual(plan["natural_language"], "截一张当前桌面图")
        self.assertNotIn("ssh rtx-spark", plan["intermediate_command"])
        self.assertNotIn("spark-exec", plan["intermediate_command"])
        self.assertEqual(plan["channel"], "local")
        self.assertTrue(plan["intermediate_command"])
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
        self._wait_task(self.state, task_resp["task"]["id"])
        _, summary = self._req("/v1/summary")
        self.assertIsNotNone(summary["virtual_desktop"].get("latest_screenshot"))

    @mock.patch("spark_daemon.platform.system", return_value="Darwin")
    def test_ssh_monitor_payload_parsing_and_get_plan(self, _system) -> None:
        raw_clixml = (
            "#< CLIXML\n"
            '{"w":1.2,"t":27.44,"g":0,"mem":936,"total":49152,'
            '"jobs":["ollama   PID 21420   18 MB","python PID 999 512 MB"],'
            '"models":["qwen4"]}\n'
            '<Objs Version="1.1.0.1" xmlns="http://schemas.microsoft.com/powershell/2004/04"></Objs>\n'
        )
        obj = spark_daemon.SparkState._parse_ssh_monitor_payload(raw_clixml)
        self.assertIsNotNone(obj)
        assert obj is not None
        self.assertEqual(obj["total"], 49152)
        self.assertEqual(obj["models"], ["qwen4"])

        jobs = spark_daemon.SparkState._parse_job_lines(obj["jobs"])
        self.assertEqual(len(jobs), 2)
        self.assertEqual(jobs[0], {"name": "ollama", "pid": 21420, "ram_mb": 18})
        self.assertEqual(jobs[1], {"name": "python", "pid": 999, "ram_mb": 512})

        # GET /v1/plan query string path works without NameError
        code, planned = self._req("/v1/plan?prompt=screenshot")
        self.assertEqual(code, 200)
        self.assertEqual(planned["spec"]["type"], "desktop_screenshot")

        # Non-demo offline state reports offline truthfully instead of idle
        tmp_db = os.path.join(self.tmpdir.name, "offline_test.db")
        offline_state = spark_daemon.SparkState(
            spark_daemon.DaemonConfig(demo=False, state_db=tmp_db)
        )
        summary = offline_state.build_summary()
        self.assertEqual(summary["node_state"], "offline")
        self.assertFalse(summary["collector_online"])

        # Non-demo mode without --media-root must NOT fabricate fake demo results
        task, created = offline_state.submit_task({"prompt": "找一下素材"})
        self.assertTrue(created)
        saved = self._wait_task(offline_state, task["id"])
        self.assertEqual(saved["status"], "blocked")
        self.assertEqual(saved["results"], [])

    def test_smart_folder_search_and_controlled_exec(self) -> None:
        # 1. Chinese conversational prompt extracts meaningful target keywords
        kws = spark_daemon.SparkState._extract_search_keywords("帮我看一下 tr 助手那边有什么素材")
        self.assertEqual(kws, ["tr", "助手"])

        # 2. Folder-path search matches files inside a matching folder name
        tr_dir = os.path.join(self.tmpdir.name, "TR助手_项目")
        os.makedirs(tr_dir, exist_ok=True)
        clip_path = os.path.join(tr_dir, "A001_Interview_RAW.mov")
        with open(clip_path, "wb") as f:
            f.write(b"0" * 2048)

        db_exec = os.path.join(self.tmpdir.name, "exec_test.db")
        st_exec = spark_daemon.SparkState(
            spark_daemon.DaemonConfig(
                demo=False,
                media_roots=(self.tmpdir.name,),
                state_db=db_exec,
                allow_exec=True,
            )
        )
        t_search, _ = st_exec.submit_task({"prompt": "帮我看一下 tr 助手那边有什么素材"})
        done_search = self._wait_task(st_exec, t_search["id"])
        self.assertEqual(done_search["status"], "completed")
        self.assertTrue(any(r["filename"] == "A001_Interview_RAW.mov" for r in done_search["results"]))

        # 3. Controlled shell_exec executes cleanly when allow_exec=True
        t_cmd, _ = st_exec.submit_task({"prompt": "cmd: echo SPARK_EXEC_OK"})
        done_cmd = self._wait_task(st_exec, t_cmd["id"], timeout=8.0)
        self.assertEqual(done_cmd["status"], "completed")
        self.assertEqual(done_cmd["command_plan"]["execution"]["exit_code"], 0)
        self.assertIn("SPARK_EXEC_OK", done_cmd["command_plan"]["execution"]["output"])

        # 4. Controlled shell_exec is blocked cleanly when allow_exec=False
        db_ro = os.path.join(self.tmpdir.name, "ro_exec_test.db")
        st_ro = spark_daemon.SparkState(
            spark_daemon.DaemonConfig(demo=False, state_db=db_ro, allow_exec=False)
        )
        t_blk, _ = st_ro.submit_task({"prompt": "cmd: echo SHOULD_BLOCK"})
        done_blk = self._wait_task(st_ro, t_blk["id"])
        self.assertEqual(done_blk["status"], "blocked")

        # 5. Natural Chinese desktop check routes to desktop_screenshot & never fabricates PNG in real mode
        spec_desk = st_ro.parse_prompt_to_task("帮我看一下 现在桌面怎么样了")
        self.assertEqual(spec_desk["type"], "desktop_screenshot")
        with mock.patch("spark_daemon.platform.system", return_value="Darwin"):
            shot_real = st_ro.capture_virtual_desktop_screenshot()
            vd_real = st_ro.prepare_virtual_desktop()
        self.assertFalse(shot_real["ok"])
        self.assertIsNone(shot_real["url"])
        self.assertEqual(shot_real["error"], "needs_rtx_deploy")
        self.assertFalse(vd_real["ok"])
        self.assertFalse(vd_real["display_ready"])

    def test_llm_chat_routing_and_memory_lifecycle(self) -> None:
        # Normal conversation & status questions route to llm_chat instead of literal media_search
        for prompt in ("可以的", "你好，现在显存和温度怎么样？", "这台机器适合跑哪个模型"):
            _, planned = self._req("/v1/plan", "POST", {"prompt": prompt})
            self.assertEqual(planned["spec"]["type"], "llm_chat", msg=f"Expected llm_chat for: {prompt}")
            self.assertIn("ollama chat", planned["command_plan"]["intermediate_command"])

        # Submitting a chat task executes, returns reply, and stores short-term chat memory
        code, created = self._req("/v1/tasks", "POST", {"prompt": "可以的，帮我确认下状态"})
        self.assertEqual(code, 201)
        tid = created["task"]["id"]
        self._wait_task(self.state, tid)
        _, tasks_resp = self._req("/v1/tasks")
        chat_task = next(t for t in tasks_resp["tasks"] if t["id"] == tid)
        self.assertEqual(chat_task["status"], "completed")
        self.assertTrue(chat_task.get("reply"))
        _, summary = self._req("/v1/summary")
        self.assertGreaterEqual(summary["memory"]["chat_turns"], 1)

        _, mem = self._req("/v1/memory")
        self.assertGreaterEqual(mem["chat_turns"], 1)

        _, cleared = self._req("/v1/memory/clear", "POST", {})
        self.assertEqual(cleared["chat_turns"], 0)

    def test_workspace_alias_memory_and_alias_first_search(self) -> None:
        alias_dir = os.path.join(self.media_dir, "Studio_TR_Clips")
        os.makedirs(alias_dir, exist_ok=True)
        clip = os.path.join(alias_dir, "B009_Scene_RAW.MOV")
        with open(clip, "wb") as f:
            f.write(b"RAWCLIPDATA")

        # Natural-language alias registration persists to SQLite memory
        code, created = self._req("/v1/tasks", "POST", {"prompt": f"记住 tr助手 在 {alias_dir}"})
        self.assertEqual(code, 201)
        self.assertEqual(created["task"]["type"], "save_alias")
        saved_alias_task = self._wait_task(self.state, created["task"]["id"])
        self.assertEqual(saved_alias_task["status"], "completed")

        _, mem = self._req("/v1/memory")
        self.assertEqual(mem["aliases"].get("tr助手"), alias_dir)

        # Follow-up search referencing the alias scopes directly to that directory
        code2, search_task = self._req("/v1/tasks", "POST", {"prompt": "帮我看一下 tr助手 那边有什么素材"})
        self.assertEqual(code2, 201)
        self.assertEqual(search_task["task"]["type"], "media_search")
        self._wait_task(self.state, search_task["task"]["id"])
        _, res = self._req(f"/v1/tasks/{search_task['task']['id']}/results")
        self.assertTrue(any(r["filename"] == "B009_Scene_RAW.MOV" for r in res["results"]))

        # Delete alias via API
        _, after_del = self._req("/v1/memory/alias", "POST", {"action": "delete", "alias": "tr助手"})
        self.assertNotIn("tr助手", after_del["aliases"])

    def test_media_preview_download_and_path_boundary(self) -> None:
        from urllib.parse import quote

        note_path = os.path.join(self.media_dir, "captions.srt")
        sample_content = "1\n00:00:01,000 --> 00:00:04,000\nRTX Spark live caption check.\n"
        with open(note_path, "w", encoding="utf-8", newline="") as f:
            f.write(sample_content)

        # 1. Authorized text preview returns JSON snippet
        code, prev = self._req(f"/v1/media/preview?path={quote(note_path)}")
        self.assertEqual(code, 200)
        self.assertEqual(prev["kind"], "text")
        self.assertIn("RTX Spark live caption check", prev["snippet"])

        # 2. Authorized download streams exact bytes
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        dl_req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/v1/media/download?path={quote(note_path)}",
            headers={"Authorization": f"Bearer {self.token}"},
        )
        with opener.open(dl_req, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn("captions.srt", resp.headers.get("Content-Disposition", ""))
            self.assertEqual(resp.read().decode("utf-8"), sample_content)

        # 3. Unauthorized path outside media_roots is rejected with 403
        outside_path = os.path.join(self.tmpdir.name, "secret.txt")
        with open(outside_path, "w", encoding="utf-8") as f:
            f.write("DO_NOT_LEAK")
        with self.assertRaises(urllib.error.HTTPError) as ctx_prev:
            self._req(f"/v1/media/preview?path={quote(outside_path)}")
        self.assertEqual(ctx_prev.exception.code, 403)
        with self.assertRaises(urllib.error.HTTPError) as ctx_dl:
            self._req(f"/v1/media/download?path={quote(outside_path)}")
        self.assertEqual(ctx_dl.exception.code, 403)

    def test_todesk_tray_not_promoted_as_headline_proc(self) -> None:
        db_idle = os.path.join(self.tmpdir.name, "idle_proc.db")
        st = spark_daemon.SparkState(spark_daemon.DaemonConfig(demo=False, state_db=db_idle))
        st.collector_online = True
        st.samples = [{"ts": time.time(), "hhmm": "10:00", "power_w": 1.0, "temp_c": 27.0, "gpu_util": 0.0, "vram_used_gb": 0.8, "vram_total_gb": 48.0, "is_peak": False}]
        st.external_processes = [
            {"name": "ToDesk", "pid": 23076, "ram_mb": 203},
            {"name": "ollama", "pid": 21420, "ram_mb": 18},
        ]
        summary = st.build_summary()
        self.assertIn("ollama", summary["headline_zh"])
        self.assertNotIn("ToDesk", summary["headline_zh"])

    def test_vision_attachment_self_check_and_controlled_tools(self) -> None:
        import base64

        # 1. Multimodal screenshot attachment in POST /v1/tasks persists thumbnail & chat_history
        tiny_png_path = os.path.join(self.tmpdir.name, "tiny_att.png")
        spark_daemon._generate_demo_desktop_png(tiny_png_path, width=64, height=36)
        with open(tiny_png_path, "rb") as f_png:
            b64_img = base64.b64encode(f_png.read()).decode("ascii")

        code, created = self._req("/v1/tasks", "POST", {"prompt": "帮我看看这张截图", "images": [b64_img]})
        self.assertEqual(code, 201)
        self.assertEqual(created["task"]["type"], "llm_chat")
        atts = created["task"].get("attachments") or []
        self.assertEqual(len(atts), 1)
        self.assertTrue(atts[0]["url"].startswith("/v1/screenshots/att_"))
        self._wait_task(self.state, created["task"]["id"])

        # Attachment URL is retrievable with Bearer auth
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req_att = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{atts[0]['url']}",
            headers={"Authorization": f"Bearer {self.token}"},
        )
        with opener.open(req_att, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("Content-Type"), "image/png")

        _, summary = self._req("/v1/summary")
        self.assertTrue(any(m.get("attachments") for m in summary.get("chat_history") or []))

        # 2. Unified model self-check endpoint & natural-language trigger
        code_sc, sc = self._req("/v1/models/self-check", "POST", {"mode": "static"})
        self.assertEqual(code_sc, 200)
        self.assertGreaterEqual(len(sc["results"]), 3)
        self.assertTrue(any(r.get("supports_vision") for r in sc["results"]))

        code_sc_nl, sc_task = self._req("/v1/tasks", "POST", {"prompt": "帮我做一下全部模型自检"})
        self.assertEqual(code_sc_nl, 201)
        self.assertEqual(sc_task["task"]["type"], "model_self_check")
        self._wait_task(self.state, sc_task["task"]["id"])

        # 3. Controlled natural language tool launch (图吧工具箱 / 双烤) & stop
        code_tl, tools_resp = self._req("/v1/tools")
        self.assertEqual(code_tl, 200)
        self.assertTrue(any(t["id"] == "tuba" for t in tools_resp["tools"]))

        code_app, app_task = self._req("/v1/tasks", "POST", {"prompt": "帮我启动双烤测试，打开图吧工具箱"})
        self.assertEqual(code_app, 201)
        self.assertEqual(app_task["task"]["type"], "app_action")
        self._wait_task(self.state, app_task["task"]["id"])
        _, sum_active = self._req("/v1/summary")
        self.assertTrue(sum_active["stress_state"]["active"])

        code_stop, stop_task = self._req("/v1/tasks", "POST", {"prompt": "停止双烤"})
        self.assertEqual(code_stop, 201)
        self._wait_task(self.state, stop_task["task"]["id"])
        _, sum_stopped = self._req("/v1/summary")
        self.assertFalse(sum_stopped["stress_state"]["active"])

        # 4. Model pull endpoint validates tags and tracks progress
        with self.assertRaises(urllib.error.HTTPError) as ctx_bad_tag:
            self._req("/v1/models/pull", "POST", {"model": "bad tag; rm -rf /"})
        self.assertEqual(ctx_bad_tag.exception.code, 400)
        code_pull, pull_resp = self._req("/v1/models/pull", "POST", {"model": "qwen3:4b"})
        self.assertEqual(code_pull, 202)
        self.assertEqual(pull_resp["model"], "qwen3:4b")
        self.assertTrue(
            _wait_until(lambda: self._req("/v1/models/pull")[1]["status"] == "completed", timeout=4.0),
            msg="Demo model pull did not complete in time",
        )
        _, pull_done = self._req("/v1/models/pull")
        self.assertEqual(pull_done["status"], "completed")
        self.assertEqual(pull_done["percent"], 100)

        # 5. Interactive virtual desktop live frame & remote input control
        req_frame = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/v1/virtual-desktop/frame?w=640&q=70",
            headers={"Authorization": f"Bearer {self.token}"},
        )
        with opener.open(req_frame, timeout=5) as fr:
            self.assertEqual(fr.status, 200)
            self.assertEqual(fr.headers.get("Content-Type"), "image/png")
            self.assertTrue(fr.headers.get("X-Frame-Id"))
            self.assertTrue(fr.headers.get("X-Captured-At"))
            self.assertEqual(fr.read(8), b"\x89PNG\r\n\x1a\n")

        c_clk, clk_res = self._req("/v1/virtual-desktop/input", "POST", {"action": "click", "x": 0.5, "y": 0.5})
        self.assertEqual(c_clk, 200)
        self.assertTrue(clk_res["ok"])

        for action in ("type", "key", "scroll", "wake"):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self._req("/v1/virtual-desktop/input", "POST", {"action": action})
            self.assertEqual(ctx.exception.code, 409)
            blocked = json.load(ctx.exception)
            self.assertEqual(blocked["status"], "blocked")
            self.assertEqual(blocked["message_zh"], "这一版暂不支持，已收进实验功能")

        with self.assertRaises(urllib.error.HTTPError) as ctx_bad_act:
            self._req("/v1/virtual-desktop/input", "POST", {"action": "rm_rf"})
        self.assertEqual(ctx_bad_act.exception.code, 409)

    def test_tiered_model_architecture_and_tencent_small_pull(self) -> None:
        # 1. Model architecture exposes 3 roles + VRAM co-residency budget
        code_arch, arch = self._req("/v1/models/architecture")
        self.assertEqual(code_arch, 200)
        self.assertIn("router_search", arch["roles"])
        self.assertIn("main_reasoning", arch["roles"])
        self.assertIn("vision", arch["roles"])
        self.assertTrue(arch["co_resident_ok"])

        # 2. Manual role assignment (persisted to SQLite) + reset_all
        code_role, updated = self._req("/v1/models/role", "POST", {"role": "router_search", "model": "qwen4:14b-q4_K_M"})
        self.assertEqual(code_role, 200)
        self.assertEqual(updated["roles"]["router_search"]["model"], "qwen4:14b-q4_K_M")
        self.assertTrue(updated["roles"]["router_search"]["pinned"])
        reloaded_state = spark_daemon.SparkState(
            spark_daemon.DaemonConfig(demo=True, state_db=self.state.db_path)
        )
        self.assertEqual(reloaded_state.role_overrides.get("router_search"), "qwen4:14b-q4_K_M")
        code_rst, reset_arch = self._req("/v1/models/role", "POST", {"role": "reset_all"})
        self.assertEqual(code_rst, 200)
        self.assertFalse(reset_arch["roles"]["router_search"]["pinned"])

        # 3. Natural-language Tencent Hunyuan & WePocketModel pull resolve verified hf.co GGUF tags + pull cancel works
        code_plan, planned = self._req("/v1/plan", "POST", {"prompt": "帮我拉取腾讯混元 1.8B 小模型负责搜索"})
        self.assertEqual(code_plan, 200)
        self.assertEqual(planned["spec"]["type"], "model_pull")
        self.assertEqual(
            planned["spec"]["conditions"]["model"],
            "hf.co/bartowski/tencent_Hunyuan-1.8B-Instruct-GGUF:Q4_K_M",
        )
        code_wp, planned_wp = self._req("/v1/plan", "POST", {"prompt": "拉取腾讯 WePocketModel 小模型"})
        self.assertEqual(code_wp, 200)
        self.assertEqual(
            planned_wp["spec"]["conditions"]["model"],
            "hf.co/tencent/WePocketModel1.0-2B-GGUF:Q4_K_M",
        )
        self._req("/v1/models/pull", "POST", {"model": "qwen3:4b"})
        code_c, c_res = self._req("/v1/models/pull/cancel", "POST", {})
        self.assertEqual(code_c, 200)
        self.assertFalse(c_res["running"])
        self.assertEqual(c_res["status"], "cancelled")
        self.assertIn("vram_strategy", arch)

        # 4. Advantage Hybrid preset (Local small + Cloud flagship + Local vision) applies cleanly
        preset_ids = [p["id"] for p in (arch.get("presets") or [])]
        self.assertIn("advantage_hybrid", preset_ids)
        code_adv, adv = self._req("/v1/models/architecture/apply", "POST", {"preset_id": "advantage_hybrid"})
        self.assertEqual(code_adv, 200)
        self.assertEqual(adv["vram_strategy"], "cloud_hybrid")
        self.assertEqual(adv["roles"]["main_reasoning"]["model"], "cloud:qwen4-max")
        code_cplan, cplan = self._req("/v1/plan", "POST", {"prompt": "分析下架构"})
        self.assertEqual(code_cplan, 200)
        self.assertIn("cloud-api chat", cplan["command_plan"]["intermediate_command"])

        # Cross-model natural dispatch (e.g. '把问题发给 v4.1 问题 今天什么安排') routes directly to cloud:deepseek-v4.1-flash
        code_d, disp_task = self._req("/v1/tasks", "POST", {"prompt": "把问题发给 v4.1 问题 今天什么安排"})
        self.assertEqual(code_d, 201)
        self.assertEqual(disp_task["task"]["conditions"]["model"], "cloud:deepseek-v4.1-flash")
        self._wait_task(self.state, disp_task["task"]["id"])
        _, sum_disp = self._req("/v1/summary")
        last_a = [m for m in (sum_disp.get("chat_history") or []) if m.get("role") == "assistant"][-1]
        self.assertEqual(last_a.get("model_name"), "cloud:deepseek-v4.1-flash")
        self.assertIn("今天什么安排", last_a.get("content") or "")
        self.assertTrue(last_a.get("route_trace"))

        self._req("/v1/models/role", "POST", {"role": "reset_all"})

        # 5. Live 3-stage architecture pipeline test completes cleanly
        code_test, started = self._req("/v1/models/architecture/test", "POST", {})
        self.assertEqual(code_test, 202)
        self.assertTrue(
            _wait_until(lambda: not self._req("/v1/models/architecture")[1]["last_test"]["running"], timeout=5.0),
            msg="Demo architecture test did not complete in time",
        )
        _, arch_after = self._req("/v1/models/architecture")
        self.assertFalse(arch_after["last_test"]["running"])
        self.assertTrue(arch_after["last_test"]["ok"])
        self.assertEqual(len(arch_after["last_test"]["stages"]), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
