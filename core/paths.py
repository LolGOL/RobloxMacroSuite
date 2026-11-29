"""Path resolution helpers for bundled resources and portable runtime files."""

from __future__ import annotations

import os
from pathlib import Path
import sys


def is_frozen() -> bool:
    """Return True when running inside a PyInstaller bundle."""
    return bool(getattr(sys, "frozen", False))


def _is_dir_writable(directory: Path) -> bool:
    """Return True if files can be created in directory (or if directory is virtual/mocked)."""
    if not directory.exists():
        return True
    if not directory.is_dir():
        return False
    probe = directory / f".write_probe_{os.getpid()}"
    try:
        probe.write_text("", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def get_appdata_dir() -> Path:
    """Return per-user writable data directory under %APPDATA%\\RobloxMacroSuite."""
    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else (Path.home() / "AppData" / "Roaming")
    target = base / "RobloxMacroSuite"
    target.mkdir(parents=True, exist_ok=True)
    return target


def get_app_dir() -> Path:
    """Return writable base directory (exe/project dir if writable, else %APPDATA%\\RobloxMacroSuite)."""
    if is_frozen():
        candidate = Path(os.path.dirname(os.path.abspath(sys.executable)))
    else:
        candidate = Path(__file__).resolve().parent.parent

    if _is_dir_writable(candidate):
        return candidate
    return get_appdata_dir()


def resource_path(relative_path: str | Path) -> Path:
    """Resolve a bundled read-only asset path with PyInstaller sys._MEIPASS support."""
    meipass = getattr(sys, "_MEIPASS", None)
    base_dir = Path(meipass) if meipass else Path(__file__).resolve().parent.parent
    return base_dir / relative_path
