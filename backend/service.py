"""Framework-agnostic backend service orchestrating macros, Anti-AFK, profiles, and settings."""

from __future__ import annotations

import copy
from dataclasses import dataclass
import logging
import math
from pathlib import Path
import threading
import time
from typing import Any, Callable

logger = logging.getLogger(__name__)

from core import roblox_detector, win_input
from core.autoclicker import ACTIVATION_HOLD, AutoClickerWorker
from core.diagnostics import LOCAL
from core.input_ownership import InputOwnership
from core.i18n import init_language, set_language, tr
from core.config_manager import (
    ConfigManager,
    DEFAULT_ANTI_AFK_CONFIG,
    DEFAULT_APP_CONFIG,
    DEFAULT_AUTOCLICKER_CONFIG,
    DEFAULT_HOTKEYS_CONFIG,
    DEFAULT_RECONNECT_CONFIG,
)
from core.player import (
    AFK_MODE_PING_PONG,
    AFK_MODE_RANDOM,
    AFK_MODE_SAFE_ZOOM,
    AntiAFKWorker,
    MacroPlayer,
)
from core.profile_manager import ProfileManager
from core.step_types import SUPPORTED_STEP_TYPES
from core.recorder import MacroRecorder
from core.roblox_detector import RobloxState
from backend import autostart
from backend.hotkeys import GlobalHotkeyService, normalize_hotkey
from backend.reconnect_watchdog import ReconnectWatchdog

AFK_KICK_LIMIT_SEC = 20 * 60

DEFAULT_MACRO_SETTINGS: dict[str, Any] = {
    "loops": 1,
    "infinite": False,
    "speed": 1.0,
    "randomize_timing": True,
    "record_mouse_move": True,
    "relative_mouse_mode": False,
    "smooth_mouse": False,
}

AFK_MODE_LABELS: dict[str, str] = {
    AFK_MODE_RANDOM: "Случайная",
    AFK_MODE_PING_PONG: "Ping-Pong",
    AFK_MODE_SAFE_ZOOM: "Безопасный зум",
}

AFK_MODE_HINTS: dict[str, str] = {
    AFK_MODE_RANDOM: "Случайная выбранная клавиша с удержанием 0.08–0.25 с.",
    AFK_MODE_PING_PONG: "W (0.15–0.35 с) → пауза 0.1 с → S (столько же), или A ↔ D — персонаж остаётся на точке.",
    AFK_MODE_SAFE_ZOOM: "Нажимает I и через 0.2 с возвращает O — не сдвигает персонажа.",
}

AFK_PRESETS: list[tuple[str, dict[str, Any]]] = [
    (
        "Прыжок 15–55с",
        {
            "min_interval": 15.0,
            "max_interval": 55.0,
            "mode": AFK_MODE_RANDOM,
            "allowed_keys": ["space"],
        },
    ),
    (
        "Фарм 60–180с",
        {
            "min_interval": 60.0,
            "max_interval": 180.0,
            "mode": AFK_MODE_SAFE_ZOOM,
        },
    ),
    (
        "Пинг 5–10м",
        {
            "min_interval": 300.0,
            "max_interval": 600.0,
            "mode": AFK_MODE_PING_PONG,
            "allowed_keys": ["w", "a", "s", "d"],
        },
    ),
]

def get_afk_mode_label(mode: str) -> str:
    """Return localized display label for an Anti-AFK mode."""
    keys = {
        AFK_MODE_RANDOM: "afk.mode_random",
        AFK_MODE_PING_PONG: "afk.mode_ping_pong",
        AFK_MODE_SAFE_ZOOM: "afk.mode_safe_zoom",
    }
    return tr(keys[mode]) if mode in keys else AFK_MODE_LABELS.get(mode, mode)


def get_afk_mode_hint(mode: str) -> str:
    """Return localized tooltip hint for an Anti-AFK mode."""
    keys = {
        AFK_MODE_RANDOM: "afk.hint_random",
        AFK_MODE_PING_PONG: "afk.hint_ping_pong",
        AFK_MODE_SAFE_ZOOM: "afk.hint_safe_zoom",
    }
    return tr(keys[mode]) if mode in keys else AFK_MODE_HINTS.get(mode, "")


def get_afk_presets() -> list[tuple[str, dict[str, Any]]]:
    """Return localized Anti-AFK presets."""
    key_map = ["afk.preset_jump", "afk.preset_farm", "afk.preset_ping"]
    return [(tr(key_map[i]), cfg) for i, (_title, cfg) in enumerate(AFK_PRESETS)]


def get_step_type_label(step_type: str) -> str:
    """Return localized display label for a macro step type."""
    key = f"step.{step_type}"
    translated = tr(key)
    return step_type if translated == key else translated


def _safe_float(val: Any, default: float) -> float:
    try:
        num = float(val)
        return num if math.isfinite(num) else default
    except (TypeError, ValueError, OverflowError):
        return default


def _safe_int(val: Any, default: int) -> int:
    try:
        return int(float(val))
    except (TypeError, ValueError, OverflowError):
        return default


def _format_window_rel_coords(step: dict[str, Any]) -> str:
    rx = _safe_float(step.get("rel_x"), 0.0) * 100.0
    ry = _safe_float(step.get("rel_y"), 0.0) * 100.0
    return f"{rx:.1f}%, {ry:.1f}% {tr('step.coord_win_tag')}"


