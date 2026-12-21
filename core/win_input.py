"""Low-level Windows API input emulation (64-bit SendInput + hardware scan codes) and window checks."""

from __future__ import annotations

from contextlib import contextmanager
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import logging
import os
import threading
import time
from typing import Any, Callable, Iterator, Tuple

from core.mouse_bezier import CubicBezierCurve, ResidualAccumulator, create_bezier_curve

logger = logging.getLogger(__name__)

# Pointer-sized unsigned integer for dwExtraInfo (8 bytes on x64, 4 bytes on x86)
ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
INPUT_HARDWARE = 2

VK_MENU = 0x12
SW_MINIMIZE = 6
SW_RESTORE = 9
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_SCANCODE = 0x0008

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_XDOWN = 0x0080
MOUSEEVENTF_XUP = 0x0100
MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000

XBUTTON1 = 0x0001
XBUTTON2 = 0x0002

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

MAPVK_VK_TO_VSC = 0
MAPVK_VK_TO_VSC_EX = 4

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", MOUSEINPUT),
        ("ki", KEYBDINPUT),
        ("hi", HARDWAREINPUT),
    ]


class INPUT(ctypes.Structure):
    _anonymous_ = ("_input",)
    _fields_ = [
        ("type", wintypes.DWORD),
        ("_input", _INPUT_UNION),
    ]


user32 = ctypes.windll.user32
user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.SendInput.restype = wintypes.UINT
user32.GetForegroundWindow.argtypes = ()
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT)
user32.SetWindowPos.restype = wintypes.BOOL
user32.IsWindow.argtypes = (wintypes.HWND,)
user32.IsWindow.restype = wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.IsWindowVisible.argtypes = (wintypes.HWND,)
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsIconic.argtypes = (wintypes.HWND,)
user32.IsIconic.restype = wintypes.BOOL
user32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
user32.ShowWindow.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.BringWindowToTop.argtypes = (wintypes.HWND,)
user32.BringWindowToTop.restype = wintypes.BOOL
user32.AttachThreadInput.argtypes = (wintypes.DWORD, wintypes.DWORD, wintypes.BOOL)
user32.AttachThreadInput.restype = wintypes.BOOL
user32.GetCursorPos.argtypes = (ctypes.POINTER(wintypes.POINT),)
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetSystemMetrics.argtypes = (ctypes.c_int,)
user32.GetSystemMetrics.restype = ctypes.c_int
user32.MapVirtualKeyW.argtypes = (wintypes.UINT, wintypes.UINT)
user32.MapVirtualKeyW.restype = wintypes.UINT
user32.GetAsyncKeyState.argtypes = (ctypes.c_int,)
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
user32.GetWindowLongW.restype = wintypes.LONG
user32.SetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int, wintypes.LONG)
user32.SetWindowLongW.restype = wintypes.LONG

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = (WNDENUMPROC, wintypes.LPARAM)
user32.EnumWindows.restype = wintypes.BOOL

kernel32 = ctypes.windll.kernel32
kernel32.GetCurrentThreadId.argtypes = ()
kernel32.GetCurrentThreadId.restype = wintypes.DWORD
kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = (
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
)
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
kernel32.CloseHandle.restype = wintypes.BOOL

try:
    winmm = ctypes.windll.winmm
    winmm.timeBeginPeriod.argtypes = (wintypes.UINT,)
    winmm.timeBeginPeriod.restype = wintypes.UINT
    winmm.timeEndPeriod.argtypes = (wintypes.UINT,)
    winmm.timeEndPeriod.restype = wintypes.UINT
except Exception as exc:
    logger.debug("winmm unavailable: %s", exc)
    winmm = None

