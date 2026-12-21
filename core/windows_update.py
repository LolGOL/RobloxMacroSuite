"""Install a verified OneFile update after the Windows application exits."""

from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
import logging
import os
from pathlib import Path
import re
import subprocess
import sys

from core.i18n import tr
from core.updater import VerifiedUpdate

logger = logging.getLogger(__name__)

VC_RUNTIME_URL = "https://aka.ms/vc14/vc_redist.x64.exe"
_VC_RUNTIME_KEY = r"SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64"
# Version of the CRT shipped in the pinned Qt wheel before excluding the DLLs.
_MIN_VC_RUNTIME = (14, 44, 35211, 0)
_VC_RUNTIME_DLLS = (
    "vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll",
)
_LOAD_LIBRARY_SEARCH_SYSTEM32 = 0x800

# Windows PowerShell 5.1 runs this code directly. Paths are supplied as data
# through the environment and are never interpreted as PowerShell or cmd code.
_INSTALL_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
# stdout is redirected to a file. Write UTF-8 without changing the console code page.
$log = [IO.StreamWriter]::new([Console]::OpenStandardOutput(), [Text.UTF8Encoding]::new($false))
$log.AutoFlush = $true
$current = $env:RMS_UPDATE_CURRENT
$staged = $env:RMS_UPDATE_STAGED
$expectedHash = $env:RMS_UPDATE_SHA256
$parentId = [int]$env:RMS_UPDATE_PARENT
Remove-Item Env:RMS_UPDATE_CURRENT, Env:RMS_UPDATE_STAGED, Env:RMS_UPDATE_SHA256, Env:RMS_UPDATE_PARENT
$directory = [IO.Path]::GetDirectoryName($current)
$work = [IO.Path]::GetDirectoryName($staged)
$backup = [IO.Path]::Combine($work, 'previous.exe')
$restore = [IO.Path]::Combine($work, 'restore.exe')
$discarded = [IO.Path]::Combine($work, 'discarded.exe')
$previous = [IO.Path]::Combine($directory, [IO.Path]::GetFileNameWithoutExtension($current) + '.previous.exe')
$parentExited = $false
$replaced = $false

function Write-UpdateLog([string]$message) {
    try {
        $log.WriteLine($message)
    } catch {
        Write-Warning "Could not write the update log: $_"
    }
}

function Start-Suite {
    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.FileName = $current
    $info.WorkingDirectory = $directory
    $info.UseShellExecute = $false
    [Diagnostics.Process]::Start($info)
}