def format_step_params(step: dict[str, Any]) -> str:
    """Format macro step parameters into a compact readable string."""
    if not isinstance(step, dict):
        return str(step)
    stype = step.get("type", "")
    is_win_rel = roblox_detector.get_step_coord_mode(step) == roblox_detector.COORD_MODE_WINDOW_REL
    if stype in ("key_down", "key_up"):
        key = str(step.get("key") or "?").upper()
        scan = _safe_int(step.get("scan_code"), 0)
        return f"{key} (0x{scan:02X})"
    if stype == "mouse_move":
        if is_win_rel:
            return _format_window_rel_coords(step)
        return f"X={step.get('x', 0)}, Y={step.get('y', 0)}"
    if stype == "mouse_move_rel":
        return f"dX={step.get('dx', 0)}, dY={step.get('dy', 0)}"
    if stype in ("mouse_down", "mouse_up"):
        btn = str(step.get("button") or "left").upper()
        if is_win_rel:
            return f"{btn} ({_format_window_rel_coords(step)})"
        if step.get("x") is None or step.get("y") is None:
            return btn
        return f"{btn} ({step.get('x', 0)}, {step.get('y', 0)})"
    if stype == "mouse_scroll":
        base = f"dx={step.get('dx', 0)}, dy={step.get('dy', 0)}"
        if is_win_rel:
            return f"{base} ({_format_window_rel_coords(step)})"
        return base
    if stype == "wait":
        unit = tr("afk.sec_suffix").strip()
        return f"{_safe_float(step.get('delay'), 0.0):.3f} {unit}"
    if stype == "wait_pixel":
        raw_rgb = step.get("rgb")
        if isinstance(raw_rgb, (list, tuple)) and len(raw_rgb) >= 3:
            rgb = (_safe_int(raw_rgb[0], 0), _safe_int(raw_rgb[1], 0), _safe_int(raw_rgb[2], 0))
        else:
            rgb = (0, 0, 0)
        cond = "≠" if str(step.get("condition") or "match").lower() == "mismatch" else "="
        tol = _safe_int(step.get("tolerance"), 15)
        tout = _safe_float(step.get("timeout_sec"), 10.0)
        unit = tr("afk.sec_suffix").strip()
        coords = (
            _format_window_rel_coords(step)
            if is_win_rel
            else f"{step.get('x', 0)},{step.get('y', 0)}"
        )
        return f"({coords}) RGB({rgb[0]},{rgb[1]},{rgb[2]}) {cond}±{tol} [{tout:g}{unit}]"
    if stype in ("click_image", "wait_image"):
        raw_size = step.get("template_size")
        if isinstance(raw_size, (list, tuple)):
            w = _safe_int(raw_size[0], 0) if len(raw_size) >= 1 else 0
            h = _safe_int(raw_size[1], 0) if len(raw_size) >= 2 else 0
        else:
            w, h = 0, 0
        thr_pct = int(round(_safe_float(step.get("threshold"), 0.85) * 100.0))
        tout = _safe_float(step.get("timeout_sec"), 10.0)
        details = f"≥{thr_pct}%, {tout:g}s"
        if stype == "click_image" and bool(step.get("fast_mode", False)):
            details += ", Fast"
        text = f"Image {w}×{h} ({details})"
        if stype == "click_image" and str(step.get("action_type") or "click").strip().lower() == "key":
            key_name = str(step.get("key_name") or "").strip().upper()
            if key_name:
                text += f" -> [{key_name}]"
        return text
    return str(step)


def format_step_tooltip(step: dict[str, Any]) -> str:
    """Return descriptive tooltip showing coordinate mode and fallback/screen coordinates."""
    if not isinstance(step, dict):
        return ""
    stype = step.get("type", "")
    if stype in ("click_image", "wait_image"):
        raw_size = step.get("template_size")
        if isinstance(raw_size, (list, tuple)):
            w = _safe_int(raw_size[0], 0) if len(raw_size) >= 1 else 0
            h = _safe_int(raw_size[1], 0) if len(raw_size) >= 2 else 0
        else:
            w, h = 0, 0
        thr_pct = int(round(_safe_float(step.get("threshold"), 0.85) * 100.0))
        tout = _safe_float(step.get("timeout_sec"), 10.0)
        tip = tr("step.image_tip", w=w, h=h, thr=thr_pct, timeout=tout)
        if stype == "click_image":
            if bool(step.get("fast_mode", False)):
                tip += " · Fast"
            if str(step.get("action_type") or "click").strip().lower() == "key":
                key_name = str(step.get("key_name") or "").strip().upper()
                if key_name:
                    tip += f" · [{key_name}]"
        return tip
    if stype not in ("mouse_move", "mouse_down", "mouse_up", "mouse_scroll", "wait_pixel"):
        return ""
    if roblox_detector.get_step_coord_mode(step) == roblox_detector.COORD_MODE_WINDOW_REL:
        rx = _safe_float(step.get("rel_x"), 0.0) * 100.0
        ry = _safe_float(step.get("rel_y"), 0.0) * 100.0
        fx = step.get("x")
        fy = step.get("y")
        return tr(
            "step.coord_win_tip",
            rx=rx,
            ry=ry,
            x="-" if fx is None else fx,
            y="-" if fy is None else fy,
        )
    if step.get("x") is None or step.get("y") is None:
        return ""
    return tr("step.coord_abs_tip", x=step.get("x", 0), y=step.get("y", 0))


@dataclass
class BackendCallbacks:
    """Callbacks invoked by MacroSuiteService (potentially from worker threads)."""

    on_status: Callable[[str], None] | None = None
    on_toast: Callable[[str, str], None] | None = None
    on_state_changed: Callable[[], None] | None = None
    on_recorded_step: Callable[[dict[str, Any], int], None] | None = None
    on_recording_finished: Callable[[list[dict[str, Any]]], None] | None = None
    on_playback_step: Callable[[int, int], None] | None = None
    on_playback_finished: Callable[[], None] | None = None
    on_anti_afk_action: Callable[[str, float, float], None] | None = None
    on_anti_afk_finished: Callable[[], None] | None = None
    on_uipi_blocked: Callable[[], None] | None = None
    on_hotkey_triggered: Callable[[str], None] | None = None
    on_roblox_action: Callable[[], None] | None = None
    dispatch_to_main: Callable[[Callable[[], None]], None] | None = None


