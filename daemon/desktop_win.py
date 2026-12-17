"""Interactive Windows desktop primitives. Authentication belongs to the daemon."""
from __future__ import annotations

import ctypes as c
import hashlib
import os
import struct
import sys
import threading
import time
import uuid
import zlib
from collections.abc import Mapping
from contextlib import ExitStack, contextmanager, suppress
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True, order=True)
class DesktopBounds:
    left: int
    top: int
    width: int
    height: int

    def __post_init__(self):
        if self.width < 1 or self.height < 1:
            raise ValueError("invalid desktop size")

    def contains(self, x, y):
        return (self.left <= x < self.left + self.width and
                self.top <= y < self.top + self.height)


@dataclass(frozen=True)
class DesktopFrame:
    data: bytes
    mime_type: str
    bounds: DesktopBounds
    frame_id: str
    captured_at: str
    session_id: int
    geometry_id: str


_MESSAGES = {
    "windows_only": "需要在 Windows RTX 上运行",
    "session_zero": "当前服务没有进入用户桌面",
    "session_disconnected": "用户会话已断开",
    "session_locked": "Windows 已锁定，请先解锁",
    "session_unknown": "无法确认用户会话状态",
    "desktop_unavailable": "当前桌面无法访问",
    "no_active_display": "没有检测到有效显示区域",
    "dpi_unavailable": "无法确认屏幕坐标",
    "capture_failed": "Windows 截屏失败",
    "blank_frame": "获取到黑色画面，原因尚未确认",
    "invalid_action": "不支持此操作",
    "invalid_coordinate": "点击坐标无效",
    "stale_frame": "画面已过期，请刷新后操作",
    "geometry_changed": "显示器布局已变化，请刷新",
    "input_permission_denied": "当前窗口的权限高于桌面服务",
    "input_permission_unknown": "无法确认目标窗口权限",
    "input_failed": "Windows 未完整接收输入事件",
    "backend_unavailable": "无法初始化 Windows 桌面接口",
}


class DesktopError(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(_MESSAGES[code])


def map_normalized_point(x, y, bounds: DesktopBounds) -> tuple[int, int]:
    for value in (x, y):
        if type(value) not in (int, float) or not 0 <= value <= 1:
            raise ValueError("invalid_coordinate")
    return (bounds.left + round(x * (bounds.width - 1)),
            bounds.top + round(y * (bounds.height - 1)))


def _png(bgra, bounds, max_width):
    """Top-down, tightly packed 32-bit BI_RGB. Ignore the reserved byte."""
    w, h = bounds.width, bounds.height
    if len(bgra) != w * h * 4:
        raise DesktopError("capture_failed")
    if not any(bgra[i::4].count(0) != w * h for i in range(3)):
        raise DesktopError("blank_frame")
    width = min(max_width or w, w)
    height = max(1, round(h * width / w))
    cols = [4 * round(i * (w - 1) / max(1, width - 1)) for i in range(width)]
    encoder = zlib.compressobj(3)
    compressed = bytearray()
    for j in range(height):
        start = 4 * w * round(j * (h - 1) / max(1, height - 1))
        row = bgra[start:start + 4 * w]
        if width != w:
            row = b"".join(row[i:i+4] for i in cols)
        rgb = bytearray(1 + 3 * width)  # filter None
        rgb[1::3], rgb[2::3], rgb[3::3] = row[2::4], row[1::4], row[0::4]
        compressed.extend(encoder.compress(rgb))
    compressed.extend(encoder.flush())

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(data, zlib.crc32(tag))))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")


# Fixed-width Windows types, including on non-Windows test hosts.
_D, _L, _H = c.c_uint32, c.c_int32, c.c_void_p
_ptr = c.POINTER


class _Point(c.Structure):
    _fields_ = [("x", _L), ("y", _L)]


class _Rect(c.Structure):
    _fields_ = [(key, _L) for key in ("left", "top", "right", "bottom")]


class _BitmapHeader(c.Structure):
    _fields_ = [("size", _D), ("width", _L), ("height", _L),
                ("planes", c.c_uint16), ("bits", c.c_uint16),
                ("compression", _D), ("image_size", _D), ("xppm", _L),
                ("yppm", _L), ("used", _D), ("important", _D)]


