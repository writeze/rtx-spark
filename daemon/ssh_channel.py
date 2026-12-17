#!/usr/bin/env python3
"""
RTX Spark SSH Channel (stdlib only).

Provides a controlled, non-interactive OpenSSH transport for:
- Read-only telemetry monitoring (forced-command SSH key)
- Dedicated SSH execution channel (separate key, PowerShell -EncodedCommand, CLIXML stripping)
- Local port-forwarding SSH tunnel (ssh -N -L) for connecting to an RTX logon daemon
- Unified error classification (never collapses all exit 255 into host-key errors)
"""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from typing import Any

_CLIXML_OBJS_RE = re.compile(r"<Objs\b[^>]*>.*?</Objs>", flags=re.DOTALL | re.IGNORECASE)
_PS_SINGLE_QUOTES = ("'", "\u2018", "\u2019", "\u201a", "\u201b")


def ps_single_quote(value: str) -> str:
    """Wraps a string as a PowerShell single-quoted literal, escaping ASCII and Unicode single quotes.

    PowerShell treats U+0027 ('), U+2018 (\u2018), U+2019 (\u2019), U+201A (\u201a), and U+201B (\u201b)
    as single-quote delimiters. For structured JSON payloads, pass `json.dumps(obj, ensure_ascii=True)`
    into this helper so all non-ASCII characters become `\\uXXXX` escapes decoded by `ConvertFrom-Json`.
    """
    text = str(value)
    for q in _PS_SINGLE_QUOTES:
        if q in text:
            text = text.replace(q, q + q)
    return f"'{text}'"


@dataclass
class SSHResult:
    ok: bool
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int
    error_kind: str | None = None  # host_key_failed | auth_failed | timeout | unreachable | exec_failed
    hint_zh: str = ""
    hint_en: str = ""
    truncated: bool = False


def encode_powershell_command(script: str) -> str:
    """Encodes a PowerShell script as UTF-16LE Base64 for `powershell.exe -EncodedCommand`."""
    return base64.b64encode(script.encode("utf-16-le")).decode("ascii")


def decode_powershell_command(encoded: str) -> str:
    """Decodes a PowerShell `-EncodedCommand` UTF-16LE Base64 payload back into source text."""
    return base64.b64decode(encoded.encode("ascii")).decode("utf-16-le")


def strip_clixml(raw_text: str) -> str:
    """Removes PowerShell CLIXML framing (`#< CLIXML` and `<Objs ...>...</Objs>`) from output."""
    if not raw_text:
        return ""
    cleaned = _CLIXML_OBJS_RE.sub("", raw_text)
    kept_lines: list[str] = []
    for line in cleaned.splitlines():
        s = line.strip()
        if not s:
            continue
        if s == "#< CLIXML" or s.startswith("#< CLIXML"):
            continue
        if s.startswith("<Objs ") and s.endswith("</Objs>"):
            continue
        kept_lines.append(line)
    return "\n".join(kept_lines)


def parse_json_output(raw_text: str) -> Any | None:
    """Strips PowerShell CLIXML noise and parses either the whole payload or the last valid JSON line."""
    cleaned = strip_clixml(raw_text).strip()
    if not cleaned:
        return None
    if (cleaned.startswith("{") and cleaned.endswith("}")) or (cleaned.startswith("[") and cleaned.endswith("]")):
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass
    for line in reversed(cleaned.splitlines()):
        s = line.strip()
        if not s:
            continue
        if not ((s.startswith("{") and s.endswith("}")) or (s.startswith("[") and s.endswith("]"))):
            continue
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            continue
    return None


def _truncate_output(text: str, max_output: int) -> tuple[str, bool]:
    if max_output > 0 and len(text) > max_output:
        return text[:max_output] + "\n…(truncated)", True
    return text, False