try {
    $parent = Get-Process -Id $parentId -ErrorAction SilentlyContinue
    if ($parent -and -not $parent.WaitForExit(30000)) {
        throw 'The old application did not exit within 30 seconds.'
    }
    $parentExited = $true
    for ($attempt = 1; $attempt -le 5; $attempt++) {
        if (-not [IO.File]::Exists($staged)) {
            throw 'The staged EXE is missing.'
        }
        if ((Get-FileHash -LiteralPath $staged -Algorithm SHA256).Hash -ne $expectedHash) {
            throw 'SHA-256 no longer matches the verified download.'
        }
        try {
            [IO.File]::Replace($staged, $current, $backup)
            $replaced = $true
            break
        } catch {
            Write-UpdateLog "Replacement attempt ${attempt}: $_"
            # A partial ReplaceFile failure can leave the original at $backup.
            if ($attempt -eq 5 -or [IO.File]::Exists($backup) -or -not [IO.File]::Exists($current)) {
                throw
            }
            Start-Sleep -Seconds 2
        }
    }

    $child = Start-Suite
    $earlyFailure = $null
    try {
        if ($child.WaitForExit(10000) -and $child.ExitCode -ne 0) {
            $earlyFailure = $child.ExitCode
        }
    } catch {
        Write-UpdateLog "Could not observe the new process: $_"
    } finally {
        $child.Dispose()
    }
    if ($null -ne $earlyFailure) {
        throw "The new process exited during startup (code $earlyFailure)."
    }

    Write-UpdateLog 'EXE replaced and launch requested. Application readiness has not been verified.'
    try {
        if ([IO.File]::Exists($previous)) {
            [IO.File]::Replace($backup, $previous, $discarded)
        } else {
            [IO.File]::Move($backup, $previous)
        }
        Write-UpdateLog "Recovery copy: $previous"
    } catch {
        Write-UpdateLog "Could not move the recovery copy to ${previous}: $_"
        Write-UpdateLog "Recovery copy: $backup"
    }
} catch {
    Write-UpdateLog "Update failed: $_"
    if ([IO.File]::Exists($backup)) {
        try {
            if (-not [IO.File]::Exists($current)) {
                [IO.File]::Move($backup, $current)
            } elseif ($replaced) {
                # Keep the backup intact if the restoration itself fails.
                [IO.File]::Copy($backup, $restore)
                [IO.File]::Replace($restore, $current, $discarded)
                [IO.File]::Delete($backup)
            } else {
                throw "Replacement stopped in an intermediate state. Restore from $backup."
            }
            Write-UpdateLog "Previous EXE is available at: $current"
        } catch {
            Write-UpdateLog "Automatic restoration failed: $_"
            Write-UpdateLog "Recovery copy: $backup"
            exit 1
        }
    }
    if ($parentExited -and [IO.File]::Exists($current)) {
        try {
            (Start-Suite).Dispose()
        } catch {
            Write-UpdateLog "Could not restart the previous EXE: $_"
        }
    }
    exit 1
} finally {
    foreach ($item in @($staged, $restore, $discarded)) {
        try {
            [IO.File]::Delete($item)
        } catch {
            Write-UpdateLog "Could not remove ${item}: $_"
        }
    }
    if (-not [IO.File]::Exists($backup)) {
        try {
            [IO.Directory]::Delete($work)
        } catch {
            Write-UpdateLog "Could not remove ${work}: $_"
        }
    }
}
"""


class MissingRuntimeError(OSError):
    """The installed system Visual C++ x64 Runtime failed the preflight."""


def update_log_path(current: Path | None = None) -> Path:
    executable = Path(sys.executable).resolve() if current is None else current
    return executable.with_suffix(".update.log")


def _system_directory() -> Path:
    buffer = ctypes.create_unicode_buffer(32768)
    size = ctypes.windll.kernel32.GetSystemDirectoryW(buffer, len(buffer))
    if not 0 < size < len(buffer):
        raise ctypes.WinError()
    return Path(buffer.value)


def _runtime_registered() -> bool:
    import winreg

    for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _VC_RUNTIME_KEY, 0, winreg.KEY_QUERY_VALUE | view) as key:
                installed = winreg.QueryValueEx(key, "Installed")
                version, value_type = winreg.QueryValueEx(key, "Version")
        except OSError:
            continue
        if installed != (1, winreg.REG_DWORD) or value_type != winreg.REG_SZ:
            continue
        match = re.fullmatch(r"v?(\d{1,6})\.(\d{1,6})\.(\d{1,6})\.(\d{1,6})", version, re.IGNORECASE)
        if match and tuple(map(int, match.groups())) >= _MIN_VC_RUNTIME:
            return True
    return False


def _can_load_system_runtime(system_dir: Path) -> bool:
    free_library = ctypes.windll.kernel32.FreeLibrary
    free_library.argtypes = (wintypes.HMODULE,)
    free_library.restype = wintypes.BOOL
    try:
        for name in _VC_RUNTIME_DLLS:
            dll = ctypes.WinDLL(str(system_dir / name), winmode=_LOAD_LIBRARY_SEARCH_SYSTEM32)
            free_library(dll._handle)
    except OSError:
        logger.warning("Could not load the system Visual C++ runtime", exc_info=True)
        return False
    return True


def _launch_installer(
    system_dir: Path, current: Path, update: VerifiedUpdate, parent_pid: int,
) -> subprocess.Popen:
    powershell = system_dir / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    # The directory is private to this attempt. Keep a recovery copy here if
    # rotation or automatic restoration fails, and remove the directory otherwise.
    command = base64.b64encode(_INSTALL_SCRIPT.encode("utf-16-le")).decode("ascii")
    env = {
        **os.environ,
        "PYINSTALLER_RESET_ENVIRONMENT": "1",
        "RMS_UPDATE_CURRENT": str(current),
        "RMS_UPDATE_STAGED": str(update.path),
        "RMS_UPDATE_SHA256": update.sha256,
        "RMS_UPDATE_PARENT": str(parent_pid),
    }
    for name in ("_PYI_ARCHIVE_FILE", "_MEIPASS2"):
        env.pop(name, None)
    unpack_dir = getattr(sys, "_MEIPASS", None)
    if unpack_dir and "PATH" in env:
        # The PySide6 runtime hook also prepends OneFile paths to PATH.
        root = Path(unpack_dir)
        env["PATH"] = os.pathsep.join(
            entry for entry in env["PATH"].split(os.pathsep)
            if not Path(entry.strip('"')).is_relative_to(root)
        )

    set_dll_directory = ctypes.windll.kernel32.SetDllDirectoryW
    set_dll_directory.argtypes = (wintypes.LPCWSTR,)
    set_dll_directory.restype = wintypes.BOOL
    with update_log_path(current).open("w", encoding="utf-8") as log:
        log.write(f"Preparing to update {current}\n")
        log.flush()
        # The system PowerShell host must not inherit OneFile's DLL directory.
        if not set_dll_directory(None):
            raise ctypes.WinError()
        try:
            return subprocess.Popen(
                [str(powershell), "-NoLogo", "-NoProfile", "-NonInteractive", "-EncodedCommand", command],
                cwd=str(system_dir),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except OSError as exc:
            log.write(f"Could not start Windows PowerShell: {exc}\n")
            raise
        finally:
            if not set_dll_directory(unpack_dir):
                logger.warning("Could not restore PyInstaller's DLL directory")


def apply_windows_update_and_restart(update: VerifiedUpdate) -> None:
    """Leave the running installation untouched until a checked handoff succeeds."""
    try:
        if sys.platform != "win32" or not getattr(sys, "frozen", False):
            raise OSError(tr("set.upd_exe_only"))
        current = Path(sys.executable).resolve(strict=True)
        staged = update.path.resolve()
        if (
            not update.is_staging_path()
            or update.path.is_symlink()
            or not staged.is_file()
            or staged.parent.parent != current.parent
            or not re.fullmatch(r"[0-9a-f]{64}", update.sha256)
        ):
            raise OSError(tr("set.upd_stage_invalid"))
        system_dir = _system_directory()
        if not _runtime_registered() or not _can_load_system_runtime(system_dir):
            raise MissingRuntimeError(tr("set.upd_runtime_missing", url=VC_RUNTIME_URL))
        _launch_installer(system_dir, current, update, os.getpid())
    except Exception:
        update.discard()
        raise