class _Mouse(c.Structure):
    _fields_ = [("dx", _L), ("dy", _L), ("data", _D), ("flags", _D),
                ("time", _D), ("extra", c.c_size_t)]


class _Input(c.Structure):
    # MOUSEINPUT is the largest and most aligned member of the INPUT union.
    _fields_ = [("type", _D), ("mouse", _Mouse)]


class _Win32Backend:
    def __init__(self):
        if sys.platform != "win32":
            raise DesktopError("windows_only")
        kernel, user, wts, gdi, adv = (c.WinDLL(name, use_last_error=True)
                                      for name in ("kernel32", "user32", "wtsapi32", "gdi32", "advapi32"))

        def bind(lib, name, result, *args):
            fn = getattr(lib, name)
            fn.argtypes, fn.restype = args, result
            setattr(self, name, fn)

        self.callback = c.WINFUNCTYPE(_L, _H, _H, _ptr(_Rect), c.c_ssize_t)
        bind(kernel, "ProcessIdToSessionId", _L, _D, _ptr(_D))
        bind(wts, "WTSQuerySessionInformationW", _L, _H, _D, _L, _ptr(_H), _ptr(_D))
        bind(wts, "WTSFreeMemory", None, _H)
        bind(user, "OpenInputDesktop", _H, _D, _L, _D)
        bind(user, "GetThreadDesktop", _H, _D)
        bind(kernel, "GetCurrentThreadId", _D)
        bind(user, "GetUserObjectInformationW", _L, _H, _L, _H, _D, _ptr(_D))
        bind(user, "CloseDesktop", _L, _H)
        bind(user, "SetThreadDpiAwarenessContext", _H, _H)
        bind(user, "EnumDisplayMonitors", _L, _H, _H, self.callback, c.c_ssize_t)
        bind(user, "GetDC", _H, _H)
        bind(user, "ReleaseDC", _L, _H, _H)
        bind(gdi, "CreateCompatibleDC", _H, _H)
        bind(gdi, "CreateCompatibleBitmap", _H, _H, _L, _L)
        bind(gdi, "SelectObject", _H, _H, _H)
        bind(gdi, "BitBlt", _L, _H, _L, _L, _L, _L, _H, _L, _L, _D)
        bind(gdi, "GetDIBits", _L, _H, _H, _D, _D, _H, _ptr(_BitmapHeader), _D)
        bind(gdi, "DeleteObject", _L, _H)
        bind(gdi, "DeleteDC", _L, _H)
        bind(user, "WindowFromPoint", _H, _Point)
        bind(user, "GetWindowThreadProcessId", _D, _H, _ptr(_D))
        bind(kernel, "OpenProcess", _H, _D, _L, _D)
        bind(kernel, "CloseHandle", _L, _H)
        bind(adv, "OpenProcessToken", _L, _H, _D, _ptr(_H))
        bind(adv, "GetTokenInformation", _L, _H, _L, _H, _D, _ptr(_D))
        bind(adv, "GetSidSubAuthorityCount", _ptr(c.c_ubyte), _H)
        bind(adv, "GetSidSubAuthority", _ptr(_D), _H, _D)
        bind(user, "SendInput", _D, _D, _ptr(_Input), _L)

    @staticmethod
    def _require(value):
        if not value:
            raise OSError("Win32 call failed")
        return value

    def session_id(self):
        sid = _D()
        self._require(self.ProcessIdToSessionId(os.getpid(), c.byref(sid)))
        return sid.value

    def _query(self, sid, kind):
        buf, size = _H(), _D()
        self._require(self.WTSQuerySessionInformationW(None, sid, kind, c.byref(buf), c.byref(size)))
        try:
            self._require(buf.value)
            return c.string_at(buf, size.value)
        finally:
            self.WTSFreeMemory(buf)

    def session_state(self, sid):
        state = self._query(sid, 8)  # WTSConnectState
        if len(state) != 4:
            return "unknown"
        value = int.from_bytes(state, "little")
        if value == 4:
            return "disconnected"
        if value != 0 or not self._query(sid, 5).rstrip(b"\0"):  # WTSUserName
            return "unknown"
        # WTSSessionInfoEx Level 1: union aligned to 8 bytes on x64/ARM64.
        info = self._query(sid, 25)
        if len(info) < 20:
            return "unknown"
        level, actual, connection, flags = struct.unpack_from("<I4xIII", info)
        if (level, actual, connection) != (1, sid, 0):
            return "unknown"
        return {0: "locked", 1: "active"}.get(flags, "unknown")

    def check_desktop(self):
        desktop = self._require(self.OpenInputDesktop(0, False, 1))  # DESKTOP_READOBJECTS
        try:
            thread = self._require(self.GetThreadDesktop(self.GetCurrentThreadId()))
            for handle in (desktop, thread):
                name, size = c.create_unicode_buffer(256), _D()
                self._require(self.GetUserObjectInformationW(handle, 2, name, c.sizeof(name), c.byref(size)))
                if name.value.casefold() != "default":
                    raise DesktopError("desktop_unavailable")
        finally:
            self._require(self.CloseDesktop(desktop))

    @contextmanager
    def dpi(self):
        previous = self.SetThreadDpiAwarenessContext(-4)
        if not previous:
            raise DesktopError("dpi_unavailable")
        try:
            yield
        except BaseException:
            with suppress(OSError):
                self.SetThreadDpiAwarenessContext(previous)
            raise
        if not self.SetThreadDpiAwarenessContext(previous):
            raise DesktopError("dpi_unavailable")

    def monitors(self):
        screens = []

        @self.callback
        def collect(monitor, dc, rect, data):
            r = rect.contents
            if r.right <= r.left or r.bottom <= r.top:
                return False
            screens.append(DesktopBounds(r.left, r.top, r.right-r.left, r.bottom-r.top))
            return True

        self._require(self.EnumDisplayMonitors(None, None, collect, 0))
        return screens

    def pixels(self, bounds):
        w, h = bounds.width, bounds.height
        with ExitStack() as stack:
            screen = self._require(self.GetDC(None))
            stack.callback(self.ReleaseDC, None, screen)
            dc = self._require(self.CreateCompatibleDC(screen))
            # If deselection fails, dispose of the DC first (only once).
            stack.callback(lambda: dc and self.DeleteDC(dc))
            bitmap = self._require(self.CreateCompatibleBitmap(screen, w, h))
            stack.callback(self.DeleteObject, bitmap)
            old = self._require(self.SelectObject(dc, bitmap))
            try:
                self._require(self.BitBlt(dc, 0, 0, w, h, screen, bounds.left, bounds.top, 0x40CC0020))
            finally:
                if not self.SelectObject(dc, old):
                    # Delete the DC before attempting to free a still-selected bitmap.
                    self.DeleteDC(dc)
                    dc = None
                    raise OSError("failed to deselect bitmap")
            header = _BitmapHeader(c.sizeof(_BitmapHeader), w, -h, 1, 32)
            data = c.create_string_buffer(w*h*4)
            if self.GetDIBits(screen, bitmap, 0, h, data, c.byref(header), 0) != h:
                raise OSError("incomplete bitmap")
            return data.raw

    def _integrity(self, pid):
        with ExitStack() as stack:
            process = self._require(self.OpenProcess(0x1000, False, pid))
            stack.callback(self.CloseHandle, process)
            token, size = _H(), _D()
            self._require(self.OpenProcessToken(process, 8, c.byref(token)))
            stack.callback(self.CloseHandle, token)
            self.GetTokenInformation(token, 25, None, 0, c.byref(size))  # TokenIntegrityLevel
            buf = c.create_string_buffer(self._require(size.value))
            self._require(self.GetTokenInformation(token, 25, buf, len(buf), c.byref(size)))
            sid = self._require(_H.from_buffer(buf).value)
            count = self._require(self.GetSidSubAuthorityCount(sid))[0]
            return self._require(self.GetSidSubAuthority(sid, self._require(count)-1))[0]

    def permitted(self, x, y):
        window = self._require(self.WindowFromPoint(_Point(x, y)))
        pid = _D()
        self._require(self.GetWindowThreadProcessId(window, c.byref(pid)))
        return self._integrity(self._require(pid.value)) <= self._integrity(os.getpid())

    def send(self, events):
        batch = (_Input * len(events))(*events)
        return self.SendInput(len(batch), batch, c.sizeof(_Input))