class MacroSuiteService:
    """Independent backend owning macro logic, Anti-AFK, profiles, config, and global hotkeys."""

    def __init__(
        self,
        config_manager: ConfigManager | None = None,
        profile_manager: ProfileManager | None = None,
        callbacks: BackendCallbacks | None = None,
    ) -> None:
        self.callbacks = callbacks or BackendCallbacks()
        self.config_manager = config_manager or ConfigManager()
        self.profile_manager = profile_manager or ProfileManager()

        loaded = self.config_manager.load()
        self.afk_config: dict[str, Any] = copy.deepcopy(loaded.get("anti_afk", DEFAULT_ANTI_AFK_CONFIG))
        self.hotkeys: dict[str, str] = copy.deepcopy(loaded.get("hotkeys", DEFAULT_HOTKEYS_CONFIG))
        self.app_config: dict[str, Any] = copy.deepcopy(loaded.get("app", DEFAULT_APP_CONFIG))
        self.reconnect_config: dict[str, Any] = copy.deepcopy(loaded.get("reconnect", DEFAULT_RECONNECT_CONFIG))
        self.autoclicker_config: dict[str, Any] = copy.deepcopy(loaded.get("autoclicker", DEFAULT_AUTOCLICKER_CONFIG))
        self.app_config["autostart"] = autostart.is_autostart_enabled()
        init_language(self.app_config.get("language"))

        self.current_profile_name: str | None = None
        self._profile_metadata: dict[str, Any] = {}
        self.steps: list[dict[str, Any]] = []
        self.macro_settings: dict[str, Any] = dict(DEFAULT_MACRO_SETTINGS)
        self._state_lock = threading.RLock()
        self._is_dirty: bool = False
        self._state_revision: int = 0

        self._last_roblox_action_ts: float = time.monotonic()
        self._last_uipi_emit_ts: float = 0.0
        self._uipi_lock = threading.Lock()
        self._wd_resume_macro: bool = False
        self._wd_resume_afk: bool = False
        self._wd_resume_autoclicker: bool = False
        self._wd_cancelled_by_user: bool = False
        self._shutting_down: bool = False
        self._task_epoch = 0
        self._watchdog_epoch = 0
        self._wd_attempt_epoch: tuple[int, int] | None = None
        self._autoclicker_stop_epoch = 0

        self.recorder = MacroRecorder(
            ignored_keys=self._ignored_keys_from_hotkeys(),
            on_step=self._handle_recorded_step,
        )
        inputs = InputOwnership()
        self.player = MacroPlayer(
            on_status=self._emit_status,
            on_finished=self._handle_playback_finished,
            on_step=self._handle_playback_step,
            on_input_success=self._handle_roblox_action,
            on_uipi_blocked=self._handle_uipi_blocked,
            inputs=inputs,
        )
        self.anti_afk = AntiAFKWorker(
            on_status=self._emit_status,
            on_action=self._handle_anti_afk_action,
            on_finished=self._handle_anti_afk_finished,
            on_uipi_blocked=self._handle_uipi_blocked,
            inputs=inputs,
        )
        self.autoclicker = AutoClickerWorker(
            on_status=self._emit_status,
            on_finished=self._emit_state_changed,
            on_input_success=self._handle_roblox_action,
            on_uipi_blocked=self._handle_uipi_blocked,
            inputs=inputs,
        )
        self.watchdog = ReconnectWatchdog(
            get_config=self._get_reconnect_config_snapshot,
            get_inactivity_elapsed=self.get_inactivity_elapsed,
            on_status=self._emit_status,
            on_toast=self._emit_toast,
            on_before_relaunch=self._handle_watchdog_before_relaunch,
            on_reconnected=self._handle_watchdog_reconnected,
            inputs=inputs,
        )
        self.hotkey_service = GlobalHotkeyService(
            bindings=self.hotkeys,
            callbacks={
                "record": lambda: self._emit_hotkey("record"),
                "play": lambda: self._emit_hotkey("play"),
                "stop": lambda: self._emit_hotkey("stop"),
                "autoclicker": lambda: self._emit_hotkey("autoclicker"),
                "anti_afk": lambda: self._emit_hotkey("anti_afk"),
            },
            on_error=lambda msg: self._emit_toast(msg, "error"),
            hold_callbacks=self._build_hold_callbacks(),
        )
        win_input.set_input_blocked_callback(self._handle_uipi_blocked)

    # ---- Status & capability queries ----
    @property
    def is_recording(self) -> bool:
        return self.recorder.is_recording

    @property
    def is_playing(self) -> bool:
        return self.player.is_playing

    @property
    def is_afk_running(self) -> bool:
        return self.anti_afk.is_running

    @property
    def is_autoclicker_running(self) -> bool:
        return self.autoclicker.is_running

    @property
    def is_any_active(self) -> bool:
        return self.is_recording or self.is_playing or self.is_afk_running or self.is_autoclicker_running

    @property
    def is_dirty(self) -> bool:
        return self._is_dirty

    @property
    def state_revision(self) -> int:
        return self._state_revision

    @property
    def last_roblox_action_ts(self) -> float:
        return self._last_roblox_action_ts

    def get_inactivity_elapsed(self) -> float:
        with self._state_lock:
            last_ts = self._last_roblox_action_ts
        return min(float(AFK_KICK_LIMIT_SEC), max(0.0, time.monotonic() - last_ts))

    def is_roblox_active(self) -> bool:
        return roblox_detector.is_roblox_active()

    def get_roblox_state(self) -> RobloxState:
        return roblox_detector.get_roblox_state()

    def _get_reconnect_config_snapshot(self) -> dict[str, Any]:
        with self._state_lock:
            return dict(self.reconnect_config)

    def _build_hold_callbacks(self) -> dict[str, tuple[Callable[[], None], Callable[[], None]]]:
        with self._state_lock:
            mode = str(self.autoclicker_config.get("activation_mode", "toggle"))
        if mode == ACTIVATION_HOLD:
            return {
                "autoclicker": (
                    lambda: self._emit_hotkey("autoclicker_press"),
                    lambda: self._emit_hotkey("autoclicker_release"),
                )
            }
        return {}

    def _ignored_keys_from_hotkeys(self) -> set[str]:
        with self._state_lock:
            specs = list(self.hotkeys.values())
        ignored: set[str] = set()
        for spec in specs:
            norm = normalize_hotkey(spec)
            if norm:
                ignored.add(norm)
        return ignored or {"f6", "f7", "f8"}

    # ---- Callback forwarders ----
    def _emit_status(self, message: str) -> None:
        if self.callbacks.on_status is not None:
            self.callbacks.on_status(message)

    def _emit_toast(self, message: str, level: str = "info") -> None:
        if self.callbacks.on_toast is not None:
            self.callbacks.on_toast(message, level)

    def _emit_state_changed(self) -> None:
        if self.callbacks.on_state_changed is not None:
            self.callbacks.on_state_changed()

    def _emit_hotkey(self, action: str) -> None:
        if self.callbacks.on_hotkey_triggered is not None:
            self.callbacks.on_hotkey_triggered(action)

    def _handle_recorded_step(self, step: dict[str, Any], idx: int) -> None:
        if self.callbacks.on_recorded_step is not None:
            self.callbacks.on_recorded_step(step, idx)

    def _handle_playback_step(self, idx: int, cycle: int) -> None:
        if self.callbacks.on_playback_step is not None:
            self.callbacks.on_playback_step(idx, cycle)

    def _handle_playback_finished(self) -> None:
        if self.callbacks.on_playback_finished is not None:
            self.callbacks.on_playback_finished()
        self._emit_state_changed()

    def _handle_anti_afk_action(self, label: str, hold_sec: float, wait_sec: float) -> None:
        self._handle_roblox_action()
        if self.callbacks.on_anti_afk_action is not None:
            self.callbacks.on_anti_afk_action(label, hold_sec, wait_sec)

    def _handle_anti_afk_finished(self) -> None:
        if self.callbacks.on_anti_afk_finished is not None:
            self.callbacks.on_anti_afk_finished()
        self._emit_state_changed()

    def _handle_roblox_action(self) -> None:
        with self._state_lock:
            self._last_roblox_action_ts = time.monotonic()
        if self.callbacks.on_roblox_action is not None:
            self.callbacks.on_roblox_action()

    def _handle_uipi_blocked(self) -> None:
        now = time.monotonic()
        should_emit = False
        with self._uipi_lock:
            if (now - self._last_uipi_emit_ts) >= 5.0:
                self._last_uipi_emit_ts = now
                should_emit = True
        if should_emit and self.callbacks.on_uipi_blocked is not None:
            self.callbacks.on_uipi_blocked()

    # ---- Lifecycle & global hotkeys ----
    def start_hotkeys(self) -> None:
        self.hotkey_service.start()

    def pause_hotkeys(self) -> None:
        self.hotkey_service.pause()

    def resume_hotkeys(self) -> None:
        self.hotkey_service.resume()

    @property
    def task_epoch(self) -> int:
        with self._state_lock:
            return self._task_epoch

    def accepts_task_epoch(self, epoch: int) -> bool:
        with self._state_lock:
            return not self._shutting_down and self._task_epoch == epoch

    def _clear_watchdog_resume(self) -> None:
        self._wd_resume_macro = False
        self._wd_resume_afk = False
        self._wd_resume_autoclicker = False
        self._wd_attempt_epoch = None

    def _allow_future_watchdog_resume(self) -> None:
        if self._wd_cancelled_by_user:
            self._watchdog_epoch += 1
            self._clear_watchdog_resume()
            self._wd_cancelled_by_user = False

    def cancel_task_starts(self) -> int:
        """Invalidate starts already queued before a manual Stop."""
        with self._state_lock:
            self._task_epoch += 1
            self._state_revision += 1
            self._wd_cancelled_by_user = True
            self._clear_watchdog_resume()
            return self._task_epoch

    def shutdown(self) -> None:
        with self._state_lock:
            if self._shutting_down:
                return
            self._shutting_down = True
            self.cancel_task_starts()
        self.hotkey_service.stop()
        win_input.set_input_blocked_callback(None)
        workers = (self.watchdog, self.autoclicker, self.player, self.anti_afk)
        for worker in workers:
            worker.stop(wait=False)
        if self.recorder.is_recording:
            self.recorder.stop()
        deadline = time.monotonic() + 0.6
        for worker in workers:
            worker.stop(wait=True, timeout=max(0.0, deadline - time.monotonic()))
        # A worker may still be inside screen capture. Its stop flag prevents
        # further presses while we release any remaining inputs before exiting.
        for worker in workers:
            worker._release_all_inputs()

    def update_hotkey(self, action: str, new_spec: str) -> tuple[bool, str]:
        if action not in ("record", "play", "stop", "autoclicker", "anti_afk"):
            return False, tr("svc.unknown_action")
        norm = normalize_hotkey(new_spec)
        if not norm:
            return False, tr("svc.invalid_key")

        with self._state_lock:
            updated = dict(self.hotkeys)
            for other_action, other_spec in updated.items():
                if other_action != action and other_spec == norm:
                    updated[other_action] = updated[action]
            updated[action] = norm
            self.hotkeys = updated
            hotkeys_copy = dict(self.hotkeys)

        self.recorder.ignored_keys = self._ignored_keys_from_hotkeys()
        self.config_manager.save_hotkeys(hotkeys_copy)
        self.hotkey_service.update_bindings(hotkeys_copy)
        self._emit_state_changed()
        return True, tr("svc.hotkey_updated", key=norm.upper())

    def reset_hotkeys(self) -> None:
        with self._state_lock:
            self.hotkeys = copy.deepcopy(DEFAULT_HOTKEYS_CONFIG)
            hotkeys_copy = dict(self.hotkeys)
        self.recorder.ignored_keys = self._ignored_keys_from_hotkeys()
        self.config_manager.save_hotkeys(hotkeys_copy)
        self.hotkey_service.update_bindings(hotkeys_copy)
        self._emit_state_changed()

    # ---- App settings & autostart ----
    def update_app_setting(self, key: str, value: Any) -> tuple[bool, str]:
        if key == "autostart":
            ok, msg = autostart.set_autostart_enabled(bool(value))
            actual = autostart.is_autostart_enabled()
            with self._state_lock:
                self.app_config["autostart"] = actual
                self.config_manager.save_app(dict(self.app_config))
            self._emit_state_changed()
            return ok, msg

        if key == "language":
            lang = set_language(str(value))
            with self._state_lock:
                self.app_config["language"] = lang
                self.config_manager.save_app(dict(self.app_config))
            self._emit_state_changed()
            return True, ""

        if key in ("always_on_top", "close_to_tray", "start_minimized", "hud_overlay", "last_profile"):
            with self._state_lock:
                self.app_config[key] = value
                self.config_manager.save_app(dict(self.app_config))
            self._emit_state_changed()
            return True, ""

        return False, tr("svc.unknown_setting")

    # ---- Profiles & steps ----
    def list_profiles(self) -> list[str]:
        return self.profile_manager.list_profiles()

    def load_initial_profile(self) -> str | None:
        names = self.list_profiles()
        if not names:
            with self._state_lock:
                self.current_profile_name = None
                self._profile_metadata = {}
                self.steps = []
            return None
        with self._state_lock:
            preferred = self.app_config.get("last_profile")
        target = preferred if preferred in names else names[0]
        try:
            self.load_profile(target, persist_selection=False)
            return target
        except Exception as exc:
            logger.warning("Could not activate the initial macro profile", extra=LOCAL)
            with self._state_lock:
                self.current_profile_name = None
                self._profile_metadata = {}
                self.steps = []
                self.macro_settings = dict(DEFAULT_MACRO_SETTINGS)
                self._is_dirty = False
            self._emit_toast(f"{target}: {exc}", "warning")
            return None

    def load_profile(self, name: str, *, persist_selection: bool = True) -> dict[str, Any]:
        if self.is_recording or self.is_playing:
            raise RuntimeError(tr("svc.stop_before_profile"))
        data = self.profile_manager.load_profile(name)
        settings = data.get("settings") or {}
        if not isinstance(settings, dict):
            settings = {}
        next_settings = {**settings, **DEFAULT_MACRO_SETTINGS}
        if "loops" in settings:
            next_settings["loops"] = max(1, _safe_int(settings["loops"], 1))
        if "infinite" in settings:
            next_settings["infinite"] = bool(settings["infinite"])
        if "speed" in settings:
            next_settings["speed"] = max(0.1, _safe_float(settings["speed"], 1.0))
        if "randomize_timing" in settings:
            next_settings["randomize_timing"] = bool(settings["randomize_timing"])
        if "record_mouse_move" in settings:
            next_settings["record_mouse_move"] = bool(settings["record_mouse_move"])
        if "relative_mouse_mode" in settings:
            next_settings["relative_mouse_mode"] = bool(settings["relative_mouse_mode"])
        next_settings["smooth_mouse"] = bool(settings.get("smooth_mouse", False))

        with self._state_lock:
            loaded_name = self.profile_manager.sanitize_name(name)
            next_app_config = {**self.app_config, "last_profile": loaded_name}
            if persist_selection and next_app_config != self.app_config:
                self.config_manager.save_app(next_app_config)
            self.current_profile_name = loaded_name
            self._profile_metadata = {
                key: value for key, value in data.items()
                if key not in ("name", "version", "settings", "steps")
            }
            self.steps = list(data.get("steps") or [])
            self.macro_settings = next_settings
            self._is_dirty = False
            self._state_revision += 1
            self.app_config = next_app_config
            loaded_count = len(self.steps)
        self._emit_status(tr("svc.profile_loaded", name=loaded_name, count=loaded_count))
        self._emit_state_changed()
        return data

    def create_profile(self, name: str) -> str:
        safe = self.profile_manager.sanitize_name(name)
        if self.profile_manager.profile_exists(safe):
            raise FileExistsError(tr("svc.profile_exists", name=safe))
        with self._state_lock:
            steps_copy = [dict(s) for s in self.steps]
            settings_copy = self._export_macro_settings()
            metadata = dict(self._profile_metadata)
        self.profile_manager.save_profile(safe, steps_copy, settings_copy, metadata=metadata)
        with self._state_lock:
            self.current_profile_name = safe
            self._is_dirty = False
            self._state_revision += 1
            self.app_config["last_profile"] = safe
            self.config_manager.save_app(dict(self.app_config))
        self._emit_status(tr("svc.profile_created", name=safe))
        self._emit_state_changed()
        return safe

    def save_current_profile(self) -> str:
        with self._state_lock:
            if not self.current_profile_name:
                raise ValueError(tr("svc.no_profile"))
            name = self.current_profile_name
            steps_copy = [dict(s) for s in self.steps]
            settings_copy = self._export_macro_settings()
        self.profile_manager.save_profile(name, steps_copy, settings_copy)
        with self._state_lock:
            self._is_dirty = False
            self._state_revision += 1
        self._emit_status(tr("svc.profile_saved", name=name))
        self._emit_state_changed()
        return name

    def rename_profile(self, new_name: str) -> str:
        with self._state_lock:
            if not self.current_profile_name:
                raise ValueError(tr("svc.no_profile"))
            old_name = self.current_profile_name
        self.profile_manager.rename_profile(old_name, new_name)
        safe = self.profile_manager.sanitize_name(new_name)
        with self._state_lock:
            self.current_profile_name = safe
            self._state_revision += 1
            self.app_config["last_profile"] = safe
            self.config_manager.save_app(dict(self.app_config))
        self._emit_status(tr("svc.profile_renamed", name=safe))
        self._emit_state_changed()
        return safe

    def delete_current_profile(self) -> str:
        with self._state_lock:
            if not self.current_profile_name:
                raise ValueError(tr("svc.no_profile"))
            if self.is_recording or self.is_playing:
                raise RuntimeError(tr("svc.stop_before_delete"))
            deleted = self.current_profile_name
        self.profile_manager.delete_profile(deleted)
        with self._state_lock:
            self.current_profile_name = None
            self._profile_metadata = {}
            self.macro_settings = {
                key: self.macro_settings[key] for key in DEFAULT_MACRO_SETTINGS
            }
            self.steps = []
            self._is_dirty = False
            self._state_revision += 1
            self.app_config["last_profile"] = None
            self.config_manager.save_app(dict(self.app_config))
        self._emit_status(tr("svc.profile_deleted", name=deleted))
        self._emit_state_changed()
        return deleted

    def export_profile(self, target_path: str | Path) -> Path:
        """Export current steps and settings to a standalone JSON file."""
        dest = Path(target_path)
        with self._state_lock:
            payload = {
                **self._profile_metadata,
                "name": self.current_profile_name or dest.stem or "macro",
                "version": 1,
                "settings": self._export_macro_settings(),
                "steps": [dict(s) for s in self.steps],
            }
        self.profile_manager.write_profile_json(dest, payload)
        self._emit_status(tr("svc.profile_exported", name=dest.name))
        return dest

    def import_profile(self, source_path: str | Path, target_name: str | None = None) -> str:
        """Import a profile from JSON file, resolve name collisions, and activate it."""
        if self.is_recording or self.is_playing:
            raise RuntimeError(tr("svc.stop_before_import"))
        src = Path(source_path)
        profile = self.profile_manager.read_profile(src)
        steps = profile["steps"]
        base_name = target_name or profile["name"].strip()
        safe = self.profile_manager.sanitize_name(base_name)
        candidate = safe
        suffix = 2
        while self.profile_manager.profile_exists(candidate):
            candidate = self.profile_manager.sanitize_name(f"{safe}_{suffix}")
            suffix += 1

        self.profile_manager.save_profile(candidate, steps, profile["settings"], metadata=profile)
        self.load_profile(candidate)
        self._emit_status(tr("svc.profile_imported", name=candidate, count=len(steps)))
        return candidate

    def _export_macro_settings(self) -> dict[str, Any]:
        with self._state_lock:
            return {
                **self.macro_settings,
                "loops": max(1, int(self.macro_settings.get("loops", 1))),
                "infinite": bool(self.macro_settings.get("infinite", False)),
                "speed": max(0.1, float(self.macro_settings.get("speed", 1.0))),
                "randomize_timing": bool(self.macro_settings.get("randomize_timing", True)),
                "record_mouse_move": bool(self.macro_settings.get("record_mouse_move", True)),
                "relative_mouse_mode": bool(self.macro_settings.get("relative_mouse_mode", False)),
                "smooth_mouse": bool(self.macro_settings.get("smooth_mouse", False)),
            }

    def update_macro_settings(
        self,
        *,
        loops: int | None = None,
        infinite: bool | None = None,
        speed: float | None = None,
        randomize_timing: bool | None = None,
        record_mouse_move: bool | None = None,
        relative_mouse_mode: bool | None = None,
        smooth_mouse: bool | None = None,
    ) -> None:
        changed = False
        with self._state_lock:
            if loops is not None:
                val = max(1, int(loops))
                if self.macro_settings.get("loops") != val:
                    self.macro_settings["loops"] = val
                    changed = True
            if infinite is not None:
                val_b = bool(infinite)
                if self.macro_settings.get("infinite") != val_b:
                    self.macro_settings["infinite"] = val_b
                    changed = True
            if speed is not None:
                val_f = max(0.1, float(speed))
                if self.macro_settings.get("speed") != val_f:
                    self.macro_settings["speed"] = val_f
                    changed = True
            if randomize_timing is not None:
                val_b = bool(randomize_timing)
                if self.macro_settings.get("randomize_timing") != val_b:
                    self.macro_settings["randomize_timing"] = val_b
                    changed = True
            if record_mouse_move is not None:
                val_b = bool(record_mouse_move)
                if self.macro_settings.get("record_mouse_move") != val_b:
                    self.macro_settings["record_mouse_move"] = val_b
                    changed = True
            if relative_mouse_mode is not None:
                val_b = bool(relative_mouse_mode)
                if self.macro_settings.get("relative_mouse_mode") != val_b:
                    self.macro_settings["relative_mouse_mode"] = val_b
                    changed = True
            if smooth_mouse is not None:
                val_b = bool(smooth_mouse)
                if self.macro_settings.get("smooth_mouse") != val_b:
                    self.macro_settings["smooth_mouse"] = val_b
                    changed = True
            if changed:
                self._is_dirty = True
                self._state_revision += 1
        if changed:
            self._emit_state_changed()

    def update_step_delay(self, indices: list[int], new_delay: float) -> float:
        delay = round(max(0.0, float(new_delay)), 4)
        updated = False
        with self._state_lock:
            for idx in indices:
                if 0 <= idx < len(self.steps) and self.steps[idx].get("type") in SUPPORTED_STEP_TYPES:
                    self.steps[idx]["delay"] = delay
                    updated = True
            if updated:
                self._is_dirty = True
                self._state_revision += 1
        if updated:
            self._emit_status(tr("svc.delay_updated", delay=delay))
            self._emit_state_changed()
        return delay

    def delete_steps(self, indices: list[int]) -> bool:
        if self.is_recording or self.is_playing:
            return False
        removed = False
        with self._state_lock:
            for idx in sorted(set(indices), reverse=True):
                if 0 <= idx < len(self.steps):
                    self.steps.pop(idx)
                    removed = True
            if removed:
                self._is_dirty = True
                self._state_revision += 1
        if removed:
            self._emit_state_changed()
        return removed

    def move_step(self, index: int, direction: int) -> int | None:
        """Move a step up (direction=-1) or down (direction=+1). Returns new index or None."""
        moved = self.move_steps([index], direction)
        return moved[0] if moved else None

    def move_steps(self, indices: list[int], direction: int) -> list[int]:
        """Move one or more selected steps up (direction=-1) or down (direction=+1)."""
        if self.is_recording or self.is_playing or direction not in (-1, 1):
            return []
        with self._state_lock:
            unique = sorted(set(i for i in indices if 0 <= i < len(self.steps)))
            if not unique:
                return []
            if direction == -1:
                if unique[0] == 0:
                    return []
                for idx in unique:
                    self.steps[idx - 1], self.steps[idx] = self.steps[idx], self.steps[idx - 1]
                new_indices = [i - 1 for i in unique]
            else:
                if unique[-1] >= len(self.steps) - 1:
                    return []
                for idx in reversed(unique):
                    self.steps[idx + 1], self.steps[idx] = self.steps[idx], self.steps[idx + 1]
                new_indices = [i + 1 for i in unique]
            self._is_dirty = True
            self._state_revision += 1
        self._emit_state_changed()
        return new_indices

    def update_step(self, index: int, step: dict[str, Any]) -> bool:
        """Replace an existing step at index with updated fields."""
        if self.is_recording or self.is_playing:
            return False
        with self._state_lock:
            if not (0 <= index < len(self.steps)):
                return False
            self.steps[index] = dict(step)
            self._is_dirty = True
            self._state_revision += 1
        self._emit_state_changed()
        return True

    def duplicate_steps(self, indices: list[int]) -> list[int]:
        """Duplicate selected steps immediately after each selected row (or block)."""
        if self.is_recording or self.is_playing:
            return []
        with self._state_lock:
            unique = sorted(set(i for i in indices if 0 <= i < len(self.steps)))
            if not unique:
                return []
            insert_pos = unique[-1] + 1
            clones = [dict(self.steps[i]) for i in unique]
            for offset, clone in enumerate(clones):
                self.steps.insert(insert_pos + offset, clone)
            self._is_dirty = True
            self._state_revision += 1
        self._emit_state_changed()
        return list(range(insert_pos, insert_pos + len(clones)))

    def insert_step(self, index: int | None, step: dict[str, Any]) -> int | None:
        """Insert a manual step at index (or append if None)."""
        if self.is_recording or self.is_playing:
            return None
        with self._state_lock:
            pos = len(self.steps) if index is None else max(0, min(len(self.steps), int(index)))
            self.steps.insert(pos, dict(step))
            self._is_dirty = True
            self._state_revision += 1
        self._emit_state_changed()
        return pos

    def scale_delays(self, factor: float, indices: list[int] | None = None) -> bool:
        """Scale delays of selected steps (or all steps) by factor."""
        if self.is_recording or self.is_playing:
            return False
        mult = max(0.01, float(factor))
        changed = False
        with self._state_lock:
            targets = indices if indices else list(range(len(self.steps)))
            for idx in targets:
                if 0 <= idx < len(self.steps) and self.steps[idx].get("type") in SUPPORTED_STEP_TYPES:
                    old_d = float(self.steps[idx].get("delay", 0.0))
                    self.steps[idx]["delay"] = round(max(0.0, old_d * mult), 4)
                    changed = True
            if changed:
                self._is_dirty = True
                self._state_revision += 1
        if changed:
            self._emit_status(tr("svc.delays_scaled", mult=mult))
            self._emit_state_changed()
        return changed

    @staticmethod
    def _prune_step_xy(step: dict[str, Any]) -> tuple[int, int] | None:
        if step.get("x") is not None and step.get("y") is not None:
            return int(step["x"]), int(step["y"])
        if roblox_detector.get_step_coord_mode(step) == roblox_detector.COORD_MODE_WINDOW_REL:
            return (
                int(round(float(step.get("rel_x", 0.0)) * 1920)),
                int(round(float(step.get("rel_y", 0.0)) * 1080)),
            )
        return None

    def prune_mouse_moves(self, min_distance: int = 8) -> int:
        """Remove redundant mouse_move steps closer than min_distance, preserving total timing."""
        if self.is_recording or self.is_playing:
            return 0
        with self._state_lock:
            if not self.steps or any(step.get("type") not in SUPPORTED_STEP_TYPES for step in self.steps):
                return 0
            steps_snapshot = [dict(s) for s in self.steps]
        kept: list[dict[str, Any]] = []
        last_xy: tuple[int, int] | None = None
        last_mode: str | None = None
        carry_delay = 0.0
        removed = 0

        for step in steps_snapshot:
            stype = step.get("type")
            cur_mode = roblox_detector.get_step_coord_mode(step)
            if stype == "mouse_move":
                cur_xy = self._prune_step_xy(step)
                if (
                    cur_xy is not None
                    and last_xy is not None
                    and last_mode == cur_mode
                    and abs(cur_xy[0] - last_xy[0]) < min_distance
                    and abs(cur_xy[1] - last_xy[1]) < min_distance
                ):
                    carry_delay += float(step.get("delay", 0.0))
                    removed += 1
                    continue
                new_step = dict(step)
                if carry_delay > 0:
                    new_step["delay"] = round(float(new_step.get("delay", 0.0)) + carry_delay, 4)
                    carry_delay = 0.0
                kept.append(new_step)
                last_xy = cur_xy
                last_mode = cur_mode
            else:
                new_step = dict(step)
                if carry_delay > 0:
                    new_step["delay"] = round(float(new_step.get("delay", 0.0)) + carry_delay, 4)
                    carry_delay = 0.0
                kept.append(new_step)
                if stype in ("mouse_down", "mouse_up"):
                    xy = self._prune_step_xy(step)
                    if xy is not None:
                        last_xy = xy
                        last_mode = cur_mode

        if removed > 0:
            with self._state_lock:
                self.steps = kept
                self._is_dirty = True
                self._state_revision += 1
            self._emit_status(tr("svc.pruned_moves", count=removed))
            self._emit_state_changed()
        return removed

    def clear_steps(self) -> bool:
        if self.is_recording or self.is_playing:
            return False
        with self._state_lock:
            self.steps = []
            self._is_dirty = True
            self._state_revision += 1
        self._emit_status(tr("svc.steps_cleared"))
        self._emit_state_changed()
        return True

    # ---- Macro recording & playback ----
    def toggle_recording(self, *, confirmed_revision: int | None = None) -> bool:
        if confirmed_revision is None and self.recorder.is_recording:
            self.stop_recording()
            return False
        if self.player.is_playing:
            self._emit_status(tr("svc.stop_play_first"))
            self._emit_toast(tr("svc.stop_play_toast"), "warning")
            return False

        try:
            with self._state_lock:
                if self._shutting_down or self.recorder.is_recording:
                    return False
                if confirmed_revision != (self._state_revision if self._is_dirty else None):
                    return False
                self.recorder.ignored_keys = self._ignored_keys_from_hotkeys()
                self.recorder.start(
                    record_mouse_move=bool(self.macro_settings.get("record_mouse_move", True)),
                    relative_mouse_mode=bool(self.macro_settings.get("relative_mouse_mode", False)),
                )
                self._state_revision += 1
        except Exception:
            logger.error("Failed to start macro recording", extra=LOCAL, exc_info=True)
            message = tr("svc.recording_start_failed")
            self._emit_status(message)
            self._emit_toast(message, "error")
            return False
        self._emit_status(tr("svc.recording_started"))
        self._emit_state_changed()
        return True

    def stop_recording(self) -> list[dict[str, Any]]:
        with self._state_lock:
            if not self.recorder.is_recording:
                return list(self.steps)
            recorded = self.recorder.stop()
            if recorded:
                self.steps = recorded
                self._is_dirty = True
            self._state_revision += 1
            steps_snapshot = list(self.steps)
        if self.callbacks.on_recording_finished is not None:
            self.callbacks.on_recording_finished(list(steps_snapshot))
        self._emit_status(tr("svc.recording_finished", count=len(recorded)))
        self._emit_state_changed()
        return steps_snapshot

    def start_playback(self) -> bool:
        with self._state_lock:
            if self._shutting_down or self.player.is_playing:
                return False
            if self.recorder.is_recording:
                self.stop_recording()
            if not self.steps:
                self._emit_status(tr("svc.no_steps"))
                self._emit_toast(tr("svc.no_steps_toast"), "warning")
                return False
            ms = self.macro_settings
            started = self.player.start(
                steps=self.steps,
                loops=int(ms.get("loops", 1)),
                infinite=bool(ms.get("infinite", False)),
                speed=float(ms.get("speed", 1.0)),
                randomize_timing=bool(ms.get("randomize_timing", True)),
                require_roblox=self._is_afk_only_roblox,
                smooth_mouse=bool(ms.get("smooth_mouse", False)),
            )
            if started:
                self._allow_future_watchdog_resume()
        if started:
            self._emit_status(tr("svc.playback_started"))
            self._emit_state_changed()
        return started

    def stop_playback(self) -> None:
        self.player.request_stop()

    def _is_afk_only_roblox(self) -> bool:
        with self._state_lock:
            return bool(self.afk_config.get("only_roblox", True))

    def _is_afk_auto_focus(self) -> bool:
        with self._state_lock:
            return bool(self.afk_config.get("auto_focus", False))

    def _is_autoclicker_only_roblox(self) -> bool:
        with self._state_lock:
            return bool(self.autoclicker_config.get("only_roblox", True))

    # ---- Anti-AFK config & execution ----
    def update_afk_config(self, partial: dict[str, Any]) -> dict[str, Any]:
        with self._state_lock:
            merged = dict(self.afk_config)
            merged.update(partial)
            sanitized = self.config_manager.sanitize_anti_afk(merged)
            self.afk_config = sanitized
            self.config_manager.save_anti_afk(sanitized)
            return dict(self.afk_config)

    def apply_afk_preset(self, title: str, preset: dict[str, Any]) -> dict[str, Any]:
        updated = self.update_afk_config(preset)
        self._emit_status(tr("svc.preset_applied", title=title))
        self._emit_toast(tr("svc.preset_applied_toast", title=title), "success")
        self._emit_state_changed()
        return updated

    def toggle_anti_afk(self) -> bool:
        with self._state_lock:
            if self._shutting_down:
                return False
            if self.anti_afk.is_running:
                self.anti_afk.request_stop()
                return False
            afk_cfg = self.afk_config
            min_sec = float(afk_cfg.get("min_interval", 45.0))
            max_sec = float(afk_cfg.get("max_interval", 150.0))
            if min_sec <= 0 or max_sec < min_sec:
                self._emit_toast(tr("svc.invalid_interval"), "error")
                return False

            mode = str(afk_cfg.get("mode", AFK_MODE_RANDOM))
            keys = list(afk_cfg.get("allowed_keys") or [])
            if mode == AFK_MODE_RANDOM and not keys:
                self._emit_toast(tr("svc.select_afk_key"), "warning")
                return False

            started = self.anti_afk.start(
                min_interval=min_sec,
                max_interval=max_sec,
                allowed_keys=keys,
                mode=mode,
                require_roblox=self._is_afk_only_roblox,
                auto_focus=self._is_afk_auto_focus,
            )
            if started:
                self._allow_future_watchdog_resume()
        if started:
            self._emit_state_changed()
        return started

    def stop_all(self, *, cancelled_epoch: int | None = None) -> None:
        with self._state_lock:
            if cancelled_epoch is None:
                self.cancel_task_starts()
            elif not self.accepts_task_epoch(cancelled_epoch):
                return
            else:
                self._wd_cancelled_by_user = True
                self._clear_watchdog_resume()
            was_running = self.is_any_active
            self.player.request_stop()
            self.anti_afk.request_stop()
            self.autoclicker.request_stop()
            if self.recorder.is_recording:
                self.stop_recording()
        if was_running:
            self._emit_status(tr("svc.stopped"))
            self._emit_state_changed()

    # ---- AutoClicker & Reconnect Watchdog ----
    def update_autoclicker_config(self, partial: dict[str, Any]) -> dict[str, Any]:
        with self._state_lock:
            merged = dict(self.autoclicker_config)
            merged.update(partial)
            sanitized = self.config_manager.sanitize_autoclicker(merged)
            old_mode = self.autoclicker_config.get("activation_mode")
            self.autoclicker_config = sanitized
            self.config_manager.save_autoclicker(sanitized)
            hotkeys_copy = dict(self.hotkeys)
            result = dict(self.autoclicker_config)
        if old_mode != sanitized.get("activation_mode"):
            self.hotkey_service.update_bindings(hotkeys_copy, hold_callbacks=self._build_hold_callbacks())
        self._emit_state_changed()
        return result

    def start_autoclicker(self) -> bool:
        with self._state_lock:
            if self._shutting_down or self.autoclicker.is_running:
                return False
            cfg = self.autoclicker_config
            started = self.autoclicker.start(
                target=str(cfg.get("target", "left")),
                action_mode=str(cfg.get("action_mode", "spam")),
                min_ms=int(cfg.get("min_ms", 45)),
                max_ms=int(cfg.get("max_ms", 85)),
                require_roblox=self._is_autoclicker_only_roblox,
            )
            if started:
                self._allow_future_watchdog_resume()
        if started:
            self._emit_state_changed()
        return started

    def stop_autoclicker(self) -> None:
        with self._state_lock:
            self._autoclicker_stop_epoch += 1
            self._wd_resume_autoclicker = False
            self.autoclicker.request_stop()

    def toggle_autoclicker(self) -> bool:
        with self._state_lock:
            if self.autoclicker.is_running:
                self.stop_autoclicker()
                return False
            return self.start_autoclicker()

    def update_reconnect_config(self, partial: dict[str, Any]) -> dict[str, Any]:
        with self._state_lock:
            merged = dict(self.reconnect_config)
            merged.update(partial)
            sanitized = self.config_manager.sanitize_reconnect(merged)
            self.reconnect_config = sanitized
            if not sanitized.get("enabled"):
                self._watchdog_epoch += 1
                self._clear_watchdog_resume()
                self.watchdog.cancel_recovery()
            self.config_manager.save_reconnect(sanitized)
            result = dict(self.reconnect_config)
        self._emit_state_changed()
        return result

    def start_watchdog(self) -> None:
        with self._state_lock:
            if not self._shutting_down:
                self.watchdog.start()

    def stop_watchdog(self) -> None:
        with self._state_lock:
            self._watchdog_epoch += 1
            self._clear_watchdog_resume()
            self.watchdog.stop()

    def _watchdog_can_resume(self, epoch: tuple[int, int] | None) -> bool:
        return (
            not self._shutting_down
            and not self._wd_cancelled_by_user
            and bool(self.reconnect_config.get("enabled"))
            and epoch == (self._task_epoch, self._watchdog_epoch)
        )

    def _handle_watchdog_before_relaunch(self) -> None:
        with self._state_lock:
            if self._shutting_down or not self.reconnect_config.get("enabled") or self.watchdog.recovery_cancelled:
                return
            self._wd_attempt_epoch = (self._task_epoch, self._watchdog_epoch)
            macro = self.player.is_playing
            afk = self.anti_afk.is_running
            autoclicker = self.autoclicker.is_running
            if not self._wd_cancelled_by_user:
                self._wd_resume_macro |= macro and not self.player.stop_requested
                self._wd_resume_afk |= afk and not self.anti_afk.stop_requested
                self._wd_resume_autoclicker |= autoclicker and not self.autoclicker.stop_requested
            threads = (
                self.player.request_stop() if macro else None,
                self.anti_afk.request_stop() if afk else None,
                self.autoclicker.request_stop() if autoclicker else None,
            )

        # Only the Watchdog worker waits for the paused workers, using their
        # original handles so an explicit restart cannot be stopped here.
        deadline = time.monotonic() + 1.0
        for thread in threads:
            if thread is not None and thread is not threading.current_thread():
                thread.join(timeout=max(0.0, deadline - time.monotonic()))

    def _handle_watchdog_reconnected(self) -> None:
        with self._state_lock:
            epoch = self._wd_attempt_epoch
            if self.watchdog.recovery_cancelled or not self._watchdog_can_resume(epoch):
                return
            self._last_roblox_action_ts = time.monotonic()
            resume_macro = self._wd_resume_macro
            resume_afk = self._wd_resume_afk
            resume_autoclicker = self._wd_resume_autoclicker
            click_epoch = self._autoclicker_stop_epoch
            self._clear_watchdog_resume()

        def _apply_resume() -> None:
            with self._state_lock:
                if not self._watchdog_can_resume(epoch):
                    return
                cfg = self.reconnect_config
                if (resume_afk or cfg.get("auto_start_afk")) and not self.anti_afk.is_running:
                    self.toggle_anti_afk()
                if resume_autoclicker and click_epoch == self._autoclicker_stop_epoch:
                    self.start_autoclicker()
                if (resume_macro or cfg.get("auto_start_macro")) and not self.player.is_playing:
                    prof = cfg.get("macro_profile")
                    if (
                        cfg.get("auto_start_macro")
                        and prof
                        and prof != self.current_profile_name
                        and self.profile_manager.profile_exists(str(prof))
                    ):
                        try:
                            self.load_profile(str(prof))
                        except Exception:
                            logger.warning("Watchdog could not activate the configured macro profile", extra=LOCAL)
                            return
                    if self.steps:
                        self.start_playback()

        dispatcher = self.callbacks.dispatch_to_main
        if dispatcher is not None:
            dispatcher(_apply_resume)
        else:
            _apply_resume()