# Hardware Set-1 scan codes (compatible with DirectInput / Roblox)
SCAN_CODES: dict[str, int] = {
    "esc": 0x01,
    "escape": 0x01,
    "1": 0x02,
    "2": 0x03,
    "3": 0x04,
    "4": 0x05,
    "5": 0x06,
    "6": 0x07,
    "7": 0x08,
    "8": 0x09,
    "9": 0x0A,
    "0": 0x0B,
    "-": 0x0C,
    "=": 0x0D,
    "backspace": 0x0E,
    "tab": 0x0F,
    "q": 0x10,
    "w": 0x11,
    "e": 0x12,
    "r": 0x13,
    "t": 0x14,
    "y": 0x15,
    "u": 0x16,
    "i": 0x17,
    "o": 0x18,
    "p": 0x19,
    "[": 0x1A,
    "]": 0x1B,
    "enter": 0x1C,
    "return": 0x1C,
    "ctrl": 0x1D,
    "ctrl_l": 0x1D,
    "ctrl_r": 0x1D,
    "a": 0x1E,
    "s": 0x1F,
    "d": 0x20,
    "f": 0x21,
    "g": 0x22,
    "h": 0x23,
    "j": 0x24,
    "k": 0x25,
    "l": 0x26,
    ";": 0x27,
    "'": 0x28,
    "`": 0x29,
    "shift": 0x2A,
    "shift_l": 0x2A,
    "\\": 0x2B,
    "z": 0x2C,
    "x": 0x2D,
    "c": 0x2E,
    "v": 0x2F,
    "b": 0x30,
    "n": 0x31,
    "m": 0x32,
    ",": 0x33,
    ".": 0x34,
    "/": 0x35,
    "shift_r": 0x36,
    "alt": 0x38,
    "alt_l": 0x38,
    "alt_r": 0x38,
    "space": 0x39,
    "caps_lock": 0x3A,
    "f1": 0x3B,
    "f2": 0x3C,
    "f3": 0x3D,
    "f4": 0x3E,
    "f5": 0x3F,
    "f6": 0x40,
    "f7": 0x41,
    "f8": 0x42,
    "f9": 0x43,
    "f10": 0x44,
    "f11": 0x57,
    "f12": 0x58,
    "num_lock": 0x45,
    "scroll_lock": 0x46,
    "home": 0x47,
    "up": 0x48,
    "page_up": 0x49,
    "left": 0x4B,
    "right": 0x4D,
    "end": 0x4F,
    "down": 0x50,
    "page_down": 0x51,
    "insert": 0x52,
    "delete": 0x53,
    "cmd": 0x5B,
    "cmd_l": 0x5B,
    "cmd_r": 0x5C,
}

EXTENDED_KEYS: set[str] = {
    "ctrl_r",
    "alt_r",
    "home",
    "up",
    "page_up",
    "left",
    "right",
    "end",
    "down",
    "page_down",
    "insert",
    "delete",
    "cmd",
    "cmd_l",
    "cmd_r",
}


def enable_dpi_awareness() -> None:
    """Enable per-monitor DPI awareness so mouse coordinates match SendInput."""
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        user32.SetProcessDpiAwarenessContext.argtypes = (ctypes.c_void_p,)
        user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except Exception as exc:
        logger.debug("SetProcessDpiAwarenessContext(-4) unavailable: %s", exc)
    try:
        user32.SetProcessDPIAware.argtypes = ()
        user32.SetProcessDPIAware.restype = wintypes.BOOL
        user32.SetProcessDPIAware()
    except Exception as exc:
        logger.debug("SetProcessDPIAware failed: %s", exc)


def get_cursor_pos() -> Tuple[int, int]:
    """Return physical screen cursor coordinates (x, y) via WinAPI."""
    pt = wintypes.POINT()
    if user32.GetCursorPos(ctypes.byref(pt)):
        return int(pt.x), int(pt.y)
    return 0, 0


_uipi_lock = threading.Lock()
_thread_uipi_state = threading.local()
_input_blocked_callback: Callable[[], None] | None = None