def _backend():
    try:
        return _Win32Backend()
    except (AttributeError, OSError) as exc:
        raise DesktopError("backend_unavailable") from exc


def _check(status, message):
    return {"status": status, "message_zh": message}


def _report():
    keys = ("interactive_session", "input_desktop", "dpi", "display", "capture", "input_permission")
    return dict(ok=False, status="unknown", display_ready=False, capture_ready=None,
                input_ready=None, session_state="unknown", session_locked=None,
                session_id=None, resolution=None, driver="Unknown",
                checks={key: _check("unknown", "尚未确认") for key in keys})


@contextmanager
def _desktop(api, report):
    checks = report["checks"]
    stage = "interactive_session"
    failures = dict(interactive_session="session_unknown", input_desktop="desktop_unavailable",
                    dpi="dpi_unavailable", display="no_active_display", capture="capture_failed")
    try:
        sid = report["session_id"] = api.session_id()
        if sid == 0:
            raise DesktopError("session_zero")
        state = report["session_state"] = api.session_state(sid)
        report["session_locked"] = {"locked": True, "active": False}.get(state)
        if state != "active":
            raise DesktopError({"locked": "session_locked", "disconnected": "session_disconnected"}
                               .get(state, "session_unknown"))
        checks[stage] = _check("pass", "当前用户会话处于活动状态")
        stage = "input_desktop"
        api.check_desktop()
        checks[stage] = _check("pass", "可以访问当前桌面")
        stage = "dpi"
        with api.dpi():
            checks[stage] = _check("pass", "已使用物理像素坐标")
            stage = "display"
            screens = sorted(api.monitors())
            if not screens:
                raise DesktopError("no_active_display")
            left, top = min(m.left for m in screens), min(m.top for m in screens)
            bounds = DesktopBounds(left, top, max(m.left+m.width for m in screens)-left,
                                   max(m.top+m.height for m in screens)-top)
            geometry = hashlib.sha256(repr(screens).encode()).hexdigest()
            report.update(display_ready=True, resolution=f"{bounds.width}x{bounds.height}",
                          geometry_id=geometry)
            checks[stage] = _check("pass", "检测到有效显示区域")
            stage = "capture"
            yield bounds, screens
            stage = "dpi"
    except (OSError, DesktopError) as exc:
        error = exc if isinstance(exc, DesktopError) else DesktopError(failures[stage])
        if error.code == "dpi_unavailable":
            stage = "dpi"
        if error.code in failures.values() or error.code in (
                "session_zero", "session_locked", "session_disconnected", "blank_frame"):
            status = "unknown" if error.code == "session_unknown" else "fail"
            checks[stage] = _check(status, str(error))
        raise error


