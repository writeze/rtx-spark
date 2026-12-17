#!/usr/bin/env python3
"""Unit tests for Batch 2: SSHChannel, ssh_exec_bridge integration, honest command plans, and deploy scripts.

All tests run purely locally with a temporary fake ssh script injected via `ssh_bin` — zero real SSH or network calls.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "daemon"))

import spark_daemon  # noqa: E402
import ssh_channel  # noqa: E402


_TERMINAL_TASK_STATUSES = frozenset({"completed", "failed", "blocked", "cancelled"})


def _wait_until(predicate, timeout: float = 2.5, step: float = 0.03) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(step)
    return bool(predicate())


def _wait_task_terminal(state: spark_daemon.SparkState, task_id: str, timeout: float = 3.0) -> dict:
    """Waits under state.lock until the task reaches a terminal status and its DB write has finished."""
    def _done() -> bool:
        with state.lock:
            task = state.tasks.get(task_id)
            return bool(task and task.get("status") in _TERMINAL_TASK_STATUSES)

    if not _wait_until(_done, timeout=timeout):
        with state.lock:
            cur_status = (state.tasks.get(task_id) or {}).get("status")
        raise AssertionError(f"Task {task_id} did not reach terminal status within {timeout}s (status={cur_status!r})")
    with state.lock:
        return dict(state.tasks[task_id])


_FAKE_SSH_TEMPLATE = """#!{python_exe}
import base64
import json
import os
import signal
import sys
import time

CALLS_LOG = {calls_log!r}
SCENARIO_FILE = {scenario_file!r}

argv = sys.argv[1:]
decoded_ps = None
if argv:
    last = argv[-1]
    marker = "-EncodedCommand "
    if marker in last:
        b64_part = last.split(marker, 1)[1].strip().split()[0]
        try:
            decoded_ps = base64.b64decode(b64_part.encode("ascii")).decode("utf-16-le")
        except Exception as exc:
            decoded_ps = f"DECODE_ERROR: {{exc}}"

with open(CALLS_LOG, "a", encoding="utf-8") as f:
    f.write(json.dumps({{"argv": argv, "decoded_ps": decoded_ps}}, ensure_ascii=False) + "\\n")

cfg = {{"mode": "ok"}}
if os.path.exists(SCENARIO_FILE):
    with open(SCENARIO_FILE, "r", encoding="utf-8") as f:
        cfg = json.load(f)

mode = cfg.get("mode", "ok")

if mode == "ok":
    if cfg.get("stdout"):
        sys.stdout.write(cfg["stdout"])
    if cfg.get("stderr"):
        sys.stderr.write(cfg["stderr"])
    sys.exit(int(cfg.get("exit_code", 0)))

if mode == "monitor_clixml":
    sys.stdout.write("#< CLIXML\\n")
    sys.stdout.write('<Objs Version="1.1.0.1" xmlns="http://schemas.microsoft.com/powershell/2004/04"><S S="Warning">init</S></Objs>\\n')
    sys.stdout.write(json.dumps({{
        "w": 42.5,
        "t": 55.0,
        "g": 18,
        "mem": 4096,
        "total": 49152,
        "jobs": ["ollama PID 4200 512 MB"],
        "models": ["qwen4:14b-q4_K_M"],
    }}) + "\\n")
    sys.exit(0)

if mode == "ps_json_clixml":
    sys.stdout.write("#< CLIXML\\n")
    sys.stdout.write('<Objs Version="1.1.0.1" xmlns="http://schemas.microsoft.com/powershell/2004/04">\\n  <S S="Progress">working</S>\\n</Objs>\\n')
    sys.stdout.write(json.dumps({{"ok": True, "value": 42, "label": "干净结果"}}, ensure_ascii=False) + "\\n")
    sys.exit(0)

if mode == "host_key_failed":
    sys.stderr.write("Host key verification failed.\\n")
    sys.exit(255)

if mode == "auth_failed":
    sys.stderr.write("spark@192.168.1.99: Permission denied (publickey).\\n")
    sys.exit(255)

if mode == "connect_timeout":
    sys.stderr.write("ssh: connect to host 192.168.1.99 port 22: Connection timed out\\n")
    sys.exit(255)

if mode == "unreachable":
    sys.stderr.write("ssh: connect to host 192.168.1.99 port 22: Connection refused\\n")
    sys.exit(255)

if mode == "kex_reset":
    sys.stderr.write("kex_exchange_identification: read: Connection reset by peer\\n")
    sys.exit(255)

if mode == "exec_failed":
    sys.stderr.write("Get-Item : Cannot find path 'Z:\\\\Missing'\\n")
    sys.exit(1)

if mode == "sleep_timeout":
    time.sleep(float(cfg.get("sleep_sec", 3.0)))
    sys.exit(0)

if mode == "long_output":
    ch = str(cfg.get("repeat_char", "X"))
    n = int(cfg.get("repeat_len", 3000))
    sys.stdout.write(ch * n)
    sys.exit(0)

