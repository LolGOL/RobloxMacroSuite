"""Auto-clicker and key/button hold engine with anti-cheat random intervals."""

from __future__ import annotations

import logging
import random
import threading
from typing import Callable

from core import win_input
from core.i18n import tr

logger = logging.getLogger(__name__)

ACTION_SPAM = "spam"
ACTION_HOLD = "hold"
ACTIVATION_TOGGLE = "toggle"
ACTIVATION_HOLD = "hold"

MOUSE_TARGETS = {"left", "right", "middle", "x1", "x2"}


class AutoClickerWorker:
    """Thread-safe auto-clicker (spam) and hold worker for mouse buttons or keyboard keys."""

    def __init__(
        self,
        on_status: Callable[[str], None] | None = None,
        on_finished: Callable[[], None] | None = None,
        on_input_success: Callable[[], None] | None = None,
        on_uipi_blocked: Callable[[], None] | None = None,
    ) -> None:
        self.on_status = on_status
        self.on_finished = on_finished
        self.on_input_success = on_input_success
        self.on_uipi_blocked = on_uipi_blocked

        self._lock = threading.Lock()
        self._input_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._held_button: str | None = None
        self._held_key: str | None = None

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def _emit_status(self, message: str) -> None:
        if self.on_status is not None:
            self.on_status(message)

    @staticmethod
    def _eval_flag(flag: bool | Callable[[], bool]) -> bool:
        return bool(flag()) if callable(flag) else bool(flag)

    @staticmethod
    def is_valid_target(target: str) -> bool:
        norm = target.strip().lower()
        if norm in MOUSE_TARGETS:
            return True
        scan, _ext = win_input.resolve_scan_code(key_name=norm)
        return scan > 0

    def start(
        self,
        target: str = "left",
        action_mode: str = ACTION_SPAM,
        min_ms: int = 45,
        max_ms: int = 85,
        require_roblox: bool | Callable[[], bool] = True,
    ) -> bool:
        norm_target = target.strip().lower() or "left"
        if not self.is_valid_target(norm_target):
            self._emit_status(tr("ac.unknown_target", target=target))
            return False

        mode = action_mode if action_mode in (ACTION_SPAM, ACTION_HOLD) else ACTION_SPAM
        low_ms = max(10, int(min_ms))
        high_ms = max(low_ms, int(max_ms))

        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return False
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run,
                args=(norm_target, mode, low_ms, high_ms, require_roblox),
                daemon=True,
                name="AutoClickerThread",
            )
            self._thread.start()
        return True

    def stop(self, wait: bool = False, timeout: float = 1.5) -> None:
        self._stop_event.set()
        if wait:
            with self._lock:
                thread = self._thread
            if thread is not None and thread.is_alive() and threading.current_thread() is not thread:
                thread.join(timeout=timeout)
        self._release_all_inputs()

    def _release_all_inputs(self) -> None:
        with self._input_lock:
            btn = self._held_button
            self._held_button = None
            key = self._held_key
            self._held_key = None

        if btn is not None:
            try:
                win_input.mouse_up(button=btn)
            except Exception as exc:
                logger.warning("Failed to release mouse button %s: %s", btn, exc)

        if key is not None:
            try:
                win_input.key_up(key_name=key)
            except Exception as exc:
                logger.warning("Failed to release key %s: %s", key, exc)

    def _press_target(self, target: str) -> bool:
        if target in MOUSE_TARGETS:
            ok = win_input.mouse_down(button=target)
            if ok:
                with self._input_lock:
                    self._held_button = target
            return ok
        ok = win_input.key_down(key_name=target)
        if ok:
            with self._input_lock:
                self._held_key = target
        return ok

    def _spam_once(self, target: str) -> bool:
        if target in MOUSE_TARGETS:
            if not win_input.mouse_down(button=target):
                return False
            with self._input_lock:
                self._held_button = target
            try:
                self._stop_event.wait(0.015)
            finally:
                up_ok = win_input.mouse_up(button=target)
                with self._input_lock:
                    if self._held_button == target:
                        self._held_button = None
            return up_ok

        if not win_input.key_down(key_name=target):
            return False
        with self._input_lock:
            self._held_key = target
        try:
            self._stop_event.wait(0.02)
        finally:
            up_ok = win_input.key_up(key_name=target)
            with self._input_lock:
                if self._held_key == target:
                    self._held_key = None
        return up_ok

    def _run(
        self,
        target: str,
        mode: str,
        low_ms: int,
        high_ms: int,
        require_roblox: bool | Callable[[], bool],
    ) -> None:
        label = target.upper()
        self._emit_status(
            tr("ac.active_hold", label=label)
            if mode == ACTION_HOLD
            else tr("ac.active_spam", label=label, low=low_ms, high=high_ms)
        )
        try:
            while not self._stop_event.is_set():
                if self._eval_flag(require_roblox) and not win_input.is_roblox_active():
                    self._release_all_inputs()
                    if self._stop_event.wait(0.15):
                        break
                    continue

                if mode == ACTION_HOLD:
                    with self._input_lock:
                        has_held = self._held_button is not None or self._held_key is not None
                    if not has_held:
                        ok = self._press_target(target)
                        if not ok and win_input.consume_input_blocked():
                            if self.on_uipi_blocked is not None:
                                self.on_uipi_blocked()
                        elif ok and self.on_input_success is not None:
                            self.on_input_success()
                    if self._stop_event.wait(0.1):
                        break
                else:
                    ok = self._spam_once(target)
                    if not ok and win_input.consume_input_blocked():
                        if self.on_uipi_blocked is not None:
                            self.on_uipi_blocked()
                    elif ok and self.on_input_success is not None:
                        self.on_input_success()
                    delay_sec = random.uniform(low_ms, high_ms) / 1000.0
                    if self._stop_event.wait(delay_sec):
                        break
        finally:
            self._release_all_inputs()
            with self._lock:
                if self._thread is threading.current_thread():
                    self._thread = None
            self._emit_status(tr("ac.stopped"))
            if self.on_finished is not None:
                self.on_finished()