def set_input_blocked_callback(callback: Callable[[], None] | None) -> None:
    """Register a callback invoked when SendInput returns 0 (likely UIPI block)."""
    global _input_blocked_callback
    with _uipi_lock:
        _input_blocked_callback = callback


def consume_input_blocked() -> bool:
    """Return True if a recent SendInput call in the current thread returned 0 and clear the flag."""
    blocked = bool(getattr(_thread_uipi_state, "blocked", False))
    _thread_uipi_state.blocked = False
    return blocked


def _record_uipi_status(sent: int) -> None:
    cb: Callable[[], None] | None = None
    if sent == 0:
        _thread_uipi_state.blocked = True
        with _uipi_lock:
            cb = _input_blocked_callback
    else:
        _thread_uipi_state.blocked = False
    if cb is not None:
        try:
            cb()
        except Exception as exc:
            logger.debug("UIPI callback failed: %s", exc)


def _send_input(*inputs: INPUT, track_uipi: bool = True) -> int:
    if not inputs:
        return 0
    arr = (INPUT * len(inputs))(*inputs)
    sent = int(user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT)))
    if track_uipi:
        _record_uipi_status(sent)
    return sent


def resolve_scan_code(key_name: str | None = None, vk: int | None = None) -> Tuple[int, bool]:
    """Resolve a hardware scan code and extended-key flag from key name or virtual key."""
    if key_name:
        normalized = key_name.strip().lower()
        if normalized in SCAN_CODES:
            return SCAN_CODES[normalized], normalized in EXTENDED_KEYS

    if vk:
        mapped = int(user32.MapVirtualKeyW(int(vk), MAPVK_VK_TO_VSC_EX))
        if mapped:
            prefix = (mapped >> 8) & 0xFF
            scan = mapped & 0xFF
            return scan, prefix in (0xE0, 0xE1)

    return 0, False


def resolve_key_scan(
    key_name: str | None, scan_code: int | None, extended: bool | None, vk: int | None,
) -> tuple[int, bool]:
    """Resolve the physical identity used by both ownership and SendInput."""
    if scan_code is None or scan_code <= 0:
        scan_code, resolved_ext = resolve_scan_code(key_name=key_name, vk=vk)
        if extended is None:
            extended = resolved_ext
    elif extended is None:
        extended = bool(key_name and key_name.strip().lower() in EXTENDED_KEYS)
    return scan_code, bool(extended)


def key_down(key_name: str | None = None, scan_code: int | None = None, extended: bool | None = None, vk: int | None = None) -> bool:
    """Press a key using hardware scan code (KEYEVENTF_SCANCODE)."""
    scan_code, extended = resolve_key_scan(key_name, scan_code, extended, vk)
    if scan_code <= 0:
        return False

    flags = KEYEVENTF_SCANCODE
    if extended:
        flags |= KEYEVENTF_EXTENDEDKEY

    inp = INPUT(
        type=INPUT_KEYBOARD,
        ki=KEYBDINPUT(wVk=0, wScan=scan_code, dwFlags=flags, time=0, dwExtraInfo=0),
    )
    return _send_input(inp) == 1


def key_up(key_name: str | None = None, scan_code: int | None = None, extended: bool | None = None, vk: int | None = None) -> bool:
    """Release a key using hardware scan code (KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP)."""
    scan_code, extended = resolve_key_scan(key_name, scan_code, extended, vk)
    if scan_code <= 0:
        return False

    flags = KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP
    if extended:
        flags |= KEYEVENTF_EXTENDEDKEY

    inp = INPUT(
        type=INPUT_KEYBOARD,
        ki=KEYBDINPUT(wVk=0, wScan=scan_code, dwFlags=flags, time=0, dwExtraInfo=0),
    )
    return _send_input(inp) == 1


