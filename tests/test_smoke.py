"""Verification tests for Roblox Macro & Anti-AFK Suite."""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class SmokeTests(unittest.TestCase):
    def test_input_struct_size_is_40(self) -> None:
        from core.win_input import INPUT, KEYBDINPUT, MOUSEINPUT, resolve_scan_code

        self.assertEqual(ctypes.sizeof(ctypes.c_void_p), 8, "Expected 64-bit Python runtime")
        self.assertEqual(ctypes.sizeof(INPUT), 40)
        self.assertEqual(ctypes.sizeof(MOUSEINPUT), 32)
        self.assertEqual(ctypes.sizeof(KEYBDINPUT), 24)

        scan_w, ext_w = resolve_scan_code("w")
        self.assertEqual((scan_w, ext_w), (0x11, False))
        scan_up, ext_up = resolve_scan_code("up")
        self.assertEqual((scan_up, ext_up), (0x48, True))

    def test_all_modules_import_cleanly(self) -> None:
        import backend
        import backend.autostart
        import backend.hotkeys
        import backend.qt_bridge
        import backend.reconnect_watchdog
        import backend.service
        import core
        import core.autoclicker
        import core.config_manager
        import core.i18n
        import core.mouse_bezier
        import core.paths
        import core.pixel_trigger
        import core.player
        import core.profile_manager
        import core.recorder
        import core.roblox_detector
        import core.roblox_uri
        import core.updater
        import core.version
        import core.vision
        import core.win_input
        import main
        import ui
        import ui.app
        import ui.snipper
        import ui.tabs.afk_tab
        import ui.tabs.macro_tab
        import ui.tabs.settings_tab
        import ui.tabs.utilities_tab
        import ui.titlebar
        import ui.widgets

        self.assertTrue(hasattr(main, "main"))
        self.assertTrue(hasattr(ui.app, "RobloxMacroApp"))
        self.assertTrue(hasattr(backend.service, "MacroSuiteService"))
        self.assertTrue(hasattr(backend.qt_bridge, "BackendController"))
        self.assertTrue(callable(core.win_input.is_roblox_active))
        self.assertTrue(callable(core.win_input.focus_roblox_and_run))

    def test_paths_meipass_and_frozen_app_dir(self) -> None:
        from core import paths

        with mock.patch.object(sys, "_MEIPASS", r"C:\Temp\_MEI1234", create=True):
            resolved = paths.resource_path("assets/style.qss")
            self.assertEqual(resolved, Path(r"C:\Temp\_MEI1234") / "assets" / "style.qss")

        with (
            mock.patch.object(sys, "frozen", True, create=True),
            mock.patch.object(sys, "executable", r"D:\Games\Tools\RobloxMacroSuite.exe"),
        ):
            self.assertEqual(paths.get_app_dir(), Path(r"D:\Games\Tools"))

    def test_autostart_command_quoted_and_mocked_winreg(self) -> None:
        from backend import autostart

        with (
            mock.patch.object(sys, "frozen", True, create=True),
            mock.patch.object(sys, "executable", r"C:\Program Files\RobloxMacro\RobloxMacroSuite.exe"),
        ):
            cmd = autostart.get_autostart_command()
            self.assertEqual(cmd, r'"C:\Program Files\RobloxMacro\RobloxMacroSuite.exe"')

        fake_key = mock.MagicMock()
        fake_key.__enter__.return_value = fake_key
        with (
            mock.patch.object(sys, "frozen", True, create=True),
            mock.patch.object(sys, "executable", r"D:\Apps\RobloxMacroSuite.exe"),
            mock.patch("backend.autostart.winreg.OpenKey", return_value=fake_key) as open_mock,
            mock.patch("backend.autostart.winreg.SetValueEx") as set_mock,
        ):
            ok, _msg = autostart.set_autostart_enabled(True)
            self.assertTrue(ok)
            open_mock.assert_called_once()
            set_mock.assert_called_once_with(
                fake_key,
                autostart.APP_RUN_VALUE_NAME,
                0,
                autostart.winreg.REG_SZ,
                r'"D:\Apps\RobloxMacroSuite.exe"',
            )

    def test_hotkey_normalization_and_pause_resume(self) -> None:
        from backend.hotkeys import (
            GlobalHotkeyService,
            format_hotkey_badge,
            normalize_hotkey,
            to_pynput_hotkey,
        )

        self.assertEqual(normalize_hotkey("Shift+Ctrl+F6"), "ctrl+shift+f6")
        self.assertEqual(to_pynput_hotkey("ctrl+shift+f6"), "<ctrl>+<shift>+<f6>")
        self.assertEqual(format_hotkey_badge("ctrl+f7"), "Ctrl+F7")

        fake_listener = mock.MagicMock()
        with mock.patch("backend.hotkeys.keyboard.GlobalHotKeys", return_value=fake_listener) as gh_cls:
            svc = GlobalHotkeyService(
                bindings={"record": "f6", "play": "f7", "stop": "f8"},
                callbacks={"record": lambda: None, "play": lambda: None, "stop": lambda: None},
            )
            svc.start()
            self.assertFalse(svc.is_paused)
            gh_cls.assert_called_once()
            svc.pause()
            self.assertTrue(svc.is_paused)
            fake_listener.stop.assert_called_once()
            svc.resume()
            self.assertFalse(svc.is_paused)
            self.assertEqual(gh_cls.call_count, 2)
            svc.stop()

    def test_profile_manager_roundtrip_and_cleanup(self) -> None:
        from core.profile_manager import ProfileManager

        pm = ProfileManager()
        test_name = "__smoke_test_profile__"
        sample_steps = [
            {"type": "key_down", "key": "w", "vk": 87, "scan_code": 0x11, "extended": False, "delay": 0.0},
            {"type": "key_up", "key": "w", "vk": 87, "scan_code": 0x11, "extended": False, "delay": 0.15},
        ]
        sample_settings = {"loops": 3, "infinite": False, "speed": 1.25, "randomize_timing": True}

        saved_path = pm.save_profile(test_name, sample_steps, sample_settings)
        try:
            self.assertTrue(saved_path.is_file())
            self.assertIn(test_name, pm.list_profiles())

            loaded = pm.load_profile(test_name)
            self.assertEqual(loaded["name"], test_name)
            self.assertEqual(loaded["steps"], sample_steps)
            self.assertEqual(loaded["settings"], sample_settings)
        finally:
            pm.delete_profile(test_name)
            self.assertFalse(saved_path.exists())

    def test_is_roblox_executable_path(self) -> None:
        from core.win_input import is_roblox_executable_path

        with mock.patch.dict(os.environ, {"LOCALAPPDATA": r"C:\Users\user\AppData\Local"}):
            self.assertTrue(
                is_roblox_executable_path(
                    r"C:\Users\user\AppData\Local\Roblox\Versions\version-2c6fd5e09aaf4cfa\RobloxPlayerBeta.exe"
                )
            )
            self.assertTrue(
                is_roblox_executable_path(
                    r"c:\users\user\appdata\local\roblox\versions\version-1234567890abcdef\robloxplayerbeta.exe"
                )
            )
            self.assertFalse(is_roblox_executable_path(sys.executable))
            self.assertFalse(is_roblox_executable_path(r"C:\Windows\System32\notepad.exe"))
            self.assertFalse(is_roblox_executable_path(r"C:\Fake\Roblox\Versions\version-1\RobloxPlayerBeta.exe"))
            self.assertFalse(
                is_roblox_executable_path(
                    r"C:\Users\user\AppData\Local\Roblox\Versions\version-2c6fd5e09aaf4cfa\RobloxStudioBeta.exe"
                )
            )
            self.assertFalse(is_roblox_executable_path(""))

    def test_config_manager_roundtrip_and_fallback(self) -> None:
        from core.config_manager import (
            ConfigManager,
            DEFAULT_ANTI_AFK_CONFIG,
            DEFAULT_APP_CONFIG,
            DEFAULT_HOTKEYS_CONFIG,
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            cfg_path = Path(tmp_dir) / "config.json"
            cm = ConfigManager(cfg_path)

            defaults = cm.load_anti_afk()
            self.assertEqual(defaults, DEFAULT_ANTI_AFK_CONFIG)
            self.assertEqual(cm.load_hotkeys(), DEFAULT_HOTKEYS_CONFIG)
            self.assertEqual(cm.load_app(), DEFAULT_APP_CONFIG)

            custom = {
                "min_interval": 60.0,
                "max_interval": 180.0,
                "allowed_keys": ["w", "s", "space"],
                "mode": "ping_pong",
                "only_roblox": False,
                "auto_focus": True,
            }
            cm.save_anti_afk(custom)
            cm.save_hotkeys({"record": "ctrl+f6", "play": "f9", "stop": "f10", "autoclicker": "f11", "anti_afk": "f12"})
            cm.save_app({"always_on_top": True, "close_to_tray": False, "start_minimized": True, "autostart": True})
            self.assertTrue(cfg_path.is_file())
            self.assertEqual(cm.load_anti_afk(), custom)
            self.assertEqual(
                cm.load_hotkeys(),
                {"record": "ctrl+f6", "play": "f9", "stop": "f10", "autoclicker": "f11", "anti_afk": "f12"},
            )
            self.assertTrue(cm.load_app()["always_on_top"])
            self.assertTrue(cm.load_app()["start_minimized"])

            cfg_path.write_text("{broken json", encoding="utf-8")
            self.assertEqual(cm.load_anti_afk(), DEFAULT_ANTI_AFK_CONFIG)

    def test_anti_afk_patterns(self) -> None:
        from core.player import (
            AFK_MODE_PING_PONG,
            AFK_MODE_RANDOM,
            AFK_MODE_SAFE_ZOOM,
            AntiAFKWorker,
        )

        worker = AntiAFKWorker()
        events: list[tuple[str, str | float]] = []

        def fake_down(key_name: str | None = None, **_kwargs: object) -> bool:
            events.append(("down", str(key_name)))
            return True

        def fake_up(key_name: str | None = None, **_kwargs: object) -> bool:
            events.append(("up", str(key_name)))
            return True

        def fake_wait(seconds: float) -> bool:
            events.append(("wait", round(seconds, 4)))
            return False

        with (
            mock.patch("core.win_input.key_down", side_effect=fake_down),
            mock.patch("core.win_input.key_up", side_effect=fake_up),
            mock.patch.object(worker._stop_event, "wait", side_effect=fake_wait),
        ):
            events.clear()
            ok, label, hold = worker._execute_pattern(AFK_MODE_PING_PONG, ["w", "s"])
            self.assertTrue(ok)
            self.assertEqual(label, "W ↔ S")
            self.assertGreaterEqual(hold, 0.15)
            self.assertLessEqual(hold, 0.35)
            self.assertEqual(events[0], ("down", "w"))
            self.assertEqual(events[2], ("up", "w"))
            self.assertEqual(events[3], ("wait", 0.1))
            self.assertEqual(events[4], ("down", "s"))
            self.assertEqual(events[6], ("up", "s"))
            self.assertEqual(events[1], events[5])

            events.clear()
            ok, label, _dur = worker._execute_pattern(AFK_MODE_SAFE_ZOOM, [])
            self.assertTrue(ok)
            self.assertIn("I → O", label)
            self.assertEqual([e[:2] for e in events], [
                ("down", "i"),
                ("wait", 0.08),
                ("up", "i"),
                ("wait", 0.2),
                ("down", "o"),
                ("wait", 0.08),
                ("up", "o"),
            ])

            events.clear()
            ok, label, hold = worker._execute_pattern(AFK_MODE_RANDOM, ["space"])
            self.assertTrue(ok)
            self.assertEqual(label, "SPACE")
            self.assertEqual(events[0], ("down", "space"))
            self.assertEqual(events[2], ("up", "space"))

    def test_uipi_blocked_and_focus_roblox_and_run(self) -> None:
        from core import win_input

        triggered: list[bool] = []
        win_input.set_input_blocked_callback(lambda: triggered.append(True))
        try:
            with mock.patch.object(win_input.user32, "SendInput", return_value=0):
                self.assertFalse(win_input.key_down("w"))
                self.assertTrue(triggered)
                self.assertTrue(win_input.consume_input_blocked())
                self.assertFalse(win_input.consume_input_blocked())
        finally:
            win_input.set_input_blocked_callback(None)

        calls: list[str] = []
        with (
            mock.patch.object(win_input, "is_roblox_active", return_value=False),
            mock.patch.object(win_input, "find_roblox_window", return_value=2222),
            mock.patch.object(win_input.user32, "GetForegroundWindow", side_effect=[1111, 1111, 2222]),
            mock.patch.object(win_input.user32, "IsIconic", return_value=1),
            mock.patch.object(win_input.user32, "ShowWindow", side_effect=lambda hwnd, cmd: calls.append(f"show:{hwnd}:{cmd}") or 1),
            mock.patch.object(win_input, "_activate_window", side_effect=lambda hwnd, _tap_alt: calls.append(f"focus:{hwnd}")),
            mock.patch("core.win_input.time.sleep", side_effect=lambda sec: calls.append(f"sleep:{sec}")),
        ):
            ok = win_input.focus_roblox_and_run(lambda: calls.append("action") or True)
            self.assertTrue(ok)
            self.assertEqual(
                calls,
                [
                    "show:2222:9",
                    "focus:2222",
                    "sleep:0.15",
                    "action",
                    "show:2222:6",
                    "focus:1111",
                ],
            )

    def test_pyside6_ui_instantiation_and_tabs(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QEvent, QPointF, QRect, QSize, Qt
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QWidget

        from backend.qt_bridge import BackendController
        from backend.service import MacroSuiteService
        from core.config_manager import ConfigManager
        from core.profile_manager import ProfileManager
        from main import load_stylesheet
        from ui.app import RobloxMacroApp

        app = QApplication.instance() or QApplication([])
        qss = load_stylesheet()
        if qss:
            app.setStyleSheet(qss)

        def _assert_no_sibling_overlaps(container: QWidget, label: str) -> None:
            children = [
                c
                for c in container.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
                if c.isVisible() and c.width() > 0 and c.height() > 0
            ]
            c_rect = QRect(0, 0, container.width(), container.height())
            for idx, a in enumerate(children):
                self.assertTrue(
                    c_rect.contains(a.geometry()),
                    f"{label}: widget {a.objectName() or type(a).__name__} {a.geometry()} outside {c_rect}",
                )
                for b in children[idx + 1 :]:
                    self.assertFalse(
                        a.geometry().intersects(b.geometry()),
                        f"{label}: overlap between {a.objectName() or type(a).__name__} {a.geometry()} "
                        f"and {b.objectName() or type(b).__name__} {b.geometry()}",
                    )
                _assert_no_sibling_overlaps(a, f"{label}/{a.objectName() or type(a).__name__}")

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            cm = ConfigManager(tmp_path / "config.json")
            cm.save_app({"language": "ru"})
            pm = ProfileManager(tmp_path / "profiles")
            service = MacroSuiteService(config_manager=cm, profile_manager=pm)
            controller = BackendController(service=service)
            with (
                mock.patch.object(service, "start_hotkeys"),
                mock.patch.object(controller._monitor, "start"),
            ):
                win = RobloxMacroApp(controller=controller)
                self.assertEqual(win.size(), QSize(412, 576))
                self.assertTrue(bool(win.windowFlags() & Qt.WindowType.FramelessWindowHint))
                self.assertTrue(win.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
                self.assertEqual(win.carousel.count(), 4)
                self.assertEqual(win.stack.count(), 4)
                self.assertEqual(win.carousel.currentIndex(), 0)

                win.show()
                app.processEvents()

                # Check titlebar and bottom nav bar geometry + telemetry
                win.titlebar.set_roblox_state("BACKGROUND")
                self.assertEqual(win.titlebar.roblox_status_lbl.text(), "ROBLOX: В ФОНЕ")
                win.titlebar.status_pill.set_modules(afk=True)
                self.assertEqual(win.titlebar.status_pill._text, "AFK: ON")
                app.processEvents()
                _assert_no_sibling_overlaps(win.titlebar, "titlebar")
                _assert_no_sibling_overlaps(win.nav_bar, "nav_bar")

                # Verify all 4 screens with non-animated switch for deterministic layout check
                for idx, page_name in enumerate(("afk_tab", "macro_tab", "utilities_tab", "settings_tab")):
                    win.carousel.switch_to(idx, animate=False)
                    app.processEvents()
                    self.assertEqual(win.nav_bar._current_index, idx)
                    page = win.carousel.widget(idx)
                    assert page is not None
                    self.assertTrue(page.isVisible())
                    _assert_no_sibling_overlaps(page, page_name)

                # Verify MacroTab steps table is not crushed at 412x576
                win.carousel.switch_to(1, animate=False)
                app.processEvents()
                self.assertGreaterEqual(win.macro_tab.steps_table.height(), 250)

                # Verify Ctrl+Left / Ctrl+Right keyboard shortcuts
                win.carousel.switch_to(0, animate=False)
                app.processEvents()
                QTest.keyClick(win, Qt.Key.Key_Right, Qt.KeyboardModifier.ControlModifier)
                app.processEvents()
                self.assertEqual(win.carousel.currentIndex(), 1)
                QTest.keyClick(win, Qt.Key.Key_Left, Qt.KeyboardModifier.ControlModifier)
                app.processEvents()
                self.assertEqual(win.carousel.currentIndex(), 0)

                # Verify drag-to-swipe on background canvas switches screen, while interactive controls are ignored
                self.assertTrue(win.carousel._is_interactive_widget(win.afk_tab.hero_btn))
                self.assertFalse(win.carousel._is_interactive_widget(win.afk_tab.hero_canvas))
                canvas = win.afk_tab.hero_canvas
                p0 = QPointF(300.0, 40.0)
                p1 = QPointF(160.0, 40.0)
                g0 = QPointF(canvas.mapToGlobal(p0.toPoint()))
                g1 = QPointF(canvas.mapToGlobal(p1.toPoint()))
                QApplication.sendEvent(
                    canvas,
                    QMouseEvent(QEvent.Type.MouseButtonPress, p0, g0, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier),
                )
                QApplication.sendEvent(
                    canvas,
                    QMouseEvent(QEvent.Type.MouseMove, p1, g1, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier),
                )
                QApplication.sendEvent(
                    canvas,
                    QMouseEvent(QEvent.Type.MouseButtonRelease, p1, g1, Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier),
                )
                app.processEvents()
                self.assertEqual(win.carousel.currentIndex(), 1)

                # Exercise animated switches & Hero core pulse
                win.carousel.switch_to(0, animate=True)
                win.afk_tab.hero_btn.trigger_pulse()
                win.afk_tab.hero_btn.set_inactivity(325.0)
                win.toast.show_toast("Test toast", "success")
                app.processEvents()

                # Switch language to English live and verify layout & translations across all 4 screens
                win.settings_tab.btn_lang_en.click()
                app.processEvents()
                self.assertEqual(win.titlebar.roblox_status_lbl.text(), "ROBLOX: BACKGROUND")
                self.assertEqual(win.macro_tab.steps_table.horizontalHeaderItem(1).text(), "ACTION")
                for idx, page_name in enumerate(("afk_tab", "macro_tab", "utilities_tab", "settings_tab")):
                    win.carousel.switch_to(idx, animate=False)
                    app.processEvents()
                    page = win.carousel.widget(idx)
                    assert page is not None
                    _assert_no_sibling_overlaps(page, f"{page_name}_en")
                _assert_no_sibling_overlaps(win.titlebar, "titlebar_en")

                win.quit_application()
                app.processEvents()

    def test_paths_fallback_to_appdata_when_not_writable(self) -> None:
        from core import paths

        with (
            mock.patch.object(sys, "frozen", True, create=True),
            mock.patch.object(sys, "executable", r"C:\Program Files\RobloxMacroSuite\RobloxMacroSuite.exe"),
            mock.patch.object(paths, "_is_dir_writable", return_value=False),
            mock.patch.dict(os.environ, {"APPDATA": r"C:\Users\user\AppData\Roaming"}),
            mock.patch.object(Path, "mkdir"),
        ):
            self.assertEqual(paths.get_app_dir(), Path(r"C:\Users\user\AppData\Roaming\RobloxMacroSuite"))

    def test_ignored_keys_with_modifiers_and_dangling_cleanup(self) -> None:
        from pynput import keyboard as pynput_kb, mouse as pynput_mouse
        from backend.service import MacroSuiteService
        from core.config_manager import ConfigManager
        from core.profile_manager import ProfileManager
        from core.recorder import MacroRecorder

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            cm = ConfigManager(tmp_path / "config.json")
            cm.save_hotkeys({"record": "ctrl+f6", "play": "alt+shift+f7", "stop": "f8"})
            svc = MacroSuiteService(config_manager=cm, profile_manager=ProfileManager(tmp_path / "profiles"))

            ignored = svc._ignored_keys_from_hotkeys()
            self.assertIn("ctrl+f6", ignored)
            self.assertIn("alt+shift+f7", ignored)
            self.assertIn("f8", ignored)
            self.assertTrue({"ctrl", "ctrl_l", "alt", "alt_l", "shift", "shift_l"}.isdisjoint(ignored))

            rec_combo = MacroRecorder(ignored_keys=ignored)
            with rec_combo._lock:
                rec_combo._recording = True
            with mock.patch("core.recorder.resolve_scan_code", return_value=(0x1D, False)):
                rec_combo._on_key_press(pynput_kb.Key.ctrl_l)
                rec_combo._on_key_press(pynput_kb.Key.f6)
                rec_combo._on_key_release(pynput_kb.Key.f6)
                rec_combo._on_key_release(pynput_kb.Key.ctrl_l)
            combo_steps = rec_combo.stop()
            self.assertEqual([s["key"] for s in combo_steps], ["ctrl_l", "ctrl_l"])
            self.assertEqual([s["type"] for s in combo_steps], ["key_down", "key_up"])

        rec = MacroRecorder(ignored_keys={"f6"})
        with rec._lock:
            rec._recording = True
            rec._pressed_keys = {"ctrl_l", "w"}
            rec._steps = [
                {"type": "key_down", "key": "w", "scan_code": 0x11, "extended": False, "delay": 0.0},
                {"type": "mouse_down", "button": "left", "coord_mode": "screen_abs", "x": 100, "y": 200, "delay": 0.05},
                {"type": "key_down", "key": "ctrl_l", "scan_code": 0x1D, "extended": False, "delay": 0.05},
            ]
        closed = rec.stop()
        self.assertEqual(len(closed), 6)
        self.assertEqual(
            [(s["type"], s.get("key") or s.get("button")) for s in closed[3:]],
            [("mouse_up", "left"), ("key_up", "ctrl_l"), ("key_up", "w")],
        )
        # Ensure real mouse_click also tracks/closes cleanly
        rec2 = MacroRecorder(ignored_keys={"f6"})
        with rec2._lock:
            rec2._recording = True
        with mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=None):
            rec2._on_mouse_click(50, 60, pynput_mouse.Button.right, True)
        closed2 = rec2.stop()
        self.assertEqual([(s["type"], s["button"]) for s in closed2], [("mouse_down", "right"), ("mouse_up", "right")])

    def test_recorder_mouse_move_threshold_and_relative_mode(self) -> None:
        from core.recorder import MacroRecorder

        rec = MacroRecorder(move_sample_interval=0.0, move_min_distance=4, relative_mouse_mode=False)
        with rec._lock:
            rec._recording = True
        rec._on_mouse_move(100, 100)
        rec._on_mouse_move(102, 101)  # < 4 px, should be ignored
        rec._on_mouse_move(110, 100)  # >= 4 px, should be recorded
        steps = rec.stop()
        self.assertEqual(len(steps), 2)
        self.assertEqual((steps[0]["x"], steps[0]["y"]), (100, 100))
        self.assertEqual((steps[1]["x"], steps[1]["y"]), (110, 100))

        rel_rec = MacroRecorder(move_sample_interval=0.0, move_min_distance=4, relative_mouse_mode=True)
        with rel_rec._lock:
            rel_rec._recording = True
        rel_rec._on_mouse_move(200, 200)  # baseline
        rel_rec._on_mouse_move(212, 190)  # dx=+12, dy=-10
        rel_steps = rel_rec.stop()
        self.assertEqual(len(rel_steps), 1)
        self.assertEqual(rel_steps[0]["type"], "mouse_move_rel")
        self.assertEqual((rel_steps[0]["dx"], rel_steps[0]["dy"]), (12, -10))

    def test_player_stop_wait_joins_and_releases_inputs(self) -> None:
        from core.player import MacroPlayer

        released: list[str] = []
        player = MacroPlayer()
        steps = [
            {"type": "key_down", "key": "w", "scan_code": 0x11, "extended": False, "delay": 0.0},
            {"type": "wait", "delay": 5.0},
            {"type": "key_up", "key": "w", "scan_code": 0x11, "extended": False, "delay": 0.0},
        ]
        with (
            mock.patch("core.win_input.key_down", return_value=True),
            mock.patch("core.win_input.key_up", side_effect=lambda key_name=None, **_kw: released.append(str(key_name)) or True),
        ):
            started = player.start(steps=steps, loops=1, require_roblox=False)
            self.assertTrue(started)
            player.stop(wait=True, timeout=1.5)
            self.assertFalse(player.is_playing)
            self.assertIn("w", released)

    def test_service_profiles_dirty_state_and_locks(self) -> None:
        from backend.service import MacroSuiteService
        from core.config_manager import ConfigManager
        from core.profile_manager import ProfileManager

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            svc = MacroSuiteService(
                config_manager=ConfigManager(tmp_path / "config.json"),
                profile_manager=ProfileManager(tmp_path / "profiles"),
            )
            svc.steps = [
                {"type": "mouse_move", "x": 100, "y": 100, "delay": 0.1},
                {"type": "mouse_move", "x": 102, "y": 101, "delay": 0.2},
                {"type": "wait", "delay": 0.5},
            ]
            svc.update_macro_settings(record_mouse_move=False, relative_mouse_mode=True)
            self.assertTrue(svc.is_dirty)

            svc.create_profile("test_prof")
            self.assertFalse(svc.is_dirty)

            removed = svc.prune_mouse_moves(min_distance=8)
            self.assertEqual(removed, 1)
            self.assertTrue(svc.is_dirty)
            self.assertAlmostEqual(svc.steps[1]["delay"], 0.7, places=3)

            svc.save_current_profile()
            loaded = svc.load_profile("test_prof")
            self.assertFalse(loaded["settings"]["record_mouse_move"])
            self.assertTrue(loaded["settings"]["relative_mouse_mode"])

            with mock.patch.object(svc.player, "start", return_value=True), mock.patch.object(
                type(svc), "is_playing", new_callable=mock.PropertyMock, return_value=True
            ):
                self.assertFalse(svc.delete_steps([0]))
                with self.assertRaises(RuntimeError):
                    svc.load_profile("test_prof")

    def test_roblox_detector_states_and_uwp_matching(self) -> None:
        from core import roblox_detector
        from core.roblox_detector import RobloxState

        self.assertTrue(
            roblox_detector._is_roblox_window_match(r"C:\Roblox\Versions\v1\RobloxPlayerBeta.exe", 0)
        )
        self.assertFalse(
            roblox_detector._is_roblox_window_match(r"C:\Program Files\Google\Chrome\chrome.exe", 123)
        )

        with (
            mock.patch.object(roblox_detector.user32, "IsWindowVisible", return_value=1),
            mock.patch.object(roblox_detector, "get_window_title", return_value="Roblox"),
        ):
            self.assertTrue(
                roblox_detector._is_roblox_window_match(r"C:\Program Files\WindowsApps\ROBLOX\Windows10Universal.exe", 999)
            )

        with (
            mock.patch.object(roblox_detector.user32, "IsWindowVisible", return_value=1),
            mock.patch.object(roblox_detector, "get_window_title", return_value="Calculator"),
        ):
            self.assertFalse(
                roblox_detector._is_roblox_window_match(r"C:\Windows\Windows10Universal.exe", 999)
            )

        with (
            mock.patch.object(roblox_detector, "is_roblox_foreground", return_value=True),
            mock.patch.object(roblox_detector, "is_roblox_process_running", return_value=True),
        ):
            self.assertEqual(roblox_detector.get_roblox_state(), RobloxState.FOREGROUND)

        with (
            mock.patch.object(roblox_detector, "is_roblox_foreground", return_value=False),
            mock.patch.object(roblox_detector, "is_roblox_process_running", return_value=True),
        ):
            self.assertEqual(roblox_detector.get_roblox_state(), RobloxState.BACKGROUND)

        with (
            mock.patch.object(roblox_detector, "is_roblox_foreground", return_value=False),
            mock.patch.object(roblox_detector, "is_roblox_process_running", return_value=False),
        ):
            self.assertEqual(roblox_detector.get_roblox_state(), RobloxState.NOT_RUNNING)

    def test_wait_pixel_rgb_tolerance_and_timeout(self) -> None:
        from core.pixel_trigger import evaluate_pixel_condition, rgb_matches
        from core.player import MacroPlayer

        self.assertTrue(rgb_matches((100, 150, 200), (110, 140, 215), tolerance=15))
        self.assertFalse(rgb_matches((100, 150, 200), (120, 150, 200), tolerance=15))
        self.assertTrue(evaluate_pixel_condition((100, 150, 200), (105, 148, 202), tolerance=10, condition="match"))
        self.assertTrue(evaluate_pixel_condition((10, 10, 10), (200, 200, 200), tolerance=15, condition="mismatch"))
        self.assertFalse(evaluate_pixel_condition((100, 150, 200), (105, 148, 202), tolerance=10, condition="mismatch"))

        player = MacroPlayer()
        after_steps: list[str] = []
        steps = [
            {
                "type": "wait_pixel",
                "x": 10,
                "y": 20,
                "rgb": [255, 0, 0],
                "tolerance": 15,
                "condition": "match",
                "timeout_sec": 0.2,
                "on_timeout": "stop",
                "delay": 0.0,
            },
            {"type": "key_down", "key": "w", "scan_code": 0x11, "extended": False, "delay": 0.0},
        ]
        with (
            mock.patch("core.pixel_trigger.get_pixel_rgb", return_value=(0, 0, 0)),
            mock.patch("core.win_input.key_down", side_effect=lambda **_kw: after_steps.append("w") or True),
        ):
            player.start(steps=steps, loops=1, require_roblox=False)
            if player._thread is not None:
                player._thread.join(timeout=2.0)
            self.assertEqual(after_steps, [])

    def test_reconnect_watchdog_url_and_banner(self) -> None:
        from backend.reconnect_watchdog import (
            DISCONNECT_BANNER_RGB,
            build_roblox_launch_url,
            is_disconnect_banner_visible,
        )

        self.assertEqual(
            build_roblox_launch_url("2753915549"),
            "roblox://experiences/start?placeId=2753915549",
        )
        self.assertEqual(
            build_roblox_launch_url("2753915549", "abc123XYZ"),
            "roblox://experiences/start?placeId=2753915549&linkCode=abc123XYZ",
        )
        self.assertEqual(
            build_roblox_launch_url(
                "2753915549",
                "https://www.roblox.com/games/2753915549/Blox-Fruits?privateServerLinkCode=VIP_999",
            ),
            "roblox://experiences/start?placeId=2753915549&linkCode=VIP_999",
        )
        with self.assertRaises(ValueError):
            build_roblox_launch_url("not_a_number")

        with (
            mock.patch("core.roblox_detector.get_roblox_window_rect", return_value=(0, 0, 800, 600)),
            mock.patch("core.pixel_trigger.sample_region_pixels", return_value=[DISCONNECT_BANNER_RGB] * 5),
        ):
            self.assertTrue(is_disconnect_banner_visible())

        with (
            mock.patch("core.roblox_detector.get_roblox_window_rect", return_value=(0, 0, 800, 600)),
            mock.patch("core.pixel_trigger.sample_region_pixels", return_value=[(255, 255, 255)] * 5),
        ):
            self.assertFalse(is_disconnect_banner_visible())

    def test_autoclicker_spam_hold_and_release(self) -> None:
        from core.autoclicker import ACTION_HOLD, ACTION_SPAM, AutoClickerWorker

        events: list[str] = []
        worker = AutoClickerWorker()

        with (
            mock.patch("core.win_input.mouse_down", side_effect=lambda button="left": events.append(f"md:{button}") or True),
            mock.patch("core.win_input.mouse_up", side_effect=lambda button="left": events.append(f"mu:{button}") or True),
        ):
            self.assertTrue(worker.start(target="left", action_mode=ACTION_HOLD, require_roblox=False))
            import time
            time.sleep(0.08)
            worker.stop(wait=True, timeout=1.5)
            self.assertFalse(worker.is_running)
            self.assertIn("md:left", events)
            self.assertIn("mu:left", events)

        events.clear()
        with (
            mock.patch("core.win_input.key_down", side_effect=lambda key_name=None, **_kw: events.append(f"kd:{key_name}") or True),
            mock.patch("core.win_input.key_up", side_effect=lambda key_name=None, **_kw: events.append(f"ku:{key_name}") or True),
        ):
            self.assertTrue(
                worker.start(target="e", action_mode=ACTION_SPAM, min_ms=15, max_ms=25, require_roblox=False)
            )
            import time
            time.sleep(0.08)
            worker.stop(wait=True, timeout=1.5)
            self.assertFalse(worker.is_running)
            self.assertIn("kd:e", events)
            self.assertIn("ku:e", events)

    def test_v110_log_watcher_x1_x2_and_profile_export_import(self) -> None:
        from types import SimpleNamespace
        from backend.hotkeys import GlobalHotkeyService
        from backend.reconnect_watchdog import RobloxLogWatcher
        from backend.service import MacroSuiteService
        from core.autoclicker import AutoClickerWorker
        from core.config_manager import ConfigManager
        from core.profile_manager import ProfileManager

        # 1. RobloxLogWatcher incremental disconnect detection
        with tempfile.TemporaryDirectory() as tmp:
            logs_dir = Path(tmp) / "logs"
            logs_dir.mkdir()
            log_file = logs_dir / "client_01.log"
            log_file.write_text("2026-11-29 Joining game\n", encoding="utf-8")

            watcher = RobloxLogWatcher(logs_dir=logs_dir)
            self.assertIsNone(watcher.poll_disconnect_reason())  # initial seek to EOF

            with log_file.open("a", encoding="utf-8") as fh:
                fh.write("2026-11-29 Error: Connection lost (Error code: 277)\n")
            reason = watcher.poll_disconnect_reason()
            self.assertIsNotNone(reason)
            self.assertIn("Connection lost", str(reason))

            # Subsequent reconnect resets disconnect state
            with log_file.open("a", encoding="utf-8") as fh:
                fh.write("2026-11-29 Joining game\n")
            self.assertIsNone(watcher.poll_disconnect_reason())

        # 2. X1/X2 autoclicker target validation
        self.assertTrue(AutoClickerWorker.is_valid_target("x1"))
        self.assertTrue(AutoClickerWorker.is_valid_target("x2"))

        # 3. vk-fallback for Cyrillic layout in GlobalHotkeyService
        fake_cyrillic_q = SimpleNamespace(char="й", vk=81)
        self.assertEqual(GlobalHotkeyService._pynput_key_to_token(fake_cyrillic_q), "q")

        # 4. Profile export/import, move_steps, duplicate_steps, update_step
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            svc = MacroSuiteService(
                config_manager=ConfigManager(base / "config.json"),
                profile_manager=ProfileManager(base / "profiles"),
            )
            svc.create_profile("src")
            svc.steps = [
                {"type": "wait", "delay": 0.1},
                {"type": "key_down", "key": "w", "delay": 0.2},
            ]
            svc.save_current_profile()
            export_path = base / "exported" / "shared.json"
            svc.export_profile(export_path)
            self.assertTrue(export_path.is_file())

            imported_name = svc.import_profile(export_path)
            self.assertEqual(imported_name, "src_2")
            self.assertEqual(len(svc.steps), 2)

            duped = svc.duplicate_steps([0, 1])
            self.assertEqual(duped, [2, 3])
            self.assertEqual(len(svc.steps), 4)

            moved = svc.move_steps([2, 3], -1)
            self.assertEqual(moved, [1, 2])
            self.assertTrue(svc.update_step(0, {"type": "wait", "delay": 0.75}))
            self.assertEqual(svc.steps[0]["delay"], 0.75)

    def test_mouse_bezier_math_residual_and_budget(self) -> None:
        import random
        from core.mouse_bezier import (
            ResidualAccumulator,
            allocate_move_budget,
            create_bezier_curve,
            minimum_jerk,
        )

        # 1. Minimum-jerk boundary, symmetry, monotonicity, and bell-shaped velocity
        self.assertEqual(minimum_jerk(-0.2), 0.0)
        self.assertEqual(minimum_jerk(0.0), 0.0)
        self.assertAlmostEqual(minimum_jerk(0.5), 0.5, places=9)
        self.assertEqual(minimum_jerk(1.0), 1.0)
        self.assertEqual(minimum_jerk(1.5), 1.0)

        samples = [minimum_jerk(i / 20.0) for i in range(21)]
        deltas = [samples[i + 1] - samples[i] for i in range(20)]
        self.assertTrue(all(d >= 0.0 for d in deltas))
        self.assertGreater(deltas[9], deltas[0] * 4.0)
        self.assertGreater(deltas[10], deltas[-1] * 4.0)

        # 2. Curve endpoints and residual accumulator exact sum
        rng = random.Random(42)
        for sx, sy, ex, ey in [(100, 200, 950, 640), (800, 700, 120, 150), (0, 0, -317, 211)]:
            curve = create_bezier_curve(sx, sy, ex, ey, curvature=0.2, max_offset=120.0, rng=rng)
            p_start = curve.evaluate_eased(0.0)
            p_end = curve.evaluate_eased(1.0)
            self.assertEqual(p_start, (float(sx), float(sy)))
            self.assertEqual(p_end, (float(ex), float(ey)))

            acc = ResidualAccumulator(float(sx), float(sy))
            sum_dx = 0
            sum_dy = 0
            for step in range(1, 61):
                bx, by = curve.evaluate_eased(step / 60.0)
                dx_i, dy_i = acc.step_to(bx, by)
                sum_dx += dx_i
                sum_dy += dy_i
            self.assertEqual((sum_dx, sum_dy), (ex - sx, ey - sy))

        # 3. Budget allocation & Fast-Path Bypass
        pre_short, dur_short = allocate_move_budget(0.5, 5.0)
        self.assertEqual((pre_short, dur_short), (0.5, 0.0))

        pre_fast, dur_fast = allocate_move_budget(0.015, 300.0)
        self.assertEqual((pre_fast, dur_fast), (0.015, 0.0))

        pre_ok, dur_ok = allocate_move_budget(0.4, 500.0, speed=1.0)
        self.assertGreater(dur_ok, 0.025)
        self.assertAlmostEqual(pre_ok + dur_ok, 0.4, places=9)

    def test_smooth_mouse_profile_persistence_and_player(self) -> None:
        from backend.service import MacroSuiteService
        from core.config_manager import ConfigManager
        from core.player import MacroPlayer
        from core.profile_manager import ProfileManager

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            svc = MacroSuiteService(
                config_manager=ConfigManager(tmp_path / "config.json"),
                profile_manager=ProfileManager(tmp_path / "profiles"),
            )
            svc.steps = [{"type": "mouse_move", "x": 500, "y": 400, "delay": 0.25}]
            svc.update_macro_settings(smooth_mouse=True)
            svc.create_profile("smooth_prof")

            loaded = svc.load_profile("smooth_prof")
            self.assertTrue(loaded["settings"]["smooth_mouse"])
            self.assertEqual(loaded["steps"], [{"type": "mouse_move", "x": 500, "y": 400, "delay": 0.25}])

            # Legacy profile without smooth_mouse resets it to False
            svc.profile_manager.save_profile("legacy_prof", [{"type": "wait", "delay": 0.1}], {"loops": 1})
            legacy_loaded = svc.load_profile("legacy_prof")
            self.assertNotIn("smooth_mouse", legacy_loaded["settings"])
            self.assertFalse(svc.macro_settings["smooth_mouse"])

        calls: list[tuple[str, object]] = []
        player = MacroPlayer()
        steps = [
            {"type": "mouse_move", "x": 500, "y": 500, "delay": 0.20},
            {"type": "mouse_move", "x": 502, "y": 501, "delay": 0.01},  # fast-path bypass
            {"type": "mouse_move_rel", "dx": 180, "dy": -90, "delay": 0.20},
            {"type": "mouse_down", "button": "left", "x": 700, "y": 300, "delay": 0.20},
        ]
        with (
            mock.patch("core.win_input.get_cursor_pos", return_value=(100, 100)),
            mock.patch(
                "core.win_input.move_mouse_bezier",
                side_effect=lambda x, y, dur, **_kw: calls.append(("bezier_abs", (x, y, round(dur, 3)))) or True,
            ),
            mock.patch(
                "core.win_input.move_mouse_relative_bezier",
                side_effect=lambda dx, dy, dur, **_kw: calls.append(("bezier_rel", (dx, dy, round(dur, 3)))) or True,
            ),
            mock.patch(
                "core.win_input.move_mouse",
                side_effect=lambda x, y: calls.append(("direct_abs", (x, y))) or True,
            ),
            mock.patch(
                "core.win_input.mouse_down",
                side_effect=lambda btn, x=None, y=None: calls.append(("mouse_down", (btn, x, y))) or True,
            ),
            mock.patch("core.win_input.mouse_up", return_value=True),
        ):
            started = player.start(
                steps=steps,
                loops=1,
                speed=1.0,
                randomize_timing=False,
                require_roblox=False,
                smooth_mouse=True,
            )
            self.assertTrue(started)
            if player._thread is not None:
                player._thread.join(timeout=3.0)

        self.assertEqual(calls[0][0], "bezier_abs")
        self.assertEqual(calls[0][1][:2], (500, 500))
        self.assertEqual(calls[1], ("direct_abs", (502, 501)))
        self.assertEqual(calls[2][0], "bezier_rel")
        self.assertEqual(calls[2][1][:2], (180, -90))
        self.assertEqual(calls[3][0], "bezier_abs")
        self.assertEqual(calls[3][1][:2], (700, 300))
        self.assertEqual(calls[4], ("mouse_down", ("left", None, None)))

    def test_i18n_translations_and_live_switching(self) -> None:
        from PySide6.QtCore import QLocale
        from backend.service import MacroSuiteService
        from core.config_manager import ConfigManager
        from core.i18n import (
            TRANSLATIONS,
            detect_system_language,
            get_language,
            language_changed,
            set_language,
            tr,
        )
        from core.profile_manager import ProfileManager

        ru_keys = set(TRANSLATIONS["ru"].keys())
        en_keys = set(TRANSLATIONS["en"].keys())
        self.assertEqual(ru_keys, en_keys, "RU and EN translation key sets must match 100%")
        for lang_code, table in TRANSLATIONS.items():
            for key, val in table.items():
                self.assertIsInstance(val, str, f"{lang_code}.{key} must be str")
                self.assertTrue(val.strip(), f"{lang_code}.{key} must not be empty")

        with mock.patch.object(QLocale, "system", return_value=QLocale("ru_RU")):
            self.assertEqual(detect_system_language(), "ru")
        with mock.patch.object(QLocale, "system", return_value=QLocale("en_US")):
            self.assertEqual(detect_system_language(), "en")
        with mock.patch.object(QLocale, "system", return_value=QLocale("de_DE")):
            self.assertEqual(detect_system_language(), "en")

        seen_signals: list[str] = []
        language_changed.connect(seen_signals.append)
        try:
            set_language("ru")
            self.assertEqual(get_language(), "ru")
            self.assertEqual(tr("status.idle"), "Ожидание")

            set_language("en")
            self.assertEqual(get_language(), "en")
            self.assertEqual(tr("status.idle"), "Idle")
            self.assertEqual(tr("status.roblox_not_found"), "Roblox not found")
            self.assertIn("en", seen_signals)
        finally:
            language_changed.disconnect(seen_signals.append)

        # Config persistence roundtrip via MacroSuiteService
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            cm = ConfigManager(tmp_path / "config.json")
            pm = ProfileManager(tmp_path / "profiles")
            svc = MacroSuiteService(config_manager=cm, profile_manager=pm)
            svc.update_app_setting("language", "en")
            self.assertEqual(cm.load_app()["language"], "en")

            set_language("ru")
            svc2 = MacroSuiteService(config_manager=cm, profile_manager=pm)
            self.assertEqual(get_language(), "en")
            self.assertEqual(svc2.app_config["language"], "en")

    def test_language_switch_does_not_trigger_pixel_picker_or_actions(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        from backend.qt_bridge import BackendController
        from backend.service import MacroSuiteService
        from core.config_manager import ConfigManager
        from core.i18n import set_language
        from core.profile_manager import ProfileManager
        from ui.app import RobloxMacroApp

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            cm = ConfigManager(tmp_path / "config.json")
            cm.save_app({"language": "ru"})
            pm = ProfileManager(tmp_path / "profiles")
            service = MacroSuiteService(config_manager=cm, profile_manager=pm)
            controller = BackendController(service=service)
            with (
                mock.patch.object(service, "start_hotkeys"),
                mock.patch.object(controller._monitor, "start"),
            ):
                win = RobloxMacroApp(controller=controller)
                with (
                    mock.patch.object(win.manual_overlay._picker, "start_picking") as pick_mock,
                    mock.patch.object(win.manual_overlay, "_start_pixel_picker") as slot_mock,
                    mock.patch.object(service, "toggle_recording") as rec_mock,
                    mock.patch.object(service, "start_playback") as play_mock,
                    mock.patch.object(service, "toggle_anti_afk") as afk_mock,
                    mock.patch.object(service, "start_autoclicker") as clk_mock,
                ):
                    set_language("en")
                    app.processEvents()
                    set_language("ru")
                    app.processEvents()
                    win.settings_tab.btn_lang_en.click()
                    app.processEvents()
                    win.settings_tab.btn_lang_ru.click()
                    app.processEvents()

                    pick_mock.assert_not_called()
                    slot_mock.assert_not_called()
                    rec_mock.assert_not_called()
                    play_mock.assert_not_called()
                    afk_mock.assert_not_called()
                    clk_mock.assert_not_called()
                    self.assertFalse(win.manual_overlay._picker.isVisible())
                win.quit_application()
                app.processEvents()

    def test_window_client_rect_and_relative_coordinate_conversion(self) -> None:
        from core import roblox_detector

        def fake_get_client_rect(_hwnd: int, rect_ptr: object) -> int:
            rect = ctypes.cast(rect_ptr, ctypes.POINTER(roblox_detector.RECT)).contents
            rect.left = 0
            rect.top = 0
            rect.right = 1920
            rect.bottom = 1080
            return 1

        def fake_client_to_screen(_hwnd: int, pt_ptr: object) -> int:
            pt = ctypes.cast(pt_ptr, ctypes.POINTER(ctypes.wintypes.POINT)).contents
            pt.x += 100
            pt.y += 50
            return 1

        with (
            mock.patch.object(roblox_detector, "find_roblox_window", return_value=12345),
            mock.patch.object(roblox_detector.user32, "IsIconic", return_value=0),
            mock.patch.object(roblox_detector.user32, "GetClientRect", side_effect=fake_get_client_rect),
            mock.patch.object(roblox_detector.user32, "ClientToScreen", side_effect=fake_client_to_screen),
        ):
            self.assertEqual(roblox_detector.get_roblox_client_rect(), (100, 50, 2020, 1130))

        with (
            mock.patch.object(roblox_detector, "find_roblox_window", return_value=12345),
            mock.patch.object(roblox_detector.user32, "IsIconic", return_value=1),
        ):
            self.assertIsNone(roblox_detector.get_roblox_client_rect())

        # Round-trip & cross-resolution scaling: 1920x1080 -> shifted 1280x720
        rect_1080p = (0, 0, 1920, 1080)
        rect_720p_shifted = (200, 120, 1480, 840)

        rel_center = roblox_detector.screen_to_window_rel(960, 540, rect_1080p)
        self.assertEqual(rel_center, (0.5, 0.5))
        self.assertEqual(roblox_detector.window_rel_to_screen(*rel_center, rect_720p_shifted), (840, 480))

        rel_quarter = roblox_detector.screen_to_window_rel(480, 270, rect_1080p)
        self.assertEqual(rel_quarter, (0.25, 0.25))
        self.assertEqual(roblox_detector.window_rel_to_screen(*rel_quarter, rect_720p_shifted), (520, 300))

        rel_custom = roblox_detector.screen_to_window_rel(1000, 600, rect_1080p)
        self.assertEqual(rel_custom, (round(1000 / 1920, 5), round(600 / 1080, 5)))
        self.assertEqual(roblox_detector.window_rel_to_screen(*rel_custom, rect_1080p), (1000, 600))
        self.assertEqual(roblox_detector.window_rel_to_screen(*rel_custom, rect_720p_shifted), (867, 520))

        with self.assertRaises(ValueError):
            roblox_detector.screen_to_window_rel(10, 10, (0, 0, 0, 100))
        with self.assertRaises(ValueError):
            roblox_detector.window_rel_to_screen(0.5, 0.5, (10, 10, 10, 10))

    def test_recorder_and_legacy_profile_coord_mode_compatibility(self) -> None:
        import json
        from backend.service import format_step_params
        from core import roblox_detector
        from core.player import MacroPlayer
        from core.profile_manager import ProfileManager
        from core.recorder import MacroRecorder

        rec = MacroRecorder(move_sample_interval=0.0, move_min_distance=4, relative_mouse_mode=False)
        with rec._lock:
            rec._recording = True

        from pynput import mouse as pynput_mouse

        with mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=(100, 50, 1100, 850)):
            rec._on_mouse_move(600, 450)  # inside: (0.5, 0.5)
            rec._on_mouse_move(50, 20)    # outside client area
            rec._on_mouse_click(350, 250, pynput_mouse.Button.left, True)
            rec._on_mouse_scroll(350, 250, 0, -1)

        steps = rec.stop()
        in_move = steps[0]
        self.assertEqual(in_move["coord_mode"], "window_rel")
        self.assertEqual((in_move["rel_x"], in_move["rel_y"]), (0.5, 0.5))
        self.assertEqual((in_move["x"], in_move["y"]), (600, 450))
        self.assertIn("[Win]", format_step_params(in_move))

        out_move = steps[1]
        self.assertEqual(out_move["coord_mode"], "screen_abs")
        self.assertEqual((out_move["x"], out_move["y"]), (50, 20))
        self.assertNotIn("rel_x", out_move)

        in_click = steps[2]
        self.assertEqual(in_click["coord_mode"], "window_rel")
        self.assertEqual((in_click["rel_x"], in_click["rel_y"]), (0.25, 0.25))
        self.assertIn("[Win]", format_step_params(in_click))

        in_scroll = steps[3]
        self.assertEqual(in_scroll["coord_mode"], "window_rel")
        self.assertIn("[Win]", format_step_params(in_scroll))

        # Backward compatibility with v1.3.0 JSON profile lacking coord_mode
        with tempfile.TemporaryDirectory() as tmp_dir:
            pm = ProfileManager(Path(tmp_dir) / "profiles")
            legacy_payload = {
                "name": "legacy_v130",
                "version": 1,
                "settings": {"loops": 1, "speed": 1.0},
                "steps": [
                    {"type": "mouse_move", "x": 420, "y": 310, "delay": 0.05},
                    {"type": "mouse_down", "button": "left", "x": 420, "y": 310, "delay": 0.05},
                    {"type": "wait_pixel", "x": 15, "y": 25, "rgb": [10, 20, 30], "delay": 0.0},
                ],
            }
            (pm.profiles_dir / "legacy_v130.json").write_text(json.dumps(legacy_payload), encoding="utf-8")
            loaded = pm.load_profile("legacy_v130")
            for st in loaded["steps"]:
                self.assertEqual(roblox_detector.get_step_coord_mode(st), "screen_abs")
                self.assertEqual(pm.get_step_coord_mode(st), "screen_abs")
                self.assertNotIn("[Win]", format_step_params(st))

            calls: list[tuple[str, object]] = []
            player = MacroPlayer()
            with (
                mock.patch("core.win_input.move_mouse", side_effect=lambda x, y: calls.append(("move", (x, y))) or True),
                mock.patch("core.win_input.mouse_down", side_effect=lambda b, x=None, y=None: calls.append(("down", (b, x, y))) or True),
                mock.patch("core.pixel_trigger.get_pixel_rgb", return_value=(10, 20, 30)),
            ):
                player.start(steps=loaded["steps"], loops=1, randomize_timing=False, require_roblox=False, smooth_mouse=False)
                if player._thread is not None:
                    player._thread.join(timeout=2.0)
            self.assertEqual(calls, [("move", (420, 310)), ("down", ("left", 420, 310))])

    def test_player_window_rel_recalculation_and_fallback(self) -> None:
        from core.player import MacroPlayer

        bezier_targets: list[tuple[int, int]] = []
        click_calls: list[tuple[str, object, object]] = []
        statuses: list[str] = []

        player = MacroPlayer(on_status=statuses.append)
        steps = [
            {
                "type": "mouse_move",
                "coord_mode": "window_rel",
                "rel_x": 0.5,
                "rel_y": 0.5,
                "x": 960,
                "y": 540,
                "delay": 0.25,
            },
            {
                "type": "mouse_down",
                "button": "left",
                "coord_mode": "window_rel",
                "rel_x": 0.25,
                "rel_y": 0.75,
                "x": 480,
                "y": 810,
                "delay": 0.25,
            },
        ]

        # Roblox window moved & resized to 1280x720 at (200, 100)
        with (
            mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=(200, 100, 1480, 820)),
            mock.patch("core.win_input.get_cursor_pos", return_value=(0, 0)),
            mock.patch(
                "core.win_input.move_mouse_bezier",
                side_effect=lambda x, y, _dur, **_kw: bezier_targets.append((x, y)) or True,
            ),
            mock.patch(
                "core.win_input.mouse_down",
                side_effect=lambda btn, x=None, y=None: click_calls.append((btn, x, y)) or True,
            ),
            mock.patch("core.win_input.mouse_up", return_value=True),
        ):
            self.assertTrue(
                player.start(steps=steps, loops=1, randomize_timing=False, require_roblox=False, smooth_mouse=True)
            )
            if player._thread is not None:
                player._thread.join(timeout=3.0)

        self.assertEqual(bezier_targets, [(840, 460), (520, 640)])
        self.assertEqual(click_calls, [("left", None, None)])

        # Fallback to stored (x, y) with warning status when window unavailable and require_roblox=False
        direct_moves: list[tuple[int, int]] = []
        statuses.clear()
        with (
            mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=None),
            mock.patch("core.win_input.move_mouse", side_effect=lambda x, y: direct_moves.append((x, y)) or True),
            mock.patch("core.win_input.mouse_down", return_value=True),
            mock.patch("core.win_input.mouse_up", return_value=True),
        ):
            self.assertTrue(
                player.start(steps=steps, loops=1, randomize_timing=False, require_roblox=False, smooth_mouse=False)
            )
            if player._thread is not None:
                player._thread.join(timeout=2.0)

        self.assertEqual(direct_moves, [(960, 540)])
        self.assertTrue(any("960" in msg and "540" in msg for msg in statuses))

        # Pause when require_roblox=True and window rect unavailable, then resume when available
        paused_targets: list[tuple[int, int]] = []
        statuses.clear()
        rect_seq = [None, None, (100, 100, 500, 500)]

        def next_rect() -> tuple[int, int, int, int] | None:
            return rect_seq.pop(0) if rect_seq else (100, 100, 500, 500)

        with (
            mock.patch("core.win_input.is_roblox_active", return_value=True),
            mock.patch("core.roblox_detector.get_roblox_client_rect", side_effect=next_rect),
            mock.patch("core.win_input.move_mouse", side_effect=lambda x, y: paused_targets.append((x, y)) or True),
        ):
            self.assertTrue(
                player.start(
                    steps=[steps[0]],
                    loops=1,
                    randomize_timing=False,
                    require_roblox=True,
                    smooth_mouse=False,
                )
            )
            if player._thread is not None:
                player._thread.join(timeout=3.0)
        self.assertEqual(paused_targets, [(300, 300)])

    def test_manual_step_overlay_eyedropper_and_coord_edit(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication, QWidget
        from ui.widgets import ManualStepOverlay

        _app = QApplication.instance() or QApplication([])
        host = QWidget()
        host.resize(400, 560)
        overlay = ManualStepOverlay(host)
        submitted: list[list[dict[str, object]]] = []

        # Eyedropper inside Roblox window -> window_rel
        overlay.open_dialog(lambda st: submitted.append(st))
        overlay._type_combo.setCurrentIndex(overlay._type_combo.findData("wait_pixel"))
        with mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=(100, 50, 1100, 850)):
            overlay._on_pixel_picked(600, 450, 10, 20, 30)
            self.assertEqual(overlay._px_mode_combo.currentData(), "window_rel")
            self.assertAlmostEqual(overlay._px_rel_x_spin.value(), 50.0, places=3)
            self.assertAlmostEqual(overlay._px_rel_y_spin.value(), 50.0, places=3)
            overlay._accept()

        self.assertEqual(len(submitted), 1)
        px_step = submitted[0][0]
        self.assertEqual(px_step["type"], "wait_pixel")
        self.assertEqual(px_step["coord_mode"], "window_rel")
        self.assertEqual((px_step["rel_x"], px_step["rel_y"]), (0.5, 0.5))
        self.assertEqual((px_step["x"], px_step["y"]), (600, 450))

        # Editing a window_rel mouse_move step recalculates fallback x, y when window present
        submitted.clear()
        overlay.open_edit_dialog(
            {"type": "mouse_move", "coord_mode": "window_rel", "rel_x": 0.5, "rel_y": 0.5, "x": 600, "y": 450, "delay": 0.2},
            lambda st: submitted.append(st),
        )
        overlay._rel_x_spin.setValue(25.0)
        overlay._rel_y_spin.setValue(75.0)
        with mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=(0, 0, 1280, 720)):
            overlay._accept()

        edited = submitted[0][0]
        self.assertEqual(edited["coord_mode"], "window_rel")
        self.assertEqual((edited["rel_x"], edited["rel_y"]), (0.25, 0.75))
        self.assertEqual((edited["x"], edited["y"]), (320, 540))
        overlay.close_overlay()
        host.close()

    def test_parse_roblox_launch_uri_and_share_detection(self) -> None:
        from core.roblox_uri import is_roblox_share_url, parse_roblox_launch_uri

        # Web URL with privateServerLinkCode
        self.assertEqual(
            parse_roblox_launch_uri(
                "https://www.roblox.com/games/2753915549/Blox-Fruits?privateServerLinkCode=VIP_987-ab"
            ),
            "roblox://placeId=2753915549&linkCode=VIP_987-ab",
        )
        # Web URL without privateServerLinkCode, including localized path & no scheme
        self.assertEqual(
            parse_roblox_launch_uri("https://www.roblox.com/games/2753915549/Blox-Fruits"),
            "roblox://placeId=2753915549",
        )
        self.assertEqual(
            parse_roblox_launch_uri("www.roblox.com/ru/games/155615604/Prison-Life?foo=bar"),
            "roblox://placeId=155615604",
        )
        # Direct roblox:// URI forms normalized
        self.assertEqual(
            parse_roblox_launch_uri("roblox://placeId=2753915549&linkCode=abc123"),
            "roblox://placeId=2753915549&linkCode=abc123",
        )
        self.assertEqual(
            parse_roblox_launch_uri("roblox://experiences/start?placeid=2753915549&privateServerLinkCode=XYZ"),
            "roblox://placeId=2753915549&linkCode=XYZ",
        )
        self.assertEqual(
            parse_roblox_launch_uri("roblox://placeId=2753915549"),
            "roblox://placeId=2753915549",
        )
        # Empty, invalid, and short share URLs
        self.assertIsNone(parse_roblox_launch_uri(""))
        self.assertIsNone(parse_roblox_launch_uri("   "))
        self.assertIsNone(parse_roblox_launch_uri("https://example.com/games/12345"))
        self.assertIsNone(parse_roblox_launch_uri("https://www.roblox.com/home"))
        self.assertIsNone(parse_roblox_launch_uri("roblox://placeId=notdigits"))
        share_url = "https://www.roblox.com/share?code=f01a2b3c4d&type=Server"
        self.assertIsNone(parse_roblox_launch_uri(share_url))
        self.assertTrue(is_roblox_share_url(share_url))
        self.assertTrue(is_roblox_share_url("roblox.com/share?code=abc123"))
        self.assertFalse(is_roblox_share_url("https://www.roblox.com/games/2753915549/Game"))

    def test_watchdog_vip_relaunch_crash_resume_and_rate_limit(self) -> None:
        from backend.reconnect_watchdog import ReconnectWatchdog, RobloxLogWatcher
        from backend.service import MacroSuiteService
        from core.config_manager import ConfigManager
        from core.profile_manager import ProfileManager
        from core.roblox_detector import RobloxState

        # 1. Log watcher recognizes Error 279 and 529
        with tempfile.TemporaryDirectory() as tmp:
            logs_dir = Path(tmp) / "logs"
            logs_dir.mkdir()
            log_file = logs_dir / "client_02.log"
            log_file.write_text("2026-11-30 Joining game\n", encoding="utf-8")
            lw = RobloxLogWatcher(logs_dir=logs_dir)
            self.assertIsNone(lw.poll_disconnect_reason())
            with log_file.open("a", encoding="utf-8") as fh:
                fh.write("2026-11-30 Error code: 279 Connection failed\n")
            self.assertIn("279", str(lw.poll_disconnect_reason()))
            with log_file.open("a", encoding="utf-8") as fh:
                fh.write("2026-11-30 Error code: 529 HTTP service unavailable\n")
            self.assertIn("529", str(lw.poll_disconnect_reason()))

        # 2. ConfigManager persists vip_server_url, auto_relaunch_enabled, relaunch_load_delay
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            cm = ConfigManager(tmp_path / "config.json")
            pm = ProfileManager(tmp_path / "profiles")
            cm.save_reconnect(
                {
                    "enabled": True,
                    "vip_server_url": "https://www.roblox.com/games/2753915549/Blox-Fruits?privateServerLinkCode=VIP77",
                    "auto_relaunch_enabled": True,
                    "relaunch_load_delay": 25,
                    "auto_start_afk": False,
                    "auto_start_macro": False,
                    "soft_reconnect": True,
                }
            )
            loaded_wd = cm.load()["reconnect"]
            self.assertTrue(loaded_wd["auto_relaunch_enabled"])
            self.assertEqual(loaded_wd["relaunch_load_delay"], 25)
            self.assertIn("privateServerLinkCode=VIP77", loaded_wd["vip_server_url"])
            self.assertEqual(ConfigManager.sanitize_reconnect({"relaunch_load_delay": 1})["relaunch_load_delay"], 5)
            self.assertEqual(ConfigManager.sanitize_reconnect({"relaunch_load_delay": 999})["relaunch_load_delay"], 120)

            # 3. Scenario 1: Disconnect with VIP URL skips soft-click, terminates process, launches roblox://,
            # waits for get_roblox_client_rect() and load delay, and resumes BOTH MacroPlayer & Anti-AFK
            svc = MacroSuiteService(config_manager=cm, profile_manager=pm)
            svc.steps = [{"type": "wait", "delay": 0.05}]
            svc.reconnect_config["relaunch_load_delay"] = 0  # speed up test
            svc.watchdog = ReconnectWatchdog(
                get_config=lambda: dict(svc.reconnect_config),
                get_inactivity_elapsed=svc.get_inactivity_elapsed,
                on_status=svc._emit_status,
                on_toast=svc._emit_toast,
                on_before_relaunch=svc._handle_watchdog_before_relaunch,
                on_reconnected=svc._handle_watchdog_reconnected,
                launch_cooldown_sec=30.0,
                crash_relaunch_delay_sec=0.01,
                max_relaunch_attempts=3,
                window_wait_timeout_sec=2.0,
                poll_interval_sec=0.05,
            )

            launched_uris: list[str] = []
            resumed: list[str] = []
            with (
                mock.patch.object(type(svc.player), "is_playing", new_callable=mock.PropertyMock, side_effect=[True, False]),
                mock.patch.object(type(svc.anti_afk), "is_running", new_callable=mock.PropertyMock, side_effect=[True, False]),
                mock.patch.object(svc.player, "request_stop", return_value=None),
                mock.patch.object(svc.anti_afk, "request_stop", return_value=None),
                mock.patch.object(svc, "toggle_anti_afk", side_effect=lambda: resumed.append("afk") or True),
                mock.patch.object(svc, "start_playback", side_effect=lambda: resumed.append("macro") or True),
                mock.patch.object(svc.watchdog, "_try_soft_reconnect_click") as soft_mock,
                mock.patch("core.roblox_detector.terminate_roblox_processes", return_value=1) as term_mock,
                mock.patch("backend.reconnect_watchdog.os.startfile", side_effect=lambda uri: launched_uris.append(uri), create=True),
                mock.patch("core.roblox_detector.get_roblox_state", return_value=RobloxState.FOREGROUND),
                mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=(0, 0, 1280, 720)),
                mock.patch("backend.reconnect_watchdog.is_disconnect_banner_visible", return_value=False),
                mock.patch.object(svc.watchdog._log_watcher, "poll_disconnect_reason", return_value=None),
            ):
                svc.watchdog._perform_reconnect(
                    svc.reconnect_config,
                    "разрыв в логе Roblox (Error code: 277)",
                    allow_soft=True,
                    is_crash=False,
                )

            soft_mock.assert_not_called()
            term_mock.assert_called_once()
            self.assertEqual(launched_uris, ["roblox://placeId=2753915549&linkCode=VIP77"])
            self.assertEqual(resumed, ["afk", "macro"])

            # 4. Scenario 2: Silent crash (NOT_RUNNING -> FOREGROUND) relaunches without terminate_roblox_processes
            launched_uris.clear()
            resumed.clear()
            svc.watchdog._last_launch_ts = None
            state_seq = [RobloxState.NOT_RUNNING, RobloxState.FOREGROUND, RobloxState.FOREGROUND]
            with (
                mock.patch.object(type(svc.player), "is_playing", new_callable=mock.PropertyMock, return_value=False),
                mock.patch.object(type(svc.anti_afk), "is_running", new_callable=mock.PropertyMock, side_effect=[True, False]),
                mock.patch.object(svc.anti_afk, "request_stop", return_value=None),
                mock.patch.object(svc, "toggle_anti_afk", side_effect=lambda: resumed.append("afk") or True),
                mock.patch("core.roblox_detector.terminate_roblox_processes") as term_crash_mock,
                mock.patch("backend.reconnect_watchdog.os.startfile", side_effect=lambda uri: launched_uris.append(uri), create=True),
                mock.patch("core.roblox_detector.get_roblox_state", side_effect=lambda: state_seq.pop(0) if state_seq else RobloxState.FOREGROUND),
                mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=(100, 100, 900, 700)),
                mock.patch("backend.reconnect_watchdog.is_disconnect_banner_visible", return_value=False),
                mock.patch.object(svc.watchdog._log_watcher, "poll_disconnect_reason", return_value=None),
            ):
                svc.watchdog._perform_reconnect(
                    svc.reconnect_config,
                    "процесс Roblox закрыт",
                    allow_soft=False,
                    is_crash=True,
                )

            term_crash_mock.assert_not_called()
            self.assertEqual(launched_uris, ["roblox://placeId=2753915549&linkCode=VIP77"])
            self.assertEqual(resumed, ["afk"])

            # 5. Fallback to soft-click when vip_server_url is not set
            no_url_cfg = dict(svc.reconnect_config)
            no_url_cfg["vip_server_url"] = ""
            no_url_cfg["place_id"] = ""
            no_url_cfg["link_code"] = ""
            with (
                mock.patch.object(svc.watchdog, "_try_soft_reconnect_click", return_value=True) as soft_fb_mock,
                mock.patch("backend.reconnect_watchdog.os.startfile", create=True) as start_fb_mock,
            ):
                svc.watchdog._perform_reconnect(no_url_cfg, "banner", allow_soft=True, is_crash=False)
            soft_fb_mock.assert_called_once()
            start_fb_mock.assert_not_called()

            # 6. Anti-spam rate limit (30s cooldown) & consecutive attempt cap
            launched_uris.clear()
            svc.watchdog._last_launch_ts = None
            svc.watchdog.reset_attempt_limits()
            fake_clock = [100.0]

            def fake_monotonic() -> float:
                return fake_clock[0]

            def fake_wait(seconds: float) -> bool:
                fake_clock[0] += max(0.01, float(seconds))
                return False

            with (
                mock.patch("backend.reconnect_watchdog.time.monotonic", side_effect=fake_monotonic),
                mock.patch.object(svc.watchdog._recovery_event, "wait", side_effect=fake_wait),
                mock.patch("backend.reconnect_watchdog.os.startfile", side_effect=lambda uri: launched_uris.append(uri), create=True),
                mock.patch("core.roblox_detector.get_roblox_state", return_value=RobloxState.NOT_RUNNING),
                mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=None),
            ):
                # Attempt 1 succeeds at t=100, fails window check (no window)
                fake_clock[0] = 100.0
                svc.watchdog._window_wait_timeout_sec = 0.05
                svc.watchdog._perform_reconnect(svc.reconnect_config, "crash", is_crash=True)
                self.assertEqual(len(launched_uris), 1)

                # At t=110 (within 30s cooldown), blocked
                fake_clock[0] = 110.0
                svc.watchdog._perform_reconnect(svc.reconnect_config, "crash", is_crash=True)
                self.assertEqual(len(launched_uris), 1)

                # Attempts 2 & 3 at t=140 and t=180 hit max_relaunch_attempts=3
                fake_clock[0] = 140.0
                svc.watchdog._perform_reconnect(svc.reconnect_config, "crash", is_crash=True)
                fake_clock[0] = 180.0
                svc.watchdog._perform_reconnect(svc.reconnect_config, "crash", is_crash=True)
                self.assertEqual(len(launched_uris), 3)
                self.assertTrue(svc.watchdog._limit_reached)

                # Attempt 4 at t=220 is refused because limit was reached
                fake_clock[0] = 220.0
                svc.watchdog._perform_reconnect(svc.reconnect_config, "crash", is_crash=True)
                self.assertEqual(len(launched_uris), 3)

    def test_utilities_tab_vip_url_validation_and_geometry(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        from backend.qt_bridge import BackendController
        from backend.service import MacroSuiteService
        from core.config_manager import ConfigManager
        from core.profile_manager import ProfileManager
        from ui.app import RobloxMacroApp

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            cm = ConfigManager(tmp_path / "config.json")
            cm.save_app({"language": "ru"})
            pm = ProfileManager(tmp_path / "profiles")
            service = MacroSuiteService(config_manager=cm, profile_manager=pm)
            controller = BackendController(service=service)
            with (
                mock.patch.object(service, "start_hotkeys"),
                mock.patch.object(controller._monitor, "start"),
            ):
                win = RobloxMacroApp(controller=controller)
                win.show()
                win.carousel.switch_to(2, animate=False)
                app.processEvents()

                ut = win.utilities_tab
                self.assertEqual(ut.relaunch_delay_spin.minimum(), 5)
                self.assertEqual(ut.relaunch_delay_spin.maximum(), 120)
                self.assertEqual(ut.relaunch_delay_spin.value(), 20)

                # Short share link shows clear warning and stays inside 412x576
                ut.vip_url_edit.setText("https://www.roblox.com/share?code=abc123&type=Server")
                app.processEvents()
                self.assertTrue(ut.vip_url_hint_lbl.isVisible())
                self.assertEqual(ut.vip_url_edit.property("valid"), "false")
                self.assertIn("placeId", ut.vip_url_hint_lbl.text())
                self.assertLessEqual(ut.sizeHint().height(), 500)

                # Valid VIP URL clears warning and persists config
                ut.vip_url_edit.setText("https://www.roblox.com/games/2753915549/Blox-Fruits?privateServerLinkCode=VIP1")
                ut.wd_relaunch_switch.setChecked(True)
                ut.relaunch_delay_spin.setValue(35)
                ut._on_wd_settings_changed()
                app.processEvents()
                self.assertFalse(ut.vip_url_hint_lbl.isVisible())
                self.assertEqual(ut.vip_url_edit.property("valid"), "true")
                self.assertTrue(service.reconnect_config["auto_relaunch_enabled"])
                self.assertEqual(service.reconnect_config["relaunch_load_delay"], 35)
                self.assertEqual(cm.load()["reconnect"]["relaunch_load_delay"], 35)

                win.quit_application()
                app.processEvents()

    def test_vision_template_matching_accuracy_and_rejection(self) -> None:
        import numpy as np
        from PySide6.QtGui import QImage
        from core import vision

        rng = np.random.default_rng(123)
        frame = rng.integers(10, 230, (240, 320, 3), dtype=np.uint8)
        # Paint a distinct textured 32x24 template at (x=137, y=91)
        tx, ty, tw, th = 137, 91, 32, 24
        yy, xx = np.mgrid[0:th, 0:tw]
        tmpl = np.stack(
            [
                ((xx * 7 + yy * 3) % 256).astype(np.uint8),
                ((xx * 2 + yy * 9) % 256).astype(np.uint8),
                (((xx ^ yy) * 11) % 256).astype(np.uint8),
            ],
            axis=2,
        )
        frame[ty : ty + th, tx : tx + tw] = tmpl

        # Exact match with screen offset (200, 100)
        res = vision.find_template_in_frame(frame, tmpl, offset_x=200, offset_y=100, threshold=0.85)
        self.assertIsNotNone(res)
        assert res is not None
        cx, cy, conf = res
        self.assertEqual((cx, cy), (200 + tx + tw // 2, 100 + ty + th // 2))
        self.assertGreaterEqual(conf, 0.99)

        # Rejection of an unrelated template at high threshold
        unrelated = np.zeros((th, tw, 3), dtype=np.uint8)
        unrelated[:, : tw // 2, 0] = 255
        unrelated[:, tw // 2 :, 2] = 255
        self.assertIsNone(vision.find_template_in_frame(frame, unrelated, threshold=0.85))

        # Base64 <-> QImage <-> NumPy roundtrip
        b64 = vision.rgb_array_to_base64(tmpl)
        decoded_arr = vision.base64_to_rgb_array(b64)
        self.assertTrue(np.array_equal(tmpl, decoded_arr))

        # Oversized template clamping <= 300x300
        big_img = QImage(360, 240, QImage.Format.Format_RGB888)
        big_img.fill(0x224466)
        scaled_img, was_scaled = vision.clamp_qimage_size(big_img, max_size=vision.MAX_TEMPLATE_SIZE)
        self.assertTrue(was_scaled)
        self.assertLessEqual(scaled_img.width(), 300)
        self.assertLessEqual(scaled_img.height(), 300)
        self.assertEqual((scaled_img.width(), scaled_img.height()), (300, 200))

        # get_search_region prefers Roblox client rect, else primary monitor
        with mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=(50, 60, 850, 660)):
            self.assertEqual(vision.get_search_region(), (50, 60, 850, 660))

        fake_sct = mock.MagicMock()
        fake_sct.monitors = [
            {"left": 0, "top": 0, "width": 3840, "height": 1080},
            {"left": 0, "top": 0, "width": 1920, "height": 1080},
        ]
        with (
            mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=None),
            mock.patch("core.pixel_trigger._get_sct", return_value=fake_sct),
        ):
            self.assertEqual(vision.get_search_region(), (0, 0, 1920, 1080))

    def test_snipper_overlay_constraints_and_manual_step_image_ui(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QPoint, QRect, Qt
        from PySide6.QtGui import QImage, QKeyEvent
        from PySide6.QtWidgets import QApplication, QWidget
        from backend.service import format_step_params
        from ui.snipper import RegionSnipperOverlay
        from ui.widgets import ManualStepOverlay

        _app = QApplication.instance() or QApplication([])
        snipper = RegionSnipperOverlay()
        captured: list[QImage] = []
        scaled_events: list[tuple[int, int, int, int]] = []
        cancelled_calls: list[bool] = []
        snipper.regionCaptured.connect(captured.append)
        snipper.regionScaled.connect(lambda ow, oh, nw, nh: scaled_events.append((ow, oh, nw, nh)))
        snipper.cancelled.connect(lambda: cancelled_calls.append(True))

        frozen = QImage(800, 600, QImage.Format.Format_RGB888)
        frozen.fill(0x181A1F)
        snipper.start_snipping(frozen_image=frozen)
        snipper.resize(800, 600)

        # 1. Micro-selection < 8x8 px is blocked
        snipper._finalize_selection(QRect(10, 10, 5, 5))
        self.assertEqual(len(captured), 0)
        self.assertTrue(snipper._warning_text)

        # 2. Valid 32x24 selection emits exact crop
        snipper._finalize_selection(QRect(40, 50, 32, 24))
        self.assertEqual(len(captured), 1)
        self.assertEqual((captured[0].width(), captured[0].height()), (32, 24))
        self.assertFalse(snipper.isVisible())

        # 3. Oversized 360x180 selection scales down <= 300x300 and emits regionScaled
        snipper.start_snipping(frozen_image=frozen)
        snipper.resize(800, 600)
        snipper._finalize_selection(QRect(10, 10, 360, 180))
        self.assertEqual(len(captured), 2)
        self.assertEqual((captured[1].width(), captured[1].height()), (300, 150))
        self.assertEqual(scaled_events, [(360, 180, 300, 150)])

        # 4. Esc cancels snipper
        snipper.start_snipping(frozen_image=frozen)
        snipper.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))
        self.assertEqual(len(cancelled_calls), 1)
        self.assertFalse(snipper.isVisible())

        # 5. ManualStepOverlay add & edit flow for click_image / wait_image
        host = QWidget()
        host.resize(400, 560)
        overlay = ManualStepOverlay(host)
        submitted: list[list[dict[str, object]]] = []

        overlay.open_image_dialog(lambda st: submitted.append(st), kind="click_image", start_snipper=False)
        self.assertEqual(overlay.objectName(), "scrimOverlay")
        # Empty template cannot be submitted
        overlay._accept()
        self.assertEqual(len(submitted), 0)
        self.assertFalse(overlay.isHidden())

        sample_crop = QImage(32, 24, QImage.Format.Format_RGB888)
        sample_crop.fill(0x10B981)
        overlay._on_region_captured(sample_crop)
        overlay._img_thr_spin.setValue(90)
        overlay._img_timeout_spin.setValue(15.0)
        overlay._accept()

        self.assertEqual(len(submitted), 1)
        img_step = submitted[0][0]
        self.assertEqual(img_step["type"], "click_image")
        self.assertEqual(img_step["template_size"], [32, 24])
        self.assertEqual(img_step["threshold"], 0.9)
        self.assertEqual(img_step["timeout_sec"], 15.0)
        self.assertTrue(str(img_step["template_b64"]))
        self.assertEqual(format_step_params(img_step), "Image 32×24 (≥90%, 15s)")

        # Edit wait_image step
        submitted.clear()
        wait_step = dict(img_step)
        wait_step["type"] = "wait_image"
        overlay.open_edit_dialog(wait_step, lambda st: submitted.append(st))
        overlay._img_thr_spin.setValue(80)
        overlay._img_timeout_spin.setValue(25.0)
        overlay._accept()
        self.assertEqual(submitted[0][0]["type"], "wait_image")
        self.assertEqual(submitted[0][0]["threshold"], 0.8)
        self.assertEqual(submitted[0][0]["timeout_sec"], 25.0)
        overlay.close_overlay()
        host.close()

    def test_image_steps_profile_persistence_and_player_execution(self) -> None:
        import numpy as np
        from core import vision
        from core.player import MacroPlayer
        from core.profile_manager import ProfileManager

        # Build synthetic template and frame
        yy, xx = np.mgrid[0:24, 0:32]
        tmpl = np.stack(
            [
                ((xx * 8 + yy * 4) % 256).astype(np.uint8),
                ((xx * 3 + yy * 7) % 256).astype(np.uint8),
                ((xx * 5 + yy * 11) % 256).astype(np.uint8),
            ],
            axis=2,
        )
        b64 = vision.rgb_array_to_base64(tmpl)
        blank_frame = np.zeros((160, 200, 3), dtype=np.uint8)
        matched_frame = blank_frame.copy()
        matched_frame[50:74, 80:112] = tmpl  # top-left (80, 50) -> local center (96, 62)

        # 1. ProfileManager save & load roundtrip with template_b64
        with tempfile.TemporaryDirectory() as tmp_dir:
            pm = ProfileManager(Path(tmp_dir) / "profiles")
            steps_to_save = [
                {
                    "type": "wait_image",
                    "template_b64": b64,
                    "template_size": [32, 24],
                    "threshold": 0.85,
                    "timeout_sec": 2.0,
                    "delay": 0.0,
                },
                {
                    "type": "click_image",
                    "template_b64": b64,
                    "template_size": [32, 24],
                    "threshold": 0.85,
                    "timeout_sec": 1.0,
                    "delay": 0.0,
                },
            ]
            pm.save_profile("img_prof", steps_to_save, {"loops": 1})
            loaded = pm.load_profile("img_prof")
            self.assertEqual(loaded["steps"], steps_to_save)

        # 2. MacroPlayer wait_image (appears on 3rd poll) -> click_image (Bezier move + LMB click)
        events: list[tuple[str, object]] = []
        poll_frames = [
            (blank_frame, (100, 200, 300, 360)),
            (blank_frame, (100, 200, 300, 360)),
            (matched_frame, (100, 200, 300, 360)),
            (matched_frame, (100, 200, 300, 360)),
        ]

        def next_frame(_rect: object = None) -> tuple[np.ndarray, tuple[int, int, int, int]]:
            return poll_frames.pop(0) if poll_frames else (matched_frame, (100, 200, 300, 360))

        player = MacroPlayer()
        with (
            mock.patch("core.vision.capture_region_rgb", side_effect=next_frame),
            mock.patch("core.win_input.get_cursor_pos", return_value=(0, 0)),
            mock.patch(
                "core.win_input.move_mouse_bezier",
                side_effect=lambda x, y, _dur, **_kw: events.append(("bezier", (x, y))) or True,
            ),
            mock.patch(
                "core.win_input.mouse_down",
                side_effect=lambda btn="left": events.append(("down", btn)) or True,
            ),
            mock.patch(
                "core.win_input.mouse_up",
                side_effect=lambda btn="left": events.append(("up", btn)) or True,
            ),
        ):
            self.assertTrue(
                player.start(
                    steps=steps_to_save,
                    loops=1,
                    randomize_timing=False,
                    require_roblox=False,
                )
            )
            if player._thread is not None:
                player._thread.join(timeout=4.0)

        # Screen offset (100, 200) + local (80, 50) + half (16, 12) = (196, 262)
        self.assertEqual(events, [("bezier", (196, 262)), ("down", "left"), ("up", "left")])

        # 3. click_image timeout logs warning and gracefully proceeds to next step without crash
        after_timeout: list[str] = []
        statuses: list[str] = []
        player2 = MacroPlayer(on_status=statuses.append)
        timeout_steps = [
            {
                "type": "click_image",
                "template_b64": b64,
                "template_size": [32, 24],
                "threshold": 0.9,
                "timeout_sec": 0.05,
                "delay": 0.0,
            },
            {"type": "key_down", "key": "e", "scan_code": 0x12, "extended": False, "delay": 0.0},
        ]
        with (
            mock.patch("core.vision.capture_region_rgb", return_value=(blank_frame, (0, 0, 200, 160))),
            mock.patch("core.win_input.move_mouse_bezier") as bezier_mock,
            mock.patch("core.win_input.key_down", side_effect=lambda **_kw: after_timeout.append("e") or True),
        ):
            self.assertTrue(player2.start(steps=timeout_steps, loops=1, randomize_timing=False, require_roblox=False))
            if player2._thread is not None:
                player2._thread.join(timeout=3.0)
        bezier_mock.assert_not_called()
        self.assertEqual(after_timeout, ["e"])

        # 4. wait_image supports instant stop via stop()
        player3 = MacroPlayer()
        long_wait = [
            {
                "type": "wait_image",
                "template_b64": b64,
                "template_size": [32, 24],
                "threshold": 0.85,
                "timeout_sec": 60.0,
                "delay": 0.0,
            }
        ]
        with mock.patch("core.vision.capture_region_rgb", return_value=(blank_frame, (0, 0, 200, 160))):
            self.assertTrue(player3.start(steps=long_wait, loops=1, randomize_timing=False, require_roblox=False))
            player3.stop(wait=True, timeout=1.5)
            self.assertFalse(player3.is_playing)

    def test_click_image_fast_mode_keypress_and_legacy_compat(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        import numpy as np
        from PySide6.QtGui import QImage
        from PySide6.QtWidgets import QApplication, QWidget
        from backend.service import format_step_params
        from core import vision
        from core.player import MacroPlayer
        from core.profile_manager import ProfileManager
        from ui.widgets import ManualStepOverlay

        yy, xx = np.mgrid[0:24, 0:32]
        tmpl = np.stack(
            [
                ((xx * 7 + yy * 3) % 256).astype(np.uint8),
                ((xx * 5 + yy * 9) % 256).astype(np.uint8),
                ((xx * 11 + yy * 2) % 256).astype(np.uint8),
            ],
            axis=2,
        )
        b64 = vision.rgb_array_to_base64(tmpl)
        blank_frame = np.zeros((160, 200, 3), dtype=np.uint8)
        matched_frame = blank_frame.copy()
        matched_frame[50:74, 80:112] = tmpl  # local center (96, 62)

        # 1. fast_mode=True uses poll_interval=0.05 and direct move_mouse (ignoring smooth_mouse=True)
        fast_events: list[tuple[str, object]] = []
        poll_intervals: list[float] = []
        fast_steps = [
            {
                "type": "click_image",
                "template_b64": b64,
                "template_size": [32, 24],
                "threshold": 0.85,
                "timeout_sec": 2.0,
                "delay": 0.0,
                "fast_mode": True,
                "action_type": "click",
            }
        ]
        fast_frames = [
            (blank_frame, (10, 20, 210, 180)),
            (matched_frame, (10, 20, 210, 180)),
        ]
        player_fast = MacroPlayer()
        orig_wait = player_fast._wait_for_template

        def spy_wait(*args: object, **kwargs: object) -> tuple[tuple[int, int, float] | None, bool]:
            poll_intervals.append(float(kwargs.get("poll_interval", 0.0)))
            return orig_wait(*args, **kwargs)  # type: ignore[arg-type]

        with (
            mock.patch.object(player_fast, "_wait_for_template", side_effect=spy_wait),
            mock.patch(
                "core.vision.capture_region_rgb",
                side_effect=lambda _rect=None: fast_frames.pop(0) if fast_frames else (matched_frame, (10, 20, 210, 180)),
            ),
            mock.patch("core.win_input.move_mouse_bezier") as bezier_mock,
            mock.patch(
                "core.win_input.move_mouse",
                side_effect=lambda x, y: fast_events.append(("move", (x, y))) or True,
            ),
            mock.patch(
                "core.win_input.mouse_down",
                side_effect=lambda btn="left": fast_events.append(("down", btn)) or True,
            ),
            mock.patch(
                "core.win_input.mouse_up",
                side_effect=lambda btn="left": fast_events.append(("up", btn)) or True,
            ),
        ):
            self.assertTrue(
                player_fast.start(
                    steps=fast_steps,
                    loops=1,
                    randomize_timing=False,
                    require_roblox=False,
                    smooth_mouse=True,
                )
            )
            if player_fast._thread is not None:
                player_fast._thread.join(timeout=3.0)

        bezier_mock.assert_not_called()
        self.assertEqual(poll_intervals, [0.05])
        # (10, 20) + (80, 50) + (16, 12) = (106, 82)
        self.assertEqual(fast_events, [("move", (106, 82)), ("down", "left"), ("up", "left")])
        self.assertEqual(format_step_params(fast_steps[0]), "Image 32×24 (≥85%, 2s, Fast)")

        # 2. action_type="key" with key_name="e" triggers key_down/key_up without moving mouse
        key_events: list[tuple[str, object]] = []
        key_steps = [
            {
                "type": "click_image",
                "template_b64": b64,
                "template_size": [32, 24],
                "threshold": 0.85,
                "timeout_sec": 2.0,
                "delay": 0.0,
                "fast_mode": True,
                "action_type": "key",
                "key_name": "e",
            }
        ]
        player_key = MacroPlayer()
        with (
            mock.patch("core.vision.capture_region_rgb", return_value=(matched_frame, (0, 0, 200, 160))),
            mock.patch("core.win_input.move_mouse") as move_mock,
            mock.patch("core.win_input.move_mouse_bezier") as bezier_mock2,
            mock.patch("core.win_input.mouse_down") as mdown_mock,
            mock.patch(
                "core.win_input.key_down",
                side_effect=lambda key_name=None, **_kw: key_events.append(("key_down", key_name)) or True,
            ),
            mock.patch(
                "core.win_input.key_up",
                side_effect=lambda key_name=None, **_kw: key_events.append(("key_up", key_name)) or True,
            ),
        ):
            self.assertTrue(
                player_key.start(
                    steps=key_steps,
                    loops=1,
                    randomize_timing=False,
                    require_roblox=False,
                    smooth_mouse=True,
                )
            )
            if player_key._thread is not None:
                player_key._thread.join(timeout=3.0)

        move_mock.assert_not_called()
        bezier_mock2.assert_not_called()
        mdown_mock.assert_not_called()
        self.assertEqual(key_events, [("key_down", "e"), ("key_up", "e")])
        self.assertEqual(format_step_params(key_steps[0]), "Image 32×24 (≥85%, 2s, Fast) -> [E]")

        # 3. Backward compatibility for legacy click_image steps without new fields
        legacy_step = {
            "type": "click_image",
            "template_b64": b64,
            "template_size": [32, 24],
            "threshold": 0.85,
            "timeout_sec": 1.0,
            "delay": 0.0,
        }
        with tempfile.TemporaryDirectory() as tmp_dir:
            pm = ProfileManager(Path(tmp_dir) / "profiles")
            pm.save_profile("legacy_img", [legacy_step], {"loops": 1})
            loaded = pm.load_profile("legacy_img")
            self.assertEqual(loaded["steps"], [legacy_step])

            pm.save_profile("new_img", key_steps, {"loops": 1})
            loaded_new = pm.load_profile("new_img")
            self.assertEqual(loaded_new["steps"], key_steps)

        legacy_events: list[tuple[str, object]] = []
        legacy_polls: list[float] = []
        player_legacy = MacroPlayer()
        orig_legacy_wait = player_legacy._wait_for_template

        def spy_legacy_wait(*args: object, **kwargs: object) -> tuple[tuple[int, int, float] | None, bool]:
            legacy_polls.append(float(kwargs.get("poll_interval", 0.0)))
            return orig_legacy_wait(*args, **kwargs)  # type: ignore[arg-type]

        with (
            mock.patch.object(player_legacy, "_wait_for_template", side_effect=spy_legacy_wait),
            mock.patch("core.vision.capture_region_rgb", return_value=(matched_frame, (0, 0, 200, 160))),
            mock.patch("core.win_input.get_cursor_pos", return_value=(0, 0)),
            mock.patch(
                "core.win_input.move_mouse_bezier",
                side_effect=lambda x, y, _dur, **_kw: legacy_events.append(("bezier", (x, y))) or True,
            ),
            mock.patch(
                "core.win_input.mouse_down",
                side_effect=lambda btn="left": legacy_events.append(("down", btn)) or True,
            ),
            mock.patch(
                "core.win_input.mouse_up",
                side_effect=lambda btn="left": legacy_events.append(("up", btn)) or True,
            ),
        ):
            self.assertTrue(
                player_legacy.start(
                    steps=[legacy_step],
                    loops=1,
                    randomize_timing=False,
                    require_roblox=False,
                )
            )
            if player_legacy._thread is not None:
                player_legacy._thread.join(timeout=3.0)

        self.assertEqual(legacy_polls, [0.18])
        self.assertEqual(legacy_events, [("bezier", (96, 62)), ("down", "left"), ("up", "left")])
        self.assertEqual(format_step_params(legacy_step), "Image 32×24 (≥85%, 1s)")

        # 4. ManualStepOverlay roundtrip for fast_mode & Press Key
        _app = QApplication.instance() or QApplication([])
        host = QWidget()
        host.resize(412, 576)
        overlay = ManualStepOverlay(host)
        submitted: list[list[dict[str, object]]] = []
        overlay.open_image_dialog(lambda st: submitted.append(st), kind="click_image", start_snipper=False)
        sample_crop = QImage(32, 24, QImage.Format.Format_RGB888)
        sample_crop.fill(0x10B981)
        overlay._on_region_captured(sample_crop)
        overlay._img_action_combo.setCurrentIndex(overlay._img_action_combo.findData("key"))
        overlay._img_key_badge.set_hotkey("r")
        overlay._img_fast_switch.setChecked(True)
        overlay._accept()

        self.assertEqual(len(submitted), 1)
        created = submitted[0][0]
        self.assertTrue(created["fast_mode"])
        self.assertEqual(created["action_type"], "key")
        self.assertEqual(created["key_name"], "r")
        self.assertEqual(format_step_params(created), "Image 32×24 (≥85%, 10s, Fast) -> [R]")

        submitted.clear()
        overlay.open_edit_dialog(created, lambda st: submitted.append(st))
        self.assertTrue(overlay._img_fast_switch.isChecked())
        self.assertEqual(overlay._img_action_combo.currentData(), "key")
        self.assertEqual(overlay._img_key_badge.hotkey(), "r")
        overlay._img_action_combo.setCurrentIndex(overlay._img_action_combo.findData("click"))
        overlay._img_fast_switch.setChecked(False)
        overlay._accept()
        self.assertFalse(submitted[0][0]["fast_mode"])
        self.assertEqual(submitted[0][0]["action_type"], "click")
        overlay.close_overlay()
        host.close()

    def test_version_comparison_and_github_release_parsing(self) -> None:
        import json
        from core.updater import (
            REQUEST_TIMEOUT_SEC,
            USER_AGENT,
            UpdateCheckWorker,
            UpdateInfo,
            is_newer_version,
            parse_github_release,
        )
        from core.version import APP_VERSION, GITHUB_REPO

        self.assertEqual(APP_VERSION, "1.4.6")
        self.assertEqual(GITHUB_REPO, "LolGOL/RobloxMacroSuite")

        self.assertTrue(is_newer_version("v1.4.1", "1.4.0"))
        self.assertTrue(is_newer_version("v2.0.0", "v1.9.9"))
        self.assertFalse(is_newer_version("1.4.0", "v1.4.0"))
        self.assertFalse(is_newer_version("v1.4.0", "1.4.0"))
        self.assertFalse(is_newer_version("1.3.9", "1.4.0"))
        self.assertFalse(is_newer_version("v1.4.1-beta", "1.4.1"))
        self.assertTrue(is_newer_version("v1.4.1", "1.4.1-beta"))

        sample_release = {
            "tag_name": "v1.5.0",
            "html_url": "https://github.com/LolGOL/RobloxMacroSuite/releases/tag/v1.5.0",
            "body": "- Added auto-updater\n- Improved anti-AFK stability",
            "assets": [
                {
                    "name": "checksums.txt",
                    "browser_download_url": "https://example.com/checksums.txt",
                    "size": 128,
                },
                {
                    "name": "RobloxMacroSuite.exe",
                    "browser_download_url": "https://github.com/LolGOL/RobloxMacroSuite/releases/download/v1.5.0/RobloxMacroSuite.exe",
                    "size": 12_500_000,
                },
            ],
        }
        parsed = parse_github_release(sample_release)
        self.assertEqual(parsed.tag_name, "v1.5.0")
        self.assertEqual(parsed.version, "1.5.0")
        self.assertIn("Added auto-updater", parsed.changelog)
        self.assertEqual(
            parsed.download_url,
            "https://github.com/LolGOL/RobloxMacroSuite/releases/download/v1.5.0/RobloxMacroSuite.exe",
        )
        self.assertEqual(parsed.asset_size, 12_500_000)

        fake_resp = mock.MagicMock()
        fake_resp.__enter__.return_value = fake_resp
        fake_resp.read.return_value = json.dumps(sample_release).encode("utf-8")

        captured_req: list[object] = []
        captured_timeout: list[float] = []

        def fake_urlopen(req: object, timeout: float = 0) -> object:
            captured_req.append(req)
            captured_timeout.append(timeout)
            return fake_resp

        worker = UpdateCheckWorker(repo=GITHUB_REPO, current_version="1.4.0")
        available: list[UpdateInfo] = []
        up_to_date: list[str] = []
        failed: list[str] = []
        worker.update_available.connect(available.append)
        worker.up_to_date.connect(up_to_date.append)
        worker.check_failed.connect(failed.append)

        with mock.patch("core.updater._HTTPS_OPENER.open", side_effect=fake_urlopen):
            worker.run()

        self.assertEqual(failed, [])
        self.assertEqual(up_to_date, [])
        self.assertEqual(len(available), 1)
        self.assertEqual(available[0].tag_name, "v1.5.0")
        self.assertEqual(captured_timeout, [float(REQUEST_TIMEOUT_SEC)])
        req_obj = captured_req[0]
        self.assertEqual(req_obj.full_url, f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest")  # type: ignore[attr-defined]
        self.assertEqual(req_obj.get_header("User-agent"), USER_AGENT)  # type: ignore[attr-defined]

    def test_updater_download_size_guard_and_progress(self) -> None:
        import hashlib
        import io
        from core.updater import MIN_UPDATE_SIZE_BYTES, STAGED_EXE_FILENAME, UpdateDownloadWorker, VerifiedUpdate

        for size in (MIN_UPDATE_SIZE_BYTES, MIN_UPDATE_SIZE_BYTES + 2048):
            with self.subTest(size=size), tempfile.TemporaryDirectory() as tmp_dir:
                tmp_path = Path(tmp_dir)
                payload = b"MZ" + b"A" * (size - 2)
                response = mock.MagicMock()
                response.__enter__.return_value = response
                response.headers = {"Content-Length": str(size)}
                response.read.side_effect = io.BytesIO(payload).read
                worker = UpdateDownloadWorker(
                    download_url="https://example.com/RobloxMacroSuite.exe",
                    target_dir=tmp_path,
                    asset_digest=f"sha256:{hashlib.sha256(payload).hexdigest()}",
                )
                progress: list[int] = []
                finished: list[VerifiedUpdate] = []
                failed: list[str] = []
                worker.progress_changed.connect(progress.append)
                worker.download_finished.connect(finished.append)
                worker.download_failed.connect(failed.append)

                with mock.patch("core.updater._HTTPS_OPENER.open", return_value=response):
                    worker.run()

                self.assertEqual(progress[0], 0)
                if size == MIN_UPDATE_SIZE_BYTES:
                    self.assertIn("too small", failed[0])
                    self.assertEqual(finished, [])
                    self.assertEqual(list(tmp_path.iterdir()), [])
                else:
                    self.assertEqual(failed, [])
                    self.assertEqual(len(finished), 1)
                    staged = finished[0].path
                    self.assertEqual(staged.name, STAGED_EXE_FILENAME)
                    self.assertEqual(staged.read_bytes(), payload)
                    self.assertEqual(progress[-1], 100)

    def test_settings_tab_updater_ui_and_source_notice(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QRect, Qt
        from PySide6.QtWidgets import QApplication, QWidget
        from backend.qt_bridge import BackendController
        from backend.service import MacroSuiteService
        from core.config_manager import ConfigManager
        from core.i18n import set_language, tr
        from core.profile_manager import ProfileManager
        from core.updater import UpdateInfo, VerifiedUpdate
        from core.version import APP_VERSION
        from core.windows_update import MissingRuntimeError, VC_RUNTIME_URL
        from main import load_stylesheet
        from ui.app import RobloxMacroApp

        app = QApplication.instance() or QApplication([])
        qss = load_stylesheet()
        if qss:
            app.setStyleSheet(qss)

        def _check_geometry(container: QWidget, label: str) -> None:
            children = [
                c
                for c in container.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
                if c.isVisible() and c.width() > 0 and c.height() > 0
            ]
            c_rect = QRect(0, 0, container.width(), container.height())
            for idx, a in enumerate(children):
                self.assertTrue(c_rect.contains(a.geometry()), f"{label}: {a.geometry()} outside {c_rect}")
                for b in children[idx + 1 :]:
                    self.assertFalse(a.geometry().intersects(b.geometry()), f"{label}: overlap")
                _check_geometry(a, f"{label}/{type(a).__name__}")

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            cm = ConfigManager(tmp_path / "config.json")
            cm.save_app({"language": "ru"})
            svc = MacroSuiteService(config_manager=cm, profile_manager=ProfileManager(tmp_path / "profiles"))
            ctrl = BackendController(service=svc)
            with (
                mock.patch.object(svc, "start_hotkeys"),
                mock.patch.object(ctrl._monitor, "start"),
            ):
                win = RobloxMacroApp(controller=ctrl)
                win.show()
                win.carousel.switch_to(3, animate=False)
                app.processEvents()

                st = win.settings_tab
                self.assertEqual(st.version_badge.text(), f"v{APP_VERSION}")
                self.assertIn(APP_VERSION, win.windowTitle())

                info = UpdateInfo(
                    tag_name="v1.5.0",
                    version="1.5.0",
                    changelog="- New release",
                    download_url="https://example.com/RobloxMacroSuite.exe",
                    asset_size=10_000_000,
                    asset_digest=f"sha256:{'a' * 64}",
                )
                st._on_update_available(info)
                st.update_progress_bar.show()
                app.processEvents()
                self.assertTrue(st._install_row_widget.isVisible())
                _check_geometry(st, "settings_tab_update_ru")

                set_language("en")
                app.processEvents()
                _check_geometry(st, "settings_tab_update_en")

                toasts: list[tuple[str, str]] = []
                ctrl.toastRequested.connect(lambda m, k: toasts.append((m, k)))
                with mock.patch.object(sys, "frozen", False, create=True):
                    st.download_and_install_update()
                self.assertTrue(any(m == tr("set.upd_exe_only") for m, _k in toasts))

                with (
                    mock.patch("ui.tabs.settings_tab.is_frozen", return_value=True),
                    mock.patch("ui.tabs.settings_tab.UpdateDownloadWorker") as worker,
                ):
                    st.install_update_btn.click()
                    worker.assert_called_once_with(
                        download_url=info.download_url, expected_size=info.asset_size, parent=None,
                        asset_digest=info.asset_digest, checksum_url=info.checksum_url,
                    )
                    worker.return_value.start.assert_called_once()

                    update = VerifiedUpdate(tmp_path / "staged.exe", "a" * 64)
                    worker.return_value.take_verified_update.return_value = True
                    restarted = mock.Mock()
                    st.restartRequested.connect(restarted)
                    log = tmp_path / "RobloxMacroSuite.update.log"
                    log.write_text("Update diagnostics", encoding="utf-8")
                    with (
                        mock.patch("ui.tabs.settings_tab.update_log_path", return_value=log),
                        mock.patch(
                            "ui.tabs.settings_tab.apply_windows_update_and_restart",
                            side_effect=MissingRuntimeError(tr("set.upd_runtime_missing", url=VC_RUNTIME_URL)),
                        ) as install,
                    ):
                        st._on_download_finished(update)
                        install.assert_called_once_with(update)
                        restarted.assert_not_called()
                        self.assertTrue(st.install_update_btn.isEnabled())
                        self.assertIn(f'href="{VC_RUNTIME_URL}"', st.update_status_lbl.text())
                        self.assertTrue(st._update_log_btn.isVisible())
                        app.processEvents()
                        _check_geometry(st, "settings_tab_runtime_error")

                    st._on_download_worker_finished()
                    st.install_update_btn.click()
                    with mock.patch("ui.tabs.settings_tab.apply_windows_update_and_restart") as install:
                        st._on_download_finished(update)
                    install.assert_called_once_with(update)
                    restarted.assert_called_once_with()
                    self.assertIn((tr("set.upd_restarting"), "info"), toasts)

                app.processEvents()

    def test_vision_template_larger_than_search_rect_and_invalid_bounds(self) -> None:
        import numpy as np
        from core import vision

        tmpl = np.full((64, 80, 3), 128, dtype=np.uint8)
        small_frame = np.zeros((32, 40, 3), dtype=np.uint8)
        self.assertIsNone(vision.find_template_in_frame(small_frame, tmpl))

        # Shrunk Roblox search_rect smaller than template must return None without capturing/crashing
        with mock.patch("core.vision.capture_region_rgb") as cap_mock:
            self.assertIsNone(vision.find_template_on_screen(tmpl, search_rect=(100, 100, 140, 130)))
            self.assertIsNone(vision.find_template_on_screen(tmpl, search_rect=(100, 100, 100, 100)))
            self.assertIsNone(vision.find_template_on_screen(tmpl, search_rect=(200, 200, 100, 100)))
            cap_mock.assert_not_called()

        # Single-channel (H, W, 1) frames/templates should normalize cleanly
        gray_frame = np.zeros((40, 50, 1), dtype=np.uint8)
        gray_tmpl = np.full((10, 12, 1), 200, dtype=np.uint8)
        gray_frame[10:20, 15:27, 0] = 200
        res = vision.find_template_in_frame(gray_frame, gray_tmpl, threshold=0.9)
        self.assertIsNotNone(res)

    def test_corrupted_template_b64_malformed_profile_and_legacy_settings_isolation(self) -> None:
        import json
        from backend.service import MacroSuiteService, format_step_params, format_step_tooltip
        from core import vision
        from core.config_manager import ConfigManager
        from core.player import MacroPlayer
        from core.profile_manager import ProfileManager

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            pm = ProfileManager(tmp_path / "profiles")
            cm = ConfigManager(tmp_path / "config.json")

            # 1. Corrupted JSON at startup must not crash load_initial_profile
            (pm.profiles_dir / "broken.json").write_text("{not valid json", encoding="utf-8")
            cm.save_app({"last_profile": "broken"})
            svc = MacroSuiteService(config_manager=cm, profile_manager=pm)
            self.assertIsNone(svc.load_initial_profile())
            self.assertEqual(svc.steps, [])

            # 2. Corrupted / oversized template_b64 & malformed fields are sanitized without crashing
            oversized_b64 = "A" * (vision.MAX_TEMPLATE_B64_CHARS + 64)
            bad_profile = {
                "name": "corrupt_steps",
                "version": 1,
                "settings": "not_a_dict",
                "steps": [
                    "not_a_dict_step",
                    {
                        "type": "click_image",
                        "template_b64": "!!!not-base64!!!",
                        "template_size": [32, 24],
                        "threshold": "oops",
                        "timeout_sec": None,
                        "delay": None,
                    },
                    {
                        "type": "wait_image",
                        "template_b64": oversized_b64,
                        "template_size": 123,
                    },
                    {
                        "type": "wait_pixel",
                        "x": 0,
                        "y": 0,
                        "rgb": [255],
                        "tolerance": None,
                        "timeout_sec": 0.05,
                        "delay": "nan",
                    },
                ],
            }
            (pm.profiles_dir / "corrupt_steps.json").write_text(json.dumps(bad_profile), encoding="utf-8")
            loaded = pm.load_profile("corrupt_steps")
            self.assertEqual(loaded["version"], 1)
            self.assertEqual(loaded["settings"], {})
            self.assertEqual(len(loaded["steps"]), 3)
            self.assertEqual(loaded["steps"][0]["template_b64"], "")
            self.assertEqual(loaded["steps"][1]["template_b64"], "")
            self.assertEqual(loaded["steps"][2]["rgb"], [255, 255, 255])
            for st in loaded["steps"]:
                self.assertIsInstance(format_step_params(st), str)
                self.assertIsInstance(format_step_tooltip(st), str)

            # Player skips corrupted image steps cleanly without crashing
            player = MacroPlayer()
            self.assertTrue(player.start(steps=loaded["steps"], loops=1, require_roblox=False))
            if player._thread is not None:
                player._thread.join(timeout=3.0)
            self.assertFalse(player.is_playing)

            # 3. Legacy v1.3.0 profile without full settings does not inherit previous profile settings
            pm.save_profile("full_cfg", [{"type": "wait", "delay": 0.01}], {"loops": 7, "speed": 2.5, "smooth_mouse": True})
            (pm.profiles_dir / "legacy_v130.json").write_text(
                json.dumps({"name": "legacy_v130", "version": 1, "steps": [{"type": "wait", "delay": 0.01}]}),
                encoding="utf-8",
            )
            svc.load_profile("full_cfg")
            self.assertEqual(svc.macro_settings["loops"], 7)
            self.assertEqual(svc.macro_settings["speed"], 2.5)
            svc.load_profile("legacy_v130")
            self.assertEqual(svc.macro_settings["loops"], 1)
            self.assertEqual(svc.macro_settings["speed"], 1.0)
            self.assertFalse(svc.macro_settings["smooth_mouse"])

            # 4. List-root legacy JSON is accepted by import_profile
            list_export = tmp_path / "legacy_list.json"
            list_export.write_text(json.dumps([{"type": "wait", "delay": 0.05}]), encoding="utf-8")
            imported_name = svc.import_profile(list_export, target_name="from_list")
            self.assertEqual(imported_name, "from_list")
            self.assertEqual(len(svc.steps), 1)

    def test_updater_truncation_and_network_errors(self) -> None:
        import hashlib
        import io
        import json
        import urllib.error
        from core.updater import (
            MIN_UPDATE_SIZE_BYTES,
            UpdateCheckWorker,
            UpdateDownloadWorker,
        )

        # Truncated >5MB download rejected when Content-Length mismatches actual bytes
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            partial_size = MIN_UPDATE_SIZE_BYTES + 1024
            expected_len = partial_size + 4096
            chunks = [b"MZ" + b"\x00" * (partial_size - 2), b""]
            fake_resp = mock.MagicMock()
            fake_resp.__enter__.return_value = fake_resp
            fake_resp.headers = {"Content-Length": str(expected_len)}
            fake_resp.read.side_effect = lambda _n=65536: chunks.pop(0) if chunks else b""

            digest = hashlib.sha256(chunks[0]).hexdigest()
            dl = UpdateDownloadWorker(
                download_url="https://example.com/RobloxMacroSuite.exe",
                target_dir=tmp_path,
                asset_digest=f"sha256:{digest}",
            )
            failed: list[str] = []
            dl.download_failed.connect(failed.append)
            with mock.patch("core.updater._HTTPS_OPENER.open", return_value=fake_resp):
                dl.run()
            from core.i18n import tr

            self.assertEqual(failed, [tr("set.upd_truncated", actual=partial_size, expected=expected_len)])
            self.assertEqual(list(tmp_path.iterdir()), [])

        # HTTP 403 rate limit, URLError (no internet), and missing .exe asset
        checker = UpdateCheckWorker(current_version="1.4.1")
        errors: list[str] = []
        checker.check_failed.connect(errors.append)

        rate_err = urllib.error.HTTPError(
            url="https://api.github.com/repos/x/y/releases/latest",
            code=403,
            msg="Forbidden",
            hdrs={"X-RateLimit-Remaining": "0"},  # type: ignore[arg-type]
            fp=io.BytesIO(b"{}"),
        )
        with mock.patch("core.updater._HTTPS_OPENER.open", side_effect=rate_err):
            checker.run()
        self.assertEqual(len(errors), 1)
        self.assertIn("403", errors[0])

        with mock.patch("core.updater._HTTPS_OPENER.open", side_effect=urllib.error.URLError("offline")):
            checker.run()
        self.assertEqual(len(errors), 2)

        no_exe_payload = json.dumps({"tag_name": "v9.9.9", "assets": [{"name": "notes.txt", "browser_download_url": "https://x/n.txt"}]}).encode("utf-8")
        fake_api_resp = mock.MagicMock()
        fake_api_resp.__enter__.return_value = fake_api_resp
        fake_api_resp.read.return_value = no_exe_payload
        with mock.patch("core.updater._HTTPS_OPENER.open", return_value=fake_api_resp):
            checker.run()
        self.assertEqual(len(errors), 3)

    def test_mixed_dpi_snipper_negative_coords_and_player_stop_immediate_release(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QImage
        from PySide6.QtWidgets import QApplication
        from backend.reconnect_watchdog import ReconnectWatchdog
        from core.i18n import set_language
        from core.player import MacroPlayer
        from ui.snipper import RegionSnipperOverlay, _build_screen_segments

        _app = QApplication.instance() or QApplication([])

        # 1. Mixed-DPI multi-monitor segment mapping with left secondary monitor (negative X)
        class _FakeScreen:
            def __init__(self, geom: QRect, dpr: float) -> None:
                self._geom = geom
                self._dpr = dpr

            def geometry(self) -> QRect:
                return self._geom

            def devicePixelRatio(self) -> float:
                return self._dpr

        s_left = _FakeScreen(QRect(-1920, 0, 1920, 1080), 1.0)
        s_main = _FakeScreen(QRect(0, 0, 1280, 720), 1.5)
        vgeom = s_left.geometry().united(s_main.geometry())
        phys_rect = QRect(-1920, 0, 3840, 1080)
        mon_rects = [QRect(-1920, 0, 1920, 1080), QRect(0, 0, 1920, 1080)]
        segs = _build_screen_segments([s_left, s_main], vgeom, phys_rect, mon_rects)
        self.assertEqual(len(segs), 2)

        snipper = RegionSnipperOverlay()
        snipper._frozen_image = QImage(3840, 1080, QImage.Format.Format_RGB888)
        snipper._virtual_rect = vgeom
        snipper._phys_rect = phys_rect
        snipper._screen_segments = segs
        snipper.resize(vgeom.size())

        # Selection on the 150% DPI primary monitor (starts at widget x=1920)
        crop = snipper._widget_rect_to_image_rect(QRect(1920 + 100, 100, 40, 20))
        # Physical image x starts at 1920; logical (100,100,40,20) * 1.5 = (150,150,60,30)
        self.assertEqual((crop.x(), crop.y(), crop.width(), crop.height()), (1920 + 150, 150, 60, 30))
        snipper.stop_snipping()
        self.assertTrue(snipper._frozen_image.isNull())

        # 2. MacroPlayer.stop(wait=False) releases held inputs immediately & scan-code keys
        released_calls: list[tuple[object, object]] = []
        player = MacroPlayer()
        with (
            mock.patch("core.win_input.key_down", return_value=True),
            mock.patch("core.win_input.mouse_down", return_value=True),
            mock.patch("core.win_input.key_up", side_effect=lambda key_name=None, scan_code=None, **_kw: released_calls.append((key_name, scan_code)) or True),
            mock.patch("core.win_input.mouse_up", side_effect=lambda button="left", **_kw: released_calls.append(("btn", button)) or True),
        ):
            player._execute_step({"type": "key_down", "key": "w", "scan_code": 0x11})
            player._execute_step({"type": "key_down", "scan_code": 30})
            player._execute_step({"type": "mouse_down", "button": "left"})
            player.stop(wait=False)
        self.assertIn(("w", 0x11), released_calls)
        self.assertIn((None, 30), released_calls)
        self.assertIn(("btn", "left"), released_calls)

        # 3. Watchdog summary tracks active language dynamically
        wd = ReconnectWatchdog(get_config=lambda: {"enabled": False}, get_inactivity_elapsed=lambda: 0.0)
        set_language("ru")
        self.assertEqual(wd.status_summary, "Выключен")
        set_language("en")
        self.assertEqual(wd.status_summary, "Disabled")
        set_language("ru")

    def test_review_fixes_watchdog_hotkeys_recorder_player_and_shutdown(self) -> None:
        import threading
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from backend.hotkeys import GlobalHotkeyService
        from backend.qt_bridge import BackendController
        from backend.reconnect_watchdog import ReconnectWatchdog
        from backend.service import MacroSuiteService
        from core import roblox_detector
        from core.config_manager import ConfigManager
        from core.player import MacroPlayer
        from core.profile_manager import ProfileManager
        from core.recorder import MacroRecorder
        from ui.app import RobloxMacroApp

        app = QApplication.instance() or QApplication([])

        # 1. _try_soft_reconnect_click uses mouse_down/mouse_up and passes stop_event
        wd = ReconnectWatchdog(get_config=lambda: {"enabled": True}, get_inactivity_elapsed=lambda: 0.0)
        events: list[str] = []

        def fake_focus(fn, stop_event=None, *, tap_alt=None):
            self.assertIs(stop_event, wd._stop_event)
            return fn()

        with (
            mock.patch("core.roblox_detector.get_roblox_window_rect", return_value=(100, 100, 900, 700)),
            mock.patch("core.roblox_detector.get_roblox_state", return_value=roblox_detector.RobloxState.FOREGROUND),
            mock.patch("core.win_input.focus_roblox_and_run", side_effect=fake_focus),
            mock.patch("core.win_input.move_mouse", return_value=True),
            mock.patch("core.win_input.mouse_down", side_effect=lambda *_a, **_kw: events.append("down") or True),
            mock.patch("core.win_input.mouse_up", side_effect=lambda *_a, **_kw: events.append("up") or True),
            mock.patch("backend.reconnect_watchdog.is_disconnect_banner_visible", return_value=False),
            mock.patch.object(wd._stop_event, "wait", return_value=False),
        ):
            self.assertTrue(wd._try_soft_reconnect_click())
        self.assertEqual(events, ["down", "up"])

        # 2. update_hotkey allows anti_afk and GlobalHotkeyService releases active holds before replacing callbacks
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            cm = ConfigManager(tmp_path / "config.json")
            pm = ProfileManager(tmp_path / "profiles")
            svc = MacroSuiteService(config_manager=cm, profile_manager=pm)
            ok, _msg = svc.update_hotkey("anti_afk", "ctrl+f10")
            self.assertTrue(ok)
            self.assertEqual(svc.hotkeys["anti_afk"], "ctrl+f10")

            # Watchdog restores autoclicker and dispatches via GUI thread when wrapped by BackendController
            ctrl = BackendController(service=svc)
            svc.update_reconnect_config({"enabled": True, "auto_start_afk": False, "auto_start_macro": False})
            with (
                mock.patch.object(type(svc.player), "is_playing", new_callable=mock.PropertyMock, return_value=False),
                mock.patch.object(type(svc.anti_afk), "is_running", new_callable=mock.PropertyMock, return_value=False),
                mock.patch.object(type(svc.autoclicker), "is_running", new_callable=mock.PropertyMock, return_value=True),
                mock.patch.object(svc.autoclicker, "request_stop", return_value=None),
                mock.patch.object(svc, "start_autoclicker", return_value=True) as clk_resume_mock,
            ):
                svc._handle_watchdog_before_relaunch()
                done_ev = threading.Event()

                def run_in_worker() -> None:
                    svc._handle_watchdog_reconnected()
                    done_ev.set()

                t = threading.Thread(target=run_in_worker)
                t.start()
                t.join(timeout=2.0)
                self.assertTrue(done_ev.is_set())
                app.processEvents()
                clk_resume_mock.assert_called_once()

            # BackendController.toggle_recording stops _drain_timer on stop
            with (
                mock.patch("core.recorder.keyboard.Listener", return_value=mock.MagicMock()),
                mock.patch("core.recorder.mouse.Listener", return_value=mock.MagicMock()),
                mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=None),
            ):
                ctrl.toggle_recording()
                self.assertTrue(ctrl._drain_timer.isActive())
                ctrl.toggle_recording()
                self.assertFalse(ctrl._drain_timer.isActive())
            ctrl.shutdown()

            # shutdown() stops hotkeys first and signals all workers before joining
            call_order: list[tuple[str, object]] = []
            svc2 = MacroSuiteService(config_manager=cm, profile_manager=pm)
            with (
                mock.patch.object(svc2.hotkey_service, "stop", side_effect=lambda: call_order.append(("hotkeys", None))),
                mock.patch.object(svc2.watchdog, "stop", side_effect=lambda wait=False, **_kw: call_order.append(("wd", wait))),
                mock.patch.object(svc2.autoclicker, "stop", side_effect=lambda wait=False, **_kw: call_order.append(("ac", wait))),
                mock.patch.object(svc2.player, "stop", side_effect=lambda wait=False, **_kw: call_order.append(("pl", wait))),
                mock.patch.object(svc2.anti_afk, "stop", side_effect=lambda wait=False, **_kw: call_order.append(("afk", wait))),
            ):
                svc2.shutdown()
            self.assertEqual(call_order[0], ("hotkeys", None))
            self.assertEqual([w for _name, w in call_order[1:5]], [False, False, False, False])
            self.assertEqual([w for _name, w in call_order[5:9]], [True, True, True, True])

        released_holds: list[str] = []
        with (
            mock.patch("backend.hotkeys.keyboard.GlobalHotKeys", return_value=mock.MagicMock()),
            mock.patch("backend.hotkeys.keyboard.Listener", return_value=mock.MagicMock()),
        ):
            hs = GlobalHotkeyService(
                bindings={"autoclicker": "f9"},
                callbacks={},
                hold_callbacks={"autoclicker": (lambda: None, lambda: released_holds.append("released"))},
            )
            hs.start()
            hs._active_holds.add("autoclicker")
            hs.update_bindings({"autoclicker": "f9"}, hold_callbacks={})
            self.assertEqual(released_holds, ["released"])
            hs.stop()

        # 3. is_roblox_active avoids CreateToolhelp32Snapshot; _on_mouse_move avoids direct get_roblox_client_rect
        with (
            mock.patch.object(roblox_detector, "is_roblox_foreground", return_value=False),
            mock.patch.object(roblox_detector, "_iter_roblox_pids", side_effect=AssertionError("snapshot called")),
        ):
            self.assertFalse(roblox_detector.is_roblox_active())

        rec = MacroRecorder(move_sample_interval=0.0, move_min_distance=4, relative_mouse_mode=False)
        with (
            mock.patch("core.recorder.keyboard.Listener", return_value=mock.MagicMock()),
            mock.patch("core.recorder.mouse.Listener", return_value=mock.MagicMock()),
            mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=(0, 0, 1000, 1000)) as rect_mock,
        ):
            rec.start()
            calls_after_start = rect_mock.call_count
            rec._on_mouse_move(500, 500)
            rec._on_mouse_move(520, 520)
            self.assertEqual(rect_mock.call_count, calls_after_start)
            rec.stop()

        # 4. MacroPlayer._run releases held inputs on step exception and wait_pixel/wait_for_template compensate pause time
        player = MacroPlayer()
        released_on_err: list[str] = []
        err_steps = [
            {"type": "key_down", "key": "w", "scan_code": 0x11, "extended": False, "delay": 0.0},
            {"type": "mouse_move", "x": "bad_int", "y": 10, "delay": 0.0},
        ]
        with (
            mock.patch("core.win_input.key_down", return_value=True),
            mock.patch("core.win_input.key_up", side_effect=lambda key_name=None, **_kw: released_on_err.append(str(key_name)) or True),
        ):
            player.start(steps=err_steps, loops=1, require_roblox=False)
            if player._thread is not None:
                player._thread.join(timeout=2.0)
        self.assertIn("w", released_on_err)

        # wait_pixel pause compensation: fake clock advances by 2.0s during pause, timeout is 0.5s, pixel matches after pause
        fake_now = [0.0]

        def fake_perf() -> float:
            return fake_now[0]

        pause_calls = [0]

        def fake_wait_inactive(_req) -> bool:
            pause_calls[0] += 1
            if pause_calls[0] == 1:
                fake_now[0] += 2.0
            return True

        pixel_calls = [0]

        def fake_pixel(_x: int, _y: int) -> tuple[int, int, int]:
            pixel_calls[0] += 1
            return (0, 0, 0) if pixel_calls[0] == 1 else (255, 0, 0)

        p2 = MacroPlayer()
        with (
            mock.patch("core.player.time.perf_counter", side_effect=fake_perf),
            mock.patch.object(p2, "_wait_if_roblox_inactive", side_effect=fake_wait_inactive),
            mock.patch("core.pixel_trigger.get_pixel_rgb", side_effect=fake_pixel),
        ):
            ok_px, stop_px = p2._execute_wait_pixel(
                {"type": "wait_pixel", "x": 10, "y": 10, "rgb": [255, 0, 0], "timeout_sec": 0.5, "on_timeout": "stop"},
                require_roblox=True,
            )
            self.assertTrue(ok_px)
            self.assertFalse(stop_px)

        # wait_for_template pause compensation
        pause_calls[0] = 0
        fake_now[0] = 0.0
        tpl_calls = [0]

        def fake_find_tpl(_tpl, threshold=0.85):
            tpl_calls[0] += 1
            return None if tpl_calls[0] == 1 else (100, 100, 0.99)

        with (
            mock.patch("core.player.time.perf_counter", side_effect=fake_perf),
            mock.patch.object(p2, "_wait_if_roblox_inactive", side_effect=fake_wait_inactive),
            mock.patch("core.vision.find_template_on_screen", side_effect=fake_find_tpl),
        ):
            match, stopped = p2._wait_for_template(object(), threshold=0.85, timeout_sec=0.5, require_roblox=True, poll_interval=0.01)
            self.assertEqual(match, (100, 100, 0.99))
            self.assertFalse(stopped)

        # 5. RobloxMacroApp.closeEvent closes ManualStepOverlay (_picker / _snipper)
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            cm = ConfigManager(tmp_path / "config.json")
            pm = ProfileManager(tmp_path / "profiles")
            svc3 = MacroSuiteService(config_manager=cm, profile_manager=pm)
            ctrl3 = BackendController(service=svc3)
            with (
                mock.patch.object(svc3, "start_hotkeys"),
                mock.patch.object(ctrl3._monitor, "start"),
            ):
                win = RobloxMacroApp(controller=ctrl3)
                with (
                    mock.patch.object(win.manual_overlay, "close_overlay") as close_ov_mock,
                    mock.patch.object(win.manual_overlay._picker, "close") as close_pick_mock,
                    mock.patch.object(win.manual_overlay._snipper, "close") as close_snip_mock,
                ):
                    win.quit_application()
                    app.processEvents()
                close_ov_mock.assert_called_once()
                close_pick_mock.assert_called_once()
                close_snip_mock.assert_called_once()


class ConfigurationSafetyTests(unittest.TestCase):
    def test_invalid_numeric_values_fall_back_without_discarding_other_options(self) -> None:
        from core.config_manager import ConfigManager

        for value in (
            float("inf"), float("-inf"), float("nan"), "Infinity", "-Infinity", "NaN",
            "1e400", "invalid", None, [], {}, True,
        ):
            with self.subTest(value=value):
                afk = ConfigManager.sanitize_anti_afk(
                    {"min_interval": value, "max_interval": value, "mode": "safe_zoom"}
                )
                reconnect = ConfigManager.sanitize_reconnect(
                    {"load_delay_sec": value, "relaunch_load_delay": value, "enabled": True}
                )
                clicker = ConfigManager.sanitize_autoclicker(
                    {"min_ms": value, "max_ms": value, "target": "right"}
                )
                self.assertEqual((afk["min_interval"], afk["max_interval"], afk["mode"]),
                                 (45.0, 150.0, "safe_zoom"))
                self.assertEqual((reconnect["load_delay_sec"], reconnect["relaunch_load_delay"],
                                  reconnect["enabled"]), (15.0, 20, True))
                self.assertEqual((clicker["min_ms"], clicker["max_ms"], clicker["target"]),
                                 (45, 85, "right"))

    def test_numeric_ranges_and_legacy_values(self) -> None:
        from core.config_manager import ConfigManager

        for sanitize, keys, value, expected in (
            (ConfigManager.sanitize_anti_afk, ("min_interval", "max_interval"), -1, (45.0, 45.0)),
            (ConfigManager.sanitize_anti_afk, ("min_interval", "max_interval"), 1e100, (3600.0, 3600.0)),
            (ConfigManager.sanitize_anti_afk, ("min_interval", "max_interval"), 10**400, (45.0, 150.0)),
            (ConfigManager.sanitize_reconnect, ("load_delay_sec", "relaunch_load_delay"), -1, (3.0, 5)),
            (ConfigManager.sanitize_reconnect, ("load_delay_sec", "relaunch_load_delay"), 1e100, (120.0, 120)),
            (ConfigManager.sanitize_autoclicker, ("min_ms", "max_ms"), -1, (10, 10)),
            (ConfigManager.sanitize_autoclicker, ("min_ms", "max_ms"), 10**400, (5000, 5000)),
        ):
            with self.subTest(sanitizer=sanitize.__name__, expected=expected):
                config = sanitize(dict.fromkeys(keys, value))
                self.assertEqual(tuple(config[key] for key in keys), expected)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(
                '{"min_interval":"0.5","max_interval":"180.25",'
                '"reconnect":{"load_delay_sec":"18.5","relaunch_load_delay":"21.6"},'
                '"autoclicker":{"min_ms":"65","max_ms":85.9}}',
                encoding="utf-8",
            )
            config = ConfigManager(path).load()
            self.assertEqual(config["anti_afk"]["min_interval"], 0.5)
            self.assertEqual(config["anti_afk"]["max_interval"], 180.25)
            self.assertEqual(config["reconnect"]["load_delay_sec"], 18.5)
            self.assertEqual(config["reconnect"]["relaunch_load_delay"], 22)
            self.assertEqual(config["autoclicker"]["min_ms"], 65)
            self.assertEqual(config["autoclicker"]["max_ms"], 85)
            afk = ConfigManager.sanitize_anti_afk({"min_interval": 200, "max_interval": None})
            self.assertEqual(afk["max_interval"], 200)
            clicker = ConfigManager.sanitize_autoclicker({"min_ms": 200, "max_ms": None})
            self.assertEqual(clicker["max_ms"], 200)

    def test_load_and_save_recovers_non_finite_config(self) -> None:
        import json

        from core.config_manager import ConfigManager

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(
                '{"anti_afk":{"min_interval":Infinity,"max_interval":NaN},'
                '"reconnect":{"load_delay_sec":-Infinity,"relaunch_load_delay":"Infinity"},'
                '"autoclicker":{"min_ms":null,"max_ms":Infinity},"hotkeys":{"record":"ctrl+f6"}}',
                encoding="utf-8",
            )
            manager = ConfigManager(path)
            config = manager.load()
            self.assertEqual(config["hotkeys"]["record"], "ctrl+f6")
            self.assertEqual(config["anti_afk"]["min_interval"], 45.0)
            self.assertEqual(config["anti_afk"]["max_interval"], 150.0)
            self.assertEqual(config["reconnect"]["load_delay_sec"], 15.0)
            self.assertEqual(config["reconnect"]["relaunch_load_delay"], 20)
            self.assertEqual(config["autoclicker"]["min_ms"], 45)
            self.assertEqual(config["autoclicker"]["max_ms"], 85)
            json.dumps(config, allow_nan=False)
            manager.save_app({"language": "en"})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")),
                             {**config, "app": manager.load_app()})
            self.assertEqual(manager.load_app()["language"], "en")


class RecordingSafetyTests(unittest.TestCase):
    def setUp(self) -> None:
        from backend.service import BackendCallbacks, MacroSuiteService
        from core.config_manager import ConfigManager
        from core.profile_manager import ProfileManager

        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.toast = mock.Mock()
        self.service = MacroSuiteService(
            config_manager=ConfigManager(self.root / "config.json"),
            profile_manager=ProfileManager(self.root / "profiles"),
            callbacks=BackendCallbacks(on_toast=self.toast),
        )
        self.old_step = {"type": "mouse_move_rel", "dx": 12, "dy": 3, "delay": 0.1}
        self.service.steps = [self.old_step.copy()]
        self.service.create_profile("Example")
        self.enterContext(mock.patch("core.roblox_detector.get_roblox_client_rect", return_value=None))

    def test_failed_start_preserves_steps_and_dirty_for_clean_and_confirmed_profiles(self) -> None:
        for dirty in (False, True):
            with self.subTest(dirty=dirty):
                if dirty:
                    self.service.update_macro_settings(record_mouse_move=False)
                revision = self.service.state_revision
                start = mock.Mock(side_effect=RuntimeError("synthetic listener failure"))
                with mock.patch.object(self.service.recorder, "start", start):
                    if dirty:
                        self.assertFalse(self.service.toggle_recording())
                        start.assert_not_called()
                    with self.assertLogs("backend.service", level="ERROR"):
                        self.assertFalse(self.service.toggle_recording(
                            confirmed_revision=revision if dirty else None,
                        ))
                    start.assert_called_once()
                self.assertEqual(self.service.steps, [self.old_step])
                self.assertIs(self.service.is_dirty, dirty)
                self.assertEqual(self.service.state_revision, revision)
                self.assertFalse(self.service.is_recording)
                self.assertEqual(list(self.root.glob("profiles/*.json")),
                                 [self.root / "profiles" / "Example.json"])
        self.assertEqual(self.toast.call_count, 2)

    def test_partial_start_cleans_up_listeners_and_allows_retry(self) -> None:
        recorder = self.service.recorder
        for failing_stage in ("mouse_constructor", "mouse_start", "rect_start"):
            with self.subTest(stage=failing_stage):
                keyboard_listener = mock.Mock()
                mouse_listener = mock.Mock()
                rect_thread = mock.Mock()
                mouse_factory = mock.Mock(return_value=mouse_listener)
                failure = RuntimeError(failing_stage)
                if failing_stage == "mouse_constructor":
                    mouse_factory.side_effect = failure
                elif failing_stage == "mouse_start":
                    mouse_listener.start.side_effect = failure
                else:
                    rect_thread.start.side_effect = failure
                keyboard_listener.is_alive.return_value = failing_stage != "mouse_constructor"
                mouse_listener.is_alive.return_value = failing_stage == "rect_start"
                with (
                    mock.patch("core.recorder.keyboard.Listener", return_value=keyboard_listener),
                    mock.patch("core.recorder.mouse.Listener", mouse_factory),
                    mock.patch("core.recorder.threading.Thread", return_value=rect_thread),
                    self.assertLogs("backend.service", level="ERROR"),
                ):
                    self.assertFalse(self.service.toggle_recording())
                self.assertFalse(recorder.is_recording)
                self.assertIsNone(recorder._kb_listener)
                self.assertIsNone(recorder._mouse_listener)
                self.assertIsNone(recorder._rect_thread)
                keyboard_listener.stop.assert_called_once()
                if failing_stage == "mouse_constructor":
                    keyboard_listener.start.assert_not_called()
                    keyboard_listener.join.assert_not_called()
                else:
                    keyboard_listener.start.assert_called_once()
                    keyboard_listener.join.assert_called_once_with(timeout=0.3)
                    mouse_listener.stop.assert_called_once()
                if failing_stage == "rect_start":
                    mouse_listener.join.assert_called_once_with(timeout=0.3)
                self.assertEqual(self.service.steps, [self.old_step])

        with (
            mock.patch("core.recorder.keyboard.Listener", return_value=mock.Mock()),
            mock.patch("core.recorder.mouse.Listener", return_value=mock.Mock()),
        ):
            self.assertTrue(self.service.toggle_recording())
            self.assertEqual(self.service.stop_recording(), [self.old_step])
            self.assertFalse(self.service.is_dirty)
            self.assertTrue(self.service.toggle_recording())
            new_step = {"type": "mouse_move_rel", "dx": 5, "dy": 0}
            recorder._append_step(dict(new_step))
            steps = self.service.stop_recording()
            self.assertEqual(len(steps), 1)
            self.assertEqual(steps[0]["dx"], 5)
            self.assertTrue(self.service.is_dirty)

    def test_record_button_and_f6_share_confirmation_and_error_path(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from backend.qt_bridge import BackendController
        from ui.app import RobloxMacroApp

        app = QApplication.instance() or QApplication([])
        controller = BackendController(service=self.service)
        with mock.patch.object(controller, "start"):
            window = RobloxMacroApp(controller=controller)
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.hide)
        self.service.update_macro_settings(record_mouse_move=False)
        start = mock.Mock(side_effect=RuntimeError("synthetic hook failure"))

        def press_f6() -> None:
            controller.hotkeyTriggered.emit("record")
            app.processEvents()

        with mock.patch.object(self.service.recorder, "start", start):
            for trigger in (window.macro_tab.btn_record.click, press_f6):
                with self.subTest(trigger=trigger.__name__):
                    start.reset_mock()
                    trigger()
                    self.assertTrue(window.modal_overlay.isVisible())
                    window.modal_overlay.close_overlay()
                    start.assert_not_called()

                    trigger()
                    self.service.update_macro_settings(relative_mouse_mode=True)
                    window.modal_overlay._accept()
                    start.assert_not_called()

                    trigger()
                    with self.assertLogs("backend.service", level="ERROR"):
                        window.modal_overlay._accept()
                    start.assert_called_once()
                    self.assertFalse(controller._drain_timer.isActive())
                    self.assertEqual(self.service.steps, [self.old_step])
                    self.assertTrue(self.service.is_dirty)
                    self.service.update_macro_settings(relative_mouse_mode=False)

        with (
            mock.patch("core.recorder.keyboard.Listener", return_value=mock.Mock()),
            mock.patch("core.recorder.mouse.Listener", return_value=mock.Mock()),
        ):
            for trigger in (window.macro_tab.btn_record.click, press_f6):
                trigger()
                window.modal_overlay._accept()
                self.assertTrue(controller._drain_timer.isActive())
                self.assertEqual(window.macro_tab.steps_table.rowCount(), 0)
                trigger()
                self.assertFalse(controller._drain_timer.isActive())
                self.assertEqual(window.macro_tab.steps_table.rowCount(), 1)
                self.assertEqual(self.service.steps, [self.old_step])
                self.assertTrue(self.service.is_dirty)


if __name__ == "__main__":
    unittest.main(verbosity=2)