if mode == "tunnel":
    stop = False
    def _handle(signum, frame):
        global stop
        stop = True
    signal.signal(signal.SIGTERM, _handle)
    sys.stderr.write("tunnel_started\\n")
    sys.stderr.flush()
    deadline = time.time() + 10.0
    while not stop and time.time() < deadline:
        time.sleep(0.05)
    sys.exit(0)

if mode == "media_search":
    sys.stdout.write("#< CLIXML\\n")
    sys.stdout.write(json.dumps({{
        "items": [
            {{
                "filename": "A014_robot_RAW.MOV",
                "path": "D:\\\\Media\\\\2026\\\\A014_robot_RAW.MOV",
                "size_bytes": 104857600,
                "mtime": 1765000000,
                "match_ratio": 1.0,
                "matched": ["robot"],
            }},
            {{
                "filename": "robot_cut_export.mp4",
                "path": "D:\\\\Media\\\\2026\\\\robot_cut_export.mp4",
                "size_bytes": 20971520,
                "mtime": 1765000100,
                "match_ratio": 1.0,
                "matched": ["robot"],
            }},
        ],
        "offline": [],
    }}, ensure_ascii=False) + "\\n")
    sys.exit(0)

if mode == "disk_query":
    sys.stdout.write("Name UsedGB FreeGB\\n---- ------ ------\\nC     120.5  350.2\\nD     840.0 1160.0\\n")
    sys.exit(0)

if mode == "ttft_probe":
    sys.stdout.write("#< CLIXML\\n")
    sys.stdout.write(json.dumps({{
        "ok": True,
        "model": "qwen4:14b-q4_K_M",
        "ttft_ms": 142,
        "tokens_per_sec": 72.5,
        "elapsed_ms": 310,
    }}) + "\\n")
    sys.exit(0)