def _to_absolute_coords(x: int, y: int) -> Tuple[int, int]:
    vx = int(user32.GetSystemMetrics(SM_XVIRTUALSCREEN))
    vy = int(user32.GetSystemMetrics(SM_YVIRTUALSCREEN))
    vw = max(2, int(user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)))
    vh = max(2, int(user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)))

    abs_x = int(round((x - vx) * 65535 / (vw - 1)))
    abs_y = int(round((y - vy) * 65535 / (vh - 1)))
    abs_x = max(0, min(65535, abs_x))
    abs_y = max(0, min(65535, abs_y))
    return abs_x, abs_y


def move_mouse(x: int, y: int) -> bool:
    """Move cursor to absolute screen coordinates (x, y)."""
    abs_x, abs_y = _to_absolute_coords(x, y)
    inp = INPUT(
        type=INPUT_MOUSE,
        mi=MOUSEINPUT(
            dx=abs_x,
            dy=abs_y,
            mouseData=0,
            dwFlags=MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK,
            time=0,
            dwExtraInfo=0,
        ),
    )
    return _send_input(inp) == 1


def move_mouse_relative(dx: int, dy: int) -> bool:
    """Move cursor/camera by relative delta (dx, dy) for 3D camera control."""
    if dx == 0 and dy == 0:
        return True
    inp = INPUT(
        type=INPUT_MOUSE,
        mi=MOUSEINPUT(
            dx=int(dx),
            dy=int(dy),
            mouseData=0,
            dwFlags=MOUSEEVENTF_MOVE,
            time=0,
            dwExtraInfo=0,
        ),
    )
    return _send_input(inp) == 1


@dataclass(frozen=True, slots=True)
class VirtualScreenMetrics:
    """Cached virtual desktop bounds and SendInput absolute scaling factors."""

    vx: int
    vy: int
    vw: int
    vh: int
    scale_x: float
    scale_y: float

    def to_absolute(self, x: float, y: float) -> Tuple[int, int]:
        abs_x = int(round((x - self.vx) * self.scale_x))
        abs_y = int(round((y - self.vy) * self.scale_y))
        if abs_x < 0:
            abs_x = 0
        elif abs_x > 65535:
            abs_x = 65535
        if abs_y < 0:
            abs_y = 0
        elif abs_y > 65535:
            abs_y = 65535
        return abs_x, abs_y

    def clamp_point(self, x: float, y: float) -> Tuple[float, float]:
        cx = min(max(x, float(self.vx)), float(self.vx + self.vw - 1))
        cy = min(max(y, float(self.vy)), float(self.vy + self.vh - 1))
        return cx, cy


def get_virtual_screen_metrics() -> VirtualScreenMetrics:
    """Read virtual screen dimensions once and precompute SendInput scale factors."""
    vx = int(user32.GetSystemMetrics(SM_XVIRTUALSCREEN))
    vy = int(user32.GetSystemMetrics(SM_YVIRTUALSCREEN))
    vw = max(2, int(user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)))
    vh = max(2, int(user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)))
    return VirtualScreenMetrics(
        vx=vx,
        vy=vy,
        vw=vw,
        vh=vh,
        scale_x=65535.0 / (vw - 1),
        scale_y=65535.0 / (vh - 1),
    )


def get_foreground_hwnd() -> int:
    """Return raw HWND of the current foreground window (zero process-lookup overhead)."""
    return int(user32.GetForegroundWindow() or 0)


def set_window_topmost(hwnd: int, enabled: bool) -> None:
    """Change the native Z-order while preserving geometry and focus."""
    insert_after = HWND_TOPMOST if enabled else HWND_NOTOPMOST
    if not user32.SetWindowPos(hwnd, insert_after, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE):
        logger.warning("SetWindowPos failed to set topmost=%s for HWND %s", enabled, hwnd)


