"""Macro playback engine and Smart Anti-AFK worker."""

from __future__ import annotations

from contextlib import nullcontext
import logging
import math
import random
import threading
import time
from typing import Any, Callable

from core import pixel_trigger, roblox_detector, vision, win_input
from core.i18n import tr
from core.mouse_bezier import allocate_move_budget, compute_move_duration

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
            self._emit_status(tr("player.empty_steps"))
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
            for track_id, (scan_code, extended, vk) in list(self._held_keys.items()):
                try:
                    if win_input.key_up(key_name=track_id, scan_code=scan_code, extended=extended, vk=vk):
                        del self._held_keys[track_id]
                    else:
                        logger.warning("Failed to release key %s", track_id)
                except Exception as exc:
                    logger.warning("Failed to release key %s: %s", track_id, exc)

            for btn in tuple(self._held_buttons):
                try:
                    if win_input.mouse_up(button=btn):
                        self._held_buttons.remove(btn)
                    else:
                        logger.warning("Failed to release button %s", btn)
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

    def _wait_for_roblox_client_rect(
        self,
        require_roblox: bool | Callable[[], bool],
    ) -> tuple[int, int, int, int] | None:
        """Pause until Roblox client area is available or playback is stopped."""
        waiting_logged = False
        while not self._stop_event.is_set():
            if not self._should_require_roblox(require_roblox):
                return roblox_detector.get_roblox_client_rect()
            if win_input.is_roblox_active():
                rect = roblox_detector.get_roblox_client_rect()
                if rect is not None:
                    return rect
            if not waiting_logged:
                self._release_all_inputs()
                self._emit_status(tr("player.wait_roblox_rect"))
                waiting_logged = True
            self._stop_event.wait(0.25)
        return None

    def _resolve_step_coordinates(
        self,
        step: dict[str, Any],
        require_roblox: bool | Callable[[], bool],
        *,
        wait_if_missing: bool = True,
        emit_warning: bool = True,
    ) -> tuple[dict[str, Any], bool]:
        """Resolve window_rel coordinates into current screen pixels.

        Returns (resolved_step, used_fallback_without_rect).
        """
        if roblox_detector.get_step_coord_mode(step) != roblox_detector.COORD_MODE_WINDOW_REL:
            return step, False
        if step.get("type") not in ("mouse_move", "mouse_down", "mouse_up", "mouse_scroll", "wait_pixel"):
            return step, False

        client_rect = roblox_detector.get_roblox_client_rect()
        if client_rect is None and wait_if_missing and self._should_require_roblox(require_roblox):
            client_rect = self._wait_for_roblox_client_rect(require_roblox)

        if client_rect is not None:
            px, py = roblox_detector.window_rel_to_screen(
                float(step["rel_x"]),
                float(step["rel_y"]),
                client_rect,
            )
            resolved = dict(step)
            resolved["x"] = px
            resolved["y"] = py
            return resolved, False

        if self._stop_event.is_set():
            return step, False

        if step.get("x") is not None and step.get("y") is not None:
            fx, fy = int(step["x"]), int(step["y"])
            if emit_warning:
                logger.warning(
                    "Roblox client rect unavailable for window_rel step %s; using fallback (%s, %s)",
                    step.get("type"),
                    fx,
                    fy,
                )
                self._emit_status(tr("player.rect_fallback", x=fx, y=fy))
            return step, True

        if emit_warning:
            logger.warning(
                "Roblox client rect unavailable and no fallback x/y for window_rel step %s",
                step.get("type"),
            )
            self._emit_status(tr("player.rect_unavailable"))
        resolved = dict(step)
        resolved["x"] = None
        resolved["y"] = None
        return resolved, True

    def _execute_step(self, step: dict[str, Any]) -> bool:
        stype = step.get("type")
        ok = True
        is_win_rel = roblox_detector.get_step_coord_mode(step) == roblox_detector.COORD_MODE_WINDOW_REL
        if stype == "key_down":
            raw_key = step.get("key")
            key_name = str(raw_key).strip().lower() if raw_key else None
            scan_code = step.get("scan_code")
            extended = step.get("extended")
            vk = step.get("vk")
            track_id = key_name or (
                f"__scan:{int(scan_code or 0)}:{int(bool(extended))}:{int(vk or 0)}"
                if (scan_code or vk)
                else ""
            )
            with self._input_lock:
                if self._stop_event.is_set():
                    return False
                ok = win_input.key_down(key_name=key_name, scan_code=scan_code, extended=extended, vk=vk)
                if ok and track_id:
                    self._held_keys[track_id] = (scan_code, extended, vk)
        elif stype == "key_up":
            raw_key = step.get("key")
            key_name = str(raw_key).strip().lower() if raw_key else None
            scan_code = step.get("scan_code")
            extended = step.get("extended")
            vk = step.get("vk")
            track_id = key_name or (
                f"__scan:{int(scan_code or 0)}:{int(bool(extended))}:{int(vk or 0)}"
                if (scan_code or vk)
                else ""
            )
            with self._input_lock:
                ok = win_input.key_up(key_name=key_name, scan_code=scan_code, extended=extended, vk=vk)
                if ok and track_id:
                    self._held_keys.pop(track_id, None)
        elif stype == "mouse_move":
            if step.get("x") is None or step.get("y") is None:
                return False
            ok = win_input.move_mouse(int(step["x"]), int(step["y"]))
        elif stype == "mouse_move_rel":
            ok = win_input.move_mouse_relative(int(step.get("dx", 0) or 0), int(step.get("dy", 0) or 0))
        elif stype == "wait":
            ok = True
        elif stype == "mouse_down":
            if is_win_rel and (step.get("x") is None or step.get("y") is None):
                return False
            btn = str(step.get("button") or "left").strip().lower() or "left"
            with self._input_lock:
                if self._stop_event.is_set():
                    return False
                ok = win_input.mouse_down(btn, step.get("x"), step.get("y"))
                if ok:
                    self._held_buttons.add(btn)
        elif stype == "mouse_up":
            if is_win_rel and (step.get("x") is None or step.get("y") is None):
                return False
            btn = str(step.get("button") or "left").strip().lower() or "left"
            with self._input_lock:
                ok = win_input.mouse_up(btn, step.get("x"), step.get("y"))
                if ok:
                    self._held_buttons.discard(btn)
        elif stype == "mouse_scroll":
            if is_win_rel and (step.get("x") is None or step.get("y") is None):
                return False
            ok = win_input.mouse_scroll(
                int(step.get("dx", 0) or 0),
                int(step.get("dy", 0) or 0),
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
        resolved_init, warn_logged = self._resolve_step_coordinates(
            step,
            require_roblox,
            wait_if_missing=True,
            emit_warning=True,
        )
        if self._stop_event.is_set():
            return False, True

        x = resolved_init.get("x")
        y = resolved_init.get("y")
        raw_rgb = step.get("rgb")
        if isinstance(raw_rgb, (list, tuple)) and len(raw_rgb) >= 3:
            target_rgb = (int(raw_rgb[0]), int(raw_rgb[1]), int(raw_rgb[2]))
        else:
            target_rgb = (255, 255, 255)
        try:
            tolerance = max(0, min(50, int(step.get("tolerance") if step.get("tolerance") is not None else 15)))
        except (TypeError, ValueError):
            tolerance = 15
        condition = str(step.get("condition") or "match").strip().lower()
        try:
            timeout_sec = max(0.0, float(step.get("timeout_sec") if step.get("timeout_sec") is not None else 10.0))
        except (TypeError, ValueError):
            timeout_sec = 10.0
        on_timeout = str(step.get("on_timeout") or "continue").strip().lower()

        if x is not None and y is not None:
            self._emit_status(tr("player.wait_pixel", x=int(x), y=int(y), rgb=target_rgb))
        start_ts = time.perf_counter()

        while not self._stop_event.is_set():
            pause_t0 = time.perf_counter()
            if not self._wait_if_roblox_inactive(require_roblox):
                return False, True
            start_ts += time.perf_counter() - pause_t0

            resolved, used_fallback = self._resolve_step_coordinates(
                step,
                require_roblox,
                wait_if_missing=True,
                emit_warning=not warn_logged,
            )
            if used_fallback:
                warn_logged = True
            if self._stop_event.is_set():
                return False, True

            rx = resolved.get("x")
            ry = resolved.get("y")
            if rx is not None and ry is not None:
                try:
                    actual_rgb = pixel_trigger.get_pixel_rgb(int(rx), int(ry))
                    if pixel_trigger.evaluate_pixel_condition(actual_rgb, target_rgb, tolerance, condition):
                        return True, False
                except Exception as exc:
                    logger.debug("wait_pixel capture error at (%s, %s): %s", rx, ry, exc)

            if timeout_sec > 0 and (time.perf_counter() - start_ts) >= timeout_sec:
                if on_timeout == "stop":
                    self._emit_status(tr("player.wait_pixel_stop"))
                    return False, True
                self._emit_status(tr("player.wait_pixel_cont"))
                return True, False

            if self._stop_event.wait(0.02):
                return False, True

        return False, True

    def _decode_step_template(
        self,
        step: dict[str, Any],
        cache: dict[str, Any],
    ) -> Any | None:
        b64 = str(step.get("template_b64") or "").strip()
        if not b64:
            logger.warning("Image step '%s' has empty template_b64 — skipping", step.get("type"))
            self._emit_status(tr("player.image_missing"))
            return None
        cached = cache.get(b64)
        if cached is not None:
            return cached
        try:
            arr = vision.base64_to_rgb_array(b64)
        except Exception as exc:
            logger.warning("Failed to decode template_b64 for step '%s': %s", step.get("type"), exc)
            self._emit_status(tr("player.image_invalid"))
            return None
        cache[b64] = arr
        return arr

    def _wait_for_template(
        self,
        template_rgb: Any,
        *,
        threshold: float,
        timeout_sec: float,
        require_roblox: bool | Callable[[], bool],
        poll_interval: float = 0.18,
    ) -> tuple[tuple[int, int, float] | None, bool]:
        """Poll screen for template_rgb up to timeout_sec. Returns (match_or_None, stopped)."""
        start_ts = time.perf_counter()
        while not self._stop_event.is_set():
            pause_t0 = time.perf_counter()
            if not self._wait_if_roblox_inactive(require_roblox):
                return None, True
            start_ts += time.perf_counter() - pause_t0
            try:
                match = vision.find_template_on_screen(template_rgb, threshold=threshold)
            except Exception as exc:
                logger.debug("Template search error: %s", exc)
                match = None
            if match is not None:
                return match, False
            if timeout_sec <= 0.0 or (time.perf_counter() - start_ts) >= timeout_sec:
                return None, False
            if self._stop_event.wait(poll_interval):
                return None, True
        return None, True

    def _execute_image_step(
        self,
        step: dict[str, Any],
        require_roblox: bool | Callable[[], bool],
        speed: float,
        screen_metrics: win_input.VirtualScreenMetrics | None,
        template_cache: dict[str, Any],
    ) -> tuple[bool, bool]:
        """Execute 'click_image' or 'wait_image' step. Returns (ok, should_stop)."""
        stype = str(step.get("type") or "")
        template_rgb = self._decode_step_template(step, template_cache)
        if template_rgb is None:
            return False, False

        try:
            raw_thr = step.get("threshold")
            threshold = max(0.5, min(1.0, float(vision.DEFAULT_MATCH_THRESHOLD if raw_thr is None else raw_thr)))
        except (TypeError, ValueError):
            threshold = vision.DEFAULT_MATCH_THRESHOLD
        try:
            raw_tout = step.get("timeout_sec")
            timeout_sec = max(0.0, float(10.0 if raw_tout is None else raw_tout))
        except (TypeError, ValueError):
            timeout_sec = 10.0
        on_timeout = str(step.get("on_timeout") or "continue").strip().lower()
        fast_mode = stype == "click_image" and bool(step.get("fast_mode", False))
        poll_interval = 0.05 if fast_mode else 0.18
        actual_w = int(template_rgb.shape[1])
        actual_h = int(template_rgb.shape[0])
        self._emit_status(
            tr("player.image_searching", w=actual_w, h=actual_h, thr=int(round(threshold * 100)))
        )

        match, stopped = self._wait_for_template(
            template_rgb,
            threshold=threshold,
            timeout_sec=timeout_sec,
            require_roblox=require_roblox,
            poll_interval=poll_interval,
        )
        if stopped or self._stop_event.is_set():
            return False, True

        if match is None:
            logger.warning(
                "Template (%sx%s, thr=%.2f) not found within %.1fs for step '%s'",
                actual_w,
                actual_h,
                threshold,
                timeout_sec,
                stype,
            )
            if on_timeout == "stop":
                self._emit_status(tr("player.image_timeout_stop", secs=timeout_sec))
                return False, True
            self._emit_status(tr("player.image_timeout_continue", secs=timeout_sec))
            return False, False

        cx, cy, conf = match
        if stype == "wait_image":
            self._emit_status(tr("player.image_found", x=cx, y=cy, conf=int(round(conf * 100))))
            return True, False

        action_type = str(step.get("action_type") or "click").strip().lower()
        if action_type == "key":
            key_name = str(step.get("key_name") or "").strip().lower()
            if not key_name:
                logger.warning("Image step 'click_image' with action_type='key' has empty key_name — skipping")
                self._emit_status(tr("player.image_key_missing"))
                return False, False
            if not self._wait_if_roblox_inactive(require_roblox):
                return False, True
            with self._input_lock:
                if self._stop_event.is_set():
                    return False, True
                pressed = win_input.key_down(key_name=key_name)
                if pressed:
                    self._held_keys[key_name] = (None, None, None)
            if pressed:
                interrupted = self._stop_event.wait(0.03)
                with self._input_lock:
                    pressed = win_input.key_up(key_name=key_name)
                    if pressed:
                        self._held_keys.pop(key_name, None)
                if interrupted:
                    return False, True
                if pressed:
                    self._emit_status(
                        tr("player.image_key_pressed", key=key_name.upper(), x=cx, y=cy, conf=int(round(conf * 100)))
                    )
            else:
                logger.warning("Image step 'click_image' failed to press key '%s'", key_name)
            return pressed, False

        if fast_mode:
            if not self._wait_if_roblox_inactive(require_roblox):
                return False, True
            moved = win_input.move_mouse(cx, cy)
        else:
            # click_image: smooth Bezier move to match center and LMB click
            sx, sy = win_input.get_cursor_pos()
            dist = math.hypot(cx - sx, cy - sy)
            move_dur = compute_move_duration(dist, min_duration=0.05, max_duration=0.35, speed=speed)
            check_hwnd = win_input.get_foreground_hwnd() if self._should_require_roblox(require_roblox) else None
            on_focus_lost = (lambda: self._wait_if_roblox_inactive(require_roblox)) if check_hwnd else None

            moved = win_input.move_mouse_bezier(
                cx,
                cy,
                move_dur,
                stop_event=self._stop_event,
                screen_metrics=screen_metrics,
                check_hwnd=check_hwnd,
                on_focus_lost=on_focus_lost,
            )
        if not moved or self._stop_event.is_set():
            return False, self._stop_event.is_set()

        if not self._wait_if_roblox_inactive(require_roblox):
            return False, True

        with self._input_lock:
            if self._stop_event.is_set():
                return False, True
            clicked = win_input.mouse_down("left")
            if clicked:
                self._held_buttons.add("left")
        if clicked:
            interrupted = self._stop_event.wait(0.03)
            with self._input_lock:
                clicked = win_input.mouse_up("left")
                if clicked:
                    self._held_buttons.discard("left")
            if interrupted:
                return False, True
            if clicked:
                self._emit_status(tr("player.image_clicked", x=cx, y=cy, conf=int(round(conf * 100))))
        return clicked, False

    def _plan_smooth_move(self, step: dict[str, Any], base_delay: float, speed: float) -> tuple[float, float]:
        """Compute (pre_sleep, move_duration) for smooth Bezier mouse transitions."""
        stype = step.get("type")
        resolved, _ = self._resolve_step_coordinates(
            step,
            require_roblox=False,
            wait_if_missing=False,
            emit_warning=False,
        )
        if stype == "mouse_move" or (
            stype in ("mouse_down", "mouse_up", "mouse_scroll")
            and resolved.get("x") is not None
            and resolved.get("y") is not None
        ):
            if resolved.get("x") is None or resolved.get("y") is None:
                return base_delay, 0.0
            sx, sy = win_input.get_cursor_pos()
            dist = math.hypot(int(resolved["x"]) - sx, int(resolved["y"]) - sy)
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
            if step.get("x") is None or step.get("y") is None:
                return False
            return win_input.move_mouse_bezier(
                int(step["x"]),
                int(step["y"]),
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
            if step.get("x") is None or step.get("y") is None:
                return False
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
            step_at_cursor.pop("coord_mode", None)
            step_at_cursor.pop("rel_x", None)
            step_at_cursor.pop("rel_y", None)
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
        safe_steps = [s for s in steps if isinstance(s, dict)]
        has_image_steps = any(s.get("type") in ("click_image", "wait_image") for s in safe_steps)
        template_cache: dict[str, Any] = {}
        timer_ctx = win_input.high_resolution_timer(1) if (smooth_mouse or has_image_steps) else nullcontext()
        try:
            with timer_ctx:
                while not self._stop_event.is_set() and not stopped_by_trigger and (infinite or cycle < loops):
                    cycle += 1
                    cycle_label = f"∞ (#{cycle})" if infinite else f"{cycle}/{loops}"
                    self._emit_status(tr("player.cycle", cycle=cycle_label))
                    screen_metrics = (
                        win_input.get_virtual_screen_metrics()
                        if (smooth_mouse or has_image_steps)
                        else None
                    )

                    for idx, step in enumerate(safe_steps):
                        if self._stop_event.is_set():
                            break
                        try:
                            raw_delay = step.get("delay", 0.0)
                            base_delay = max(0.0, float(0.0 if raw_delay is None else raw_delay)) / speed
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

                            stype = step.get("type")
                            if stype == "wait_pixel":
                                step_ok, should_stop = self._execute_wait_pixel(step, require_roblox)
                                if should_stop:
                                    stopped_by_trigger = True
                                    if self.on_step is not None:
                                        self.on_step(idx, cycle)
                                    break
                            elif stype in ("click_image", "wait_image"):
                                step_ok, should_stop = self._execute_image_step(
                                    step,
                                    require_roblox,
                                    speed,
                                    screen_metrics,
                                    template_cache,
                                )
                                if should_stop:
                                    stopped_by_trigger = True
                                    if self.on_step is not None:
                                        self.on_step(idx, cycle)
                                    break
                            else:
                                exec_step, _ = self._resolve_step_coordinates(
                                    step,
                                    require_roblox,
                                    wait_if_missing=True,
                                    emit_warning=True,
                                )
                                if self._stop_event.is_set():
                                    break
                                if move_duration > 0.0:
                                    step_ok = self._execute_smooth_step(
                                        exec_step,
                                        move_duration,
                                        require_roblox,
                                        screen_metrics,
                                    )
                                else:
                                    step_ok = self._execute_step(exec_step)
                            if not step_ok and win_input.consume_input_blocked():
                                self._emit_status(UIPI_BLOCKED_MESSAGE)
                                if self.on_uipi_blocked is not None:
                                    self.on_uipi_blocked()
                            elif step_ok and self.on_input_success is not None:
                                if self._should_require_roblox(require_roblox) or win_input.is_roblox_active():
                                    self.on_input_success()
                            if self.on_step is not None:
                                self.on_step(idx, cycle)
                        except Exception as exc:
                            logger.warning("Skipping malformed macro step #%d (%s): %s", idx, step.get("type"), exc)
                            self._release_all_inputs()
                            continue
        finally:
            self._release_all_inputs()
            pixel_trigger.close_thread_sct()
            with self._lock:
                if self._thread is threading.current_thread():
                    self._thread = None
            if self._stop_event.is_set() or stopped_by_trigger:
                self._emit_status(tr("player.stopped"))
            else:
                self._emit_status(tr("player.finished"))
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
            self._emit_status(tr("afk.worker_no_keys"))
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
            label = tr("afk.zoom_label")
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
                    self._emit_status(tr("afk.worker_countdown", secs=int(round(remaining))))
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

                    win_input.focus_roblox_and_run(_run_focused, stop_event=self._stop_event)
                    if self._stop_event.is_set():
                        return
                    if not outcome:
                        self._emit_status(tr("afk.worker_not_found"))
                        continue
                    ok, label, duration_sec = outcome[0]
                else:
                    waiting_logged = False
                    while not self._stop_event.is_set():
                        if not self._eval_flag(require_roblox) or win_input.is_roblox_active():
                            break
                        if not waiting_logged:
                            self._emit_status(tr("afk.worker_waiting"))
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
                    self._emit_status(tr("afk.worker_done", label=label, dur=duration_sec))
        finally:
            with self._lock:
                if self._thread is threading.current_thread():
                    self._thread = None
            if self._stop_event.is_set():
                self._emit_status(tr("afk.worker_stopped"))
            if self.on_finished is not None:
                self.on_finished()