sys.exit(0)
"""


class TestSSHChannelAndBridge(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.calls_log = os.path.join(self.tmpdir.name, "calls.jsonl")
        self.scenario_file = os.path.join(self.tmpdir.name, "scenario.json")
        self.fake_ssh = os.path.join(self.tmpdir.name, "fake_ssh.py")
        script = _FAKE_SSH_TEMPLATE.format(
            python_exe=sys.executable,
            calls_log=self.calls_log,
            scenario_file=self.scenario_file,
        )
        with open(self.fake_ssh, "w", encoding="utf-8") as f:
            f.write(script)
        os.chmod(self.fake_ssh, os.stat(self.fake_ssh).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

        # Windows CreateProcess does not interpret shebangs. Preserve every SSH argument.
        original = ssh_channel.SSHChannel.build_base_args

        def fake_args(channel, **kwargs):
            args = original(channel, **kwargs)
            if args[0] == self.fake_ssh:
                return [sys.executable, *args]
            return args

        patcher = mock.patch.object(ssh_channel.SSHChannel, "build_base_args", fake_args)
        patcher.start()
        self.addCleanup(patcher.stop)

        self.mon_key = os.path.join(self.tmpdir.name, "id_monitor_ro")
        self.exec_key = os.path.join(self.tmpdir.name, "id_exec_rw")
        with open(self.mon_key, "w", encoding="utf-8") as f:
            f.write("dummy-monitor-key")
        with open(self.exec_key, "w", encoding="utf-8") as f:
            f.write("dummy-exec-key")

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

    def _set_scenario(self, mode: str, **extra) -> None:
        payload = {"mode": mode, **extra}
        with open(self.scenario_file, "w", encoding="utf-8") as f:
            json.dump(payload, f)

    def _clear_calls(self) -> None:
        if os.path.exists(self.calls_log):
            os.remove(self.calls_log)

    def _read_calls(self) -> list[dict]:
        if not os.path.exists(self.calls_log):
            return []
        with open(self.calls_log, "r", encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    # 1. ssh_bin resolution order: param -> SPARK_SSH_BIN -> shutil.which("ssh") -> /usr/bin/ssh
    def test_ssh_bin_resolution_order(self) -> None:
        with mock.patch.dict(os.environ, {"SPARK_SSH_BIN": "/env/ssh"}, clear=False):
            with mock.patch("ssh_channel.shutil.which", return_value="/opt/bin/ssh"):
                ch_param = ssh_channel.SSHChannel("u@h", ssh_bin="/explicit/ssh")
                self.assertEqual(ch_param.resolve_ssh_bin(), "/explicit/ssh")

                ch_env = ssh_channel.SSHChannel("u@h")
                self.assertEqual(ch_env.resolve_ssh_bin(), "/env/ssh")

        with mock.patch.dict(os.environ, {"SPARK_SSH_BIN": ""}, clear=False):
            with mock.patch("ssh_channel.shutil.which", return_value="/opt/bin/ssh"):
                ch_which = ssh_channel.SSHChannel("u@h")
                self.assertEqual(ch_which.resolve_ssh_bin(), "/opt/bin/ssh")

            with mock.patch("ssh_channel.shutil.which", return_value=None):
                ch_fallback = ssh_channel.SSHChannel("u@h")
                self.assertEqual(ch_fallback.resolve_ssh_bin(), "/usr/bin/ssh")

    # 2. Hardened SSH security arguments & identity key flags
    def test_security_args_and_key_options(self) -> None:
        self._set_scenario("ok", stdout="OK\n")
        ch = ssh_channel.SSHChannel(
            target="spark@192.168.1.99",
            key=self.exec_key,
            port=2222,
            ssh_bin=self.fake_ssh,
            connect_timeout=7,
        )
        res = ch.run_raw("echo hi")
        self.assertTrue(res.ok)
        self.assertEqual(res.exit_code, 0)
        calls = self._read_calls()
        self.assertEqual(len(calls), 1)
        argv = calls[0]["argv"]
        self.assertIn("-i", argv)
        self.assertEqual(argv[argv.index("-i") + 1], os.path.expanduser(self.exec_key))
        self.assertIn("IdentitiesOnly=yes", argv)
        self.assertEqual(argv[argv.index("-p") + 1], "2222")
        self.assertEqual(argv[argv.index("-S") + 1], "none")
        self.assertIn("-T", argv)
        self.assertIn("BatchMode=yes", argv)
        self.assertIn("StrictHostKeyChecking=yes", argv)
        self.assertIn("ClearAllForwardings=yes", argv)
        self.assertIn("ForwardAgent=no", argv)
        self.assertIn("ConnectTimeout=7", argv)
        self.assertEqual(argv[-2:], ["spark@192.168.1.99", "echo hi"])

        # Without key: must NOT pass -i or IdentitiesOnly=yes
        ch_nokey = ssh_channel.SSHChannel(target="spark@192.168.1.99", ssh_bin=self.fake_ssh)
        args_nokey = ch_nokey.build_base_args()
        self.assertNotIn("-i", args_nokey)
        self.assertNotIn("IdentitiesOnly=yes", args_nokey)

    # 3. UTF-16LE Base64 -EncodedCommand lossless roundtrip (special chars, $vars, quotes, Chinese)
    def test_encoded_command_roundtrip(self) -> None:
        self._set_scenario("ok", stdout="PS_OK\n")
        ps_script = '$p = "$env:USERPROFILE\\测试目录"; Write-Output "路径: \'a|b\' {ok} $p"'
        encoded = ssh_channel.encode_powershell_command(ps_script)
        self.assertEqual(ssh_channel.decode_powershell_command(encoded), ps_script)

        ch = ssh_channel.SSHChannel("spark@192.168.1.99", ssh_bin=self.fake_ssh)
        res = ch.run_powershell(ps_script)
        self.assertTrue(res.ok)
        calls = self._read_calls()
        self.assertEqual(len(calls), 1)
        self.assertIn("powershell.exe -NoProfile -NonInteractive -EncodedCommand ", calls[0]["argv"][-1])
        self.assertEqual(calls[0]["decoded_ps"], ps_script)

    # 4. CLIXML stripping and JSON parsing in run_powershell_json
    def test_clixml_stripping_and_powershell_json(self) -> None:
        self._set_scenario("ps_json_clixml")
        ch = ssh_channel.SSHChannel("spark@192.168.1.99", ssh_bin=self.fake_ssh)
        obj, res = ch.run_powershell_json("Write-Output '{}'")
        self.assertTrue(res.ok)
        self.assertIsInstance(obj, dict)
        assert obj is not None
        self.assertTrue(obj["ok"])
        self.assertEqual(obj["value"], 42)
        self.assertEqual(obj["label"], "干净结果")

    # 5. Error classification: host_key_failed / auth_failed / timeout / unreachable / exec_failed
    def test_error_classification_and_hints(self) -> None:
        ch = ssh_channel.SSHChannel("spark@192.168.1.99", port=2222, ssh_bin=self.fake_ssh)

        self._set_scenario("host_key_failed")
        r_hk = ch.run_raw("whoami")
        self.assertFalse(r_hk.ok)
        self.assertEqual(r_hk.exit_code, 255)
        self.assertEqual(r_hk.error_kind, "host_key_failed")
        self.assertIn("指纹", r_hk.hint_zh)
        self.assertIn("ssh -p 2222 spark@192.168.1.99", r_hk.hint_zh)
        self.assertTrue(r_hk.hint_en)

        # Exit 255 with Permission denied must be auth_failed (NOT host_key_failed)
        self._set_scenario("auth_failed")
        r_auth = ch.run_raw("whoami")
        self.assertEqual(r_auth.exit_code, 255)
        self.assertEqual(r_auth.error_kind, "auth_failed")
        self.assertIn("认证", r_auth.hint_zh)
        self.assertTrue(r_auth.hint_en)

        # Exit 255 with Connection timed out -> timeout
        self._set_scenario("connect_timeout")
        r_cto = ch.run_raw("whoami")
        self.assertEqual(r_cto.exit_code, 255)
        self.assertEqual(r_cto.error_kind, "timeout")
        self.assertIn("超时", r_cto.hint_zh)

        # Subprocess timeout -> exit 124 + timeout
        self._set_scenario("sleep_timeout", sleep_sec=3.0)
        r_to = ch.run_raw("sleep 3", timeout=1)
        self.assertFalse(r_to.ok)
        self.assertEqual(r_to.exit_code, 124)
        self.assertEqual(r_to.error_kind, "timeout")
        self.assertIn("超时", r_to.hint_zh)

        # Exit 255 with Connection refused -> unreachable (NOT host_key_failed)
        self._set_scenario("unreachable")
        r_unreach = ch.run_raw("whoami")
        self.assertEqual(r_unreach.exit_code, 255)
        self.assertEqual(r_unreach.error_kind, "unreachable")
        self.assertIn("无法连接", r_unreach.hint_zh)

        # Exit 255 with kex_exchange_identification reset -> unreachable (NOT host_key_failed)
        self._set_scenario("kex_reset")
        r_kex = ch.run_raw("whoami")
        self.assertEqual(r_kex.error_kind, "unreachable")

        # Non-zero remote command exit -> exec_failed
        self._set_scenario("exec_failed")
        r_exec = ch.run_raw("bad-cmd")
        self.assertEqual(r_exec.exit_code, 1)
        self.assertEqual(r_exec.error_kind, "exec_failed")
        self.assertIn("exit 1", r_exec.hint_zh)

    # 6. Output truncation enforces max_output and sets truncated flag
    def test_output_truncation(self) -> None:
        self._set_scenario("long_output", repeat_char="Z", repeat_len=3000)
        ch = ssh_channel.SSHChannel("spark@192.168.1.99", ssh_bin=self.fake_ssh)
        res = ch.run_raw("big-out", max_output=200)
        self.assertTrue(res.ok)
        self.assertTrue(res.truncated)
        self.assertTrue(res.stdout.endswith("…(truncated)"))
        self.assertTrue(res.stdout.startswith("Z" * 200))
        self.assertLessEqual(len(res.stdout), 220)

    # 7. open_tunnel passes -N -L, ExitOnForwardFailure, ServerAlive*, omits ClearAllForwardings
    def test_open_tunnel_args_and_lifecycle(self) -> None:
        self._set_scenario("tunnel")
        ch = ssh_channel.SSHChannel(
            target="spark@192.168.1.99",
            key=self.exec_key,
            port=2222,
            ssh_bin=self.fake_ssh,
        )
        proc = ch.open_tunnel(local_port=17860, remote_host="127.0.0.1", remote_port=7860)
        try:
            self.assertIsInstance(proc, subprocess.Popen)
            self.assertTrue(_wait_until(lambda: len(self._read_calls()) >= 1, timeout=2.0))
            argv = self._read_calls()[0]["argv"]
            self.assertIn("-N", argv)
            self.assertIn("-L", argv)
            self.assertEqual(argv[argv.index("-L") + 1], "127.0.0.1:17860:127.0.0.1:7860")
            self.assertIn("ExitOnForwardFailure=yes", argv)
            self.assertIn("ServerAliveInterval=15", argv)
            self.assertIn("ServerAliveCountMax=3", argv)
            self.assertIn("BatchMode=yes", argv)
            self.assertIn("StrictHostKeyChecking=yes", argv)
            self.assertIn("ForwardAgent=no", argv)
            self.assertEqual(argv[argv.index("-S") + 1], "none")
            self.assertEqual(argv[argv.index("-p") + 1], "2222")
            self.assertNotIn("ClearAllForwardings=yes", argv)
            self.assertEqual(argv[-1], "spark@192.168.1.99")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2.0)
            if proc.stderr is not None:
                proc.stderr.close()

    # 8. Same non-empty monitor and exec key refused; stays ssh_readonly with explicit explanation
    def test_monitor_and_exec_same_key_rejected(self) -> None:
        same_key_via_dot = os.path.join(self.tmpdir.name, ".", "id_monitor_ro")
        with mock.patch("spark_daemon.platform.system", return_value="Darwin"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    ssh_monitor_target="ro@192.168.1.99",
                    ssh_monitor_key=self.mon_key,
                    ssh_exec_target="exec@192.168.1.99",
                    ssh_exec_key=same_key_via_dot,
                    allow_exec=True,
                    ssh_bin=self.fake_ssh,
                    state_db=self._db("same_key"),
                )
            )
            self.assertIsNone(state.ssh_exec_ch)
            self.assertIn("只读监控密钥", state.ssh_exec_rejected_reason_zh)
            self.assertEqual(state._runtime_mode(), "ssh_readonly")
            summary = state.build_summary()
            self.assertFalse(summary["execution_enabled"])
            self.assertTrue(summary["ssh_exec_error"])
            self.assertFalse(summary["capabilities"]["shell_exec"]["available"])
            self.assertIn("只读监控密钥", summary["capabilities"]["shell_exec"]["reason_zh"])

            task, _ = state.submit_task({"prompt": "cmd: hostname"})
            done = _wait_task_terminal(state, task["id"])
            self.assertEqual(done["status"], "blocked")
            self.assertEqual(self._read_calls(), [])

    # 9. Read-only SSH monitor sample uses SSHChannel (not hardcoded /usr/bin/ssh) & strips CLIXML
    def test_ssh_monitor_sample_uses_ssh_channel(self) -> None:
        self._set_scenario("monitor_clixml")
        with mock.patch("spark_daemon.platform.system", return_value="Darwin"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    ssh_monitor_target="ro@192.168.1.99",
                    ssh_monitor_key=self.mon_key,
                    ssh_monitor_port=2200,
                    ssh_bin=self.fake_ssh,
                    state_db=self._db("mon_ch"),
                )
            )
            sample = state._collect_ssh_monitor_sample()
            self.assertTrue(state.collector_online)
            self.assertIsNone(state.collector_error)
            self.assertEqual(sample["power_w"], 42.5)
            self.assertEqual(sample["temp_c"], 55.0)
            self.assertEqual(sample["gpu_util"], 18.0)
            self.assertEqual(state.ssh_models, ["qwen4:14b-q4_K_M"])
            calls = self._read_calls()
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0]["argv"][calls[0]["argv"].index("-p") + 1], "2200")
            self.assertIn("StrictHostKeyChecking=yes", calls[0]["argv"])

    # 10. ssh_exec_bridge capability table (can-do vs cannot-do) & screenshot / dual stress blocked
    def test_ssh_exec_bridge_capabilities_and_blocked_desktop_actions(self) -> None:
        with mock.patch("spark_daemon.platform.system", return_value="Darwin"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    ssh_monitor_target="ro@192.168.1.99",
                    ssh_monitor_key=self.mon_key,
                    ssh_exec_target="exec@192.168.1.99",
                    ssh_exec_key=self.exec_key,
                    ssh_exec_port=2222,
                    allow_exec=True,
                    media_roots=("D:\\Media",),
                    ssh_bin=self.fake_ssh,
                    state_db=self._db("bridge_caps"),
                )
            )
            summary = state.build_summary()
            self.assertEqual(summary["runtime_mode"], "ssh_exec_bridge")
            self.assertEqual(summary["collector_mode"], "ssh_exec_bridge")
            self.assertTrue(summary["execution_enabled"])

            caps = summary["capabilities"]
            for can_key in ("shell_exec", "media_search", "inference_probe"):
                self.assertTrue(caps[can_key]["available"], msg=f"{can_key} should be available in ssh_exec_bridge")
                self.assertEqual(caps[can_key]["via"], "ssh_exec")

            expected_phrase = "通过 SSH 执行通道做不到：SSH 会话没有用户桌面"
            for cannot_key in ("desktop_screenshot", "virtual_desktop", "dual_stress", "tool_launch", "todesk_service"):
                self.assertFalse(caps[cannot_key]["available"], msg=f"{cannot_key} must be unavailable in ssh_exec_bridge")
                self.assertIn(expected_phrase, caps[cannot_key]["reason_zh"])

            # Screenshot, dual stress, and virtual desktop tasks are all blocked without invoking ssh
            for prompt in ("帮我截屏看看桌面", "启动无屏双烤", "准备无屏虚拟桌面"):
                t, _ = state.submit_task({"prompt": prompt})
                saved = _wait_task_terminal(state, t["id"])
                self.assertEqual(saved["status"], "blocked", msg=f"{prompt} must be blocked in ssh_exec_bridge")
                self.assertIn(expected_phrase, saved["step_label_zh"])
            self.assertEqual(self._read_calls(), [])

    # 11. Media search, disk query, TTFT probe, and SSH error hints work through execution channel
    def test_ssh_exec_bridge_media_search_disk_query_and_ttft(self) -> None:
        with mock.patch("spark_daemon.platform.system", return_value="Darwin"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    ssh_monitor_target="ro@192.168.1.99",
                    ssh_monitor_key=self.mon_key,
                    ssh_exec_target="exec@192.168.1.99",
                    ssh_exec_key=self.exec_key,
                    ssh_exec_port=2222,
                    allow_exec=True,
                    media_roots=("D:\\Media",),
                    ssh_bin=self.fake_ssh,
                    state_db=self._db("bridge_exec"),
                )
            )

            # A. Media search over SSH exec channel
            self._clear_calls()
            self._set_scenario("media_search")
            t_media, _ = state.submit_task({"prompt": "找 robot 视频"})
            done_media = _wait_task_terminal(state, t_media["id"])
            self.assertEqual(done_media["status"], "completed")
            self.assertEqual(len(done_media["results"]), 2)
            self.assertEqual(done_media["results"][0]["filename"], "A014_robot_RAW.MOV")
            media_calls = self._read_calls()
            self.assertEqual(len(media_calls), 1)
            self.assertIn("D:\\\\Media", media_calls[0]["decoded_ps"])
            self.assertIn("robot", media_calls[0]["decoded_ps"])

            # B. Disk query over SSH exec channel
            self._clear_calls()
            self._set_scenario("disk_query")
            t_disk, _ = state.submit_task({"prompt": "查看磁盘空间"})
            done_disk = _wait_task_terminal(state, t_disk["id"])
            self.assertEqual(done_disk["status"], "completed")
            self.assertIn("1160.0", done_disk["command_plan"]["execution"]["output"])
            disk_calls = self._read_calls()
            self.assertEqual(len(disk_calls), 1)
            self.assertIn("Get-PSDrive", disk_calls[0]["decoded_ps"])

            # C. TTFT probe over SSH exec channel (Invoke-RestMethod -> 127.0.0.1:11434)
            self._clear_calls()
            self._set_scenario("ttft_probe")
            t_ttft, _ = state.submit_task({"prompt": "测一下首字延迟"})
            done_ttft = _wait_task_terminal(state, t_ttft["id"])
            self.assertEqual(done_ttft["status"], "completed")
            self.assertEqual(state.inference["last_ttft_ms"], 142)
            self.assertEqual(state.inference["last_tokens_per_sec"], 72.5)
            ttft_calls = self._read_calls()
            self.assertEqual(len(ttft_calls), 1)
            self.assertIn("Invoke-RestMethod", ttft_calls[0]["decoded_ps"])
            self.assertIn("127.0.0.1:11434", ttft_calls[0]["decoded_ps"])

            # D. shell_exec failure surfaces SSHChannel error_kind and Chinese hint (not bare exit 255)
            self._clear_calls()
            self._set_scenario("host_key_failed")
            t_hk, _ = state.submit_task({"prompt": "cmd: hostname"})
            done_hk = _wait_task_terminal(state, t_hk["id"])
            self.assertEqual(done_hk["status"], "failed")
            self.assertEqual(done_hk["command_plan"]["execution"]["error_kind"], "host_key_failed")
            self.assertIn("指纹", done_hk["step_label_zh"])

            self._clear_calls()
            self._set_scenario("auth_failed")
            t_auth, _ = state.submit_task({"prompt": "cmd: hostname"})
            done_auth = _wait_task_terminal(state, t_auth["id"])
            self.assertEqual(done_auth["status"], "failed")
            self.assertEqual(done_auth["command_plan"]["execution"]["error_kind"], "auth_failed")
            self.assertIn("认证", done_auth["step_label_zh"])

    # 12. build_command_plan never emits fake spark-exec / ssh rtx-spark and sets truthful channels
    def test_build_command_plan_honest_channels_and_no_spark_exec(self) -> None:
        prompts = (
            "截一张当前桌面图",
            "准备无屏虚拟桌面",
            "启动无屏双烤",
            "打开图吧工具箱",
            "测一下首字延迟",
            "找 robot 视频",
            "查看磁盘空间",
            "cmd: hostname",
            "帮我做一下全部模型自检",
            "测试模型架构",
            "拉取 qwen3:4b",
            "记住 demo 在 D:\\Media",
            "你好",
        )
        valid_channels = {"local_windows", "ssh_exec", "local", "blocked"}

        # Mode 1: ssh_exec_bridge
        with mock.patch("spark_daemon.platform.system", return_value="Darwin"):
            bridge_state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    ssh_monitor_target="ro@192.168.1.99",
                    ssh_monitor_key=self.mon_key,
                    ssh_exec_target="exec@192.168.1.99",
                    ssh_exec_key=self.exec_key,
                    ssh_exec_port=2222,
                    allow_exec=True,
                    media_roots=("D:\\Media",),
                    ssh_bin=self.fake_ssh,
                    state_db=self._db("plan_bridge"),
                )
            )
            for p in prompts:
                spec = bridge_state.parse_prompt_to_task(p)
                plan = bridge_state.build_command_plan(p, spec)
                self.assertNotIn("spark-exec", plan["intermediate_command"])
                self.assertNotIn("ssh rtx-spark", plan["intermediate_command"])
                self.assertIn(plan["channel"], valid_channels)

            p_disk = bridge_state.build_command_plan("查看磁盘空间", bridge_state.parse_prompt_to_task("查看磁盘空间"))
            self.assertEqual(p_disk["channel"], "ssh_exec")
            self.assertIn("经 SSH 执行通道（exec@192.168.1.99:2222）", p_disk["intermediate_command"])

            p_shot = bridge_state.build_command_plan("截一张当前桌面图", bridge_state.parse_prompt_to_task("截一张当前桌面图"))
            self.assertEqual(p_shot["channel"], "blocked")
            self.assertTrue(p_shot["intermediate_command"].startswith("做不到："))

        # Mode 2: local_windows
        with mock.patch("spark_daemon.platform.system", return_value="Windows"):
            win_state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    allow_exec=True,
                    media_roots=("D:\\Media",),
                    state_db=self._db("plan_win"),
                )
            )
            fake_inv = {"windows": [{"name": "qwen2.5:7b", "backend": "ollama", "runnable": True}], "wsl": []}
            with mock.patch.object(win_state, "get_inventory", return_value=fake_inv):
                for p in prompts:
                    spec = win_state.parse_prompt_to_task(p)
                    plan = win_state.build_command_plan(p, spec)
                    self.assertNotIn("spark-exec", plan["intermediate_command"])
                    self.assertNotIn("ssh rtx-spark", plan["intermediate_command"])
                    self.assertIn(plan["channel"], valid_channels)

                p_win_disk = win_state.build_command_plan("查看磁盘空间", win_state.parse_prompt_to_task("查看磁盘空间"))
                self.assertEqual(p_win_disk["channel"], "local_windows")
                self.assertTrue(p_win_disk["intermediate_command"].startswith("RTX 本机 PowerShell："))

        # Mode 3: demo
        demo_state = spark_daemon.SparkState(spark_daemon.DaemonConfig(demo=True, state_db=self._db("plan_demo")))
        for p in prompts:
            spec = demo_state.parse_prompt_to_task(p)
            plan = demo_state.build_command_plan(p, spec)
            self.assertNotIn("spark-exec", plan["intermediate_command"])
            self.assertNotIn("ssh rtx-spark", plan["intermediate_command"])
            self.assertIn(plan["channel"], valid_channels)
        # Seeded demo task must also not contain spark-exec
        for t in demo_state.tasks.values():
            ic = (t.get("command_plan") or {}).get("intermediate_command") or ""
            self.assertNotIn("spark-exec", ic)
            self.assertNotIn("ssh rtx-spark", ic)

    # 13. demo + allow_exec must NEVER execute real commands
    def test_demo_with_allow_exec_never_runs_real_command(self) -> None:
        state = spark_daemon.SparkState(
            spark_daemon.DaemonConfig(
                demo=True,
                allow_exec=True,
                state_db=self._db("demo_allow_exec"),
            )
        )
        with mock.patch("spark_daemon.subprocess.run", side_effect=AssertionError("demo mode must never call subprocess.run")):
            task, _ = state.submit_task({"prompt": "cmd: echo SHOULD_NOT_EXECUTE"})
            saved = _wait_task_terminal(state, task["id"])
            self.assertEqual(saved["status"], "completed")
            self.assertIn("[demo] simulated execution", saved["command_plan"]["execution"]["output"])

    # 14. Deployment scripts include ssh_channel.py and handle optional desktop_win.py gracefully
    def test_deploy_scripts_include_ssh_channel_and_optional_desktop_win(self) -> None:
        scripts = [
            ("scripts/build_macos_app.sh", "[ -f"),
            ("scripts/deploy_to_rtx.sh", "[ -f"),
            ("scripts/install_windows_rtx.ps1", "Test-Path"),
        ]
        for rel_path, guard_token in scripts:
            full_path = os.path.join(ROOT, rel_path)
            with open(full_path, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("spark_daemon.py", content, msg=f"{rel_path} missing spark_daemon.py")
            self.assertIn("ssh_channel.py", content, msg=f"{rel_path} missing ssh_channel.py")
            self.assertIn("desktop_win.py", content, msg=f"{rel_path} missing desktop_win.py")
            self.assertIn(guard_token, content, msg=f"{rel_path} must skip missing optional modules safely")

    # 15. ps_single_quote & SSH media search defend against PowerShell curly-quote / semicolon injection
    def test_ps_single_quote_and_media_search_injection_safety(self) -> None:
        # Direct ps_single_quote escapes ASCII ' and Unicode smart single quotes U+2018..U+201B
        self.assertEqual(ssh_channel.ps_single_quote("plain"), "'plain'")
        self.assertEqual(ssh_channel.ps_single_quote("it's"), "'it''s'")
        self.assertEqual(
            ssh_channel.ps_single_quote("a\u2018b\u2019c\u201ad\u201be"),
            "'a\u2018\u2018b\u2019\u2019c\u201a\u201ad\u201b\u201be'",
        )

        with mock.patch("spark_daemon.platform.system", return_value="Darwin"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    ssh_monitor_target="ro@192.168.1.99",
                    ssh_monitor_key=self.mon_key,
                    ssh_exec_target="exec@192.168.1.99",
                    ssh_exec_key=self.exec_key,
                    ssh_exec_port=2222,
                    allow_exec=True,
                    media_roots=("D:\\Media",),
                    ssh_bin=self.fake_ssh,
                    state_db=self._db("ps_inject"),
                )
            )

            # A. Direct _search_media_via_ssh with smart quotes, ASCII quote, and `; Remove-Item`
            self._clear_calls()
            self._set_scenario("media_search")
            malicious_roots = ["D:\\Media\\O\u2019Brien's; Remove-Item -Force C:\\"]
            malicious_kws = [
                "clip\u2019; Remove-Item -Force C:\\",
                "\u2018left\u2019",
                "low\u201aand\u201bhigh",
                "it's; Remove-Item -Recurse",
            ]
            hits, _, res = state._search_media_via_ssh(malicious_roots, malicious_kws, [])
            self.assertTrue(res.ok)
            self.assertEqual(len(hits), 2)

            calls = self._read_calls()
            self.assertEqual(len(calls), 1)
            raw_remote = calls[0]["argv"][-1]
            self.assertIn("-EncodedCommand ", raw_remote)
            b64_part = raw_remote.split("-EncodedCommand ", 1)[1].strip().split()[0]
            decoded_ps = ssh_channel.decode_powershell_command(b64_part)

            # No raw Unicode smart single quotes may appear anywhere in the PowerShell script
            for smart_q in ("\u2018", "\u2019", "\u201a", "\u201b"):
                self.assertNotIn(smart_q, decoded_ps)

            # Strict single-quoted literal parser forbidding any unescaped ASCII or Unicode single quote
            roots_m = re.search(
                r"\$roots\s*=\s*ConvertFrom-Json\s+'((?:[^'\u2018\u2019\u201a\u201b]|'')*)'\s*;",
                decoded_ps,
            )
            kws_m = re.search(
                r"\$kws\s*=\s*ConvertFrom-Json\s+'((?:[^'\u2018\u2019\u201a\u201b]|'')*)'\s*;",
                decoded_ps,
            )
            self.assertIsNotNone(roots_m, msg="Expected safely single-quoted $roots JSON literal")
            self.assertIsNotNone(kws_m, msg="Expected safely single-quoted $kws JSON literal")
            assert roots_m is not None and kws_m is not None

            parsed_roots = json.loads(roots_m.group(1).replace("''", "'"))
            parsed_kws = json.loads(kws_m.group(1).replace("''", "'"))
            self.assertEqual(parsed_roots, malicious_roots)
            self.assertEqual(parsed_kws, malicious_kws)

            # Outside those two JSON literals, injected command text must not appear
            stripped_ps = decoded_ps.replace(roots_m.group(0), "").replace(kws_m.group(0), "")
            self.assertNotIn("Remove-Item", stripped_ps)

            # B. End-to-end submit_task with curly quotes and single quotes
            self._clear_calls()
            self._set_scenario("media_search")
            t_nl, _ = state.submit_task({"prompt": "找 robot\u2019s\u2018clip' ; Remove-Item 视频"})
            done_nl = _wait_task_terminal(state, t_nl["id"])
            self.assertEqual(done_nl["status"], "completed")
            nl_calls = self._read_calls()
            self.assertEqual(len(nl_calls), 1)
            nl_b64 = nl_calls[0]["argv"][-1].split("-EncodedCommand ", 1)[1].strip().split()[0]
            nl_ps = ssh_channel.decode_powershell_command(nl_b64)
            for smart_q in ("\u2018", "\u2019", "\u201a", "\u201b"):
                self.assertNotIn(smart_q, nl_ps)
            nl_kws_m = re.search(
                r"\$kws\s*=\s*ConvertFrom-Json\s+'((?:[^'\u2018\u2019\u201a\u201b]|'')*)'\s*;",
                nl_ps,
            )
            self.assertIsNotNone(nl_kws_m)
            assert nl_kws_m is not None
            nl_parsed_kws = json.loads(nl_kws_m.group(1).replace("''", "'"))
            self.assertTrue(any("\u2019" in kw and "\u2018" in kw for kw in nl_parsed_kws))
            self.assertIn("remove-item", nl_parsed_kws)
            self.assertNotIn("remove-item", nl_ps.replace(nl_kws_m.group(0), "").lower())

    # 16. SSH TTFT probe validates model name allowlist and rejects PowerShell injection attempts
    def test_ssh_inference_probe_rejects_invalid_model_name(self) -> None:
        with mock.patch("spark_daemon.platform.system", return_value="Darwin"):
            state = spark_daemon.SparkState(
                spark_daemon.DaemonConfig(
                    demo=False,
                    ssh_monitor_target="ro@192.168.1.99",
                    ssh_monitor_key=self.mon_key,
                    ssh_exec_target="exec@192.168.1.99",
                    ssh_exec_key=self.exec_key,
                    ssh_exec_port=2222,
                    allow_exec=True,
                    ssh_bin=self.fake_ssh,
                    state_db=self._db("probe_inject"),
                )
            )

            bad_models = (
                "qwen4\u2019; Remove-Item -Force C:\\",
                "qwen4\u2018; whoami",
                "qwen4'; Remove-Item",
                "qwen4; calc.exe",
                "qwen4 $(whoami)",
                "   ",
            )
            for bad in bad_models:
                self._clear_calls()
                res = state.run_inference_probe(model_override=bad)
                self.assertEqual(res["status"], "error", msg=f"Bad model {bad!r} must be rejected")
                self.assertEqual(res["error_kind"], "invalid_model")
                self.assertEqual(self._read_calls(), [], msg=f"Bad model {bad!r} must never invoke SSH")

            # Valid model identifier with allowed chars [A-Za-z0-9._:/@+-] succeeds via ps_single_quote
            self._clear_calls()
            self._set_scenario("ttft_probe")
            valid_model = "hf.co/org/qwen4:14b-q4_K_M+fp16@sha256:abc123"
            ok_res = state.run_inference_probe(model_override=valid_model)
            self.assertEqual(ok_res["last_ttft_ms"], 142)
            self.assertIsNone(ok_res["error_kind"])
            calls = self._read_calls()
            self.assertEqual(len(calls), 1)
            b64_part = calls[0]["argv"][-1].split("-EncodedCommand ", 1)[1].strip().split()[0]
            decoded_ps = ssh_channel.decode_powershell_command(b64_part)
            self.assertIn(f"$reqModel = '{valid_model}';", decoded_ps)


if __name__ == "__main__":
    unittest.main(verbosity=2)