@contextmanager
def high_resolution_timer(period_ms: int = 1) -> Iterator[None]:
    """Request Windows high-resolution timer (e.g. 1 ms) for the active playback scope."""
    acquired = False
    if winmm is not None:
        try:
            acquired = int(winmm.timeBeginPeriod(int(period_ms))) == 0
        except Exception as exc:
            logger.debug("timeBeginPeriod(%s) failed: %s", period_ms, exc)
            acquired = False
    try:
        yield
    finally:
        if acquired and winmm is not None:
            try:
                winmm.timeEndPeriod(int(period_ms))
            except Exception as exc:
                logger.debug("timeEndPeriod(%s) failed: %s", period_ms, exc)


def _hybrid_wait(
    deadline: float,
    stop_event: threading.Event | None,
    spin_margin: float = 0.0018,
) -> bool:
    """Sleep coarsely via Event.wait/sleep and spin briefly for sub-ms precision."""
    while True:
        if stop_event is not None and stop_event.is_set():
            return False
        rem = deadline - time.perf_counter()
        if rem <= 0.0:
            return True
        if rem > spin_margin:
            sleep_sec = rem - spin_margin
            if stop_event is not None:
                if stop_event.wait(sleep_sec):
                    return False
            else:
                time.sleep(sleep_sec)
        else:
            while time.perf_counter() < deadline:
                if stop_event is not None and stop_event.is_set():
                    return False
            return True


def _run_bezier_loop(
    duration: float,
    target_hz: float,
    stop_event: threading.Event | None,
    check_hwnd: int | None,
    on_focus_lost: Callable[[], bool] | None,
    build_curve: Callable[[], CubicBezierCurve],
    emit_point: Callable[[float, float, bool], bool],
) -> bool:
    """Execute time-driven cubic Bezier interpolation with focus & stop guards."""
    step_interval = 1.0 / max(30.0, float(target_hz))
    rem_duration = max(0.0, float(duration))
    curve = build_curve()
    t_start = time.perf_counter()
    next_tick = t_start + step_interval
    active_hwnd = check_hwnd

    while rem_duration > 0.0:
        if stop_event is not None and stop_event.is_set():
            return False

        t_end = t_start + rem_duration
        target_deadline = next_tick if next_tick < t_end else t_end
        if not _hybrid_wait(target_deadline, stop_event):
            return False

        if active_hwnd:
            fg = get_foreground_hwnd()
            if fg != active_hwnd:
                elapsed = max(0.0, time.perf_counter() - t_start)
                if on_focus_lost is None or not on_focus_lost():
                    return False
                active_hwnd = get_foreground_hwnd()
                rem_duration = max(0.0, rem_duration - elapsed)
                if rem_duration <= 0.005:
                    break
                curve = build_curve()
                t_start = time.perf_counter()
                next_tick = t_start + step_interval
                continue

        now = time.perf_counter()
        tau = (now - t_start) / rem_duration
        if tau >= 1.0:
            break

        bx, by = curve.evaluate_eased(tau)
        if not emit_point(bx, by, False):
            return False

        next_tick += step_interval
        if next_tick < now:
            next_tick = now + step_interval

    if stop_event is not None and stop_event.is_set():
        return False
    return emit_point(curve.p3x, curve.p3y, True)


