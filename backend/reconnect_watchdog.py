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
from core.diagnostics import LOCAL
from core.input_ownership import InputOwnership
from core.i18n import tr
from core.roblox_detector import RobloxState
from core.roblox_uri import is_roblox_share_url, parse_roblox_launch_uri

logger = logging.getLogger(__name__)

DISCONNECT_BANNER_RGB = (57, 59, 61)
_LINK_CODE_RE = re.compile(r"(?:privateServerLinkCode|linkCode)=([A-Za-z0-9_-]+)")
_LOG_DISCONNECT_PATTERNS = (
    "Connection lost",
    "Disconnected from game",
    "Error code: 267",
    "Error code: 277",
    "Error code: 278",
    "Error code: 279",
    "Error code: 529",
    "Server has shut down",
    "Client:Disconnect",
)
_LOG_ERROR_CODE_RE = re.compile(
    r"\berror(?:\s+code)?\s*[:=]?\s*(267|277|278|279|529)\b",
    re.IGNORECASE,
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
            matched_pat: str | None = None
            for pat in _LOG_DISCONNECT_PATTERNS:
                if pat in line:
                    matched_pat = pat
                    break
            if matched_pat is None:
                code_match = _LOG_ERROR_CODE_RE.search(line)
                if code_match:
                    matched_pat = f"Error code: {code_match.group(1)}"
            if matched_pat is not None:
                last_disconnect = f"разрыв в логе Roblox ({matched_pat})"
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


def resolve_launch_uri(cfg: dict[str, object]) -> str | None:
    """Resolve effective roblox:// launch URI from vip_server_url or legacy place_id/link_code."""
    vip_url = str(cfg.get("vip_server_url", "") or "").strip()
    if vip_url:
        return parse_roblox_launch_uri(vip_url)
    place_id = str(cfg.get("place_id", "") or "").strip()
    if place_id.isdigit():
        code = extract_link_code(str(cfg.get("link_code", "") or ""))
        if code:
            return f"roblox://placeId={place_id}&linkCode={code}"
        return f"roblox://placeId={place_id}"
    return None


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
        *,
        launch_cooldown_sec: float = 30.0,
        crash_relaunch_delay_sec: float = 4.0,
        max_relaunch_attempts: int = 5,
        window_wait_timeout_sec: float = 45.0,
        poll_interval_sec: float = 2.0,
        inputs: InputOwnership | None = None,
    ) -> None:
        self._get_config = get_config
        self._get_inactivity_elapsed = get_inactivity_elapsed
        self.on_status = on_status
        self.on_toast = on_toast
        self.on_before_relaunch = on_before_relaunch
        self.on_reconnected = on_reconnected

        self._launch_cooldown_sec = max(0.0, float(launch_cooldown_sec))
        self._crash_relaunch_delay_sec = max(0.0, float(crash_relaunch_delay_sec))
        self._max_relaunch_attempts = max(1, int(max_relaunch_attempts))
        self._window_wait_timeout_sec = max(0.1, float(window_wait_timeout_sec))
        self._poll_interval_sec = max(0.05, float(poll_interval_sec))

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._recovery_event = threading.Event()
        self._active_recovery: threading.Event | None = None
        self._inputs = inputs or InputOwnership()
        self._thread: threading.Thread | None = None
        self._reconnecting = False
        self._log_watcher = RobloxLogWatcher()
        self._summary_spec: tuple[str, dict[str, object]] | None = ("wd.off", {})
        self._status_summary: str = tr("wd.off")
        self._last_reconnect_at: str | None = None
        self._last_launch_ts: float | None = None
        self._consecutive_attempts: int = 0
        self._limit_reached: bool = False
        self._last_config_sig: tuple[object, ...] | None = None

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    @property
    def is_reconnecting(self) -> bool:
        with self._lock:
            return self._reconnecting

    @property
    def consecutive_attempts(self) -> int:
        with self._lock:
            return self._consecutive_attempts

    @property
    def status_summary(self) -> str:
        with self._lock:
            spec = self._summary_spec
            cached = self._status_summary
        if spec is not None:
            return tr(spec[0], **spec[1])
        return cached

    @property
    def last_reconnect_at(self) -> str | None:
        with self._lock:
            return self._last_reconnect_at

    def _set_summary(self, text: str) -> None:
        with self._lock:
            self._summary_spec = None
            self._status_summary = text

    def _set_summary_key(self, key: str, **kwargs: object) -> None:
        text = tr(key, **kwargs)
        with self._lock:
            self._summary_spec = (key, dict(kwargs))
            self._status_summary = text

    def reset_attempt_limits(self) -> None:
        with self._lock:
            self._consecutive_attempts = 0
            self._limit_reached = False

    def start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._recovery_event = threading.Event()
            self._log_watcher.reset()
            self._thread = threading.Thread(
                target=self._run,
                daemon=True,
                name="ReconnectWatchdogThread",
            )
            self._thread.start()

    def cancel_recovery(self) -> None:
        """Cancel the current recovery without stopping the monitor."""
        with self._lock:
            self._recovery_event.set()
            self._recovery_event = threading.Event()

    @property
    def recovery_cancelled(self) -> bool:
        with self._lock:
            return self._stop_event.is_set() or (
                self._active_recovery is not None and self._active_recovery.is_set()
            )

    def _release_all_inputs(self) -> None:
        # The soft click is the Watchdog's only held input. Use the stable
        # lifetime event as owner, and its recovery event to cancel waits.
        self._inputs.release_all(self._stop_event)

    def stop(self, wait: bool = False, timeout: float = 1.5) -> None:
        with self._lock:
            self._stop_event.set()
            self._recovery_event.set()
            if self._active_recovery is not None:
                self._active_recovery.set()
            thread = self._thread
        if wait and thread is not None and threading.current_thread() is not thread:
            thread.join(timeout=timeout)

    def _emit_status(self, message: str) -> None:
        if self.on_status is not None:
            self.on_status(message)

    def _emit_toast(self, message: str, level: str = "info") -> None:
        if self.on_toast is not None:
            self.on_toast(message, level)

    def _try_soft_reconnect_click(self, cancel: threading.Event | None = None) -> bool:
        """Attempt to click the 'Reconnect' button on Roblox's disconnect modal."""
        cancel = cancel if cancel is not None else self._stop_event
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
            if cancel.is_set():
                return False
            if not win_input.move_mouse(btn_x, btn_y):
                return False
            if cancel.wait(0.06):
                return False
            if not self._inputs.mouse_down(self._stop_event, "left", btn_x, btn_y, cancel=cancel):
                return False
            interrupted = False
            try:
                interrupted = cancel.wait(0.04)
            finally:
                up_ok = self._inputs.mouse_up(self._stop_event, "left", btn_x, btn_y)
                if not up_ok:
                    self._release_all_inputs()
            return (not interrupted) and up_ok

        if not win_input.focus_roblox_and_run(
            _do_click, stop_event=cancel, tap_alt=lambda: self._inputs.tap_alt(cancel),
        ):
            return False

        # Wait briefly and check if the disconnect modal cleared
        for _ in range(8):
            if cancel.wait(0.8):
                return False
            if roblox_detector.get_roblox_state() == RobloxState.NOT_RUNNING:
                return False
            if not is_disconnect_banner_visible():
                return True
        return False

    def _run(self) -> None:
        last_soft_ts: float | None = None
        banner_streak = 0
        try:
            while not self._stop_event.is_set():
                try:
                    with self._lock:
                        recovery_event = self._recovery_event
                    cfg = self._get_config()
                    enabled = bool(cfg.get("enabled", False))
                    auto_relaunch = bool(cfg.get("auto_relaunch_enabled", False))
                    soft_reconnect = bool(cfg.get("soft_reconnect", True))
                    vip_url = str(cfg.get("vip_server_url", "") or "").strip()
                    launch_uri = resolve_launch_uri(cfg) if auto_relaunch else None

                    sig = (
                        enabled,
                        auto_relaunch,
                        vip_url,
                        str(cfg.get("place_id", "") or "").strip(),
                        str(cfg.get("link_code", "") or "").strip(),
                    )
                    if sig != self._last_config_sig:
                        self._last_config_sig = sig
                        self.reset_attempt_limits()

                    if not enabled:
                        banner_streak = 0
                        self.reset_attempt_limits()
                        self._set_summary_key("wd.off")
                    elif self._limit_reached:
                        banner_streak = 0
                        self._set_summary_key("wd.limit_reached", max_attempts=self._max_relaunch_attempts)
                    elif auto_relaunch and vip_url and launch_uri is None and not soft_reconnect:
                        banner_streak = 0
                        self._set_summary_key(
                            "wd.share_unsupported" if is_roblox_share_url(vip_url) else "wd.invalid_url"
                        )
                    elif launch_uri is None and not soft_reconnect:
                        banner_streak = 0
                        self._set_summary_key("wd.no_target")
                    else:
                        state = roblox_detector.get_roblox_state()
                        reason: str | None = None
                        allow_soft = False
                        is_crash = False

                        log_reason = self._log_watcher.poll_disconnect_reason()
                        if state == RobloxState.NOT_RUNNING:
                            if launch_uri is not None:
                                reason = tr("wd.reason_closed")
                                is_crash = True
                        elif log_reason is not None:
                            reason = log_reason
                            allow_soft = True
                        elif is_disconnect_banner_visible():
                            banner_streak += 1
                            if banner_streak >= 2:
                                reason = tr("wd.reason_banner")
                                allow_soft = True
                        else:
                            banner_streak = 0

                        if reason is not None:
                            if launch_uri is not None:
                                banner_streak = 0
                                self._perform_reconnect(
                                    cfg,
                                    reason,
                                    allow_soft=False,
                                    is_crash=is_crash,
                                    launch_uri=launch_uri,
                                    cancel=recovery_event,
                                )
                            elif allow_soft and soft_reconnect:
                                now = time.monotonic()
                                if last_soft_ts is None or (now - last_soft_ts) >= 10.0:
                                    banner_streak = 0
                                    last_soft_ts = now
                                    self._perform_reconnect(
                                        cfg,
                                        reason,
                                        allow_soft=True,
                                        is_crash=False,
                                        launch_uri=None,
                                        cancel=recovery_event,
                                    )
                        else:
                            if auto_relaunch and vip_url and launch_uri is None:
                                self._set_summary_key(
                                    "wd.share_unsupported" if is_roblox_share_url(vip_url) else "wd.invalid_url"
                                )
                            elif self._last_reconnect_at:
                                self._set_summary_key("wd.monitoring_last", stamp=self._last_reconnect_at)
                            else:
                                self._set_summary_key("wd.monitoring")
                except Exception:
                    logger.warning("Watchdog monitoring failed", extra=LOCAL)
                self._stop_event.wait(self._poll_interval_sec)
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
        is_crash: bool = False,
        launch_uri: str | None = None,
        cancel: threading.Event | None = None,
    ) -> None:
        with self._lock:
            cancel = cancel if cancel is not None else self._recovery_event
            if self._stop_event.is_set() or cancel.is_set():
                return
            self._active_recovery = cancel
            self._reconnecting = True
        try:
            auto_relaunch = bool(cfg.get("auto_relaunch_enabled", False))
            if launch_uri is None and auto_relaunch:
                launch_uri = resolve_launch_uri(cfg)
            load_delay = max(0.0, float(cfg.get("relaunch_load_delay", cfg.get("load_delay_sec", 20))))
            soft_reconnect = bool(cfg.get("soft_reconnect", True))

            # Soft click path when no launch URI is configured
            if launch_uri is None:
                if not (allow_soft and soft_reconnect):
                    return
                self._set_summary_key("wd.reconnecting", reason=reason)
                self._emit_status(tr("wd.status_reconnecting", reason=reason))
                self._emit_toast(tr("wd.toast_reconnecting", reason=reason), "warning")
                if self.on_before_relaunch is not None:
                    self.on_before_relaunch()
                if cancel.is_set():
                    return
                self._emit_status(tr("wd.status_soft"))
                recovered = self._try_soft_reconnect_click(cancel)
                if cancel.is_set():
                    return
                if recovered:
                    self._log_watcher.reset()
                    stamp = datetime.now().strftime("%H:%M:%S")
                    with self._lock:
                        self._last_reconnect_at = stamp
                    self._set_summary_key("wd.soft_done", stamp=stamp)
                    if self.on_reconnected is not None:
                        self.on_reconnected()
                    self._emit_status(tr("wd.status_soft_done"))
                    self._emit_toast(tr("wd.toast_soft_done"), "success")
                    return
                logger.warning("Watchdog soft recovery failed", extra=LOCAL)
                self._set_summary_key("wd.soft_fail_no_id")
                self._emit_status(tr("wd.status_soft_fail"))
                self._emit_toast(tr("wd.toast_need_id"), "warning")
                return

            # Full VIP / crash relaunch path with rate limit & attempt cap
            with self._lock:
                if self._consecutive_attempts >= self._max_relaunch_attempts:
                    self._limit_reached = True
                    self._summary_spec = ("wd.limit_reached", {"max_attempts": self._max_relaunch_attempts})
                    self._status_summary = tr("wd.limit_reached", max_attempts=self._max_relaunch_attempts)
                    limit_hit = True
                else:
                    limit_hit = False
            if limit_hit:
                self._emit_status(tr("wd.status_limit", max_attempts=self._max_relaunch_attempts))
                self._emit_toast(tr("wd.toast_limit", max_attempts=self._max_relaunch_attempts), "error")
                return

            now = time.monotonic()
            if self._last_launch_ts is not None and self._launch_cooldown_sec > 0:
                elapsed = now - self._last_launch_ts
                if elapsed < self._launch_cooldown_sec:
                    wait_left = max(1, int(round(self._launch_cooldown_sec - elapsed)))
                    self._set_summary_key("wd.cooldown", secs=wait_left)
                    self._emit_status(tr("wd.status_cooldown", secs=wait_left))
                    return

            self._set_summary_key("wd.reconnecting", reason=reason)
            self._emit_status(tr("wd.status_reconnecting", reason=reason))
            self._emit_toast(tr("wd.toast_reconnecting", reason=reason), "warning")

            if self.on_before_relaunch is not None:
                self.on_before_relaunch()

            if cancel.is_set():
                return
            if is_crash:
                if self._crash_relaunch_delay_sec > 0:
                    self._emit_status(tr("wd.status_crash_wait", secs=int(round(self._crash_relaunch_delay_sec))))
                    if cancel.wait(self._crash_relaunch_delay_sec):
                        return
                if (
                    roblox_detector.get_roblox_state() != RobloxState.NOT_RUNNING
                    and roblox_detector.get_roblox_client_rect() is not None
                ):
                    self._log_watcher.reset()
                    self._set_summary_key("wd.monitoring")
                    if self.on_reconnected is not None:
                        self.on_reconnected()
                    return
            else:
                roblox_detector.terminate_roblox_processes()
                if cancel.wait(1.5):
                    return

            # Prime log watcher before launch so old disconnect lines are ignored
            self._log_watcher.reset()
            self._log_watcher.poll_disconnect_reason()

            if cancel.is_set():
                return
            with self._lock:
                self._last_launch_ts = time.monotonic()
                self._consecutive_attempts += 1
                attempt = self._consecutive_attempts

            os.startfile(launch_uri)
            self._emit_status(
                tr("wd.status_launch_uri", attempt=attempt, max_attempts=self._max_relaunch_attempts)
            )

            # Wait for active Roblox client window via get_roblox_client_rect()
            deadline = time.monotonic() + self._window_wait_timeout_sec
            window_found = False
            while not cancel.is_set() and time.monotonic() < deadline:
                if (
                    roblox_detector.get_roblox_state() != RobloxState.NOT_RUNNING
                    and roblox_detector.get_roblox_client_rect() is not None
                ):
                    window_found = True
                    break
                if cancel.wait(min(1.0, self._poll_interval_sec)):
                    return

            if cancel.is_set():
                return
            if not window_found:
                logger.warning("Watchdog did not find a client window after relaunch", extra=LOCAL)
                if attempt >= self._max_relaunch_attempts:
                    with self._lock:
                        self._limit_reached = True
                    self._set_summary_key("wd.limit_reached", max_attempts=self._max_relaunch_attempts)
                    self._emit_status(tr("wd.status_limit", max_attempts=self._max_relaunch_attempts))
                    self._emit_toast(tr("wd.toast_limit", max_attempts=self._max_relaunch_attempts), "error")
                else:
                    self._set_summary_key("wd.err_no_window")
                    self._emit_status(tr("wd.status_no_window"))
                    self._emit_toast(tr("wd.toast_no_window"), "error")
                return

            # Wait for world load delay
            remaining = load_delay
            while remaining > 0 and not cancel.is_set():
                self._emit_status(tr("wd.status_loading", secs=int(round(remaining))))
                chunk = min(1.0, remaining)
                if cancel.wait(chunk):
                    return
                remaining -= chunk

            if cancel.is_set():
                return

            # Verify client did not crash or immediately disconnect during map loading
            if (
                roblox_detector.get_roblox_state() == RobloxState.NOT_RUNNING
                or is_disconnect_banner_visible()
                or self._log_watcher.poll_disconnect_reason() is not None
            ):
                logger.warning("Watchdog client check failed after relaunch", extra=LOCAL)
                if attempt >= self._max_relaunch_attempts:
                    with self._lock:
                        self._limit_reached = True
                    self._set_summary_key("wd.limit_reached", max_attempts=self._max_relaunch_attempts)
                    self._emit_status(tr("wd.status_limit", max_attempts=self._max_relaunch_attempts))
                    self._emit_toast(tr("wd.toast_limit", max_attempts=self._max_relaunch_attempts), "error")
                else:
                    self._set_summary_key("wd.err_load_failed")
                    self._emit_status(tr("wd.status_load_failed"))
                    self._emit_toast(tr("wd.toast_load_failed"), "warning")
                return

            if cancel.is_set():
                return
            self.reset_attempt_limits()
            self._log_watcher.reset()
            stamp = datetime.now().strftime("%H:%M:%S")
            with self._lock:
                self._last_reconnect_at = stamp
            self._set_summary_key("wd.monitoring_last", stamp=stamp)
            if self.on_reconnected is not None:
                self.on_reconnected()
            self._emit_status(tr("wd.status_done"))
            self._emit_toast(tr("wd.toast_done"), "success")
        except Exception as exc:
            logger.error("Watchdog recovery failed", extra=LOCAL)
            self._set_summary_key("wd.err", err=str(exc))
            self._emit_status(tr("wd.status_err", err=exc))
            self._emit_toast(tr("wd.toast_err", err=exc), "error")
        finally:
            self._release_all_inputs()
            with self._lock:
                self._active_recovery = None
                self._reconnecting = False
