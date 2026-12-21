"""Background keyboard and mouse macro recorder using pynput."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Callable

from pynput import keyboard, mouse

from core import roblox_detector
from core.diagnostics import LOCAL
from core.win_input import resolve_scan_code

logger = logging.getLogger(__name__)

_SPECIAL_KEY_MAP: dict[keyboard.Key, str] = {
    keyboard.Key.space: "space",
    keyboard.Key.enter: "enter",
    keyboard.Key.tab: "tab",
    keyboard.Key.esc: "esc",
    keyboard.Key.backspace: "backspace",
    keyboard.Key.shift: "shift",
    keyboard.Key.shift_l: "shift_l",
    keyboard.Key.shift_r: "shift_r",
    keyboard.Key.ctrl: "ctrl",
    keyboard.Key.ctrl_l: "ctrl_l",
    keyboard.Key.ctrl_r: "ctrl_r",
    keyboard.Key.alt: "alt",
    keyboard.Key.alt_l: "alt_l",
    keyboard.Key.alt_r: "alt_r",
    keyboard.Key.caps_lock: "caps_lock",
    keyboard.Key.up: "up",
    keyboard.Key.down: "down",
    keyboard.Key.left: "left",
    keyboard.Key.right: "right",
    keyboard.Key.home: "home",
    keyboard.Key.end: "end",
    keyboard.Key.page_up: "page_up",
    keyboard.Key.page_down: "page_down",
    keyboard.Key.insert: "insert",
    keyboard.Key.delete: "delete",
    keyboard.Key.num_lock: "num_lock",
    keyboard.Key.scroll_lock: "scroll_lock",
    keyboard.Key.cmd: "cmd_l",
    keyboard.Key.cmd_l: "cmd_l",
    keyboard.Key.cmd_r: "cmd_r",
    keyboard.Key.f1: "f1",
    keyboard.Key.f2: "f2",
    keyboard.Key.f3: "f3",
    keyboard.Key.f4: "f4",
    keyboard.Key.f5: "f5",
    keyboard.Key.f6: "f6",
    keyboard.Key.f7: "f7",
    keyboard.Key.f8: "f8",
    keyboard.Key.f9: "f9",
    keyboard.Key.f10: "f10",
    keyboard.Key.f11: "f11",
    keyboard.Key.f12: "f12",
}

_MOUSE_BUTTON_MAP: dict[mouse.Button, str] = {
    mouse.Button.left: "left",
    mouse.Button.right: "right",
    mouse.Button.middle: "middle",
}


def normalize_pynput_key(key: keyboard.Key | keyboard.KeyCode) -> tuple[str, int | None, int, bool]:
    """Extract normalized key name, virtual key code, scan code, and extended flag."""
    if isinstance(key, keyboard.Key):
        name = _SPECIAL_KEY_MAP.get(key, getattr(key, "name", str(key)).lower())
        vk = getattr(getattr(key, "value", None), "vk", None)
        scan, ext = resolve_scan_code(key_name=name, vk=vk)
        return name, vk, scan, ext

    vk = getattr(key, "vk", None)
    char = getattr(key, "char", None)
    name = ""
    if char and len(char) == 1 and ord(char) >= 32:
        name = char.lower()
    elif vk is not None:
        if 65 <= vk <= 90 or 48 <= vk <= 57:
            name = chr(vk).lower()
        else:
            name = f"vk_{vk}"
    else:
        name = str(key).lower()

    scan, ext = resolve_scan_code(key_name=name, vk=vk)
    return name, vk, scan, ext


_MODIFIER_KEY_NAMES = {
    "ctrl", "ctrl_l", "ctrl_r",
    "alt", "alt_l", "alt_r",
    "shift", "shift_l", "shift_r",
    "cmd", "cmd_l", "cmd_r",
}

_MODIFIER_CANONICAL: dict[str, str] = {
    "ctrl": "ctrl", "ctrl_l": "ctrl", "ctrl_r": "ctrl",
    "alt": "alt", "alt_l": "alt", "alt_r": "alt",
    "shift": "shift", "shift_l": "shift", "shift_r": "shift",
    "cmd": "cmd", "cmd_l": "cmd", "cmd_r": "cmd",
}


class MacroRecorder:
    """Non-blocking background recorder for keyboard and mouse events."""

    def __init__(
        self,
        ignored_keys: set[str] | None = None,
        move_sample_interval: float = 0.015,
        move_min_distance: int = 4,
        record_mouse_move: bool = True,
        relative_mouse_mode: bool = False,
        on_step: Callable[[dict[str, Any], int], None] | None = None,
    ) -> None:
        self.move_sample_interval = move_sample_interval
        self.move_min_distance = max(0, int(move_min_distance))
        self.record_mouse_move = record_mouse_move
        self.relative_mouse_mode = relative_mouse_mode
        self.on_step = on_step

        self._lock = threading.Lock()
        self._ignored_keys_raw: set[str] = set()
        self._ignored_single_keys: set[str] = set()
        self._ignored_combos: list[tuple[frozenset[str], str]] = []
        self.ignored_keys = ignored_keys if ignored_keys is not None else {"f6", "f7", "f8"}

        self._recording = False
        self._steps: list[dict[str, Any]] = []
        self._last_event_time: float = 0.0
        self._last_move_time: float = 0.0
        self._last_move_pos: tuple[int, int] | None = None
        self._pressed_keys: set[str] = set()
        self._suppressed_keys: set[str] = set()
        self._kb_listener: keyboard.Listener | None = None
        self._mouse_listener: mouse.Listener | None = None
        self._rect_stop_event = threading.Event()
        self._rect_thread: threading.Thread | None = None
        self._cached_client_rect: tuple[int, int, int, int] | None = None
        self._rect_cache_ts: float = 0.0

    @property
    def ignored_keys(self) -> set[str]:
        with self._lock:
            return set(self._ignored_keys_raw)

    @ignored_keys.setter
    def ignored_keys(self, value: set[str] | None) -> None:
        raw_set = {str(k).strip().lower() for k in (value or set()) if str(k).strip()}
        single: set[str] = set()
        combos: list[tuple[frozenset[str], str]] = []
        for spec in raw_set:
            if "+" in spec:
                parts = [p.strip() for p in spec.split("+") if p.strip()]
                if len(parts) >= 2:
                    mods = frozenset(_MODIFIER_CANONICAL.get(p, p) for p in parts[:-1])
                    base = parts[-1]
                    if mods:
                        combos.append((mods, base))
                    else:
                        single.add(base)
                    continue
            single.add(spec)
        with self._lock:
            self._ignored_keys_raw = raw_set
            self._ignored_single_keys = single
            self._ignored_combos = combos

    @property
    def is_recording(self) -> bool:
        with self._lock:
            return self._recording

    def get_steps_snapshot(self, start: int = 0) -> list[dict[str, Any]]:
        """Return a thread-safe shallow copy of recorded steps."""
        with self._lock:
            return [dict(step) for step in self._steps[start:]]

    def _refresh_rect_loop(self, cancel: threading.Event) -> None:
        while not cancel.wait(0.15):
            try:
                rect = roblox_detector.get_roblox_client_rect()
            except Exception as exc:
                logger.debug("Recorder client_rect refresh failed: %s", exc)
                rect = None
            now = time.perf_counter()
            with self._lock:
                if cancel.is_set():
                    break
                self._cached_client_rect = rect
                self._rect_cache_ts = now

    def _get_cached_client_rect(self, cancel: threading.Event) -> tuple[int, int, int, int] | None:
        with self._lock:
            if self._rect_thread is not None and self._rect_thread.is_alive():
                return self._cached_client_rect
            now = time.perf_counter()
            if self._rect_cache_ts > 0.0 and (now - self._rect_cache_ts) < 0.15:
                return self._cached_client_rect
        rect = roblox_detector.get_roblox_client_rect()
        with self._lock:
            if not cancel.is_set():
                self._cached_client_rect = rect
                self._rect_cache_ts = time.perf_counter()
        return rect

    def start(
        self,
        record_mouse_move: bool | None = None,
        relative_mouse_mode: bool | None = None,
    ) -> None:
        initial_rect = roblox_detector.get_roblox_client_rect()
        listeners: list[keyboard.Listener | mouse.Listener] = []
        cancel = threading.Event()
        try:
            with self._lock:
                if self._recording:
                    return
                kb_listener = keyboard.Listener(
                    on_press=lambda key: self._on_key_press(key, cancel=cancel),
                    on_release=lambda key: self._on_key_release(key, cancel=cancel),
                )
                listeners.append(kb_listener)
                mouse_listener = mouse.Listener(
                    on_move=lambda x, y: self._on_mouse_move(x, y, cancel=cancel),
                    on_click=lambda x, y, button, pressed: self._on_mouse_click(x, y, button, pressed, cancel=cancel),
                    on_scroll=lambda x, y, dx, dy: self._on_mouse_scroll(x, y, dx, dy, cancel=cancel),
                )
                listeners.append(mouse_listener)
                rect_thread = threading.Thread(
                    target=self._refresh_rect_loop,
                    args=(cancel,),
                    daemon=True,
                    name="RecorderRectCacheThread",
                )
                for listener in listeners:
                    listener.daemon = True
                    listener.start()
                rect_thread.start()
                self._rect_stop_event = cancel

                if record_mouse_move is not None:
                    self.record_mouse_move = record_mouse_move
                if relative_mouse_mode is not None:
                    self.relative_mouse_mode = relative_mouse_mode
                self._steps = []
                self._pressed_keys.clear()
                self._suppressed_keys.clear()
                now = time.perf_counter()
                self._last_event_time = now
                self._last_move_time = now
                self._last_move_pos = None
                self._cached_client_rect = initial_rect
                self._rect_cache_ts = now
                self._kb_listener = kb_listener
                self._mouse_listener = mouse_listener
                self._rect_thread = rect_thread
                self._recording = True
        except Exception:
            cancel.set()
            # Callbacks may be waiting for _lock while the listeners stop.
            for listener in listeners:
                try:
                    listener.stop()
                except Exception as exc:
                    logger.debug("Cleanup listener after failed start: %s", exc)
            for listener in listeners:
                try:
                    if listener.is_alive():
                        listener.join(timeout=0.3)
                except Exception as exc:
                    logger.debug("Join listener after failed start: %s", exc)
            raise

    def stop(self) -> list[dict[str, Any]]:
        with self._lock:
            if not self._recording:
                return [dict(step) for step in self._steps]
            self._recording = False
            self._rect_stop_event.set()
            kb = self._kb_listener
            ms = self._mouse_listener
            self._kb_listener = None
            self._mouse_listener = None
            self._rect_thread = None

            open_keys: dict[str, dict[str, Any]] = {}
            open_buttons: dict[str, dict[str, Any]] = {}
            for step in self._steps:
                stype = step.get("type")
                if stype == "key_down":
                    k = step.get("key")
                    if isinstance(k, str) and k:
                        open_keys[k] = step
                elif stype == "key_up":
                    k = step.get("key")
                    if isinstance(k, str):
                        open_keys.pop(k, None)
                elif stype == "mouse_down":
                    b = step.get("button")
                    if isinstance(b, str) and b:
                        open_buttons[b] = step
                elif stype == "mouse_up":
                    b = step.get("button")
                    if isinstance(b, str):
                        open_buttons.pop(b, None)

            now = time.perf_counter()
            first_delay = (
                round(max(0.0, now - self._last_event_time), 4)
                if self._last_event_time > 0.0
                else 0.0
            )
            used_first_delay = False

            for btn, down_step in reversed(list(open_buttons.items())):
                delay = 0.0 if used_first_delay else first_delay
                used_first_delay = True
                up_step: dict[str, Any] = {
                    "type": "mouse_up",
                    "button": btn,
                    "delay": delay,
                }
                for field in ("coord_mode", "rel_x", "rel_y", "x", "y"):
                    if field in down_step:
                        up_step[field] = down_step[field]
                self._steps.append(up_step)

            for key_name, down_step in reversed(list(open_keys.items())):
                delay = 0.0 if used_first_delay else first_delay
                used_first_delay = True
                up_step = {
                    "type": "key_up",
                    "key": key_name,
                    "vk": down_step.get("vk"),
                    "scan_code": down_step.get("scan_code"),
                    "extended": bool(down_step.get("extended", False)),
                    "delay": delay,
                }
                self._steps.append(up_step)

            self._pressed_keys.clear()
            self._suppressed_keys.clear()
            self._last_move_pos = None
            self._cached_client_rect = None
            self._rect_cache_ts = 0.0
            steps_copy = [dict(step) for step in self._steps]

        for listener in (kb, ms):
            if listener is not None:
                try:
                    listener.stop()
                except Exception:
                    logger.warning("Could not stop a macro recording listener", extra=LOCAL)
        return steps_copy

    def _is_hotkey_combo_locked(self, name: str) -> bool:
        if name in self._ignored_single_keys:
            return True
        if not self._ignored_combos:
            return False
        active_mods = {
            _MODIFIER_CANONICAL[k]
            for k in self._pressed_keys
            if k in _MODIFIER_CANONICAL
        }
        if not active_mods:
            return False
        for mods, base in self._ignored_combos:
            if name == base and mods == active_mods:
                return True
        return False

    def _append_step(self, step: dict[str, Any], cancel: threading.Event | None = None) -> None:
        cancel = cancel if cancel is not None else self._rect_stop_event
        callback = self.on_step
        with self._lock:
            if cancel.is_set() or not self._recording:
                return
            now = time.perf_counter()
            delay = round(max(0.0, now - self._last_event_time), 4)
            self._last_event_time = now
            step["delay"] = delay
            self._steps.append(step)
            idx = len(self._steps)
            step_copy = dict(step)
        if callback is not None and not cancel.is_set():
            callback(step_copy, idx)

    def _on_key_press(self, key: keyboard.Key | keyboard.KeyCode, *, cancel: threading.Event | None = None) -> None:
        cancel = cancel if cancel is not None else self._rect_stop_event
        name, vk, scan, ext = normalize_pynput_key(key)
        if scan <= 0:
            return
        with self._lock:
            if cancel.is_set() or not self._recording or name in self._pressed_keys:
                return
            if self._is_hotkey_combo_locked(name):
                self._suppressed_keys.add(name)
                return
            self._pressed_keys.add(name)
        self._append_step(
            {
                "type": "key_down",
                "key": name,
                "vk": vk,
                "scan_code": scan,
                "extended": ext,
            },
            cancel,
        )

    def _on_key_release(self, key: keyboard.Key | keyboard.KeyCode, *, cancel: threading.Event | None = None) -> None:
        cancel = cancel if cancel is not None else self._rect_stop_event
        name, vk, scan, ext = normalize_pynput_key(key)
        if scan <= 0:
            return
        with self._lock:
            if cancel.is_set() or not self._recording:
                return
            if name in self._ignored_single_keys or name in self._suppressed_keys:
                self._suppressed_keys.discard(name)
                return
            self._pressed_keys.discard(name)
        self._append_step(
            {
                "type": "key_up",
                "key": name,
                "vk": vk,
                "scan_code": scan,
                "extended": ext,
            },
            cancel,
        )

    def _on_mouse_move(self, x: int, y: int, *, cancel: threading.Event | None = None) -> None:
        cancel = cancel if cancel is not None else self._rect_stop_event
        ix, iy = int(x), int(y)
        now = time.perf_counter()
        rel_step: dict[str, Any] | None = None
        abs_step: dict[str, Any] | None = None
        with self._lock:
            if cancel.is_set() or not self._recording or not self.record_mouse_move:
                return
            if (now - self._last_move_time) < self.move_sample_interval:
                return
            if self._last_move_pos is not None:
                dx = ix - self._last_move_pos[0]
                dy = iy - self._last_move_pos[1]
                if abs(dx) < self.move_min_distance and abs(dy) < self.move_min_distance:
                    return
                if self.relative_mouse_mode:
                    rel_step = {"type": "mouse_move_rel", "dx": dx, "dy": dy}
            elif self.relative_mouse_mode:
                # First move sample establishes baseline position for relative deltas
                self._last_move_time = now
                self._last_move_pos = (ix, iy)
                return

            self._last_move_time = now
            self._last_move_pos = (ix, iy)
            if not self.relative_mouse_mode:
                abs_step = {"type": "mouse_move"}

        if rel_step is not None:
            self._append_step(rel_step, cancel)
        elif abs_step is not None:
            client_rect = self._get_cached_client_rect(cancel)
            abs_step.update(roblox_detector.encode_point_for_step(ix, iy, client_rect))
            self._append_step(abs_step, cancel)

    def _on_mouse_click(self, x: int, y: int, button: mouse.Button, pressed: bool, *, cancel: threading.Event | None = None) -> None:
        cancel = cancel if cancel is not None else self._rect_stop_event
        btn_name = _MOUSE_BUTTON_MAP.get(button)
        if not btn_name:
            btn_name = getattr(button, "name", "left").lower()
            if btn_name not in {"left", "right", "middle", "x1", "x2"}:
                return
        with self._lock:
            if cancel.is_set() or not self._recording:
                return
            rel = self.relative_mouse_mode
        step: dict[str, Any] = {
            "type": "mouse_down" if pressed else "mouse_up",
            "button": btn_name,
        }
        if not rel:
            client_rect = roblox_detector.get_roblox_client_rect()
            step.update(roblox_detector.encode_point_for_step(int(x), int(y), client_rect))
        self._append_step(step, cancel)

    def _on_mouse_scroll(self, x: int, y: int, dx: int, dy: int, *, cancel: threading.Event | None = None) -> None:
        cancel = cancel if cancel is not None else self._rect_stop_event
        with self._lock:
            if cancel.is_set() or not self._recording:
                return
            rel = self.relative_mouse_mode
        step: dict[str, Any] = {
            "type": "mouse_scroll",
            "dx": int(dx),
            "dy": int(dy),
        }
        if not rel:
            client_rect = roblox_detector.get_roblox_client_rect()
            step.update(roblox_detector.encode_point_for_step(int(x), int(y), client_rect))
        self._append_step(step, cancel)