def move_mouse_bezier(
    x: int,
    y: int,
    duration: float,
    *,
    curvature: float = 0.18,
    max_offset: float = 120.0,
    target_hz: float = 120.0,
    stop_event: threading.Event | None = None,
    screen_metrics: VirtualScreenMetrics | None = None,
    check_hwnd: int | None = None,
    on_focus_lost: Callable[[], bool] | None = None,
) -> bool:
    """Smoothly move cursor to absolute (x, y) along a cubic Bezier curve."""
    target_x = int(x)
    target_y = int(y)
    if duration <= 0.0:
        return move_mouse(target_x, target_y)

    start_x, start_y = get_cursor_pos()
    if start_x == target_x and start_y == target_y:
        return True

    metrics = screen_metrics or get_virtual_screen_metrics()
    inp = INPUT(
        type=INPUT_MOUSE,
        mi=MOUSEINPUT(
            dx=0,
            dy=0,
            mouseData=0,
            dwFlags=MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK,
            time=0,
            dwExtraInfo=0,
        ),
    )
    inp_ptr = ctypes.byref(inp)
    inp_size = ctypes.sizeof(INPUT)

    prev_ix = start_x
    prev_iy = start_y
    any_sent = False

    def _build_curve() -> CubicBezierCurve:
        cx, cy = get_cursor_pos()
        return create_bezier_curve(
            cx,
            cy,
            target_x,
            target_y,
            curvature=curvature,
            max_offset=max_offset,
        )

    def _emit_point(bx: float, by: float, is_final: bool) -> bool:
        nonlocal prev_ix, prev_iy, any_sent
        if is_final:
            ix, iy = target_x, target_y
        else:
            cx, cy = metrics.clamp_point(bx, by)
            ix = int(round(cx))
            iy = int(round(cy))
            if ix == prev_ix and iy == prev_iy:
                return True

        if not is_final or ix != prev_ix or iy != prev_iy or not any_sent:
            abs_x, abs_y = metrics.to_absolute(ix, iy)
            inp.mi.dx = abs_x
            inp.mi.dy = abs_y
            sent = int(user32.SendInput(1, inp_ptr, inp_size))
            if sent == 0:
                _record_uipi_status(0)
                return False
            any_sent = True
            prev_ix = ix
            prev_iy = iy

        if is_final and any_sent:
            _thread_uipi_state.blocked = False
        return True

    return _run_bezier_loop(
        duration=duration,
        target_hz=target_hz,
        stop_event=stop_event,
        check_hwnd=check_hwnd,
        on_focus_lost=on_focus_lost,
        build_curve=_build_curve,
        emit_point=_emit_point,
    )


def move_mouse_relative_bezier(
    dx: int,
    dy: int,
    duration: float,
    *,
    curvature: float = 0.14,
    max_offset: float = 80.0,
    target_hz: float = 120.0,
    stop_event: threading.Event | None = None,
    check_hwnd: int | None = None,
    on_focus_lost: Callable[[], bool] | None = None,
) -> bool:
    """Smoothly move cursor/camera by relative (dx, dy) along a cubic Bezier curve."""
    total_dx = int(dx)
    total_dy = int(dy)
    if total_dx == 0 and total_dy == 0:
        return True
    if duration <= 0.0:
        return move_mouse_relative(total_dx, total_dy)

    inp = INPUT(
        type=INPUT_MOUSE,
        mi=MOUSEINPUT(
            dx=0,
            dy=0,
            mouseData=0,
            dwFlags=MOUSEEVENTF_MOVE,
            time=0,
            dwExtraInfo=0,
        ),
    )
    inp_ptr = ctypes.byref(inp)
    inp_size = ctypes.sizeof(INPUT)

    acc = ResidualAccumulator(0.0, 0.0)
    any_sent = False

    def _build_curve() -> CubicBezierCurve:
        return create_bezier_curve(
            acc._prev_x,
            acc._prev_y,
            float(total_dx),
            float(total_dy),
            curvature=curvature,
            max_offset=max_offset,
        )

    def _emit_point(bx: float, by: float, is_final: bool) -> bool:
        nonlocal any_sent
        tx = float(total_dx) if is_final else bx
        ty = float(total_dy) if is_final else by
        step_dx, step_dy = acc.step_to(tx, ty)
        if step_dx != 0 or step_dy != 0:
            inp.mi.dx = step_dx
            inp.mi.dy = step_dy
            sent = int(user32.SendInput(1, inp_ptr, inp_size))
            if sent == 0:
                _record_uipi_status(0)
                return False
            any_sent = True

        if is_final and any_sent:
            _thread_uipi_state.blocked = False
        return True

    return _run_bezier_loop(
        duration=duration,
        target_hz=target_hz,
        stop_event=stop_event,
        check_hwnd=check_hwnd,
        on_focus_lost=on_focus_lost,
        build_curve=_build_curve,
        emit_point=_emit_point,
    )