_lock = threading.Lock()
_FRAME_TTL = 10.0
_latest = None  # (id, session, geometry, monotonic start), never cache image bytes


def set_frame_ttl(seconds):
    global _FRAME_TTL
    if type(seconds) not in (int, float) or not 0 < seconds < float("inf"):
        raise ValueError("expected a positive finite frame lifetime in seconds")
    with _lock:
        _FRAME_TTL = seconds


def _read_frame(api, report, max_width):
    global _latest
    _latest = None
    with _desktop(api, report) as (bounds, _):
        start = time.monotonic()
        timestamp = datetime.now(timezone.utc).isoformat()
        pixels = api.pixels(bounds)
        data = _png(pixels, bounds, max_width)
    frame = DesktopFrame(data, "image/png", bounds, uuid.uuid4().hex, timestamp,
                         report["session_id"], report["geometry_id"])
    _latest = (frame.frame_id, frame.session_id, frame.geometry_id, start)
    return frame


def capture_frame(max_width=None, image_format="png") -> DesktopFrame:
    if image_format != "png" or (max_width is not None and
                                 (type(max_width) is not int or max_width <= 0)):
        raise ValueError("expected png and a positive integer width")
    with _lock:
        return _read_frame(_backend(), _report(), max_width)


def probe_desktop(verify_capture=False) -> dict:
    global _latest
    report = _report()
    with _lock:
        try:
            api = _backend()
            if verify_capture:
                report["frame"] = _read_frame(api, report, None)
                report["checks"]["capture"] = _check("pass", "已获取桌面画面")
                report.update(ok=True, status="verified", capture_ready=True,
                              message_zh="可以查看桌面，点击权限将在操作前检查")
            else:
                with _desktop(api, report):
                    pass
                if _latest and _latest[1:3] != (report["session_id"], report["geometry_id"]):
                    _latest = None
                report.update(status="unverified", message_zh="检测到显示区域，尚未验证截屏")
        except DesktopError as exc:
            _latest = None
            report.update(status=exc.code, error=exc.code, message_zh=str(exc),
                          capture_ready=None if exc.code == "session_unknown" else False)
    return report


