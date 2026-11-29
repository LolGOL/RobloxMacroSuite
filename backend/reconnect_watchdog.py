"""Background Reconnect Watchdog for Roblox crash/disconnect recovery."""

from __future__ import annotations

import os
import re
import threading
import time
from typing import Callable

from core import pixel_trigger, roblox_detector
from core.roblox_detector import RobloxState

DISCONNECT_BANNER_RGB = (57, 59, 61)
_LINK_CODE_RE = re.compile(r"(?:privateServerLinkCode|linkCode)=([A-Za-z0-9_-]+)")


def extract_link_code(raw_link: str) -> str:
    """Extract private server link code from raw code or full Roblox share URL."""
    text = raw_link.strip()
    if not text:
        return ""
    match = _LINK_CODE_RE.search(text)
    if match:
        return match.group(1)
    return text


def build_roblox_launch_url(place_id: str | int, link_code: str = "") -> str:
    """Build roblox:// deeplink URL for launching a place (with optional private server)."""
    clean_id = str(place_id).strip()
    if not clean_id or not clean_id.isdigit():
        raise ValueError("Place ID должен содержать только цифры.")
    url = f"roblox://experiences/start?placeId={clean_id}"
    code = extract_link_code(link_code)
    if code:
        url += f"&linkCode={code}"
    return url


def is_disconnect_banner_visible(
    hwnd: int | None = None,
    tolerance: int = 12,
) -> bool:
    """Detect the characteristic dark-gray Roblox disconnect/error modal near window center."""
    rect = roblox_detector.get_roblox_window_rect(hwnd)
    if rect is None:
        return False
    left, top, right, bottom = rect
    width = right - left
    height = bottom - top
    if width < 300 or height < 220:
        return False

    cx = width // 2
    cy = height // 2
    probe_points = (
        (cx - 90, cy - 55),
        (cx + 90, cy - 55),
        (cx, cy - 65),
        (cx - 90, cy + 45),
        (cx + 90, cy + 45),
    )
    try:
        samples = pixel_trigger.sample_region_pixels(left, top, width, height, probe_points)
    except Exception:
        return False

    if len(samples) < len(probe_points):
        return False
    matches = sum(
        1 for rgb in samples if pixel_trigger.rgb_matches(rgb, DISCONNECT_BANNER_RGB, tolerance)
    )
    return matches >= 4


class ReconnectWatchdog:
    """Monitors Roblox process and disconnect banner, relaunching the place when needed."""

    def __init__(
        self,
        get_config: Callable[[], dict[str, object]],
        get_inactivity_elapsed: Callable[[], float],
        on_status: Callable[[str], None] | None = None,
        on_toast: Callable[[str, str], None] | None = None,
        on_before_relaunch: Callable[[], None] | None = None,
        on_reconnected: Callable[[], None] | None = None,
    ) -> None:
        self._get_config = get_config
        self._get_inactivity_elapsed = get_inactivity_elapsed
        self.on_status = on_status
        self.on_toast = on_toast
        self.on_before_relaunch = on_before_relaunch
        self.on_reconnected = on_reconnected

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._reconnecting = False

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    @property
    def is_reconnecting(self) -> bool:
        return self._reconnecting

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run,
                daemon=True,
                name="ReconnectWatchdogThread",
            )
            self._thread.start()

    def stop(self, wait: bool = False, timeout: float = 1.5) -> None:
        self._stop_event.set()
        if wait:
            with self._lock:
                thread = self._thread
            if thread is not None and thread.is_alive() and threading.current_thread() is not thread:
                thread.join(timeout=timeout)

    def _emit_status(self, message: str) -> None:
        if self.on_status is not None:
            self.on_status(message)

    def _emit_toast(self, message: str, level: str = "info") -> None:
        if self.on_toast is not None:
            self.on_toast(message, level)

    def _run(self) -> None:
        last_reconnect_ts = 0.0
        while not self._stop_event.is_set():
            try:
                cfg = self._get_config()
                enabled = bool(cfg.get("enabled", False))
                place_id = str(cfg.get("place_id", "")).strip()
                if enabled and place_id.isdigit() and (time.monotonic() - last_reconnect_ts) >= 10.0:
                    state = roblox_detector.get_roblox_state()
                    reason: str | None = None
                    if state == RobloxState.NOT_RUNNING:
                        reason = "процесс Roblox закрыт"
                    elif self._get_inactivity_elapsed() >= 30.0 and is_disconnect_banner_visible():
                        reason = "обнаружена плашка дисконнекта"

                    if reason is not None:
                        last_reconnect_ts = time.monotonic()
                        self._perform_reconnect(cfg, reason)
            except Exception:
                pass
            self._stop_event.wait(2.0)

    def _perform_reconnect(self, cfg: dict[str, object], reason: str) -> None:
        self._reconnecting = True
        try:
            place_id = str(cfg.get("place_id", "")).strip()
            link_code = str(cfg.get("link_code", "")).strip()
            load_delay = max(3.0, float(cfg.get("load_delay_sec", 15.0)))
            url = build_roblox_launch_url(place_id, link_code)

            self._emit_status(f"Watchdog: {reason}, переподключение...")
            self._emit_toast(f"Переподключение ({reason})...", "warning")

            if self.on_before_relaunch is not None:
                self.on_before_relaunch()

            roblox_detector.terminate_roblox_processes()
            if self._stop_event.wait(1.5):
                return

            os.startfile(url)
            self._emit_status(f"Watchdog: запуск Place {place_id}...")

            # Wait up to 45s for Roblox process and window
            deadline = time.monotonic() + 45.0
            window_found = False
            while not self._stop_event.is_set() and time.monotonic() < deadline:
                if (
                    roblox_detector.get_roblox_state() != RobloxState.NOT_RUNNING
                    and roblox_detector.find_roblox_window() is not None
                ):
                    window_found = True
                    break
                if self._stop_event.wait(1.0):
                    return

            if not window_found:
                self._emit_status("Watchdog: не удалось дождаться окна Roblox.")
                self._emit_toast("Watchdog: окно Roblox не появилось", "error")
                return

            # Wait for game loading delay
            remaining = load_delay
            while remaining > 0 and not self._stop_event.is_set():
                self._emit_status(f"Watchdog: ожидание загрузки игры ({int(round(remaining))} с)...")
                chunk = min(1.0, remaining)
                if self._stop_event.wait(chunk):
                    return
                remaining -= chunk

            if self._stop_event.is_set():
                return

            if self.on_reconnected is not None:
                self.on_reconnected()
            self._emit_status("Watchdog: переподключение завершено.")
            self._emit_toast("Переподключение к серверу завершено", "success")
        except Exception as exc:
            self._emit_status(f"Watchdog ошибка: {exc}")
            self._emit_toast(f"Ошибка реконнекта: {exc}", "error")
        finally:
            self._reconnecting = False