def _mouse_button_flags(button: str, is_down: bool) -> Tuple[int, int]:
    btn = button.strip().lower()
    if btn == "left":
        return (MOUSEEVENTF_LEFTDOWN if is_down else MOUSEEVENTF_LEFTUP), 0
    if btn == "right":
        return (MOUSEEVENTF_RIGHTDOWN if is_down else MOUSEEVENTF_RIGHTUP), 0
    if btn == "middle":
        return (MOUSEEVENTF_MIDDLEDOWN if is_down else MOUSEEVENTF_MIDDLEUP), 0
    if btn == "x1":
        return (MOUSEEVENTF_XDOWN if is_down else MOUSEEVENTF_XUP), XBUTTON1
    if btn == "x2":
        return (MOUSEEVENTF_XDOWN if is_down else MOUSEEVENTF_XUP), XBUTTON2
    raise ValueError(f"Unsupported mouse button: {button}")


def mouse_down(button: str = "left", x: int | None = None, y: int | None = None) -> bool:
    """Press a mouse button, optionally moving to (x, y) first."""
    if x is not None and y is not None:
        if not move_mouse(x, y):
            return False
    flags, mouse_data = _mouse_button_flags(button, is_down=True)
    inp = INPUT(
        type=INPUT_MOUSE,
        mi=MOUSEINPUT(dx=0, dy=0, mouseData=mouse_data, dwFlags=flags, time=0, dwExtraInfo=0),
    )
    return _send_input(inp) == 1


def mouse_up(button: str = "left", x: int | None = None, y: int | None = None) -> bool:
    """Release a mouse button, optionally moving to (x, y) first."""
    if x is not None and y is not None:
        if not move_mouse(x, y):
            return False
    flags, mouse_data = _mouse_button_flags(button, is_down=False)
    inp = INPUT(
        type=INPUT_MOUSE,
        mi=MOUSEINPUT(dx=0, dy=0, mouseData=mouse_data, dwFlags=flags, time=0, dwExtraInfo=0),
    )
    return _send_input(inp) == 1


def mouse_scroll(dx: int = 0, dy: int = 0, x: int | None = None, y: int | None = None) -> bool:
    """Scroll mouse wheel vertically/horizontally."""
    if x is not None and y is not None:
        if not move_mouse(x, y):
            return False
    sent = 0
    expected = 0
    any_blocked = False
    if dy:
        expected += 1
        data_y = ctypes.c_uint32(int(dy) * 120).value
        inp_y = INPUT(
            type=INPUT_MOUSE,
            mi=MOUSEINPUT(dx=0, dy=0, mouseData=data_y, dwFlags=MOUSEEVENTF_WHEEL, time=0, dwExtraInfo=0),
        )
        res_y = _send_input(inp_y)
        sent += res_y
        if res_y == 0:
            any_blocked = True
    if dx:
        expected += 1
        data_x = ctypes.c_uint32(int(dx) * 120).value
        inp_x = INPUT(
            type=INPUT_MOUSE,
            mi=MOUSEINPUT(dx=0, dy=0, mouseData=data_x, dwFlags=MOUSEEVENTF_HWHEEL, time=0, dwExtraInfo=0),
        )
        res_x = _send_input(inp_x)
        sent += res_x
        if res_x == 0:
            any_blocked = True
    if any_blocked:
        _thread_uipi_state.blocked = True
    return expected == 0 or sent == expected


