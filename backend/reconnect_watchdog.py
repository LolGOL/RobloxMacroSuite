"""Background Reconnect Watchdog for Roblox crash/disconnect recovery."""

from __future__ import annotations

from datetime import datetime
import logging
import os
from pathlib import Path
import re
import threading
import time
from typing import Callable

from core import pixel_trigger, roblox_detector, win_input
from core.roblox_detector import RobloxState

logger = logging.getLogger(__name__)

DISCONNECT_BANNER_RGB = (57, 59, 61)
_LINK_CODE_RE = re.compile(r"(?:privateServerLinkCode|linkCode)=([A-Za-z0-9_-]+)")
_LOG_DISCONNECT_PATTERNS = (
    "Connection lost",
    "Disconnected from game",
    "Error code: 267",
    "Error code: 277",
    "Error code: 278",
    "Server has shut down",
    "Client:Disconnect",
)
_LOG_CONNECT_PATTERNS = (
    "Joining game",
    "Connection accepted",
)


def default_roblox_logs_dir() -> Path:
    """Return standard %LOCALAPPDATA%\\Roblox\\logs directory path."""
    local_app = os.environ.get("LOCALAPPDATA")
    base = Path(local_app) if local_app else (Path.home() / "AppData" / "Local")
    return base / "Roblox" / "logs"


