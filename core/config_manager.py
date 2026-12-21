"""JSON configuration persistence for Anti-AFK and application settings."""

from __future__ import annotations

import copy
import json
import logging
import math
import os
from pathlib import Path
import threading
from typing import Any

from core.diagnostics import LOCAL
from core.paths import get_app_dir

logger = logging.getLogger(__name__)

DEFAULT_ANTI_AFK_CONFIG: dict[str, Any] = {
    "min_interval": 45.0,
    "max_interval": 150.0,
    "allowed_keys": ["w", "a", "s", "d", "space"],
    "mode": "random",
    "only_roblox": True,
    "auto_focus": False,
}

DEFAULT_HOTKEYS_CONFIG: dict[str, str] = {
    "record": "f6",
    "play": "f7",
    "stop": "f8",
    "autoclicker": "f9",
    "anti_afk": "f10",
}

DEFAULT_APP_CONFIG: dict[str, Any] = {
    "always_on_top": False,
    "close_to_tray": True,
    "start_minimized": False,
    "autostart": False,
    "hud_overlay": False,
    "last_profile": None,
    "language": None,
}

DEFAULT_RECONNECT_CONFIG: dict[str, Any] = {
    "enabled": False,
    "place_id": "",
    "link_code": "",
    "load_delay_sec": 15.0,
    "vip_server_url": "",
    "auto_relaunch_enabled": False,
    "relaunch_load_delay": 20,
    "auto_start_afk": True,
    "auto_start_macro": False,
    "macro_profile": None,
    "soft_reconnect": True,
}

DEFAULT_AUTOCLICKER_CONFIG: dict[str, Any] = {
    "target": "left",
    "action_mode": "spam",
    "activation_mode": "toggle",
    "min_ms": 45,
    "max_ms": 85,
    "only_roblox": True,
}

VALID_AFK_MODES = {"random", "ping_pong", "safe_zoom"}
VALID_AFK_KEYS = ("w", "a", "s", "d", "space")


def _finite_float(value: Any, default: float) -> float:
    if isinstance(value, bool):
        return default
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return number if math.isfinite(number) else default


def _config_int(value: Any, default: int) -> int:
    if isinstance(value, bool):
        return default
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