def is_roblox_executable_path(exe_path: str) -> bool:
    """Return True if exe_path points to RobloxPlayerBeta.exe inside %LOCALAPPDATA%\\Roblox\\Versions."""
    if not exe_path:
        return False

    norm_exe = os.path.normcase(os.path.normpath(exe_path.strip()))
    if os.path.basename(norm_exe) != "robloxplayerbeta.exe":
        return False

    local_app_data = os.environ.get("LOCALAPPDATA") or os.path.join(
        os.path.expanduser("~"), "AppData", "Local"
    )
    versions_dir = os.path.normcase(
        os.path.normpath(os.path.join(local_app_data, "Roblox", "Versions"))
    )
    try:
        return os.path.commonpath([norm_exe, versions_dir]) == versions_dir
    except ValueError:
        return False


def is_roblox_active() -> bool:
    """Check whether the active foreground window belongs to Roblox."""
    from core.roblox_detector import is_roblox_active as _detector_is_active

    return _detector_is_active()


def find_roblox_window() -> int | None:
    """Find a visible top-level window belonging to Roblox."""
    from core.roblox_detector import find_roblox_window as _detector_find_window

    return _detector_find_window()


def _tap_vk_menu() -> None:
    """Send a brief Alt (VK_MENU) tap to satisfy Windows foreground lock rules."""
    down = INPUT(
        type=INPUT_KEYBOARD,
        ki=KEYBDINPUT(wVk=VK_MENU, wScan=0, dwFlags=0, time=0, dwExtraInfo=0),
    )
    up = INPUT(
        type=INPUT_KEYBOARD,
        ki=KEYBDINPUT(wVk=VK_MENU, wScan=0, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=0),
    )
    _send_input(down, up, track_uipi=False)


def _activate_window(hwnd: int, tap_alt: Callable[[], None] | None = None) -> None:
    """Bring hwnd to foreground using AttachThreadInput and VK_MENU fallback."""
    if not hwnd or not user32.IsWindow(hwnd):
        return
    fg_hwnd = int(user32.GetForegroundWindow() or 0)
    if fg_hwnd == hwnd:
        return

    cur_tid = int(kernel32.GetCurrentThreadId())
    fg_tid = int(user32.GetWindowThreadProcessId(fg_hwnd, None)) if fg_hwnd else 0
    target_tid = int(user32.GetWindowThreadProcessId(hwnd, None))

    attached_fg = False
    attached_target = False
    try:
        if fg_tid and fg_tid != cur_tid:
            attached_fg = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
        if target_tid and target_tid != cur_tid and target_tid != fg_tid:
            attached_target = bool(user32.AttachThreadInput(cur_tid, target_tid, True))

        user32.BringWindowToTop(hwnd)
        if not user32.SetForegroundWindow(hwnd):
            (tap_alt or _tap_vk_menu)()
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
    finally:
        if attached_target:
            user32.AttachThreadInput(cur_tid, target_tid, False)
        if attached_fg:
            user32.AttachThreadInput(cur_tid, fg_tid, False)


def focus_roblox_and_run(
    action_fn: Callable[[], Any],
    stop_event: threading.Event | None = None,
    *,
    tap_alt: Callable[[], None] | None = None,
) -> bool:
    """Temporarily focus RobloxPlayerBeta.exe, run action_fn, and restore previous window."""
    if stop_event is not None and stop_event.is_set():
        return False
    if is_roblox_active():
        result = action_fn()
        return True if result is None else bool(result)

    prev_hwnd = int(user32.GetForegroundWindow() or 0)
    roblox_hwnd = find_roblox_window()
    if not roblox_hwnd:
        return False

    was_minimized = bool(user32.IsIconic(roblox_hwnd))
    try:
        if was_minimized:
            user32.ShowWindow(roblox_hwnd, SW_RESTORE)
        _activate_window(roblox_hwnd, tap_alt)
        if stop_event is not None:
            if stop_event.wait(0.15):
                return False
        else:
            time.sleep(0.15)
        result = action_fn()
        return True if result is None else bool(result)
    finally:
        if was_minimized:
            user32.ShowWindow(roblox_hwnd, SW_MINIMIZE)
        if prev_hwnd and prev_hwnd != roblox_hwnd:
            _activate_window(prev_hwnd, tap_alt)
