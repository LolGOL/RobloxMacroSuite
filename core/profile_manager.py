"""JSON profile persistence for recorded macros."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Any

from core.paths import get_app_dir
from core.roblox_detector import COORD_MODE_SCREEN_ABS, COORD_MODE_WINDOW_REL, get_step_coord_mode

_INVALID_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


class ProfileManager:
    """Manage macro profiles stored as JSON files inside `profiles/`."""

    def __init__(self, profiles_dir: str | Path | None = None) -> None:
        if profiles_dir is None:
            self.profiles_dir = get_app_dir() / "profiles"
        else:
            self.profiles_dir = Path(profiles_dir)
        self.profiles_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def sanitize_name(name: str) -> str:
        cleaned = _INVALID_CHARS_RE.sub("", name).strip().strip(".")
        if not cleaned or cleaned in {".", ".."}:
            raise ValueError("Некорректное имя профиля.")
        return cleaned

    def _profile_path(self, name: str) -> Path:
        safe = self.sanitize_name(name)
        return self.profiles_dir / f"{safe}.json"

    def list_profiles(self) -> list[str]:
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        return sorted(p.stem for p in self.profiles_dir.glob("*.json") if p.is_file())

    def profile_exists(self, name: str) -> bool:
        try:
            return self._profile_path(name).is_file()
        except ValueError:
            return False

    @staticmethod
    def get_step_coord_mode(step: dict[str, Any]) -> str:
        """Return effective coordinate mode ('window_rel' or 'screen_abs' for legacy steps)."""
        return get_step_coord_mode(step)

    @staticmethod
    def sanitize_step(step: dict[str, Any]) -> dict[str, Any]:
        """Normalize optional step fields while preserving backward compatibility for legacy steps."""
        clean = dict(step)
        if clean.get("type") == "click_image":
            if "fast_mode" in clean:
                clean["fast_mode"] = bool(clean["fast_mode"])
            if "action_type" in clean:
                act = str(clean["action_type"] or "click").strip().lower()
                clean["action_type"] = act if act in ("click", "key") else "click"
            if "key_name" in clean:
                clean["key_name"] = str(clean["key_name"] or "").strip().lower()
        return clean

    @classmethod
    def _sanitize_steps(cls, steps: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
        return [cls.sanitize_step(s) if isinstance(s, dict) else s for s in (steps or [])]

    @staticmethod
    def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(f"{path.suffix}.tmp")
        tmp_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp_path, path)

    @staticmethod
    def _sanitize_settings(raw: dict[str, Any] | None) -> dict[str, Any]:
        settings = dict(raw or {})
        if "smooth_mouse" in settings:
            settings["smooth_mouse"] = bool(settings["smooth_mouse"])
        return settings

    def save_profile(
        self,
        name: str,
        steps: list[dict[str, Any]],
        settings: dict[str, Any] | None = None,
    ) -> Path:
        safe = self.sanitize_name(name)
        path = self._profile_path(safe)
        payload = {
            "name": safe,
            "version": 1,
            "settings": self._sanitize_settings(settings),
            "steps": self._sanitize_steps(list(steps)),
        }
        self._atomic_write_json(path, payload)
        return path

    def load_profile(self, name: str) -> dict[str, Any]:
        path = self._profile_path(name)
        if not path.is_file():
            raise FileNotFoundError(f"Профиль '{name}' не найден.")
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return {
                "name": self.sanitize_name(name),
                "version": 1,
                "settings": {},
                "steps": self._sanitize_steps(raw),
            }
        if not isinstance(raw, dict):
            raise ValueError("Некорректный формат файла профиля.")
        return {
            "name": str(raw.get("name") or self.sanitize_name(name)),
            "version": int(raw.get("version", 1)),
            "settings": self._sanitize_settings(raw.get("settings")),
            "steps": self._sanitize_steps(raw.get("steps")),
        }

    def rename_profile(self, old_name: str, new_name: str) -> Path:
        old_path = self._profile_path(old_name)
        if not old_path.is_file():
            raise FileNotFoundError(f"Профиль '{old_name}' не найден.")
        safe_new = self.sanitize_name(new_name)
        new_path = self._profile_path(safe_new)
        if old_path != new_path and new_path.exists():
            raise FileExistsError(f"Профиль '{safe_new}' уже существует.")
        data = self.load_profile(old_name)
        data["name"] = safe_new
        self._atomic_write_json(new_path, data)
        if old_path != new_path and old_path.exists():
            old_path.unlink()
        return new_path

    def delete_profile(self, name: str) -> None:
        path = self._profile_path(name)
        if path.is_file():
            path.unlink()
