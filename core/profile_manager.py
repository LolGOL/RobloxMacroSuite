"""JSON profile persistence for recorded macros."""

from __future__ import annotations

import json
import logging
import math
import os
from pathlib import Path
import re
import tempfile
from typing import Any

from core import vision
from core.diagnostics import LOCAL
from core.i18n import tr
from core.paths import get_app_dir
from core.roblox_detector import get_step_coord_mode
from core.step_types import SUPPORTED_STEP_TYPES

logger = logging.getLogger(__name__)
_INVALID_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _safe_float(val: Any, default: float) -> float:
    try:
        num = float(val)
        return num if math.isfinite(num) else default
    except (TypeError, ValueError, OverflowError):
        return default


def _safe_int(val: Any, default: int) -> int:
    try:
        if isinstance(val, bool):
            return int(val)
        return int(float(val))
    except (TypeError, ValueError, OverflowError):
        return default


def _safe_opt_int(val: Any) -> int | None:
    if val is None:
        return None
    try:
        if isinstance(val, bool):
            return int(val)
        return int(float(val))
    except (TypeError, ValueError, OverflowError):
        return None


def _safe_opt_float(val: Any) -> float | None:
    if val is None:
        return None
    try:
        num = float(val)
        return num if math.isfinite(num) else None
    except (TypeError, ValueError, OverflowError):
        return None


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
        stype = str(clean.get("type") or "").strip()
        if stype not in SUPPORTED_STEP_TYPES:
            return clean
        clean["type"] = stype

        if "delay" in clean:
            clean["delay"] = max(0.0, _safe_float(clean["delay"], 0.0))
        if "x" in clean:
            clean["x"] = _safe_opt_int(clean["x"])
        if "y" in clean:
            clean["y"] = _safe_opt_int(clean["y"])
        if "rel_x" in clean:
            clean["rel_x"] = _safe_opt_float(clean["rel_x"])
        if "rel_y" in clean:
            clean["rel_y"] = _safe_opt_float(clean["rel_y"])
        if "dx" in clean:
            clean["dx"] = _safe_int(clean["dx"], 0)
        if "dy" in clean:
            clean["dy"] = _safe_int(clean["dy"], 0)
        if "scan_code" in clean:
            clean["scan_code"] = max(0, _safe_int(clean["scan_code"], 0))
        if "vk" in clean:
            clean["vk"] = _safe_opt_int(clean["vk"])
        if "threshold" in clean:
            clean["threshold"] = max(0.5, min(1.0, _safe_float(clean["threshold"], vision.DEFAULT_MATCH_THRESHOLD)))
        if "timeout_sec" in clean:
            clean["timeout_sec"] = max(0.0, _safe_float(clean["timeout_sec"], 10.0))
        if "tolerance" in clean:
            clean["tolerance"] = max(0, min(50, _safe_int(clean["tolerance"], 15)))
        if "rgb" in clean:
            raw_rgb = clean["rgb"]
            if isinstance(raw_rgb, (list, tuple)) and len(raw_rgb) >= 3:
                clean["rgb"] = [
                    max(0, min(255, _safe_int(raw_rgb[0], 0))),
                    max(0, min(255, _safe_int(raw_rgb[1], 0))),
                    max(0, min(255, _safe_int(raw_rgb[2], 0))),
                ]
            else:
                clean["rgb"] = [255, 255, 255]
        if "template_size" in clean:
            raw_size = clean["template_size"]
            if isinstance(raw_size, (list, tuple)) and len(raw_size) >= 2:
                clean["template_size"] = [
                    max(0, _safe_int(raw_size[0], 0)),
                    max(0, _safe_int(raw_size[1], 0)),
                ]
            else:
                clean["template_size"] = [0, 0]
        if "template_b64" in clean:
            raw_b64 = clean["template_b64"]
            if not isinstance(raw_b64, str):
                logger.warning("Invalid image template field; clearing in memory", extra=LOCAL)
                clean["template_b64"] = ""
            else:
                trimmed = raw_b64.strip()
                if trimmed:
                    try:
                        vision.validate_template_b64(trimmed)
                    except ValueError:
                        logger.warning("Invalid or oversized image template; clearing in memory", extra=LOCAL)
                        clean["template_b64"] = ""
                        if "template_size" in clean:
                            clean["template_size"] = [0, 0]

        if stype == "click_image":
            if "fast_mode" in clean:
                clean["fast_mode"] = bool(clean["fast_mode"])
            if "action_type" in clean:
                act = str(clean["action_type"] or "click").strip().lower()
                clean["action_type"] = act if act in ("click", "key") else "click"
            if "key_name" in clean:
                clean["key_name"] = str(clean["key_name"] or "").strip().lower()
        return clean

    @classmethod
    def _sanitize_steps(cls, steps: Any) -> list[dict[str, Any]]:
        if not isinstance(steps, list):
            return []
        result: list[dict[str, Any]] = []
        for item in steps:
            if not isinstance(item, dict) or "type" not in item:
                continue
            result.append(cls.sanitize_step(item))
        return result

    @staticmethod
    def write_profile_json(path: Path, payload: dict[str, Any]) -> None:
        tmp_path = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(prefix=f"{path.stem}_", suffix=".tmp", dir=str(path.parent))
            tmp_path = Path(tmp_name)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(payload, indent=2, ensure_ascii=False))
            os.replace(tmp_path, path)
        except Exception:
            logger.warning("Could not write macro profile", extra=LOCAL)
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
            raise

    @staticmethod
    def _sanitize_settings(raw: Any) -> dict[str, Any]:
        if not isinstance(raw, dict):
            return {}
        settings = dict(raw)
        if "smooth_mouse" in settings:
            settings["smooth_mouse"] = bool(settings["smooth_mouse"])
        return settings

    def save_profile(
        self,
        name: str,
        steps: list[dict[str, Any]],
        settings: dict[str, Any] | None = None,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> Path:
        safe = self.sanitize_name(name)
        path = self._profile_path(safe)
        existing = self.read_profile(path) if path.exists() else {}
        payload = {
            **existing,
            **(metadata or {}),
            "name": safe,
            "version": 1,
            "settings": self._sanitize_settings(settings),
            "steps": self._sanitize_steps(list(steps)),
        }
        self.write_profile_json(path, payload)
        return path

    def load_profile(self, name: str) -> dict[str, Any]:
        return self.read_profile(self._profile_path(name))

    @classmethod
    def read_profile(cls, path: Path) -> dict[str, Any]:
        """Read a stored or imported profile without modifying the source."""
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logger.warning("Could not read macro profile JSON", extra=LOCAL)
            raise
        if isinstance(raw, list):
            return {
                "name": path.stem,
                "version": 1,
                "settings": {},
                "steps": cls._sanitize_steps(raw),
            }
        if not isinstance(raw, dict):
            logger.warning("Invalid macro profile root", extra=LOCAL)
            raise ValueError(tr("svc.invalid_profile_fmt"))
        version = raw.get("version", 1)
        if isinstance(version, str):
            version = version.strip()
        if isinstance(version, bool) or version not in (1, "1"):
            logger.warning("Unsupported macro profile version", extra=LOCAL)
            raise ValueError(tr("svc.unsupported_profile_version"))
        if not isinstance(raw.get("steps"), list):
            logger.warning("Invalid macro profile steps", extra=LOCAL)
            raise ValueError(tr("svc.missing_steps"))
        return {
            **raw,
            "name": str(raw.get("name") or path.stem),
            "version": 1,
            "settings": cls._sanitize_settings(raw.get("settings")),
            "steps": cls._sanitize_steps(raw["steps"]),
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
        self.write_profile_json(new_path, data)
        if old_path != new_path and old_path.exists():
            old_path.unlink()
        return new_path

    def delete_profile(self, name: str) -> None:
        path = self._profile_path(name)
        if path.is_file():
            path.unlink()
