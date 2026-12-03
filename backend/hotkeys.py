"""Global hotkey parsing, formatting, and pauseable pynput GlobalHotKeys service."""

from __future__ import annotations

import logging
import threading
from typing import Callable

from pynput import keyboard

logger = logging.getLogger(__name__)

_MODIFIER_ORDER = ("ctrl", "alt", "shift", "cmd")
_MODIFIER_ALIASES = {
    "control": "ctrl",
    "ctrl_l": "ctrl",
    "ctrl_r": "ctrl",
    "alt_l": "alt",
    "alt_r": "alt",
    "alt_gr": "alt",
    "shift_l": "shift",
    "shift_r": "shift",
    "win": "cmd",
    "super": "cmd",
    "meta": "cmd",
    "cmd_l": "cmd",
    "cmd_r": "cmd",
}

_SPECIAL_TOKEN_MAP = {
    "escape": "esc",
    "return": "enter",
    "spacebar": "space",
    "prior": "page_up",
    "next": "page_down",
    "del": "delete",
    "ins": "insert",
    "pgup": "page_up",
    "pgdn": "page_down",
}

_PYNPUT_SPECIAL_KEYS = {
    "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10", "f11", "f12",
    "esc", "enter", "tab", "space", "backspace", "insert", "delete",
    "home", "end", "page_up", "page_down", "up", "down", "left", "right",
    "caps_lock", "num_lock", "scroll_lock", "pause", "print_screen",
}

_BADGE_DISPLAY_MAP = {
    "ctrl": "Ctrl",
    "alt": "Alt",
    "shift": "Shift",
    "cmd": "Win",
    "esc": "Esc",
    "enter": "Enter",
    "tab": "Tab",
    "space": "Space",
    "backspace": "Bksp",
    "insert": "Ins",
    "delete": "Del",
    "home": "Home",
    "end": "End",
    "page_up": "PgUp",
    "page_down": "PgDn",
    "up": "↑",
    "down": "↓",
    "left": "←",
    "right": "→",
    "caps_lock": "Caps",
    "num_lock": "Num",
    "scroll_lock": "ScrLk",
    "pause": "Pause",
    "print_screen": "PrtSc",
}


def normalize_hotkey(spec: str) -> str:
    """Normalize a hotkey string (e.g. 'Ctrl+F6' -> 'ctrl+f6')."""
    if not spec:
        return ""
    raw_parts = [p.strip().lower().strip("<>") for p in spec.split("+") if p.strip()]
    if not raw_parts:
        return ""

    mods: list[str] = []
    main_key = ""
    for part in raw_parts:
        mapped_mod = _MODIFIER_ALIASES.get(part, part)
        if mapped_mod in _MODIFIER_ORDER:
            if mapped_mod not in mods:
                mods.append(mapped_mod)
        else:
            main_key = _SPECIAL_TOKEN_MAP.get(part, part)

    if not main_key:
        return ""

    ordered_mods = [m for m in _MODIFIER_ORDER if m in mods]
    return "+".join([*ordered_mods, main_key])


def to_pynput_hotkey(spec: str) -> str:
    """Convert normalized hotkey string into pynput GlobalHotKeys syntax."""
    norm = normalize_hotkey(spec)
    if not norm:
        raise ValueError(f"Некорректная комбинация клавиш: {spec!r}")
    tokens: list[str] = []
    for part in norm.split("+"):
        if part in _MODIFIER_ORDER or part in _PYNPUT_SPECIAL_KEYS:
            tokens.append(f"<{part}>")
        else:
            tokens.append(part)
    return "+".join(tokens)


def format_hotkey_badge(spec: str) -> str:
    """Format a hotkey string into clean badge text (e.g. 'F6', 'Ctrl+F7')."""
    norm = normalize_hotkey(spec)
    if not norm:
        return "—"
    parts = norm.split("+")
    formatted: list[str] = []
    for part in parts:
        if part in _BADGE_DISPLAY_MAP:
            formatted.append(_BADGE_DISPLAY_MAP[part])
        elif part.startswith("f") and part[1:].isdigit():
            formatted.append(part.upper())
        elif len(part) == 1:
            formatted.append(part.upper())
        else:
            formatted.append(part.capitalize())
    return "+".join(formatted)


def extract_base_key(spec: str) -> str:
    """Return the non-modifier base key name for recorder ignore lists."""
    norm = normalize_hotkey(spec)
    if not norm:
        return ""
    return norm.split("+")[-1]