class RobloxLogWatcher:
    """Incremental tail reader for the latest Roblox client log file."""

    def __init__(self, logs_dir: str | Path | None = None) -> None:
        self._logs_dir = Path(logs_dir) if logs_dir is not None else default_roblox_logs_dir()
        self._current_file: Path | None = None
        self._offset: int = 0
        self._initialized: bool = False

    def reset(self) -> None:
        self._current_file = None
        self._offset = 0
        self._initialized = False

    def _find_latest_log(self) -> Path | None:
        if not self._logs_dir.is_dir():
            return None
        try:
            candidates = list(self._logs_dir.glob("*.log"))
        except OSError:
            return None
        if not candidates:
            return None
        try:
            return max(candidates, key=lambda p: p.stat().st_mtime)
        except OSError:
            return None

    def poll_disconnect_reason(self) -> str | None:
        """Read newly appended log lines and return disconnect reason if detected."""
        latest = self._find_latest_log()
        if latest is None:
            return None

        if not self._initialized:
            self._initialized = True
            self._current_file = latest
            try:
                self._offset = latest.stat().st_size
            except OSError:
                self._offset = 0
            return None

        if self._current_file != latest:
            self._current_file = latest
            self._offset = 0

        try:
            size = latest.stat().st_size
            if size < self._offset:
                self._offset = 0
            if size == self._offset:
                return None
            with latest.open("r", encoding="utf-8", errors="replace") as fh:
                fh.seek(self._offset)
                chunk = fh.read()
                self._offset = fh.tell()
        except OSError as exc:
            logger.debug("Failed to read Roblox log %s: %s", latest, exc)
            return None

        if not chunk:
            return None

        last_disconnect: str | None = None
        for line in chunk.splitlines():
            if any(pat in line for pat in _LOG_CONNECT_PATTERNS):
                last_disconnect = None
            for pat in _LOG_DISCONNECT_PATTERNS:
                if pat in line:
                    last_disconnect = f"разрыв в логе Roblox ({pat})"
                    break
        return last_disconnect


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
    except Exception as exc:
        logger.debug("Disconnect banner sample failed: %s", exc)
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
        self._log_watcher = RobloxLogWatcher()
        self._status_summary: str = "Выключен"
        self._last_reconnect_at: str | None = None

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    @property
    def is_reconnecting(self) -> bool:
        return self._reconnecting

    @property
    def status_summary(self) -> str:
        with self._lock:
            return self._status_summary

    @property
    def last_reconnect_at(self) -> str | None:
        with self._lock:
            return self._last_reconnect_at

    def _set_summary(self, text: str) -> None:
        with self._lock:
            self._status_summary = text

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._log_watcher.reset()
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

    def _try_soft_reconnect_click(self) -> bool:
        """Attempt to click the 'Reconnect' button on Roblox's disconnect modal."""
        rect = roblox_detector.get_roblox_window_rect()
        if rect is None:
            return False
        left, top, right, bottom = rect
        width = right - left
        height = bottom - top
        if width < 300 or height < 220:
            return False

        btn_x = left + width // 2 - 70
        btn_y = top + height // 2 + 55

        def _do_click() -> bool:
            if not win_input.move_mouse(btn_x, btn_y):
                return False
            time.sleep(0.06)
            return win_input.mouse_click("left", btn_x, btn_y)

        if not win_input.focus_roblox_and_run(_do_click):
            return False

        # Wait briefly and check if the disconnect modal cleared
        for _ in range(8):
            if self._stop_event.wait(0.8):
                return False
            if roblox_detector.get_roblox_state() == RobloxState.NOT_RUNNING:
                return False
            if not is_disconnect_banner_visible():
                return True
        return False

    def _run(self) -> None:
        last_reconnect_ts = 0.0
        banner_streak = 0
        try:
            while not self._stop_event.is_set():
                try:
                    cfg = self._get_config()
                    enabled = bool(cfg.get("enabled", False))
                    place_id = str(cfg.get("place_id", "")).strip()
                    soft_reconnect = bool(cfg.get("soft_reconnect", True))

                    if not enabled:
                        banner_streak = 0
                        self._set_summary("Выключен")
                    elif not place_id.isdigit() and not soft_reconnect:
                        banner_streak = 0
                        self._set_summary("Не задан Place ID")
                    else:
                        if self._last_reconnect_at:
                            self._set_summary(f"Мониторинг · реконнект {self._last_reconnect_at}")
                        else:
                            self._set_summary("Мониторинг (логи + экран)")

                        if (time.monotonic() - last_reconnect_ts) >= 10.0:
                            state = roblox_detector.get_roblox_state()
                            reason: str | None = None
                            allow_soft = False

                            log_reason = self._log_watcher.poll_disconnect_reason()
                            if state == RobloxState.NOT_RUNNING:
                                if place_id.isdigit():
                                    reason = "процесс Roblox закрыт"
                            elif log_reason is not None:
                                reason = log_reason
                                allow_soft = True
                            elif is_disconnect_banner_visible():
                                banner_streak += 1
                                if banner_streak >= 2:
                                    reason = "обнаружена плашка дисконнекта"
                                    allow_soft = True
                            else:
                                banner_streak = 0

                            if reason is not None:
                                banner_streak = 0
                                last_reconnect_ts = time.monotonic()
                                self._perform_reconnect(cfg, reason, allow_soft=allow_soft)
                except Exception as exc:
                    logger.warning("Watchdog loop error: %s", exc)
                self._stop_event.wait(2.0)
        finally:
            pixel_trigger.close_thread_sct()
            with self._lock:
                if self._thread is threading.current_thread():
                    self._thread = None

    def _perform_reconnect(
        self,
        cfg: dict[str, object],
        reason: str,
        allow_soft: bool = False,
    ) -> None:
        self._reconnecting = True
        try:
            place_id = str(cfg.get("place_id", "")).strip()
            link_code = str(cfg.get("link_code", "")).strip()
            load_delay = max(3.0, float(cfg.get("load_delay_sec", 15.0)))
            soft_reconnect = bool(cfg.get("soft_reconnect", True))

            self._set_summary(f"Реконнект: {reason}")
            self._emit_status(f"Watchdog: {reason}, переподключение...")
            self._emit_toast(f"Переподключение ({reason})...", "warning")

            if self.on_before_relaunch is not None:
                self.on_before_relaunch()

            if allow_soft and soft_reconnect:
                self._emit_status("Watchdog: попытка мягкого клика «Reconnect»...")
                if self._try_soft_reconnect_click():
                    self._log_watcher.reset()
                    stamp = datetime.now().strftime("%H:%M:%S")
                    with self._lock:
                        self._last_reconnect_at = stamp
                    self._set_summary(f"Мониторинг · мягкий реконнект {stamp}")
                    if self.on_reconnected is not None:
                        self.on_reconnected()
                    self._emit_status("Watchdog: мягкий реконнект выполнен.")
                    self._emit_toast("Переподключение (Reconnect) выполнено", "success")
                    return
                if not place_id.isdigit():
                    self._set_summary("Мягкий клик не сработал, нет Place ID")
                    self._emit_status("Watchdog: мягкий клик не помог, укажите Place ID для перезапуска.")
                    self._emit_toast("Укажите Place ID для полного перезапуска", "warning")
                    return

            if not place_id.isdigit():
                return

            url = build_roblox_launch_url(place_id, link_code)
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
                self._set_summary("Ошибка: окно Roblox не появилось")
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

            self._log_watcher.reset()
            stamp = datetime.now().strftime("%H:%M:%S")
            with self._lock:
                self._last_reconnect_at = stamp
            self._set_summary(f"Мониторинг · реконнект {stamp}")
            if self.on_reconnected is not None:
                self.on_reconnected()
            self._emit_status("Watchdog: переподключение завершено.")
            self._emit_toast("Переподключение к серверу завершено", "success")
        except Exception as exc:
            logger.exception("Watchdog reconnect error: %s", exc)
            self._set_summary(f"Ошибка: {exc}")
            self._emit_status(f"Watchdog ошибка: {exc}")
            self._emit_toast(f"Ошибка реконнекта: {exc}", "error")
        finally:
            self._reconnecting = False
