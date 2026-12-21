"""PySide6 Signal/Slot bridge and background QThread monitor for MacroSuiteService."""

from __future__ import annotations

import logging
import threading
from typing import Callable

from PySide6.QtCore import QObject, QThread, QTimer, Qt, Signal, Slot

from backend.service import BackendCallbacks, MacroSuiteService
from core.diagnostics import LOCAL

logger = logging.getLogger(__name__)


class StatusMonitorThread(QThread):
    """Background QThread polling Roblox window status and AFK inactivity off the GUI thread."""

    robloxActiveChanged = Signal(bool)
    robloxStateChanged = Signal(str)
    inactivityUpdated = Signal(float)
    watchdogStatusChanged = Signal(str)

    def __init__(self, service: MacroSuiteService, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._service = service
        self._stop_event = threading.Event()
        self._last_roblox_active: bool | None = None
        self._last_roblox_state: str | None = None
        self._last_watchdog_status: str | None = None

    def stop(self) -> None:
        self._stop_event.set()

    def run(self) -> None:
        poll_failed = False
        while not self._stop_event.is_set():
            try:
                state = self._service.get_roblox_state()
                state_val = state.value
                active = state_val == "FOREGROUND"
                if state_val != self._last_roblox_state:
                    self._last_roblox_state = state_val
                    self.robloxStateChanged.emit(state_val)
                if active != self._last_roblox_active:
                    self._last_roblox_active = active
                    self.robloxActiveChanged.emit(active)
                wd_status = self._service.watchdog.status_summary
                if wd_status != self._last_watchdog_status:
                    self._last_watchdog_status = wd_status
                    self.watchdogStatusChanged.emit(wd_status)
                self.inactivityUpdated.emit(self._service.get_inactivity_elapsed())
                poll_failed = False
            except Exception:
                if not poll_failed:
                    logger.warning("Could not poll background application status", extra=LOCAL)
                poll_failed = True
            self._stop_event.wait(0.25)


class BackendController(QObject):
    """Thread-safe Qt controller wrapping MacroSuiteService via Signals and Slots."""

    statusChanged = Signal(str)
    toastRequested = Signal(str, str)
    stateChanged = Signal()
    recordedStepsBatch = Signal(list)
    recordingConfirmationRequested = Signal(int)
    recordingFinished = Signal(list)
    playbackStep = Signal(int, int)
    playbackFinished = Signal()
    antiAfkAction = Signal(str, float, float)
    antiAfkFinished = Signal()
    uipiBlocked = Signal()
    hotkeyTriggered = Signal(str)
    robloxActiveChanged = Signal(bool)
    robloxStateChanged = Signal(str)
    inactivityUpdated = Signal(float)
    watchdogStatusChanged = Signal(str)
    _mainThreadCallRequested = Signal(object)

    def __init__(self, service: MacroSuiteService | None = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._recorded_count = 0

        callbacks = BackendCallbacks(
            on_status=self.statusChanged.emit,
            on_toast=self.toastRequested.emit,
            on_state_changed=self.stateChanged.emit,
            on_recording_finished=self.recordingFinished.emit,
            on_playback_step=self._queue_playback_step,
            on_playback_finished=self.playbackFinished.emit,
            on_anti_afk_action=self.antiAfkAction.emit,
            on_anti_afk_finished=self.antiAfkFinished.emit,
            on_uipi_blocked=self.uipiBlocked.emit,
            on_hotkey_triggered=self.hotkeyTriggered.emit,
            on_roblox_action=self._emit_inactivity_now,
            dispatch_to_main=self._dispatch_to_main_thread,
        )
        self.service = service if service is not None else MacroSuiteService(callbacks=callbacks)
        if service is not None:
            self.service.callbacks = callbacks

        self._drain_timer = QTimer(self)
        self._drain_timer.setInterval(50)
        self._drain_timer.timeout.connect(self._drain_recorded_queue)

        self._monitor = StatusMonitorThread(self.service, parent=self)
        self._monitor.robloxActiveChanged.connect(self.robloxActiveChanged)
        self._monitor.robloxStateChanged.connect(self.robloxStateChanged)
        self._monitor.inactivityUpdated.connect(self.inactivityUpdated)
        self._monitor.watchdogStatusChanged.connect(self.watchdogStatusChanged)

        self.hotkeyTriggered.connect(self._queue_hotkey_action, Qt.ConnectionType.DirectConnection)
        self.recordingFinished.connect(self._on_recording_finished_cleanup, Qt.ConnectionType.QueuedConnection)
        self._mainThreadCallRequested.connect(
            self._execute_on_main_thread,
            Qt.ConnectionType.QueuedConnection,
        )

    def start(self) -> None:
        self.service.load_initial_profile()
        self.service.start_hotkeys()
        self.service.start_watchdog()
        self._monitor.start()
        self.stateChanged.emit()

    def shutdown(self) -> None:
        self._drain_timer.stop()
        self._monitor.stop()
        self.service.shutdown()
        self._monitor.wait(1000)

    def _dispatch_to_main_thread(self, fn: Callable[[], None]) -> None:
        if QThread.currentThread() == self.thread():
            fn()
        else:
            self._mainThreadCallRequested.emit(fn)

    @Slot(object)
    def _execute_on_main_thread(self, fn: object) -> None:
        if callable(fn):
            fn()

    def _queue_playback_step(self, step: int, cycle: int) -> None:
        # Playback callbacks are emitted by the worker that owns this run.
        worker = threading.current_thread()

        def apply() -> None:
            if self.service.player.is_current_run(worker):
                self.playbackStep.emit(step, cycle)

        self._dispatch_to_main_thread(apply)

    def _emit_inactivity_now(self) -> None:
        self.inactivityUpdated.emit(self.service.get_inactivity_elapsed())

    @Slot()
    def _drain_recorded_queue(self) -> None:
        if self.service.is_recording:
            batch = self.service.recorder.get_steps_snapshot(self._recorded_count)
            if batch:
                self._recorded_count += len(batch)
                self.recordedStepsBatch.emit(batch)

    @Slot(list)
    def _on_recording_finished_cleanup(self, _steps: list[dict]) -> None:
        if not self.service.is_recording:
            self._drain_timer.stop()

    @Slot(str)
    def _queue_hotkey_action(self, action: str) -> None:
        epoch = self.service.cancel_task_starts() if action == "stop" else self.service.task_epoch

        def apply() -> None:
            if not self.service.accepts_task_epoch(epoch):
                return
            if action == "stop":
                self._drain_timer.stop()
                self.service.stop_all(cancelled_epoch=epoch)
            else:
                self._on_hotkey_action(action)

        self._mainThreadCallRequested.emit(apply)

    def _on_hotkey_action(self, action: str) -> None:
        if action == "record":
            self.toggle_recording()
        elif action == "play":
            self.start_playback()
        elif action == "autoclicker":
            self.toggle_autoclicker()
        elif action == "anti_afk":
            self.toggle_anti_afk()
        elif action == "autoclicker_press":
            self.service.start_autoclicker()
        elif action == "autoclicker_release":
            self.service.stop_autoclicker()

    # ---- UI slots ----
    @Slot()
    def toggle_recording(self) -> None:
        if self.service.is_recording:
            self._drain_timer.stop()
            self.service.stop_recording()
            return
        if self.service.is_dirty and not self.service.is_playing:
            self.recordingConfirmationRequested.emit(self.service.state_revision)
            return
        self.start_recording()

    def start_recording(self, confirmed_revision: int | None = None) -> None:
        if self.service.is_recording:
            return
        self._recorded_count = 0
        if self.service.toggle_recording(confirmed_revision=confirmed_revision):
            self._drain_timer.start()

    @Slot()
    def start_playback(self) -> None:
        self._drain_timer.stop()
        self.service.start_playback()

    @Slot()
    def stop_all(self) -> None:
        self._drain_timer.stop()
        self.service.stop_all()

    @Slot()
    def toggle_anti_afk(self) -> None:
        self.service.toggle_anti_afk()

    @Slot()
    def toggle_autoclicker(self) -> None:
        self.service.toggle_autoclicker()

    @Slot()
    def pause_hotkeys(self) -> None:
        self.service.pause_hotkeys()

    @Slot()
    def resume_hotkeys(self) -> None:
        self.service.resume_hotkeys()
