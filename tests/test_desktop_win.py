"""Offline desktop tests. Even on Windows, never access the real desktop."""
import ctypes as c
from contextlib import nullcontext
import importlib.util
from pathlib import Path
import struct
import sys
import tempfile
import warnings
import unittest
from unittest.mock import Mock, patch
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "daemon"))
import desktop_win as d
import spark_daemon as daemon

B = d.DesktopBounds
CLICK = {"action": "click", "x": 0, "y": 0}


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.api.session_id.return_value = 2
        self.api.session_state.return_value = "active"
        self.api.dpi.side_effect = nullcontext
        self.api.monitors.return_value = [B(0, 0, 2, 2)]
        self.api.pixels.return_value = bytes(range(16))
        self.api.permitted.return_value = True
        self.api.send.side_effect = len
        for name, value in (("_backend", lambda: self.api), ("_latest", None)):
            p = patch.object(d, name, value)
            p.start()
            self.addCleanup(p.stop)

    def click(self, payload=CLICK):
        return d.inject_input(payload, d.capture_frame().frame_id)

    def test_import_on_macos_without_windows_dll(self):
        spec = importlib.util.spec_from_file_location("offline_desktop", d.__file__)
        mod = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {spec.name: mod}), patch.object(sys, "platform", "darwin"), \
                patch.object(c, "WinDLL", create=True) as dll:
            spec.loader.exec_module(mod)
            self.assertEqual(mod.probe_desktop()["error"], "windows_only")
            self.assertEqual(mod.inject_input(CLICK)["error"], "windows_only")
            with self.assertRaises(mod.DesktopError) as caught:
                mod.capture_frame()
            self.assertEqual(caught.exception.code, "windows_only")
            dll.assert_not_called()

    def test_zero_coordinate_is_not_center(self):
        self.assertEqual(d.map_normalized_point(0, 0.0, B(0, 0, 800, 600)), (0, 0))

    def test_right_edge_stays_inside_screen(self):
        self.assertEqual(d.map_normalized_point(1, 1, B(0, 0, 800, 600)), (799, 599))

    def test_negative_monitor_origin(self):
        b = B(-1080, -400, 1080, 1920)
        self.assertEqual(d.map_normalized_point(0, 1, b), (-1080, 1519))
        self.assertEqual(d.map_normalized_point(.5, .5, b), (-540, 560))

    def test_physical_pixels_at_four_scales(self):
        for scale, center_y in ((1, 300), (1.25, 374), (1.5, 450), (2, 600)):
            w, h = int(800*scale), int(600*scale)
            b = B(-w, 0, w, h)
            self.assertEqual(d.map_normalized_point(.5, .5, b), (-w//2, center_y))
            move = d._events("click", -1, 0, b)[0].mouse
            self.assertEqual((move.dx*w//65536, move.dy*h//65536), (w-1, 0))

    def test_invalid_coordinates(self):
        for key in ("x", "y"):
            for value in (None, True, "0", [], -1, 1.01, float("nan"), float("inf"), -float("inf")):
                self.assertEqual(self.click({**CLICK, key: value})["error"], "invalid_coordinate")
            self.assertEqual(self.click({k: v for k, v in CLICK.items() if k != key})["error"],
                             "invalid_coordinate")
        self.api.send.assert_not_called()

    def test_monitor_gap(self):
        self.api.monitors.return_value = [B(-1, 0, 1, 2), B(0, 1, 1, 1)]
        self.assertEqual(self.click(dict(CLICK, x=1))["error"], "invalid_coordinate")
        self.api.send.assert_not_called()
        self.assertTrue(self.click()["ok"])
        self.api.permitted.assert_called_once_with(-1, 0)

    def test_session_zero_blocks_capture(self):
        self.api.session_id.return_value = 0
        self.assertEqual(d.probe_desktop(True)["error"], "session_zero")
        with self.assertRaises(d.DesktopError):
            d.capture_frame()
        self.api.pixels.assert_not_called()

    def test_locked_session_never_reports_ready(self):
        self.api.session_state.return_value = "locked"
        report = d.probe_desktop(True)
        self.assertTrue(report["session_locked"])
        self.assertFalse(report["display_ready"])
        self.assertFalse(report["ok"])
        self.api.pixels.assert_not_called()

    def test_unknown_and_disconnected(self):
        for state, status in (("unknown", "unknown"), ("disconnected", "fail")):
            self.api.session_state.return_value = state
            report = d.probe_desktop(True)
            self.assertEqual(report["checks"]["interactive_session"]["status"], status)
            self.assertFalse(report["ok"])
            self.assertIsNone(report["session_locked"])
        self.api.monitors.assert_not_called()

    def test_inaccessible_desktop_and_no_display(self):
        self.api.check_desktop.side_effect = OSError()
        self.assertEqual(d.probe_desktop(True)["error"], "desktop_unavailable")
        self.api.check_desktop.side_effect = None
        self.api.monitors.return_value = []
        self.assertEqual(d.probe_desktop(True)["error"], "no_active_display")
        self.api.pixels.assert_not_called()

    def test_light_probe_never_captures(self):
        report = d.probe_desktop()
        self.assertFalse(report["ok"])
        self.assertIsNone(report["capture_ready"])
        self.api.pixels.assert_not_called()
        self.assertEqual(report["checks"]["capture"]["status"], "unknown")
        verified = d.probe_desktop(True)
        self.assertTrue(verified["ok"])
        self.assertIsNone(verified["input_ready"])
        self.assertEqual(verified["checks"]["input_permission"]["status"], "unknown")

    def test_verified_probe_returns_clickable_frame(self):
        frame = d.probe_desktop(verify_capture=True)["frame"]
        self.assertIsInstance(frame, d.DesktopFrame)
        self.assertTrue(d.inject_input(CLICK, frame.frame_id)["ok"])
        self.api.pixels.assert_called_once()
        self.api.send.assert_called_once()

    def test_blank_frame_does_not_prove_locked(self):
        self.api.pixels.return_value = b"\0\0\0\xff"*4
        report = d.probe_desktop(True)
        self.assertEqual(report["error"], "blank_frame")
        self.assertFalse(report["session_locked"])
        self.api.pixels.return_value = b"\1" + bytes(15)
        self.assertTrue(d.probe_desktop(True)["capture_ready"])

    def test_display_present_but_capture_failed(self):
        self.api.pixels.side_effect = OSError()
        report = d.probe_desktop(True)
        self.assertTrue(report["display_ready"])
        self.assertFalse(report["ok"])
        self.assertFalse(report["capture_ready"])
        self.assertEqual(report["error"], "capture_failed")

    def test_png_rows_channels_crc_and_resize(self):
        for width, expected in [(2, [0,2,1,0,6,5,4,0,10,9,8,14,13,12]), (1, [0,2,1,0])]:
            frame = d.capture_frame(max_width=width)
            self.assertEqual(frame.bounds.width, 2)
            self.assertEqual(frame.mime_type, "image/png")
            self.assertEqual(frame.data[:8], b"\x89PNG\r\n\x1a\n")
            rest = frame.data[8:]
            for name in (b"IHDR", b"IDAT", b"IEND"):
                size, tag = struct.unpack(">I4s", rest[:8])
                self.assertEqual(tag, name)
                chunk, rest = rest[8:8+size], rest[8+size:]
                self.assertEqual(struct.unpack(">I", rest[:4])[0], zlib.crc32(tag+chunk))
                rest = rest[4:]
                if tag == b"IHDR":
                    self.assertEqual(struct.unpack(">II", chunk[:8]), (width, width))
                if tag == b"IDAT":
                    self.assertEqual(zlib.decompress(chunk), bytes(expected))
            self.assertFalse(rest)

    def test_frozen_actions_and_invalid_options(self):
        for action in ("type", "key", "scroll", "wake", None):
            self.assertEqual(d.inject_input({"action": action})["error"], "invalid_action")
        for kwargs in (dict(image_format="jpeg"), dict(max_width=0), dict(max_width=True)):
            with self.assertRaises(ValueError):
                d.capture_frame(**kwargs)
        self.api.send.assert_not_called()

    def test_default_and_configurable_frame_ttl(self):
        self.addCleanup(d.set_frame_ttl, d._FRAME_TTL)
        with patch.object(d.time, "monotonic") as clock:
            for ttl in (10, 2.5):
                if ttl != 10:
                    d.set_frame_ttl(ttl)
                for age in (ttl - 0.01, ttl):
                    clock.return_value = 0
                    frame = d.capture_frame()
                    clock.return_value = age
                    result = d.inject_input(CLICK, frame.frame_id)
                    self.assertEqual(result["status"], "sent" if age < ttl else "stale_frame")
        for invalid in (True, 0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                d.set_frame_ttl(invalid)

    def test_stale_frame_blocks_click(self):
        old = d.capture_frame()
        d.capture_frame()
        for fid in (old.frame_id, None):
            self.assertEqual(d.inject_input(CLICK, fid)["error"], "stale_frame")
        with patch.object(d, "_FRAME_TTL", 0):
            self.assertEqual(d.inject_input(CLICK, d.capture_frame().frame_id)["error"], "stale_frame")
        self.api.send.assert_not_called()

    def test_changed_session_or_geometry(self):
        frame = d.capture_frame()
        self.api.session_id.return_value = 3
        self.assertEqual(d.inject_input(CLICK, frame.frame_id)["error"], "stale_frame")
        for screens in ([B(0,0,4,1)], [B(0,0,1,2), B(1,0,1,2)]):
            frame = d.capture_frame()
            self.api.monitors.return_value = screens
            self.assertEqual(d.inject_input(CLICK, frame.frame_id)["error"], "geometry_changed")
        self.api.send.assert_not_called()

    def test_permission_must_be_confirmed(self):
        for value in (False, None, OSError()):
            self.api.permitted.side_effect = [value]
            self.assertFalse(self.click()["ok"])
        self.api.send.assert_not_called()

    def test_event_flags_counts_and_replay(self):
        for action, flags in (("click", [2,4]), ("double_click", [2,4,2,4]), ("right_click", [8,16])):
            frame = d.capture_frame()
            result = d.inject_input(dict(CLICK, action=action), frame.frame_id)
            self.assertEqual(result["message_zh"], "点击事件已发送")
            self.assertFalse(result["target_effect_verified"])
            self.assertEqual(result["events_sent"], len(flags)+1)
            events = self.api.send.call_args.args[0]
            self.assertEqual([e.mouse.flags for e in events], [0xc001]+flags)
            self.assertFalse(d.inject_input(CLICK, frame.frame_id)["ok"])

    def test_partial_sendinput_is_not_success(self):
        self.api.send.side_effect = [2, 1]
        result = self.click(dict(CLICK, action="right_click"))
        self.assertFalse(result["ok"])
        self.assertEqual(result["events_sent"], 2)
        self.assertTrue(result["release_sent"])
        self.assertEqual(self.api.send.call_args.args[0][0].mouse.flags, 16)

    def state(self, **kwargs):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return daemon.SparkState(daemon.DaemonConfig(
            state_db=str(Path(tmp.name) / "state.db"), **kwargs))

    def test_todesk_approval_does_not_enable_display(self):
        state = self.state(demo=True)
        state.virtual_desktop.update(display_ready=False, capture_ready=None)
        self.assertTrue(state._apply_todesk_state(True, "test")["ok"])
        self.assertFalse(state.virtual_desktop["display_ready"])
        self.assertIsNone(state.virtual_desktop["capture_ready"])

    def test_desktop_module_in_deployment_payload(self):
        root = Path(d.__file__).resolve().parents[1]
        self.assertTrue((root / "daemon/desktop_win.py").is_file())
        for name, copy in (
            ("build_macos_app.sh", 'cp "$ROOT_DIR/daemon/$mod" "$RES_DIR/payload/daemon/"'),
            ("deploy_to_rtx.sh", 'scp "${DAEMON_UPLOAD_FILES[@]}" "${TARGET}:rtx-spark/daemon/"'),
        ):
            script = (root / "scripts" / name).read_text()
            self.assertRegex(script, r"DAEMON_PY_MODULES=\([^)]*desktop_win\.py")
            self.assertIn('for mod in "${DAEMON_PY_MODULES[@]}"', script)
            self.assertIn(copy, script)
        install = (root / "scripts/install_windows_rtx.ps1").read_text()
        self.assertRegex(install, r'[$]DaemonPyModules = @\([^)]*"desktop_win\.py"')
        self.assertIn("foreach ($mod in $DaemonPyModules)", install)
        self.assertIn("Copy-IfDifferent $modSrc (Join-Path $DaemonDir $mod)", install)
        swift = (root / "macos/RTXSparkApp.swift").read_text()
        files = swift.split("let relFiles = [", 1)[1].split("]", 1)[0]
        if '"daemon/desktop_win.py"' not in files:
            warnings.warn("Swift relFiles 缺少 desktop_win.py，应用内部署仍待接入")

    @patch("spark_daemon.platform.system", return_value="Windows")
    def test_daemon_probe_and_click(self, _system):
        state = self.state(allow_exec=True)
        with patch("spark_daemon.subprocess.run") as run:
            run.return_value.returncode = 1
            state._refresh_virtual_desktop_real()
        self.api.pixels.assert_not_called()
        for key in ("desktop_screenshot", "virtual_desktop"):
            self.assertFalse(state.current_capabilities()[key]["available"])
        report = state.prepare_virtual_desktop()
        self.api.pixels.assert_called_once()
        self.assertTrue(state.current_capabilities()["desktop_screenshot"]["available"])
        self.assertEqual(report["frame_id"], report["frame"]["frame_id"])
        self.assertTrue(Path(report["frame"]["path"]).read_bytes().startswith(b"\x89PNG"))
        self.assertEqual(state.inject_virtual_desktop_input(CLICK)["error"], "stale_frame")
        self.api.send.assert_not_called()
        payload = dict(CLICK, frame_id=report["frame_id"])
        self.assertTrue(state.inject_virtual_desktop_input(payload)["ok"])
        self.assertFalse(state.inject_virtual_desktop_input(payload)["ok"])
        self.api.session_state.return_value = "locked"
        self.assertIsNone(state.capture_live_frame_png()[0])
        self.assertTrue(state.virtual_desktop["session_locked"])
        self.assertIsNone(state.virtual_desktop["frame_id"])
        self.assertFalse(state.prepare_virtual_desktop()["ok"])
        self.api.session_state.return_value = "active"
        data, info = state.capture_live_frame_png()
        self.assertTrue(data.startswith(b"\x89PNG"))
        self.assertEqual(info["frame_id"], state.virtual_desktop["frame_id"])
        self.assertEqual(state.virtual_desktop["checks"]["interactive_session"]["status"], "pass")
        self.api.session_state.return_value = "locked"
        self.assertFalse(state.prepare_virtual_desktop()["ok"])
        self.assertFalse(state.current_capabilities()["virtual_desktop"]["available"])

    @patch("spark_daemon.platform.system", return_value="Darwin")
    def test_blocked_reasons(self, _system):
        state = self.state()
        caps = state.current_capabilities()
        for key, result in (
            ("desktop_screenshot", state.capture_live_frame_png()[1]),
            ("desktop_screenshot", state.capture_virtual_desktop_screenshot()),
            ("virtual_desktop", state.prepare_virtual_desktop()),
            ("virtual_desktop", state.inject_virtual_desktop_input(CLICK)),
        ):
            self.assertEqual(result["status"], "blocked")
            self.assertEqual(result["message_zh"], caps[key]["reason_zh"])


class BackendTests(unittest.TestCase):
    def setUp(self):
        self.api = object.__new__(d._Win32Backend)

    @unittest.skipUnless(sys.platform == "win32", "Requires the Windows system DLLs")
    def test_native_signatures(self):
        api = d._Win32Backend()
        self.assertEqual(tuple(api.SendInput.argtypes), (d._D, c.POINTER(d._Input), d._L))
        self.assertIs(api.OpenInputDesktop.restype, d._H)
        self.assertEqual(len(api.WTSQuerySessionInformationW.argtypes), 5)

    def test_layout(self):
        self.assertEqual(c.sizeof(d._BitmapHeader), 40)
        self.assertEqual(c.sizeof(d._Input), 40)
        self.assertEqual(d._Input.mouse.offset, 8)

    def test_wts_info(self):
        for flag, expected in ((0, "locked"), (1, "active"), (0xffffffff, "unknown")):
            self.api._query = Mock(side_effect=[bytes(4), b"A\0", struct.pack("<I4xIII", 1, 3, 0, flag)])
            self.assertEqual(self.api.session_state(3), expected)

    def test_dpi_restores_on_error(self):
        self.api.SetThreadDpiAwarenessContext = Mock(side_effect=[123, 456])
        with self.assertRaises(OSError), self.api.dpi():
            raise OSError()
        self.api.SetThreadDpiAwarenessContext.assert_called_with(123)

    def test_dpi_restore_failure_preserves_original_error(self):
        self.api.SetThreadDpiAwarenessContext = Mock(side_effect=[123, None, 123, None])
        original = d.DesktopError("capture_failed")
        with self.assertRaises(d.DesktopError) as caught, self.api.dpi():
            raise original
        self.assertIs(caught.exception, original)
        self.api.SetThreadDpiAwarenessContext.assert_called_with(123)
        with self.assertRaises(d.DesktopError) as caught, self.api.dpi():
            pass
        self.assertEqual(caught.exception.code, "dpi_unavailable")

    def test_desktop_closes_on_query_failure(self):
        api = self.api
        api.OpenInputDesktop = Mock(return_value=42)
        api.GetCurrentThreadId = api.GetThreadDesktop = Mock(return_value=1)
        api.GetUserObjectInformationW = Mock(return_value=0)
        api.CloseDesktop = Mock(return_value=1)
        with self.assertRaises(OSError):
            api.check_desktop()
        api.CloseDesktop.assert_called_once_with(42)

    def test_wts_buffer_released(self):
        api = self.api
        buf = c.create_string_buffer(b"test")

        def query(server, sid, kind, out, size):
            out._obj.value = c.addressof(buf)
            size._obj.value = 4
            return 1

        api.WTSQuerySessionInformationW = query
        api.WTSFreeMemory = Mock()
        self.assertEqual(api._query(2, 8), b"test")
        self.assertEqual(api.WTSFreeMemory.call_args.args[0].value, c.addressof(buf))

    def test_token_query_failure_closes_both_handles(self):
        api = self.api
        closed = []
        api.OpenProcess = Mock(return_value=17)

        def open_token(process, access, token):
            token._obj.value = 23
            return 1

        api.OpenProcessToken = open_token
        api.GetTokenInformation = Mock(return_value=0)
        api.CloseHandle = lambda handle: closed.append(getattr(handle, "value", handle))
        with self.assertRaises(OSError):
            api._integrity(42)
        self.assertEqual(closed, [23, 17])

    def test_dpi_failure_blocks_capture(self):
        api = self.api
        api.session_id = Mock(return_value=1)
        api.session_state = Mock(return_value="active")
        api.check_desktop = Mock()
        api.SetThreadDpiAwarenessContext = Mock(return_value=None)
        api.pixels = Mock()
        with patch.object(d, "_backend", return_value=api):
            report = d.probe_desktop(True)
        self.assertEqual(report["checks"]["dpi"]["status"], "fail")
        self.assertFalse(report["ok"])
        api.pixels.assert_not_called()

    def test_sendinput_array_and_size(self):
        api = self.api
        api.SendInput = Mock(return_value=3)
        self.assertEqual(api.send(d._events("click", 0, 0, B(0, 0, 1, 1))), 3)
        count, events, size = api.SendInput.call_args.args
        self.assertEqual((count, size), (3, 40))
        self.assertEqual([e.mouse.flags for e in events], [0xc001, 2, 4])

    def test_gdi_cleanup_order(self):
        calls = ["GetDC", "CreateCompatibleDC", "CreateCompatibleBitmap", "SelectObject",
                 "BitBlt", "SelectObject", "GetDIBits"]
        for fail in range(8):
            log = []
            def fake(name):
                def call(*args):
                    log.append(name)
                    if len(log) == fail+1 and name in calls:
                        return 0
                    if name == "GetDIBits":
                        self.assertEqual(args[5]._obj.height, -2)
                    return 2
                return call
            for name in calls + ["DeleteObject", "DeleteDC", "ReleaseDC"]:
                setattr(self.api, name, fake(name))
            with self.subTest(fail=fail):
                if fail < 7:
                    with self.assertRaises(OSError):
                        self.api.pixels(B(0,0,2,2))
                else:
                    self.assertEqual(len(self.api.pixels(B(0,0,2,2))), 16)
                expected = calls[:fail+1]
                if fail == 4:
                    expected.append("SelectObject")
                cleanup = ["DeleteObject", "DeleteDC", "ReleaseDC"][max(0,3-fail):]
                if fail == 5:
                    cleanup[:2] = reversed(cleanup[:2])
                self.assertEqual(log, expected+cleanup)


if __name__ == "__main__":
    unittest.main(verbosity=2)