class SSHChannel:
    """Non-interactive OpenSSH command & tunnel channel with strict safety flags."""

    def __init__(
        self,
        target: str,
        key: str = "",
        port: int = 22,
        ssh_bin: str = "",
        connect_timeout: int = 6,
    ) -> None:
        self.target = (target or "").strip()
        self.key = (key or "").strip()
        self.port = int(port or 22)
        self.ssh_bin = (ssh_bin or "").strip()
        self.connect_timeout = max(1, int(connect_timeout or 6))

    def resolve_ssh_bin(self) -> str:
        """Resolves ssh binary path: explicit arg -> SPARK_SSH_BIN -> shutil.which('ssh') -> /usr/bin/ssh."""
        if self.ssh_bin:
            return self.ssh_bin
        env_bin = os.environ.get("SPARK_SSH_BIN", "").strip()
        if env_bin:
            return env_bin
        found = shutil.which("ssh")
        if found:
            return found
        return "/usr/bin/ssh"

    def build_base_args(self, *, allow_forwarding: bool = False) -> list[str]:
        """Builds fixed hardened OpenSSH client arguments."""
        args: list[str] = [self.resolve_ssh_bin()]
        if self.key:
            args.extend(["-i", os.path.expanduser(self.key), "-o", "IdentitiesOnly=yes"])
        args.extend(
            [
                "-p",
                str(self.port),
                "-S",
                "none",
                "-T",
                "-o",
                "BatchMode=yes",
                "-o",
                "StrictHostKeyChecking=yes",
            ]
        )
        if not allow_forwarding:
            args.extend(["-o", "ClearAllForwardings=yes"])
        args.extend(
            [
                "-o",
                "ForwardAgent=no",
                "-o",
                f"ConnectTimeout={self.connect_timeout}",
            ]
        )
        return args

    def build_tunnel_args(
        self,
        local_port: int,
        remote_host: str = "127.0.0.1",
        remote_port: int = 7860,
    ) -> list[str]:
        """Builds OpenSSH local port-forwarding (`ssh -N -L`) arguments without ClearAllForwardings."""
        lport = int(local_port)
        rport = int(remote_port)
        rhost = (remote_host or "127.0.0.1").strip()
        if not (1 <= lport <= 65535):
            raise ValueError(f"Invalid local_port: {local_port}")
        if not (1 <= rport <= 65535):
            raise ValueError(f"Invalid remote_port: {remote_port}")
        if not self.target:
            raise ValueError("SSH target is required to open tunnel")

        args = self.build_base_args(allow_forwarding=True)
        args.extend(
            [
                "-N",
                "-L",
                f"127.0.0.1:{lport}:{rhost}:{rport}",
                "-o",
                "ExitOnForwardFailure=yes",
                "-o",
                "ServerAliveInterval=15",
                "-o",
                "ServerAliveCountMax=3",
                self.target,
            ]
        )
        return args

    def open_tunnel(
        self,
        local_port: int,
        remote_host: str = "127.0.0.1",
        remote_port: int = 7860,
    ) -> subprocess.Popen:
        """Starts an `ssh -N -L` local port-forwarding process and returns its Popen handle."""
        cmd = self.build_tunnel_args(
            local_port=local_port,
            remote_host=remote_host,
            remote_port=remote_port,
        )
        return subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )

    def _classify_error(
        self,
        exit_code: int,
        stdout: str,
        stderr: str,
        *,
        timed_out: bool = False,
    ) -> tuple[str | None, str, str]:
        if timed_out:
            return (
                "timeout",
                f"SSH 连接或远端命令超时（{self.target}:{self.port}），请检查网络连通性与 RTX 主机状态",
                f"SSH connection or remote command timed out ({self.target}:{self.port}); check network and RTX host status",
            )
        if exit_code == 0:
            return None, "", ""

        combined = f"{stderr}\n{stdout}"
        low = combined.lower()

        if any(
            marker in low
            for marker in (
                "host key verification failed",
                "remote host identification has changed",
                "remote host identification",
                "offending ",
                "host key",
            )
        ):
            return (
                "host_key_failed",
                f"SSH 主机指纹校验未通过，请先在终端执行 ssh -p {self.port} {self.target} 核对并确认指纹后再试",
                f"SSH host key verification failed; run 'ssh -p {self.port} {self.target}' in a terminal to verify the host fingerprint first",
            )

        if any(
            marker in low
            for marker in (
                "permission denied",
                "authentication failed",
                "too many authentication failures",
                "no more authentication methods",
                "bad permissions",
                "load key",
                "sign_and_send_pubkey",
            )
        ):
            return (
                "auth_failed",
                f"SSH 身份认证失败（{self.target}:{self.port}），请检查用户名、执行密钥路径及远端 authorized_keys 配置",
                f"SSH authentication failed for {self.target}:{self.port}; check username, identity key path, and remote authorized_keys",
            )

        if (
            "connection timed out" in low
            or "operation timed out" in low
            or (exit_code == 255 and "timed out" in low)
        ):
            return (
                "timeout",
                f"SSH 连接超时（{self.target}:{self.port}），请确认 RTX 工作站在线且端口可达",
                f"SSH connection timed out ({self.target}:{self.port}); verify the RTX host is online and port is reachable",
            )

        if exit_code == 255 or any(
            marker in low
            for marker in (
                "connection refused",
                "no route to host",
                "could not resolve hostname",
                "name or service not known",
                "network is unreachable",
                "connection closed by remote host",
                "connection reset",
                "kex_exchange_identification",
            )
        ):
            return (
                "unreachable",
                f"无法连接 SSH 主机（{self.target}:{self.port}），请检查主机地址、端口、防火墙或 Windows OpenSSH 服务",
                f"SSH host unreachable ({self.target}:{self.port}); check host, port, firewall, and Windows OpenSSH service",
            )

        return (
            "exec_failed",
            f"远端命令执行失败（exit {exit_code}）",
            f"Remote command failed (exit {exit_code})",
        )

    def run_raw(self, remote_cmd: str, timeout: int = 20, max_output: int = 1200) -> SSHResult:
        """Executes a raw remote command over OpenSSH with strict non-interactive options."""
        if not self.target:
            return SSHResult(
                ok=False,
                exit_code=2,
                stdout="",
                stderr="",
                duration_ms=0,
                error_kind="unreachable",
                hint_zh="未配置 SSH 目标主机（user@host）",
                hint_en="SSH target (user@host) is not configured",
                truncated=False,
            )

        cmd = self.build_base_args(allow_forwarding=False) + [self.target, remote_cmd]
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            dur_ms = round((time.perf_counter() - t0) * 1000)
            raw_out = proc.stdout or ""
            raw_err = proc.stderr or ""
            err_kind, hint_zh, hint_en = self._classify_error(proc.returncode, raw_out, raw_err)
            out_s, out_trunc = _truncate_output(raw_out, max_output)
            err_s, err_trunc = _truncate_output(raw_err, max_output)
            return SSHResult(
                ok=proc.returncode == 0,
                exit_code=proc.returncode,
                stdout=out_s,
                stderr=err_s,
                duration_ms=dur_ms,
                error_kind=err_kind,
                hint_zh=hint_zh,
                hint_en=hint_en,
                truncated=out_trunc or err_trunc,
            )
        except subprocess.TimeoutExpired as exc:
            dur_ms = round((time.perf_counter() - t0) * 1000)
            raw_out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            raw_err = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
            err_kind, hint_zh, hint_en = self._classify_error(124, raw_out, raw_err, timed_out=True)
            out_s, out_trunc = _truncate_output(raw_out, max_output)
            err_s, err_trunc = _truncate_output(raw_err, max_output)
            return SSHResult(
                ok=False,
                exit_code=124,
                stdout=out_s,
                stderr=err_s,
                duration_ms=dur_ms,
                error_kind=err_kind,
                hint_zh=hint_zh,
                hint_en=hint_en,
                truncated=out_trunc or err_trunc,
            )
        except OSError as exc:
            dur_ms = round((time.perf_counter() - t0) * 1000)
            ssh_exe = cmd[0]
            return SSHResult(
                ok=False,
                exit_code=127,
                stdout="",
                stderr=str(exc),
                duration_ms=dur_ms,
                error_kind="unreachable",
                hint_zh=f"无法启动本机 SSH 客户端（{ssh_exe}）：{exc}",
                hint_en=f"Failed to invoke local SSH client ({ssh_exe}): {exc}",
                truncated=False,
            )

    def run_powershell(self, script: str, timeout: int = 20, max_output: int = 1200) -> SSHResult:
        """Runs a PowerShell script on Windows RTX via UTF-16LE Base64 `-EncodedCommand`."""
        b64 = encode_powershell_command(script)
        remote_cmd = f"powershell.exe -NoProfile -NonInteractive -EncodedCommand {b64}"
        return self.run_raw(remote_cmd, timeout=timeout, max_output=max_output)

    def run_powershell_json(
        self,
        script: str,
        timeout: int = 20,
        max_output: int = 65536,
    ) -> tuple[Any | None, SSHResult]:
        """Runs a PowerShell script via `-EncodedCommand`, strips CLIXML noise, and parses JSON."""
        res = self.run_powershell(script, timeout=timeout, max_output=max_output)
        parsed = parse_json_output(res.stdout)
        if parsed is None and res.stderr:
            parsed = parse_json_output(f"{res.stdout}\n{res.stderr}")
        return parsed, res

    def format_audit_command(self, action: str) -> str:
        """Returns a truthful audit description showing the real SSH channel and remote action."""
        act = (action or "").strip()
        if not self.target:
            return f"SSH 执行通道（未配置目标）：{act}"
        return f"经 SSH 执行通道（{self.target}:{self.port}）：{act}"