class GlobalHotkeyService:
    """Manage global pynput hotkeys with clean pause/resume and optional hold-to-run bindings."""

    def __init__(
        self,
        bindings: dict[str, str],
        callbacks: dict[str, Callable[[], None]],
        on_error: Callable[[str], None] | None = None,
        hold_callbacks: dict[str, tuple[Callable[[], None], Callable[[], None]]] | None = None,
    ) -> None:
        self._lock = threading.Lock()
        self._bindings = {k: normalize_hotkey(v) for k, v in bindings.items() if normalize_hotkey(v)}
        self._callbacks = dict(callbacks)
        self._hold_callbacks = dict(hold_callbacks or {})
        self._on_error = on_error
        self._listener: keyboard.GlobalHotKeys | None = None
        self._hold_listener: keyboard.Listener | None = None
        self._pressed_keys: set[str] = set()
        self._active_holds: set[str] = set()
        self._paused = False

    @property
    def is_paused(self) -> bool:
        with self._lock:
            return self._paused

    def get_bindings(self) -> dict[str, str]:
        with self._lock:
            return dict(self._bindings)

    def start(self) -> None:
        with self._lock:
            self._paused = False
            self._restart_locked()

    def stop(self) -> None:
        with self._lock:
            self._paused = True
            self._stop_locked()

    def pause(self) -> None:
        """Temporarily unhook global hotkeys while capturing a new hotkey."""
        with self._lock:
            self._paused = True
            self._stop_locked()

    def resume(self) -> None:
        """Re-enable global hotkeys after key capture finishes or cancels."""
        with self._lock:
            self._paused = False
            self._restart_locked()

    def update_bindings(
        self,
        bindings: dict[str, str],
        hold_callbacks: dict[str, tuple[Callable[[], None], Callable[[], None]]] | None = None,
    ) -> None:
        with self._lock:
            self._stop_locked()
            self._bindings = {k: normalize_hotkey(v) for k, v in bindings.items() if normalize_hotkey(v)}
            if hold_callbacks is not None:
                self._hold_callbacks = dict(hold_callbacks)
            if not self._paused:
                self._restart_locked()

    @staticmethod
    def _pynput_key_to_token(key: object) -> str:
        if isinstance(key, keyboard.Key):
            name = str(key.name).lower()
            return _MODIFIER_ALIASES.get(name, _SPECIAL_TOKEN_MAP.get(name, name))
        vk = getattr(key, "vk", None)
        if isinstance(vk, int):
            if 65 <= vk <= 90 or 48 <= vk <= 57:
                return chr(vk).lower()
            if 112 <= vk <= 135:
                return f"f{vk - 111}"
            vk_map = {32: "space", 13: "enter", 27: "esc", 9: "tab", 8: "backspace"}
            if vk in vk_map:
                return vk_map[vk]
        char = getattr(key, "char", None)
        if isinstance(char, str) and char and ord(char[0]) >= 32 and char.isascii():
            return char.lower()
        return ""

    def _stop_locked(self) -> None:
        listener = self._listener
        self._listener = None
        if listener is not None:
            try:
                listener.stop()
                if threading.current_thread() is not listener:
                    listener.join(timeout=0.3)
            except Exception as exc:
                logger.debug("Failed to stop GlobalHotKeys listener: %s", exc)

        hold_listener = self._hold_listener
        self._hold_listener = None
        if hold_listener is not None:
            try:
                hold_listener.stop()
                if threading.current_thread() is not hold_listener:
                    hold_listener.join(timeout=0.3)
            except Exception as exc:
                logger.debug("Failed to stop hold listener: %s", exc)
        self._pressed_keys.clear()
        for action in list(self._active_holds):
            pair = self._hold_callbacks.get(action)
            if pair is not None:
                try:
                    pair[1]()
                except Exception as exc:
                    logger.debug("Hold release callback failed during stop: %s", exc)
        self._active_holds.clear()

    def _restart_locked(self) -> None:
        self._stop_locked()
        hotkey_map: dict[str, Callable[[], None]] = {}
        hold_specs: dict[str, tuple[set[str], str, Callable[[], None], Callable[[], None]]] = {}

        for action, spec in self._bindings.items():
            if not spec:
                continue
            if action in self._hold_callbacks:
                parts = spec.split("+")
                mods = set(parts[:-1])
                base = parts[-1]
                on_press_cb, on_release_cb = self._hold_callbacks[action]
                hold_specs[action] = (mods, base, on_press_cb, on_release_cb)
                continue

            cb = self._callbacks.get(action)
            if cb is None:
                continue
            try:
                pynput_spec = to_pynput_hotkey(spec)
            except ValueError as exc:
                if self._on_error is not None:
                    self._on_error(str(exc))
                continue
            hotkey_map[pynput_spec] = cb

        if hotkey_map:
            try:
                listener = keyboard.GlobalHotKeys(hotkey_map)
                listener.daemon = True
                listener.start()
                self._listener = listener
            except Exception as exc:
                if self._on_error is not None:
                    self._on_error(f"Ошибка горячих клавиш: {exc}")

        if hold_specs:
            def _on_press(key: object) -> None:
                tok = self._pynput_key_to_token(key)
                if not tok:
                    return
                to_trigger: list[Callable[[], None]] = []
                with self._lock:
                    self._pressed_keys.add(tok)
                    for act, (mods, base, press_cb, _rel_cb) in hold_specs.items():
                        if act not in self._active_holds and tok == base and mods.issubset(self._pressed_keys):
                            self._active_holds.add(act)
                            to_trigger.append(press_cb)
                for cb in to_trigger:
                    try:
                        cb()
                    except Exception as exc:
                        logger.debug("Hold press callback failed: %s", exc)

            def _on_release(key: object) -> None:
                tok = self._pynput_key_to_token(key)
                if not tok:
                    return
                to_trigger: list[Callable[[], None]] = []
                with self._lock:
                    self._pressed_keys.discard(tok)
                    for act, (_mods, base, _press_cb, release_cb) in hold_specs.items():
                        if act in self._active_holds and tok == base:
                            self._active_holds.discard(act)
                            to_trigger.append(release_cb)
                for cb in to_trigger:
                    try:
                        cb()
                    except Exception as exc:
                        logger.debug("Hold release callback failed: %s", exc)

            try:
                hl = keyboard.Listener(on_press=_on_press, on_release=_on_release)
                hl.daemon = True
                hl.start()
                self._hold_listener = hl
            except Exception as exc:
                if self._on_error is not None:
                    self._on_error(f"Ошибка hold-хоткеев: {exc}")
