"""Macro playback engine and Smart Anti-AFK worker."""

from __future__ import annotations

from contextlib import nullcontext
import logging
import math
import random
import threading
import time
from typing import Any, Callable

from core import pixel_trigger, win_input
from core.mouse_bezier import allocate_move_budget

logger = logging.getLogger(__name__)

AFK_MODE_RANDOM = "random"
AFK_MODE_PING_PONG = "ping_pong"
AFK_MODE_SAFE_ZOOM = "safe_zoom"
VALID_AFK_MODES = {AFK_MODE_RANDOM, AFK_MODE_PING_PONG, AFK_MODE_SAFE_ZOOM}
UIPI_BLOCKED_MESSAGE = "Ввод заблокирован Windows (UIPI) — запустите макрос от имени администратора"


class MacroPlayer:
    """Play back recorded macro steps in a background thread."""

    def __init__(
        self,
        on_status: Callable[[str], None] | None = None,
        on_finished: Callable[[], None] | None = None,
        on_step: Callable[[int, int], None] | None = None,
        on_input_success: Callable[[], None] | None = None,
        on_uipi_blocked: Callable[[], None] | None = None,
    ) -> None:
        self.on_status = on_status
        self.on_finished = on_finished
        self.on_step = on_step
        self.on_input_success = on_input_success
        self.on_uipi_blocked = on_uipi_blocked

        self._lock = threading.Lock()
        self._input_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._held_keys: dict[str, tuple[int | None, bool | None, int | None]] = {}
        self._held_buttons: set[str] = set()

    @property
    def is_playing(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def start(
        self,
        steps: list[dict[str, Any]],
        loops: int = 1,
        infinite: bool = False,
        speed: float = 1.0,
        randomize_timing: bool = True,
        require_roblox: bool | Callable[[], bool] = True,
        smooth_mouse: bool = False,
    ) -> bool:
        if not steps:
            self._emit_status("Список шагов пуст.")
            return False

        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return False
            self._stop_event.clear()
            steps_copy = [dict(s) for s in steps]
            self._thread = threading.Thread(
                target=self._run,
                args=(
                    steps_copy,
                    max(1, int(loops)),
                    bool(infinite),
                    max(0.1, float(speed)),
                    bool(randomize_timing),
                    require_roblox,
                    bool(smooth_mouse),
                ),
                daemon=True,
                name="MacroPlayerThread",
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

    def _emit_status(self, message: str) -> None:
        if self.on_status is not None:
            self.on_status(message)

    @staticmethod
    def _should_require_roblox(require_roblox: bool | Callable[[], bool]) -> bool:
        return bool(require_roblox()) if callable(require_roblox) else bool(require_roblox)

    def _release_all_inputs(self) -> None:
        with self._input_lock:
            keys_snapshot = list(self._held_keys.items())
            self._held_keys.clear()
            buttons_snapshot = list(self._held_buttons)
            self._held_buttons.clear()

        for key_name, (scan_code, extended, vk) in keys_snapshot:
            try:
                win_input.key_up(key_name=key_name, scan_code=scan_code, extended=extended, vk=vk)
            except Exception as exc:
                logger.warning("Failed to release key %s: %s", key_name, exc)

        for btn in buttons_snapshot:
            try:
                win_input.mouse_up(button=btn)
            except Exception as exc:
                logger.warning("Failed to release button %s: %s", btn, exc)

    def _wait_if_roblox_inactive(self, require_roblox: bool | Callable[[], bool]) -> bool:
        """Block until Roblox is active or stopped. Returns False if stopped."""
        waiting_logged = False
        while not self._stop_event.is_set():
            if not self._should_require_roblox(require_roblox):
                return True
            if win_input.is_roblox_active():
                return True
            if not waiting_logged:
                self._release_all_inputs()
                self._emit_status("Пауза: ожидание активного окна Roblox...")
                waiting_logged = True
            self._stop_event.wait(0.25)
        return False

    def _sleep_interruptible(
        self,
        seconds: float,
        require_roblox: bool | Callable[[], bool],
    ) -> bool:
        remaining = max(0.0, seconds)
        while remaining > 0 and not self._stop_event.is_set():
            if not self._wait_if_roblox_inactive(require_roblox):
                return False
            chunk = min(0.05, remaining)
            t0 = time.perf_counter()
            if self._stop_event.wait(chunk):
                return False
            remaining -= time.perf_counter() - t0
        return not self._stop_event.is_set()

    def _execute_step(self, step: dict[str, Any]) -> bool:
        stype = step.get("type")
        ok = True
        if stype == "key_down":
            key_name = step.get("key")
            scan_code = step.get("scan_code")
            extended = step.get("extended")
            vk = step.get("vk")
            ok = win_input.key_down(key_name=key_name, scan_code=scan_code, extended=extended, vk=vk)
            if ok and key_name:
                with self._input_lock:
                    self._held_keys[str(key_name)] = (scan_code, extended, vk)
        elif stype == "key_up":
            key_name = step.get("key")
            scan_code = step.get("scan_code")
            extended = step.get("extended")
            vk = step.get("vk")
            ok = win_input.key_up(key_name=key_name, scan_code=scan_code, extended=extended, vk=vk)
            if key_name:
                with self._input_lock:
                    self._held_keys.pop(str(key_name), None)
        elif stype == "mouse_move":
            ok = win_input.move_mouse(int(step.get("x", 0)), int(step.get("y", 0)))
        elif stype == "mouse_move_rel":
            ok = win_input.move_mouse_relative(int(step.get("dx", 0)), int(step.get("dy", 0)))
        elif stype == "wait":
            ok = True
        elif stype == "mouse_down":
            btn = str(step.get("button", "left"))
            ok = win_input.mouse_down(btn, step.get("x"), step.get("y"))
            if ok:
                with self._input_lock:
                    self._held_buttons.add(btn)
        elif stype == "mouse_up":
            btn = str(step.get("button", "left"))
            ok = win_input.mouse_up(btn, step.get("x"), step.get("y"))
            with self._input_lock:
                self._held_buttons.discard(btn)
        elif stype == "mouse_scroll":
            ok = win_input.mouse_scroll(
                int(step.get("dx", 0)),
                int(step.get("dy", 0)),
                step.get("x"),
                step.get("y"),
            )
        return ok

    def _execute_wait_pixel(
        self,
        step: dict[str, Any],
        require_roblox: bool | Callable[[], bool],
    ) -> tuple[bool, bool]:
        """Wait until pixel condition is met or timeout expires. Returns (ok, should_stop)."""
        x = int(step.get("x", 0))
        y = int(step.get("y", 0))
        raw_rgb = step.get("rgb") or (255, 255, 255)
        target_rgb = (int(raw_rgb[0]), int(raw_rgb[1]), int(raw_rgb[2]))
        tolerance = max(0, min(50, int(step.get("tolerance", 15))))
        condition = str(step.get("condition", "match")).strip().lower()
        timeout_sec = float(step.get("timeout_sec", 10.0))
        on_timeout = str(step.get("on_timeout", "continue")).strip().lower()

        self._emit_status(f"Ожидание пикселя ({x}, {y}) RGB{target_rgb}...")
        start_ts = time.perf_counter()

        while not self._stop_event.is_set():
            if not self._wait_if_roblox_inactive(require_roblox):
                return False, True

            try:
                actual_rgb = pixel_trigger.get_pixel_rgb(x, y)
                if pixel_trigger.evaluate_pixel_condition(actual_rgb, target_rgb, tolerance, condition):
                    return True, False
            except Exception as exc:
                logger.debug("wait_pixel capture error at (%s, %s): %s", x, y, exc)

            if timeout_sec > 0 and (time.perf_counter() - start_ts) >= timeout_sec:
                if on_timeout == "stop":
                    self._emit_status("Таймаут пиксельного триггера — остановка.")
                    return False, True
                self._emit_status("Таймаут пиксельного триггера — продолжение.")
                return True, False

            if self._stop_event.wait(0.02):
                return False, True

        return False, True

    @staticmethod
    def _plan_smooth_move(step: dict[str, Any], base_delay: float, speed: float) -> tuple[float, float]:
        """Compute (pre_sleep, move_duration) for smooth Bezier mouse transitions."""
        stype = step.get("type")
        if stype == "mouse_move" or (
            stype in ("mouse_down", "mouse_up", "mouse_scroll")
            and step.get("x") is not None
            and step.get("y") is not None
        ):
            sx, sy = win_input.get_cursor_pos()
            dist = math.hypot(int(step.get("x", 0)) - sx, int(step.get("y", 0)) - sy)
            return allocate_move_budget(base_delay, dist, speed=speed)
        if stype == "mouse_move_rel":
            dist = math.hypot(int(step.get("dx", 0)), int(step.get("dy", 0)))
            return allocate_move_budget(base_delay, dist, speed=speed)
        return base_delay, 0.0

    def _execute_smooth_step(
        self,
        step: dict[str, Any],
        move_duration: float,
        require_roblox: bool | Callable[[], bool],
        screen_metrics: win_input.VirtualScreenMetrics | None,
    ) -> bool:
        """Execute a mouse step using cubic Bezier curve interpolation."""
        stype = step.get("type")
        check_hwnd = win_input.get_foreground_hwnd() if self._should_require_roblox(require_roblox) else None
        on_focus_lost = (lambda: self._wait_if_roblox_inactive(require_roblox)) if check_hwnd else None

        if stype == "mouse_move":
            return win_input.move_mouse_bezier(
                int(step.get("x", 0)),
                int(step.get("y", 0)),
                move_duration,
                stop_event=self._stop_event,
                screen_metrics=screen_metrics,
                check_hwnd=check_hwnd,
                on_focus_lost=on_focus_lost,
            )

        if stype == "mouse_move_rel":
            return win_input.move_mouse_relative_bezier(
                int(step.get("dx", 0)),
                int(step.get("dy", 0)),
                move_duration,
                stop_event=self._stop_event,
                check_hwnd=check_hwnd,
                on_focus_lost=on_focus_lost,
            )

        if stype in ("mouse_down", "mouse_up", "mouse_scroll"):
            moved = win_input.move_mouse_bezier(
                int(step["x"]),
                int(step["y"]),
                move_duration,
                stop_event=self._stop_event,
                screen_metrics=screen_metrics,
                check_hwnd=check_hwnd,
                on_focus_lost=on_focus_lost,
            )
            if not moved or self._stop_event.is_set():
                return False
            step_at_cursor = dict(step)
            step_at_cursor["x"] = None
            step_at_cursor["y"] = None
            return self._execute_step(step_at_cursor)

        return self._execute_step(step)

    def _run(
        self,
        steps: list[dict[str, Any]],
        loops: int,
        infinite: bool,
        speed: float,
        randomize_timing: bool,
        require_roblox: bool | Callable[[], bool],
        smooth_mouse: bool = False,
    ) -> None:
        cycle = 0
        stopped_by_trigger = False
        timer_ctx = win_input.high_resolution_timer(1) if smooth_mouse else nullcontext()
        try:
            with timer_ctx:
                while not self._stop_event.is_set() and not stopped_by_trigger and (infinite or cycle < loops):
                    cycle += 1
                    cycle_label = f"∞ (#{cycle})" if infinite else f"{cycle}/{loops}"
                    self._emit_status(f"Воспроизведение макроса: цикл {cycle_label}")
                    screen_metrics = win_input.get_virtual_screen_metrics() if smooth_mouse else None

                    for idx, step in enumerate(steps):
                        if self._stop_event.is_set():
                            break

                        base_delay = float(step.get("delay", 0.0)) / speed
                        if randomize_timing and base_delay > 0:
                            base_delay *= random.uniform(0.85, 1.15)

                        if smooth_mouse:
                            pre_sleep, move_duration = self._plan_smooth_move(step, base_delay, speed)
                        else:
                            pre_sleep, move_duration = base_delay, 0.0

                        if not self._sleep_interruptible(pre_sleep, require_roblox):
                            break
                        if not self._wait_if_roblox_inactive(require_roblox):
                            break

                        if step.get("type") == "wait_pixel":
                            step_ok, should_stop = self._execute_wait_pixel(step, require_roblox)
                            if should_stop:
                                stopped_by_trigger = True
                                if self.on_step is not None:
                                    self.on_step(idx, cycle)
                                break
                        elif move_duration > 0.0:
                            step_ok = self._execute_smooth_step(step, move_duration, require_roblox, screen_metrics)
                        else:
                            step_ok = self._execute_step(step)
                        if not step_ok and win_input.consume_input_blocked():
                            self._emit_status(UIPI_BLOCKED_MESSAGE)
                            if self.on_uipi_blocked is not None:
                                self.on_uipi_blocked()
                        elif step_ok and self.on_input_success is not None:
                            if self._should_require_roblox(require_roblox) or win_input.is_roblox_active():
                                self.on_input_success()
                        if self.on_step is not None:
                            self.on_step(idx, cycle)
        finally:
            self._release_all_inputs()
            pixel_trigger.close_thread_sct()
            with self._lock:
                if self._thread is threading.current_thread():
                    self._thread = None
            if self._stop_event.is_set() or stopped_by_trigger:
                self._emit_status("Воспроизведение остановлено.")
            else:
                self._emit_status("Воспроизведение завершено.")
            if self.on_finished is not None:
                self.on_finished()


class AntiAFKWorker:
    """Smart Anti-AFK worker supporting random taps, ping-pong movement, and safe zoom."""

    DEFAULT_KEYS = ["w", "a", "s", "d", "space"]
    PING_PONG_PAIRS = (("w", "s"), ("a", "d"))

    def __init__(
        self,
        on_status: Callable[[str], None] | None = None,
        on_action: Callable[[str, float, float], None] | None = None,
        on_finished: Callable[[], None] | None = None,
        on_uipi_blocked: Callable[[], None] | None = None,
    ) -> None:
        self.on_status = on_status
        self.on_action = on_action
        self.on_finished = on_finished
        self.on_uipi_blocked = on_uipi_blocked

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def start(
        self,
        min_interval: float = 45.0,
        max_interval: float = 150.0,
        allowed_keys: list[str] | None = None,
        mode: str = AFK_MODE_RANDOM,
        require_roblox: bool | Callable[[], bool] = True,
        auto_focus: bool | Callable[[], bool] = False,
    ) -> bool:
        normalized_mode = mode if mode in VALID_AFK_MODES else AFK_MODE_RANDOM
        raw_keys = self.DEFAULT_KEYS if allowed_keys is None else allowed_keys
        keys = [k.strip().lower() for k in raw_keys if k.strip()]
        if normalized_mode == AFK_MODE_RANDOM and not keys:
            self._emit_status("Ошибка Анти-АФК: не выбрано ни одной клавиши.")
            return False

        min_sec = max(1.0, float(min_interval))
        max_sec = max(min_sec, float(max_interval))

        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return False
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run,
                args=(min_sec, max_sec, keys, normalized_mode, require_roblox, auto_focus),
                daemon=True,
                name="AntiAFKThread",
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

    def _emit_status(self, message: str) -> None:
        if self.on_status is not None:
            self.on_status(message)

    @staticmethod
    def _eval_flag(flag: bool | Callable[[], bool]) -> bool:
        return bool(flag()) if callable(flag) else bool(flag)

    def _press_and_hold(self, key: str, hold_sec: float) -> bool:
        if not win_input.key_down(key_name=key):
            return False
        try:
            self._stop_event.wait(hold_sec)
        finally:
            up_ok = win_input.key_up(key_name=key)
        return up_ok

    def _choose_ping_pong_pair(self, keys: list[str]) -> tuple[str, str]:
        key_set = set(keys)
        enabled_pairs = [pair for pair in self.PING_PONG_PAIRS if pair[0] in key_set and pair[1] in key_set]
        pool = enabled_pairs if enabled_pairs else list(self.PING_PONG_PAIRS)
        return random.choice(pool)

    def _execute_pattern(self, mode: str, keys: list[str]) -> tuple[bool, str, float]:
        if mode == AFK_MODE_PING_PONG:
            first_key, second_key = self._choose_ping_pong_pair(keys)
            hold_sec = random.uniform(0.15, 0.35)
            label = f"{first_key.upper()} ↔ {second_key.upper()}"
            if not self._press_and_hold(first_key, hold_sec):
                return False, label, hold_sec
            if self._stop_event.wait(0.1):
                return False, label, hold_sec
            ok_second = self._press_and_hold(second_key, hold_sec)
            return ok_second, label, hold_sec

        if mode == AFK_MODE_SAFE_ZOOM:
            hold_sec = 0.08
            label = "I → O (зум)"
            if not self._press_and_hold("i", hold_sec):
                return False, label, 0.2
            if self._stop_event.wait(0.2):
                return False, label, 0.2
            ok_out = self._press_and_hold("o", hold_sec)
            return ok_out, label, 0.2

        key = random.choice(keys)
        hold_sec = random.uniform(0.08, 0.25)
        ok = self._press_and_hold(key, hold_sec)
        return ok, key.upper(), hold_sec

    def _run(
        self,
        min_sec: float,
        max_sec: float,
        keys: list[str],
        mode: str,
        require_roblox: bool | Callable[[], bool],
        auto_focus: bool | Callable[[], bool],
    ) -> None:
        try:
            while not self._stop_event.is_set():
                wait_sec = random.uniform(min_sec, max_sec)
                remaining = wait_sec
                while remaining > 0 and not self._stop_event.is_set():
                    self._emit_status(f"Анти-АФК активен: следующее действие через {int(round(remaining))} с")
                    step = min(1.0, remaining)
                    if self._stop_event.wait(step):
                        return
                    remaining -= step

                if self._stop_event.is_set():
                    return

                use_auto_focus = self._eval_flag(auto_focus)
                if use_auto_focus and not win_input.is_roblox_active():
                    outcome: list[tuple[bool, str, float]] = []

                    def _run_focused() -> bool:
                        res = self._execute_pattern(mode, keys)
                        outcome.append(res)
                        return res[0]

                    win_input.focus_roblox_and_run(_run_focused)
                    if not outcome:
                        self._emit_status("Анти-АФК: окно RobloxPlayerBeta.exe не найдено.")
                        continue
                    ok, label, duration_sec = outcome[0]
                else:
                    waiting_logged = False
                    while not self._stop_event.is_set():
                        if not self._eval_flag(require_roblox) or win_input.is_roblox_active():
                            break
                        if not waiting_logged:
                            self._emit_status("Анти-АФК: ожидание активного окна Roblox...")
                            waiting_logged = True
                        if self._stop_event.wait(0.5):
                            return

                    if self._stop_event.is_set():
                        return

                    ok, label, duration_sec = self._execute_pattern(mode, keys)

                if not ok and win_input.consume_input_blocked():
                    self._emit_status(UIPI_BLOCKED_MESSAGE)
                    if self.on_uipi_blocked is not None:
                        self.on_uipi_blocked()
                    continue

                if ok:
                    if self.on_action is not None:
                        self.on_action(label, duration_sec, wait_sec)
                    self._emit_status(f"Анти-АФК: выполнено {label} ({duration_sec:.2f} с)")
        finally:
            with self._lock:
                if self._thread is threading.current_thread():
                    self._thread = None
            if self._stop_event.is_set():
                self._emit_status("Анти-АФК остановлен.")
            if self.on_finished is not None:
                self.on_finished()
