"""WinAPI-based Roblox process and foreground window detector."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from enum import Enum
import os
from typing import Any


class RobloxState(str, Enum):
    """Execution and focus state of the Roblox client."""

    NOT_RUNNING = "NOT_RUNNING"
    BACKGROUND = "BACKGROUND"
    FOREGROUND = "FOREGROUND"


ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32

PROCESS_TERMINATE = 0x0001
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TH32CS_SNAPPROCESS = 0x00000002

ROBLOX_PLAYER_EXE = "robloxplayerbeta.exe"
ROBLOX_UWP_EXE = "windows10universal.exe"
ROBLOX_UWP_TITLE = "Roblox"


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ULONG_PTR),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.IsWindowVisible.argtypes = (wintypes.HWND,)
user32.IsWindowVisible.restype = wintypes.BOOL
user32.GetWindowTextLengthW.argtypes = (wintypes.HWND,)
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
user32.GetWindowTextW.restype = ctypes.c_int
user32.EnumWindows.argtypes = (WNDENUMPROC, wintypes.LPARAM)
user32.EnumWindows.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(RECT))
user32.GetWindowRect.restype = wintypes.BOOL
user32.IsIconic.argtypes = (wintypes.HWND,)
user32.IsIconic.restype = wintypes.BOOL
user32.GetClientRect.argtypes = (wintypes.HWND, ctypes.POINTER(RECT))
user32.GetClientRect.restype = wintypes.BOOL
user32.ClientToScreen.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.POINT))
user32.ClientToScreen.restype = wintypes.BOOL

COORD_MODE_WINDOW_REL = "window_rel"
COORD_MODE_SCREEN_ABS = "screen_abs"

kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = (
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
)
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.TerminateProcess.argtypes = (wintypes.HANDLE, wintypes.UINT)
kernel32.TerminateProcess.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
kernel32.CloseHandle.restype = wintypes.BOOL
kernel32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
kernel32.Process32FirstW.argtypes = (wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
kernel32.Process32FirstW.restype = wintypes.BOOL
kernel32.Process32NextW.argtypes = (wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W))
kernel32.Process32NextW.restype = wintypes.BOOL


def get_window_title(hwnd: int) -> str:
    """Return exact window title for hwnd."""
    if not hwnd:
        return ""
    length = int(user32.GetWindowTextLengthW(hwnd))
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def get_process_path_by_pid(pid: int) -> str:
    """Return full executable path for a process ID, excluding self."""
    if pid <= 0 or pid == os.getpid():
        return ""
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        buf_size = wintypes.DWORD(1024)
        buf = ctypes.create_unicode_buffer(buf_size.value)
        if not kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(buf_size)):
            return ""
        return buf.value
    finally:
        kernel32.CloseHandle(handle)


def _is_roblox_window_match(exe_path: str, hwnd: int) -> bool:
    """Match RobloxPlayerBeta.exe or UWP Windows10Universal.exe with visible 'Roblox' window."""
    if not exe_path:
        return False
    exe_name = os.path.basename(os.path.normpath(exe_path.strip())).lower()
    if exe_name == ROBLOX_PLAYER_EXE:
        return True
    if exe_name == ROBLOX_UWP_EXE and hwnd:
        if bool(user32.IsWindowVisible(hwnd)) and get_window_title(hwnd) == ROBLOX_UWP_TITLE:
            return True
    return False


def _has_uwp_roblox_window() -> bool:
    """Return True if Windows10Universal.exe has a visible top-level window titled 'Roblox'."""
    found = False

    def _enum_cb(hwnd: int, _lparam: int) -> bool:
        nonlocal found
        if not user32.IsWindowVisible(hwnd):
            return True
        if get_window_title(hwnd) != ROBLOX_UWP_TITLE:
            return True
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        exe_path = get_process_path_by_pid(int(pid.value))
        if os.path.basename(exe_path).lower() == ROBLOX_UWP_EXE:
            found = True
            return False
        return True

    user32.EnumWindows(WNDENUMPROC(_enum_cb), 0)
    return found


def _iter_roblox_pids() -> list[tuple[int, str]]:
    """Return list of (pid, exe_name_lower) for running Roblox processes."""
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    invalid_handle = ctypes.c_void_p(-1).value
    if not snapshot or snapshot == invalid_handle:
        return []

    results: list[tuple[int, str]] = []
    entry = PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
    try:
        if kernel32.Process32FirstW(snapshot, ctypes.byref(entry)):
            while True:
                pid = int(entry.th32ProcessID)
                exe_name = str(entry.szExeFile).strip().lower()
                if pid != os.getpid() and exe_name in (ROBLOX_PLAYER_EXE, ROBLOX_UWP_EXE):
                    results.append((pid, exe_name))
                if not kernel32.Process32NextW(snapshot, ctypes.byref(entry)):
                    break
    finally:
        kernel32.CloseHandle(snapshot)
    return results


def is_roblox_foreground() -> bool:
    """Return True only when the active foreground window belongs to Roblox."""
    hwnd = int(user32.GetForegroundWindow() or 0)
    if not hwnd:
        return False
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    exe_path = get_process_path_by_pid(int(pid.value))
    return _is_roblox_window_match(exe_path, hwnd)


def is_roblox_process_running() -> bool:
    """Return True if RobloxPlayerBeta.exe is running or UWP Roblox window is visible."""
    pids = _iter_roblox_pids()
    for _pid, exe_name in pids:
        if exe_name == ROBLOX_PLAYER_EXE:
            return True
    if any(exe_name == ROBLOX_UWP_EXE for _pid, exe_name in pids):
        return _has_uwp_roblox_window()
    return False


def get_roblox_state() -> RobloxState:
    """Return current Roblox client state: NOT_RUNNING, BACKGROUND, or FOREGROUND."""
    if is_roblox_foreground():
        return RobloxState.FOREGROUND
    if is_roblox_process_running():
        return RobloxState.BACKGROUND
    return RobloxState.NOT_RUNNING


def is_roblox_active() -> bool:
    """Return True when Roblox is the active foreground window."""
    return is_roblox_foreground()


def find_roblox_window() -> int | None:
    """Find a visible top-level window belonging to RobloxPlayerBeta.exe or UWP Roblox."""
    fg_hwnd = int(user32.GetForegroundWindow() or 0)
    if fg_hwnd and user32.IsWindowVisible(fg_hwnd):
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(fg_hwnd, ctypes.byref(pid))
        exe_path = get_process_path_by_pid(int(pid.value))
        if _is_roblox_window_match(exe_path, fg_hwnd):
            return fg_hwnd

    matches: list[tuple[int, bool]] = []

    def _enum_cb(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        exe_path = get_process_path_by_pid(int(pid.value))
        if _is_roblox_window_match(exe_path, int(hwnd)):
            has_title = user32.GetWindowTextLengthW(hwnd) > 0
            matches.append((int(hwnd), has_title))
        return True

    user32.EnumWindows(WNDENUMPROC(_enum_cb), 0)
    if not matches:
        return None
    for hwnd, has_title in matches:
        if has_title:
            return hwnd
    return matches[0][0]


def get_roblox_window_rect(hwnd: int | None = None) -> tuple[int, int, int, int] | None:
    """Return (left, top, right, bottom) screen coordinates of the Roblox window."""
    target = hwnd if hwnd is not None else find_roblox_window()
    if not target:
        return None
    if user32.IsIconic(target):
        return None
    rect = RECT()
    if not user32.GetWindowRect(target, ctypes.byref(rect)):
        return None
    if rect.right <= rect.left or rect.bottom <= rect.top:
        return None
    return int(rect.left), int(rect.top), int(rect.right), int(rect.bottom)


def get_roblox_client_rect(hwnd: int | None = None) -> tuple[int, int, int, int] | None:
    """Return (left, top, right, bottom) screen coordinates of the Roblox client area."""
    target = hwnd if hwnd is not None else find_roblox_window()
    if not target:
        return None
    if user32.IsIconic(target):
        return None
    crect = RECT()
    if not user32.GetClientRect(target, ctypes.byref(crect)):
        return None
    width = int(crect.right) - int(crect.left)
    height = int(crect.bottom) - int(crect.top)
    if width <= 0 or height <= 0:
        return None
    origin = wintypes.POINT(int(crect.left), int(crect.top))
    if not user32.ClientToScreen(target, ctypes.byref(origin)):
        return None
    left = int(origin.x)
    top = int(origin.y)
    return left, top, left + width, top + height


def is_point_in_rect(x: int, y: int, rect: tuple[int, int, int, int]) -> bool:
    """Return True if screen point (x, y) lies inside (left, top, right, bottom)."""
    left, top, right, bottom = rect
    return left <= int(x) < right and top <= int(y) < bottom


def screen_to_window_rel(
    x: int,
    y: int,
    client_rect: tuple[int, int, int, int],
) -> tuple[float, float]:
    """Convert screen pixel coordinates (x, y) to clamped [0.0, 1.0] client-area ratios."""
    left, top, right, bottom = client_rect
    width = right - left
    height = bottom - top
    if width <= 0 or height <= 0:
        raise ValueError("client_rect must have positive width and height")
    rel_x = max(0.0, min(1.0, (float(x) - left) / float(width)))
    rel_y = max(0.0, min(1.0, (float(y) - top) / float(height)))
    return round(rel_x, 5), round(rel_y, 5)


def window_rel_to_screen(
    rel_x: float,
    rel_y: float,
    client_rect: tuple[int, int, int, int],
) -> tuple[int, int]:
    """Convert [0.0, 1.0] client-area ratios back to screen pixel coordinates (x, y)."""
    left, top, right, bottom = client_rect
    width = right - left
    height = bottom - top
    if width <= 0 or height <= 0:
        raise ValueError("client_rect must have positive width and height")
    rx = max(0.0, min(1.0, float(rel_x)))
    ry = max(0.0, min(1.0, float(rel_y)))
    x = left + int(round(rx * width))
    y = top + int(round(ry * height))
    return max(left, min(right - 1, x)), max(top, min(bottom - 1, y))


def encode_point_for_step(
    x: int,
    y: int,
    client_rect: tuple[int, int, int, int] | None,
) -> dict[str, Any]:
    """Build coordinate fields ('coord_mode', 'x', 'y', and optional 'rel_x', 'rel_y') for a step."""
    ix, iy = int(x), int(y)
    if client_rect is not None and is_point_in_rect(ix, iy, client_rect):
        rel_x, rel_y = screen_to_window_rel(ix, iy, client_rect)
        return {
            "coord_mode": COORD_MODE_WINDOW_REL,
            "rel_x": rel_x,
            "rel_y": rel_y,
            "x": ix,
            "y": iy,
        }
    return {
        "coord_mode": COORD_MODE_SCREEN_ABS,
        "x": ix,
        "y": iy,
    }


def get_step_coord_mode(step: dict[str, Any]) -> str:
    """Return effective coordinate mode for a step ('window_rel' or 'screen_abs' fallback)."""
    raw_mode = str(step.get("coord_mode") or "").strip().lower()
    if (
        raw_mode == COORD_MODE_WINDOW_REL
        and step.get("rel_x") is not None
        and step.get("rel_y") is not None
    ):
        return COORD_MODE_WINDOW_REL
    return COORD_MODE_SCREEN_ABS


def terminate_roblox_processes() -> int:
    """Terminate running RobloxPlayerBeta.exe (or UWP Roblox if window is present)."""
    has_uwp = _has_uwp_roblox_window()
    terminated = 0
    for pid, exe_name in _iter_roblox_pids():
        if exe_name == ROBLOX_UWP_EXE and not has_uwp:
            continue
        handle = kernel32.OpenProcess(PROCESS_TERMINATE, False, pid)
        if not handle:
            continue
        try:
            if kernel32.TerminateProcess(handle, 1):
                terminated += 1
        finally:
            kernel32.CloseHandle(handle)
    return terminated