class ConfigManager:
    """Manage persistent application settings stored in `config.json`."""

    def __init__(self, config_path: str | Path | None = None) -> None:
        self._lock = threading.RLock()
        if config_path is None:
            self.config_path = get_app_dir() / "config.json"
        else:
            self.config_path = Path(config_path)

    @staticmethod
    def sanitize_anti_afk(raw: dict[str, Any] | None) -> dict[str, Any]:
        """Validate and normalize Anti-AFK config values against defaults."""
        cfg = copy.deepcopy(DEFAULT_ANTI_AFK_CONFIG)
        if not isinstance(raw, dict):
            return cfg

        # Use the editor's upper limit and preserve legacy positive intervals.
        min_val = _finite_float(raw.get("min_interval"), cfg["min_interval"])
        if min_val > 0:
            cfg["min_interval"] = min(3600.0, min_val)
        max_val = _finite_float(raw.get("max_interval"), cfg["max_interval"])
        cfg["max_interval"] = max(cfg["min_interval"], min(3600.0, max_val))

        keys_raw = raw.get("allowed_keys")
        if isinstance(keys_raw, list):
            normalized = []
            for item in keys_raw:
                key = str(item).strip().lower()
                if key in VALID_AFK_KEYS and key not in normalized:
                    normalized.append(key)
            cfg["allowed_keys"] = normalized

        mode_raw = str(raw.get("mode", cfg["mode"])).strip().lower()
        if mode_raw in VALID_AFK_MODES:
            cfg["mode"] = mode_raw

        if "only_roblox" in raw:
            cfg["only_roblox"] = bool(raw["only_roblox"])

        if "auto_focus" in raw:
            cfg["auto_focus"] = bool(raw["auto_focus"])

        return cfg

    @staticmethod
    def sanitize_hotkeys(raw: dict[str, Any] | None) -> dict[str, str]:
        """Validate and normalize global hotkey bindings."""
        cfg = copy.deepcopy(DEFAULT_HOTKEYS_CONFIG)
        if not isinstance(raw, dict):
            return cfg
        for action in ("record", "play", "stop", "autoclicker", "anti_afk"):
            val = raw.get(action)
            if isinstance(val, str):
                cleaned = "+".join(part.strip().lower() for part in val.split("+") if part.strip())
                if cleaned:
                    cfg[action] = cleaned
        return cfg

    @staticmethod
    def sanitize_app(raw: dict[str, Any] | None) -> dict[str, Any]:
        """Validate and normalize UI/tray/startup settings."""
        cfg = copy.deepcopy(DEFAULT_APP_CONFIG)
        if not isinstance(raw, dict):
            return cfg
        for key in ("always_on_top", "close_to_tray", "start_minimized", "autostart", "hud_overlay"):
            if key in raw:
                cfg[key] = bool(raw[key])
        if "last_profile" in raw:
            lp = raw.get("last_profile")
            cfg["last_profile"] = str(lp).strip() if isinstance(lp, str) and lp.strip() else None
        if "language" in raw:
            lang = raw.get("language")
            if isinstance(lang, str):
                norm_lang = lang.strip().lower()
                cfg["language"] = norm_lang if norm_lang in ("ru", "en") else None
            else:
                cfg["language"] = None
        return cfg

    @staticmethod
    def sanitize_reconnect(raw: dict[str, Any] | None) -> dict[str, Any]:
        """Validate and normalize ReconnectWatchdog settings."""
        cfg = copy.deepcopy(DEFAULT_RECONNECT_CONFIG)
        if not isinstance(raw, dict):
            return cfg
        if "enabled" in raw:
            cfg["enabled"] = bool(raw["enabled"])
        if "place_id" in raw:
            digits = "".join(ch for ch in str(raw.get("place_id", "")) if ch.isdigit())
            cfg["place_id"] = digits
        if "link_code" in raw:
            cfg["link_code"] = str(raw.get("link_code", "")).strip()
        delay = _finite_float(raw.get("load_delay_sec"), cfg["load_delay_sec"])
        cfg["load_delay_sec"] = max(3.0, min(120.0, delay))
        if "vip_server_url" in raw:
            cfg["vip_server_url"] = str(raw.get("vip_server_url", "") or "").strip()
        if "auto_relaunch_enabled" in raw:
            cfg["auto_relaunch_enabled"] = bool(raw["auto_relaunch_enabled"])
        relaunch_delay = _finite_float(raw.get("relaunch_load_delay"), cfg["relaunch_load_delay"])
        cfg["relaunch_load_delay"] = round(max(5, min(120, relaunch_delay)))
        for key in ("auto_start_afk", "auto_start_macro", "soft_reconnect"):
            if key in raw:
                cfg[key] = bool(raw[key])
        if "macro_profile" in raw:
            mp = raw.get("macro_profile")
            cfg["macro_profile"] = str(mp).strip() if isinstance(mp, str) and mp.strip() else None
        return cfg

    @staticmethod
    def sanitize_autoclicker(raw: dict[str, Any] | None) -> dict[str, Any]:
        """Validate and normalize AutoClicker settings."""
        cfg = copy.deepcopy(DEFAULT_AUTOCLICKER_CONFIG)
        if not isinstance(raw, dict):
            return cfg
        target = str(raw.get("target", cfg["target"])).strip().lower()
        if target:
            cfg["target"] = target
        action_mode = str(raw.get("action_mode", cfg["action_mode"])).strip().lower()
        if action_mode in ("spam", "hold"):
            cfg["action_mode"] = action_mode
        activation_mode = str(raw.get("activation_mode", cfg["activation_mode"])).strip().lower()
        if activation_mode in ("toggle", "hold"):
            cfg["activation_mode"] = activation_mode
        min_ms = _config_int(raw.get("min_ms"), cfg["min_ms"])
        max_ms = _config_int(raw.get("max_ms"), cfg["max_ms"])
        cfg["min_ms"] = max(10, min(5000, min_ms))
        cfg["max_ms"] = max(cfg["min_ms"], min(5000, max_ms))
        if "only_roblox" in raw:
            cfg["only_roblox"] = bool(raw["only_roblox"])
        return cfg

    def _default_payload(self) -> dict[str, Any]:
        return {
            "anti_afk": copy.deepcopy(DEFAULT_ANTI_AFK_CONFIG),
            "hotkeys": copy.deepcopy(DEFAULT_HOTKEYS_CONFIG),
            "app": copy.deepcopy(DEFAULT_APP_CONFIG),
            "reconnect": copy.deepcopy(DEFAULT_RECONNECT_CONFIG),
            "autoclicker": copy.deepcopy(DEFAULT_AUTOCLICKER_CONFIG),
        }

    def _atomic_write(self, payload: dict[str, Any]) -> Path:
        with self._lock:
            tmp_path = self.config_path.with_name(
                f"{self.config_path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
            )
            try:
                self.config_path.parent.mkdir(parents=True, exist_ok=True)
                tmp_path.write_text(
                    json.dumps(payload, indent=2, ensure_ascii=False),
                    encoding="utf-8",
                )
                os.replace(tmp_path, self.config_path)
            except Exception:
                logger.warning("Could not write application configuration", extra=LOCAL)
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
                raise
            return self.config_path

    def load(self) -> dict[str, Any]:
        """Load configuration from disk, falling back to defaults if missing or invalid."""
        with self._lock:
            if not self.config_path.is_file():
                return self._default_payload()
            try:
                raw = json.loads(self.config_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                logger.warning("Could not read configuration JSON; using defaults", extra=LOCAL)
                return self._default_payload()

            if not isinstance(raw, dict):
                logger.warning("Invalid configuration root; using defaults", extra=LOCAL)
                return self._default_payload()

            anti_afk_raw = raw.get("anti_afk") if isinstance(raw.get("anti_afk"), dict) else raw
            hotkeys_raw = raw.get("hotkeys") if isinstance(raw.get("hotkeys"), dict) else None
            app_raw = raw.get("app") if isinstance(raw.get("app"), dict) else None
            reconnect_raw = raw.get("reconnect") if isinstance(raw.get("reconnect"), dict) else None
            autoclicker_raw = raw.get("autoclicker") if isinstance(raw.get("autoclicker"), dict) else None
            return {
                "anti_afk": self.sanitize_anti_afk(anti_afk_raw),
                "hotkeys": self.sanitize_hotkeys(hotkeys_raw),
                "app": self.sanitize_app(app_raw),
                "reconnect": self.sanitize_reconnect(reconnect_raw),
                "autoclicker": self.sanitize_autoclicker(autoclicker_raw),
            }

    def save_reconnect(self, settings: dict[str, Any]) -> Path:
        """Persist ReconnectWatchdog settings into `config.json`."""
        with self._lock:
            current = self.load()
            current["reconnect"] = self.sanitize_reconnect(settings)
            return self._atomic_write(current)

    def save_autoclicker(self, settings: dict[str, Any]) -> Path:
        """Persist AutoClicker settings into `config.json`."""
        with self._lock:
            current = self.load()
            current["autoclicker"] = self.sanitize_autoclicker(settings)
            return self._atomic_write(current)

    def load_anti_afk(self) -> dict[str, Any]:
        """Load normalized Anti-AFK settings."""
        return self.load()["anti_afk"]

    def save_anti_afk(self, settings: dict[str, Any]) -> Path:
        """Persist Anti-AFK settings into `config.json`."""
        with self._lock:
            current = self.load()
            current["anti_afk"] = self.sanitize_anti_afk(settings)
            return self._atomic_write(current)

    def load_hotkeys(self) -> dict[str, str]:
        """Load normalized global hotkeys."""
        return self.load()["hotkeys"]

    def save_hotkeys(self, hotkeys: dict[str, Any]) -> Path:
        """Persist global hotkeys into `config.json`."""
        with self._lock:
            current = self.load()
            current["hotkeys"] = self.sanitize_hotkeys(hotkeys)
            return self._atomic_write(current)

    def load_app(self) -> dict[str, Any]:
        """Load normalized application UI/tray/startup settings."""
        return self.load()["app"]

    def save_app(self, settings: dict[str, Any]) -> Path:
        """Persist application UI/tray/startup settings into `config.json`."""
        with self._lock:
            current = self.load()
            current["app"] = self.sanitize_app(settings)
            return self._atomic_write(current)
