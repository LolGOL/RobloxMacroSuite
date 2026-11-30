"""Windows HKCU Run registry autostart helper."""

from __future__ import annotations

import os
from pathlib import Path
import sys
import winreg

from core.i18n import tr

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_RUN_VALUE_NAME = "RobloxMacroSuite"


def get_autostart_command() -> str:
    """Build the quoted executable command stored in HKCU Run."""
    exe_path = os.path.abspath(sys.executable)
    if getattr(sys, "frozen", False):
        return f'"{exe_path}"'
    main_script = Path(__file__).resolve().parent.parent / "main.py"
    return f'"{exe_path}" "{main_script}"'


def is_autostart_enabled() -> bool:
    """Return True if the HKCU Run registry value exists for this application."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            val, _ = winreg.QueryValueEx(key, APP_RUN_VALUE_NAME)
            return bool(isinstance(val, str) and val.strip())
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_autostart_enabled(enabled: bool) -> tuple[bool, str]:
    """Enable or disable HKCU Run autostart using a quoted sys.executable path."""
    try:
        if enabled:
            cmd = get_autostart_command()
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                RUN_KEY_PATH,
                0,
                winreg.KEY_SET_VALUE,
            ) as key:
                winreg.SetValueEx(key, APP_RUN_VALUE_NAME, 0, winreg.REG_SZ, cmd)
            return True, tr("autostart.enabled")

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY_PATH,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            try:
                winreg.DeleteValue(key, APP_RUN_VALUE_NAME)
            except FileNotFoundError:
                pass
        return True, tr("autostart.disabled")
    except OSError as exc:
        return False, tr("autostart.error", err=exc)