def _events(action, x, y, bounds):
    # Aim at the pixel centre in the 16-bit absolute coordinate space.
    def absolute(offset, length):
        return ((2 * offset + 1) * 32768) // length

    move = _Mouse(absolute(x-bounds.left, bounds.width), absolute(y-bounds.top, bounds.height),
                  0, 0x8000 | 0x4000 | 1)  # ABSOLUTE | VIRTUALDESK | MOVE
    buttons = (8, 16) if action == "right_click" else (2, 4)
    if action == "double_click":
        buttons *= 2
    return [_Input(0, move)] + [_Input(0, _Mouse(flags=flag)) for flag in buttons]


def inject_input(payload: Mapping, expected_frame_id=None) -> dict:
    global _latest
    action = payload.get("action") if isinstance(payload, Mapping) else None
    result = dict(ok=False, action=action, target_effect_verified=False,
                  events_requested=0, events_sent=0)
    with _lock:
        try:
            if action not in ("click", "double_click", "right_click"):
                raise DesktopError("invalid_action")
            api = _backend()
            if not _latest or expected_frame_id != _latest[0]:
                return dict(result, status="stale_frame", error="stale_frame",
                            message_zh=_MESSAGES["stale_frame"])
            _, sid, geometry, start = _latest
            report = _report()
            with _desktop(api, report) as (bounds, screens):
                if report["session_id"] != sid or time.monotonic()-start >= _FRAME_TTL:
                    raise DesktopError("stale_frame")
                if report["geometry_id"] != geometry:
                    raise DesktopError("geometry_changed")
                try:
                    x, y = map_normalized_point(payload.get("x"), payload.get("y"), bounds)
                except ValueError as exc:
                    raise DesktopError("invalid_coordinate") from exc
                if not any(m.contains(x, y) for m in screens) or max(bounds.width, bounds.height) > 65536:
                    raise DesktopError("invalid_coordinate")
                try:
                    permission = api.permitted(x, y)
                except OSError as exc:
                    raise DesktopError("input_permission_unknown") from exc
                if permission is not True:
                    raise DesktopError("input_permission_denied" if permission is False
                                       else "input_permission_unknown")
                events = _events(action, x, y, bounds)
                if time.monotonic()-start >= _FRAME_TTL:
                    raise DesktopError("stale_frame")
                _latest = None
                result["events_requested"] = len(events)
                try:
                    sent = result["events_sent"] = api.send(events)
                    if sent != len(events):
                        if 0 < sent < len(events) and sent % 2 == 0:
                            result["release_sent"] = api.send([events[sent]]) == 1
                        raise DesktopError("input_failed")
                except OSError as exc:
                    raise DesktopError("input_failed") from exc
            result.update(ok=True, status="sent", message_zh="点击事件已发送")
        except DesktopError as exc:
            if exc.code not in ("invalid_coordinate", "invalid_action"):
                _latest = None
            result.update(status=exc.code, error=exc.code, message_zh=str(exc))
    return result
