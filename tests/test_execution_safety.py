"""Deterministic task lifecycle tests. All injected input is mocked."""

import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest import mock


_app = None


def qt_app():
    # Keep one application alive for this module and the following UI tests.
    global _app
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    _app = QApplication.instance() or QApplication([])
    return _app


class ExecutionSafetyTests(unittest.TestCase):
    def make_service(self):
        from backend.service import MacroSuiteService
        from core.config_manager import ConfigManager
        from core.profile_manager import ProfileManager

        directory = self.enterContext(tempfile.TemporaryDirectory())
        root = Path(directory)
        svc = MacroSuiteService(ConfigManager(root / "config.json"), ProfileManager(root / "profiles"))
        svc.update_reconnect_config({"enabled": True, "auto_start_afk": True})
        svc.steps = [{"type": "wait", "delay": 60.0}]
        self.addCleanup(svc.shutdown)
        return svc

    def test_overlapping_key_and_button_keep_first_owner(self):
        svc = self.make_service()
        from core import win_input

        with (
            mock.patch.object(win_input, "key_down", return_value=True) as key_down,
            mock.patch.object(win_input, "key_up", return_value=True) as key_up,
            mock.patch.object(win_input, "mouse_down", return_value=True) as mouse_down,
            mock.patch.object(win_input, "mouse_up", return_value=True) as mouse_up,
        ):
            self.assertTrue(svc.player._execute_step({"type": "key_down", "scan_code": 0x11}))
            self.assertTrue(svc.player._execute_step({"type": "mouse_down", "button": "left"}))
            self.assertTrue(svc.autoclicker._press_target("right"))
            self.assertFalse(svc.anti_afk._press_and_hold("w", 0))
            self.assertFalse(svc.autoclicker._spam_once("left"))
            key_down.assert_called_once()
            key_up.assert_not_called()
            svc.autoclicker.stop()
            mouse_up.assert_called_once_with(button="right")
            svc.player.stop()
            key_up.assert_called_once()
            self.assertEqual(mouse_down.call_count, 2)
            mouse_up.assert_called_with(button="left")

    def test_watchdog_resume_stays_cancelled_across_new_cycle(self):
        svc = self.make_service()
        queue = []
        svc.callbacks.dispatch_to_main = queue.append
        with mock.patch.object(svc, "toggle_anti_afk") as start:
            svc._handle_watchdog_before_relaunch()
            svc._handle_watchdog_reconnected()
            svc.stop_all()
            svc._handle_watchdog_before_relaunch()
            svc._handle_watchdog_reconnected()
            for callback in queue:
                callback()
            start.assert_not_called()

    def test_watchdog_disable_invalidates_queued_resume_even_after_enable(self):
        svc = self.make_service()
        queue = []
        svc.callbacks.dispatch_to_main = queue.append
        with mock.patch.object(svc, "toggle_anti_afk") as start:
            svc._handle_watchdog_before_relaunch()
            svc._handle_watchdog_reconnected()
            self.assertEqual(len(queue), 1)
            svc.update_reconnect_config({"enabled": False})
            svc.update_reconnect_config({"enabled": True})
            queue.pop()()
            start.assert_not_called()

    def test_queued_hotkeys_cannot_start_after_stop_or_shutdown(self):
        from backend.qt_bridge import BackendController

        app = qt_app()
        svc = self.make_service()
        ctrl = BackendController(service=svc)
        with (
            mock.patch.object(svc, "start_playback") as play,
            mock.patch.object(svc, "start_autoclicker") as click,
        ):
            svc._emit_hotkey("play")
            svc._emit_hotkey("autoclicker_press")
            ctrl.stop_all()
            app.processEvents()
            play.assert_not_called()
            click.assert_not_called()
            svc._emit_hotkey("play")
            app.processEvents()
            play.assert_called_once()
            svc._emit_hotkey("autoclicker_press")
            ctrl.shutdown()
            app.processEvents()
            click.assert_not_called()

    def test_stop_does_not_join_a_blocked_player_and_allows_restart_after_cleanup(self):
        svc = self.make_service()
        entered = threading.Event()
        finish = threading.Event()
        with (
            mock.patch.object(svc.player, "_wait_if_roblox_inactive", return_value=True),
            mock.patch.object(svc.player, "_execute_step",
                              side_effect=lambda _: entered.set() or finish.wait(2)),
        ):
            svc.steps = [{"type": "wait"}]
            self.assertTrue(svc.start_playback())
            thread = svc.player._thread
            try:
                self.assertTrue(entered.wait(2))
                with mock.patch.object(thread, "join", wraps=thread.join) as join:
                    svc.stop_all()
                    join.assert_not_called()
                self.assertFalse(svc.start_playback())
            finally:
                finish.set()
                thread.join(2)
            self.assertFalse(thread.is_alive())
            self.assertTrue(svc.start_playback())

    def test_stop_during_recovery_and_explicit_restart_do_not_revive_old_attempt(self):
        svc = self.make_service()
        queued = []
        svc.callbacks.dispatch_to_main = queued.append
        svc._handle_watchdog_before_relaunch()
        svc.stop_all()
        self.assertTrue(svc.start_playback())
        svc._handle_watchdog_reconnected()
        self.assertEqual(queued, [])
        svc._handle_watchdog_before_relaunch()
        svc._handle_watchdog_reconnected()
        self.assertEqual(len(queued), 1)
        with mock.patch.object(svc, "toggle_anti_afk") as start:
            queued.pop()()
            start.assert_called_once()

    def test_shutdown_invalidates_watchdog_callback_and_direct_starts(self):
        svc = self.make_service()
        queued = []
        svc.callbacks.dispatch_to_main = queued.append
        svc._handle_watchdog_before_relaunch()
        svc._handle_watchdog_reconnected()
        self.assertEqual(len(queued), 1)
        svc.shutdown()
        with mock.patch.object(svc, "toggle_anti_afk") as start:
            queued.pop()()
            start.assert_not_called()
        self.assertFalse(svc.start_playback())
        self.assertFalse(svc.toggle_anti_afk())
        self.assertFalse(svc.start_autoclicker())

    def test_disable_during_recovery_cancels_remaining_relaunch_even_if_reenabled(self):
        svc = self.make_service()

        def disable_during_recovery():
            svc.update_reconnect_config({"enabled": False})
            svc.update_reconnect_config({"enabled": True})

        with (
            mock.patch("core.roblox_detector.terminate_roblox_processes", side_effect=disable_during_recovery),
            mock.patch("backend.reconnect_watchdog.os.startfile", create=True) as launch,
        ):
            svc.watchdog._perform_reconnect(
                svc.reconnect_config, "synthetic disconnect", launch_uri="roblox://placeId=1",
            )
        launch.assert_not_called()
        self.assertFalse(svc.watchdog.is_reconnecting)

    def test_autoclicker_release_invalidates_queued_watchdog_resume(self):
        svc = self.make_service()
        queued = []
        svc.callbacks.dispatch_to_main = queued.append
        svc.update_autoclicker_config({"activation_mode": "hold"})
        with mock.patch.object(type(svc.autoclicker), "is_running", new_callable=mock.PropertyMock, return_value=True):
            svc._handle_watchdog_before_relaunch()
        svc._handle_watchdog_reconnected()
        self.assertEqual(len(queued), 1)
        svc.stop_autoclicker()
        with mock.patch.object(svc, "start_autoclicker") as start, mock.patch.object(svc, "toggle_anti_afk"):
            queued.pop()()
            start.assert_not_called()

    def test_focus_loss_and_step_exception_release_only_player_inputs(self):
        from core import win_input

        svc = self.make_service()
        with (
            mock.patch.object(win_input, "key_down", return_value=True),
            mock.patch.object(win_input, "key_up", return_value=True) as key_up,
            mock.patch.object(win_input, "mouse_down", return_value=True),
            mock.patch.object(win_input, "mouse_up", return_value=True) as mouse_up,
            mock.patch.object(win_input, "is_roblox_active", side_effect=[False, True]),
            mock.patch.object(svc.player._stop_event, "wait", return_value=False),
        ):
            self.assertTrue(svc.autoclicker._press_target("right"))
            self.assertTrue(svc.player._execute_step({"type": "key_down", "key": "w"}))
            self.assertTrue(svc.player._wait_if_roblox_inactive(True))
            key_up.assert_called_once()
            mouse_up.assert_not_called()
            steps = [{"type": "key_down", "key": "a"}, {"type": "wait", "delay": "broken"}]
            with self.assertLogs("core.player", "WARNING"):
                svc.player._run(steps, 1, False, 1.0, False, False)
            self.assertEqual(key_up.call_count, 2)
            mouse_up.assert_not_called()
            svc.autoclicker.stop()
            mouse_up.assert_called_once_with(button="right")

    def test_stop_rejects_old_confirmation_and_late_recorder_hook(self):
        from core.recorder import mouse
        from backend.qt_bridge import BackendController

        app = qt_app()
        svc = self.make_service()
        ctrl = BackendController(service=svc)
        svc.update_macro_settings(record_mouse_move=False)
        revision = svc.state_revision
        ctrl.stop_all()
        with mock.patch.object(svc.recorder, "start") as start:
            ctrl.start_recording(revision)
            start.assert_not_called()

        listeners = []
        entered = threading.Event()
        release = threading.Event()

        def install_mouse(**callbacks):
            listeners.append(callbacks)
            return mock.Mock()

        def get_rect():
            if threading.current_thread() is old_hook:
                entered.set()
                release.wait(2)
            return None

        old_hook = threading.Thread(target=lambda: listeners[0]["on_click"](11, 12, mouse.Button.left, True))
        with (
            mock.patch("core.recorder.keyboard.Listener", return_value=mock.Mock()),
            mock.patch("core.recorder.mouse.Listener", side_effect=install_mouse),
            mock.patch("core.roblox_detector.get_roblox_client_rect", side_effect=get_rect),
        ):
            ctrl.start_recording(svc.state_revision)
            self.assertTrue(svc.is_recording)
            old_hook.start()
            try:
                self.assertTrue(entered.wait(2))
                ctrl.stop_all()
                ctrl.start_recording(svc.state_revision)
                self.assertTrue(svc.is_recording)
            finally:
                release.set()
                old_hook.join(2)
            self.assertFalse(old_hook.is_alive())
            self.assertEqual(svc.recorder.get_steps_snapshot(), [])
            ctrl.stop_all()
            app.processEvents()

    def test_watchdog_focus_fallback_preserves_held_alt(self):
        from core import win_input
        from core.roblox_detector import RobloxState

        svc = self.make_service()
        with (
            mock.patch.object(win_input, "key_down", return_value=True),
            mock.patch.object(win_input, "key_up", return_value=True),
            mock.patch.object(win_input, "is_roblox_active", return_value=False),
            mock.patch.object(win_input, "find_roblox_window", return_value=22),
            mock.patch.object(win_input.user32, "IsWindow", return_value=True),
            mock.patch.object(win_input.user32, "GetForegroundWindow", return_value=0),
            mock.patch.object(win_input.user32, "IsIconic", return_value=False),
            mock.patch.object(win_input.user32, "SetForegroundWindow", return_value=False),
            mock.patch.object(win_input.user32, "BringWindowToTop"),
            mock.patch.object(win_input.user32, "GetWindowThreadProcessId", return_value=1),
            mock.patch.object(win_input.kernel32, "GetCurrentThreadId", return_value=1),
            mock.patch.object(win_input, "_tap_vk_menu") as tap,
            mock.patch.object(win_input, "move_mouse", return_value=True),
            mock.patch.object(win_input, "mouse_down", return_value=True),
            mock.patch.object(win_input, "mouse_up", return_value=True),
            mock.patch("core.roblox_detector.get_roblox_window_rect", return_value=(0, 0, 800, 600)),
            mock.patch("core.roblox_detector.get_roblox_state", return_value=RobloxState.FOREGROUND),
            mock.patch("backend.reconnect_watchdog.is_disconnect_banner_visible", return_value=False),
            mock.patch.object(svc.watchdog._stop_event, "wait", return_value=False),
        ):
            self.assertTrue(svc.player._execute_step({"type": "key_down", "key": "alt_l"}))
            self.assertTrue(svc.watchdog._try_soft_reconnect_click())
            svc.player.stop()
            tap.assert_not_called()
            self.assertTrue(svc.watchdog._try_soft_reconnect_click())
            tap.assert_called_once()

    def test_f8_invalidates_already_queued_watchdog_and_hotkey(self):
        from backend.qt_bridge import BackendController

        app = qt_app()
        svc = self.make_service()
        ctrl = BackendController(service=svc)

        with (
            mock.patch.object(svc, "toggle_anti_afk") as afk,
            mock.patch.object(svc, "start_playback") as play,
        ):
            def emit_from_worker():
                svc._handle_watchdog_before_relaunch()
                svc._handle_watchdog_reconnected()
                svc._emit_hotkey("play")
                svc._emit_hotkey("stop")
                svc._emit_hotkey("play")

            thread = threading.Thread(target=emit_from_worker)
            thread.start()
            thread.join(2)
            self.assertFalse(thread.is_alive())
            app.processEvents()
            afk.assert_not_called()
            play.assert_called_once()

    def test_shutdown_releases_input_while_player_is_still_in_a_step(self):
        from core import win_input

        svc = self.make_service()
        waiting = threading.Event()
        unblock = threading.Event()

        def block_step(_step):
            self.assertTrue(svc.player._inputs.key_down(svc.player._stop_event, "w"))
            waiting.set()
            unblock.wait(4)
            return True

        svc.steps = [{"type": "wait"}]
        with (
            mock.patch.object(svc.player, "_wait_if_roblox_inactive", return_value=True),
            mock.patch.object(svc.player, "_execute_step", side_effect=block_step),
            mock.patch.object(win_input, "key_down", return_value=True),
            mock.patch.object(win_input, "key_up", return_value=True) as up,
        ):
            self.assertTrue(svc.start_playback())
            thread = svc.player._thread
            try:
                self.assertTrue(waiting.wait(2))
                svc.shutdown()
                self.assertTrue(thread.is_alive())
                up.assert_called_once()
            finally:
                unblock.set()
                thread.join(2)
            self.assertFalse(thread.is_alive())
            up.assert_called_once()

    def test_queued_playback_progress_is_dropped_after_stop(self):
        from backend.qt_bridge import BackendController

        app = qt_app()
        svc = self.make_service()
        svc.update_afk_config({"only_roblox": False})
        ctrl = BackendController(service=svc)
        progress = mock.Mock()
        ctrl.playbackStep.connect(progress)
        queued = threading.Event()
        unblock = threading.Event()

        def hold_after_emitting(step, cycle):
            svc._handle_playback_step(step, cycle)
            queued.set()
            unblock.wait(3)

        svc.steps = [{"type": "wait"}]
        with mock.patch.object(svc.player, "on_step", side_effect=hold_after_emitting):
            self.assertTrue(svc.start_playback())
            thread = svc.player._thread
            try:
                self.assertTrue(queued.wait(2))
                ctrl.stop_all()
                app.processEvents()
                progress.assert_not_called()
            finally:
                unblock.set()
                thread.join(2)
            self.assertFalse(thread.is_alive())

    def test_anti_afk_releases_hold_at_first_focus_loss_check(self):
        from core import win_input
        from core.player import AntiAFKWorker

        worker = AntiAFKWorker()
        with (
            mock.patch.object(win_input, "is_roblox_active", side_effect=[True, True, False]),
            mock.patch.object(win_input, "key_down", return_value=True),
            mock.patch.object(win_input, "key_up", return_value=True) as up,
            mock.patch.object(worker._stop_event, "wait", return_value=False) as wait,
        ):
            self.assertFalse(worker._press_and_hold("w", 0.25, require_roblox=True))
            up.assert_called_once()
            wait.assert_called_once_with(0.05)
