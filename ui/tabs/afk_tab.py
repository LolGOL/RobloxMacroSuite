"""Anti-AFK Hero Core screen: central octagonal launch core, radial 20m ring, pulse, and bottom dock."""

from __future__ import annotations

from datetime import datetime
import re
from typing import Any

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QDoubleSpinBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from backend.qt_bridge import BackendController
from backend.service import (
    AFK_KICK_LIMIT_SEC,
    get_afk_mode_hint,
    get_afk_mode_label,
    get_afk_presets,
)
from core.i18n import language_changed, tr
from core.player import AFK_MODE_PING_PONG, AFK_MODE_RANDOM, AFK_MODE_SAFE_ZOOM
from ui.theme import TOKENS, make_display_font, make_mono_font
from ui.widgets import AnimatedToggleSwitch, HeroAfkCoreButton

_COUNTDOWN_RE = re.compile(r"(?:следующее действие через|next action in)\s+(\d+)\s*(?:с|s)\b")

_COMPACT_MODE_KEYS: dict[str, str] = {
    AFK_MODE_RANDOM: "afk.mode_random",
    AFK_MODE_PING_PONG: "afk.mode_ping_pong",
    AFK_MODE_SAFE_ZOOM: "afk.mode_safe_zoom_short",
}


class HeroCoreCanvas(QWidget):
    """Clean matte background canvas for the Anti-AFK Hero button."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._active = False

    def set_active(self, active: bool) -> None:
        self._active = active


class AntiAfkTab(QWidget):
    """Screen 1: Anti-AFK Hero Core + bottom presets/mode/keycaps dock."""

    def __init__(self, controller: BackendController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.service = controller.service
        self._syncing = False
        self._mode_buttons: dict[str, QPushButton] = {}
        self._key_buttons: dict[str, QPushButton] = {}
        self._preset_buttons: list[tuple[QPushButton, dict[str, Any]]] = []
        self._log_history: list[str] = []

        self._build_ui()
        self._connect_signals()
        self.sync_from_service()
        self.retranslate_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 2, 10, 4)
        root.setSpacing(6)

        # 1. Hero Core Canvas (clean matte surface + central circular launch core)
        self.hero_canvas = HeroCoreCanvas(self)
        hero_lay = QVBoxLayout(self.hero_canvas)
        hero_lay.setContentsMargins(2, 8, 2, 4)
        hero_lay.setSpacing(4)

        hero_lay.addStretch(1)

        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 0, 0, 0)
        btn_row.addStretch(1)
        self.hero_btn = HeroAfkCoreButton(self.hero_canvas)
        self.hero_btn.clicked.connect(self._on_hero_clicked)
        btn_row.addWidget(self.hero_btn)
        btn_row.addStretch(1)
        hero_lay.addLayout(btn_row)

        hero_lay.addSpacing(4)

        status_row = QHBoxLayout()
        status_row.setSpacing(8)
        status_row.addStretch(1)

        self.afk_state_title = QLabel(tr("afk.state_stopped"), self.hero_canvas)
        self.afk_state_title.setFont(make_display_font(10, bold=True))
        self.afk_state_title.setStyleSheet(f"color: {TOKENS.ink_primary}; letter-spacing: 0.7px;")
        status_row.addWidget(self.afk_state_title)

        sep = QLabel("•", self.hero_canvas)
        sep.setObjectName("dimLabel")
        status_row.addWidget(sep)

        self.timer_label = QLabel("00:00 / 20:00", self.hero_canvas)
        self.timer_label.setFont(make_mono_font(9, bold=True))
        self.timer_label.setStyleSheet(f"color: {TOKENS.ink_secondary};")
        status_row.addWidget(self.timer_label)

        status_row.addStretch(1)
        hero_lay.addLayout(status_row)

        self.countdown_label = QLabel(tr("afk.ready"), self.hero_canvas)
        self.countdown_label.setFont(make_mono_font(8))
        self.countdown_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.countdown_label.setStyleSheet(f"color: {TOKENS.ink_secondary};")
        hero_lay.addWidget(self.countdown_label)

        hero_lay.addSpacing(4)

        event_box = QFrame(self.hero_canvas)
        event_box.setObjectName("heroEventLine")
        event_box.setFixedHeight(24)
        event_lay = QHBoxLayout(event_box)
        event_lay.setContentsMargins(8, 0, 8, 0)
        event_lay.setSpacing(6)

        ev_tag = QLabel("LOG", event_box)
        ev_tag.setFont(make_mono_font(7, bold=True))
        ev_tag.setStyleSheet(f"color: {TOKENS.ink_muted}; letter-spacing: 0.5px;")
        event_lay.addWidget(ev_tag)

        self.last_event_lbl = QLabel(tr("afk.log_waiting"), event_box)
        self.last_event_lbl.setFont(make_mono_font(8))
        self.last_event_lbl.setStyleSheet(f"color: {TOKENS.ink_secondary};")
        self.last_event_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        event_lay.addWidget(self.last_event_lbl, 1)

        hero_lay.addWidget(event_box)
        hero_lay.addStretch(1)

        root.addWidget(self.hero_canvas, 1)

        # 2. Bottom Dock: Presets + Mode Rail + Interval/Auto-focus + Keycaps
        dock = QFrame(self)
        dock.setObjectName("afkDock")
        dock_lay = QVBoxLayout(dock)
        dock_lay.setContentsMargins(10, 8, 10, 9)
        dock_lay.setSpacing(6)

        presets_row = QHBoxLayout()
        presets_row.setSpacing(5)
        for idx, (title, preset) in enumerate(get_afk_presets()):
            pbtn = QPushButton(title, dock)
            pbtn.setObjectName("presetBtn")
            pbtn.setFixedHeight(25)
            pbtn.setToolTip(
                tr(
                    "afk.preset_tip",
                    mode=get_afk_mode_label(str(preset.get("mode", ""))),
                    min_s=int(preset.get("min_interval", 0)),
                    max_s=int(preset.get("max_interval", 0)),
                )
            )
            pbtn.setCursor(Qt.CursorShape.PointingHandCursor)
            pbtn.clicked.connect(lambda _c=False, i=idx, p=preset: self._apply_preset(get_afk_presets()[i][0], p))
            presets_row.addWidget(pbtn, 1)
            self._preset_buttons.append((pbtn, preset))
        dock_lay.addLayout(presets_row)

        modes_rail = QFrame(dock)
        modes_rail.setObjectName("segmentRail")
        modes_rail.setFixedHeight(26)
        modes_row = QHBoxLayout(modes_rail)
        modes_row.setContentsMargins(0, 0, 0, 0)
        modes_row.setSpacing(0)
        mode_ids = (AFK_MODE_RANDOM, AFK_MODE_PING_PONG, AFK_MODE_SAFE_ZOOM)
        for idx, mode_id in enumerate(mode_ids):
            mbtn = QPushButton(tr(_COMPACT_MODE_KEYS[mode_id]), modes_rail)
            mbtn.setObjectName("segmentChip")
            mbtn.setToolTip(get_afk_mode_hint(mode_id))
            if idx == len(mode_ids) - 1:
                mbtn.setProperty("last", True)
            mbtn.setCheckable(True)
            mbtn.setCursor(Qt.CursorShape.PointingHandCursor)
            mbtn.clicked.connect(lambda _c=False, mid=mode_id: self._select_mode(mid))
            modes_row.addWidget(mbtn, 1)
            self._mode_buttons[mode_id] = mbtn
        dock_lay.addWidget(modes_rail)

        int_row = QHBoxLayout()
        int_row.setSpacing(5)
        self._lbl_int = QLabel(tr("afk.interval"), dock)
        self._lbl_int.setObjectName("mutedLabel")
        int_row.addWidget(self._lbl_int)

        self.min_spin = QDoubleSpinBox(dock)
        self.min_spin.setRange(1.0, 3600.0)
        self.min_spin.setDecimals(0)
        self.min_spin.setSingleStep(5.0)
        self.min_spin.setFixedWidth(54)
        self.min_spin.setToolTip(tr("afk.min_spin_tip"))
        self.min_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.min_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.min_spin.setValue(45.0)
        self.min_spin.editingFinished.connect(self._save_interval_and_keys)
        int_row.addWidget(self.min_spin)

        dash = QLabel("—", dock)
        dash.setObjectName("dimLabel")
        int_row.addWidget(dash)

        self.max_spin = QDoubleSpinBox(dock)
        self.max_spin.setRange(1.0, 3600.0)
        self.max_spin.setDecimals(0)
        self.max_spin.setSingleStep(5.0)
        self.max_spin.setSuffix(tr("afk.sec_suffix"))
        self.max_spin.setFixedWidth(62)
        self.max_spin.setToolTip(tr("afk.max_spin_tip"))
        self.max_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.max_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.max_spin.setValue(150.0)
        self.max_spin.editingFinished.connect(self._save_interval_and_keys)
        int_row.addWidget(self.max_spin)

        int_row.addStretch(1)
        self.auto_focus_switch = AnimatedToggleSwitch(
            dock, checked=False, track_on=TOKENS.accent_primary, width=34, height=18
        )
        self.auto_focus_switch.setToolTip(tr("afk.auto_focus_tip"))
        self.auto_focus_switch.toggled.connect(self._on_auto_focus_toggled)
        int_row.addWidget(self.auto_focus_switch)

        self._af_lbl = QLabel(tr("afk.auto_focus"), dock)
        self._af_lbl.setObjectName("mutedLabel")
        self._af_lbl.setToolTip(tr("afk.auto_focus_tip"))
        int_row.addWidget(self._af_lbl)
        dock_lay.addLayout(int_row)

        keys_row = QHBoxLayout()
        keys_row.setSpacing(5)
        self._k_lbl = QLabel(tr("afk.keys"), dock)
        self._k_lbl.setObjectName("mutedLabel")
        keys_row.addWidget(self._k_lbl)

        for key_id, key_title in (("w", "W"), ("a", "A"), ("s", "S"), ("d", "D"), ("space", "SPACE")):
            kbtn = QPushButton(key_title, dock)
            kbtn.setObjectName("keycapBtn")
            kbtn.setCheckable(True)
            kbtn.setFixedHeight(26)
            kbtn.setToolTip(tr("afk.key_tip", key=key_title))
            kbtn.setCursor(Qt.CursorShape.PointingHandCursor)
            kbtn.toggled.connect(self._save_interval_and_keys)
            keys_row.addWidget(kbtn, 1 if key_id == "space" else 0)
            self._key_buttons[key_id] = kbtn
        dock_lay.addLayout(keys_row)

        root.addWidget(dock)

    def _connect_signals(self) -> None:
        self.controller.antiAfkAction.connect(self._on_afk_action)
        self.controller.antiAfkFinished.connect(self.sync_from_service)
        self.controller.uipiBlocked.connect(self._on_uipi_blocked)
        self.controller.inactivityUpdated.connect(self._update_inactivity_timer)
        self.controller.statusChanged.connect(self._on_status_message)
        self.controller.stateChanged.connect(self.sync_from_service)
        language_changed.connect(self.retranslate_ui)

    def retranslate_ui(self, _lang: str | None = None) -> None:
        presets = get_afk_presets()
        for idx, (pbtn, preset) in enumerate(self._preset_buttons):
            if idx < len(presets):
                pbtn.setText(presets[idx][0])
            pbtn.setToolTip(
                tr(
                    "afk.preset_tip",
                    mode=get_afk_mode_label(str(preset.get("mode", ""))),
                    min_s=int(preset.get("min_interval", 0)),
                    max_s=int(preset.get("max_interval", 0)),
                )
            )
        for mode_id, mbtn in self._mode_buttons.items():
            mbtn.setText(tr(_COMPACT_MODE_KEYS[mode_id]))
            mbtn.setToolTip(get_afk_mode_hint(mode_id))
        self._lbl_int.setText(tr("afk.interval"))
        self.min_spin.setToolTip(tr("afk.min_spin_tip"))
        with QSignalBlocker(self.max_spin):
            self.max_spin.setSuffix(tr("afk.sec_suffix"))
        self.max_spin.setToolTip(tr("afk.max_spin_tip"))
        self.auto_focus_switch.setToolTip(tr("afk.auto_focus_tip"))
        self._af_lbl.setText(tr("afk.auto_focus"))
        self._af_lbl.setToolTip(tr("afk.auto_focus_tip"))
        self._k_lbl.setText(tr("afk.keys"))
        for kid, kbtn in self._key_buttons.items():
            kbtn.setToolTip(tr("afk.key_tip", key=kid.upper()))
        if not self._log_history:
            self.last_event_lbl.setText(tr("afk.log_waiting"))
        running = self.service.is_afk_running
        mode = str(self.service.afk_config.get("mode", AFK_MODE_RANDOM))
        if running:
            self.afk_state_title.setText(tr("afk.state_running"))
        else:
            self.afk_state_title.setText(tr("afk.state_stopped"))
            self.countdown_label.setText(tr("afk.mode_ready", mode=get_afk_mode_label(mode)))

    def sync_from_service(self) -> None:
        self._syncing = True
        try:
            cfg = self.service.afk_config
            running = self.service.is_afk_running
            mode = str(cfg.get("mode", AFK_MODE_RANDOM))

            self.hero_btn.set_running(running)
            self.hero_canvas.set_active(running)

            if running:
                self.afk_state_title.setText(tr("afk.state_running"))
                self.afk_state_title.setStyleSheet(f"color: {TOKENS.signal_active}; letter-spacing: 0.7px;")
            else:
                self.afk_state_title.setText(tr("afk.state_stopped"))
                self.afk_state_title.setStyleSheet(f"color: {TOKENS.ink_primary}; letter-spacing: 0.7px;")
                mode_label = get_afk_mode_label(mode)
                self.countdown_label.setText(tr("afk.mode_ready", mode=mode_label))
                self.countdown_label.setStyleSheet(f"color: {TOKENS.ink_secondary};")

            for mid, btn in self._mode_buttons.items():
                btn.setChecked(mid == mode)

            self.min_spin.setValue(float(cfg.get("min_interval", 45.0)))
            self.max_spin.setValue(float(cfg.get("max_interval", 150.0)))
            self.auto_focus_switch.setChecked(bool(cfg.get("auto_focus", False)))

            allowed = set(cfg.get("allowed_keys") or [])
            keys_enabled = mode != AFK_MODE_SAFE_ZOOM
            for kid, kbtn in self._key_buttons.items():
                kbtn.setChecked(kid in allowed)
                kbtn.setEnabled(keys_enabled)
        finally:
            self._syncing = False

    def _on_hero_clicked(self) -> None:
        was_running = self.service.is_afk_running
        started = self.service.toggle_anti_afk()
        if started and not was_running:
            self.hero_btn.trigger_pulse()
            cfg = self.service.afk_config
            mode = str(cfg.get("mode", AFK_MODE_RANDOM))
            mode_name = get_afk_mode_label(mode)
            keys = cfg.get("allowed_keys") or []
            details = f", [{', '.join(k.upper() for k in keys)}]" if mode != AFK_MODE_SAFE_ZOOM else ""
            self.append_log(
                tr(
                    "afk.log_started",
                    mode=mode_name,
                    min_s=f"{float(cfg['min_interval']):.0f}",
                    max_s=f"{float(cfg['max_interval']):.0f}",
                    details=details,
                )
            )
        elif was_running and not self.service.is_afk_running:
            self.append_log(tr("afk.log_stopped"))
        self.sync_from_service()

    def _apply_preset(self, title: str, preset: dict[str, Any]) -> None:
        self.service.apply_afk_preset(title, preset)
        self.append_log(tr("afk.log_preset", title=title))

    def _select_mode(self, mode_id: str) -> None:
        if self._syncing:
            return
        self.service.update_afk_config({"mode": mode_id})
        self.sync_from_service()

    def _on_auto_focus_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        self.service.update_afk_config({"auto_focus": checked})

    def _save_interval_and_keys(self) -> None:
        if self._syncing:
            return
        min_val = max(1.0, float(self.min_spin.value()))
        max_val = max(1.0, float(self.max_spin.value()))
        if max_val < min_val:
            max_val = min_val
            self._syncing = True
            self.max_spin.setValue(max_val)
            self._syncing = False

        keys = [kid for kid, btn in self._key_buttons.items() if btn.isChecked()]
        updated = self.service.update_afk_config(
            {
                "min_interval": min_val,
                "max_interval": max_val,
                "allowed_keys": keys,
            }
        )
        self._syncing = True
        self.min_spin.setValue(float(updated.get("min_interval", min_val)))
        self.max_spin.setValue(float(updated.get("max_interval", max_val)))
        self._syncing = False

    def _on_status_message(self, message: str) -> None:
        if not self.service.is_afk_running:
            return
        match = _COUNTDOWN_RE.search(message)
        if match:
            secs = int(match.group(1))
            self.countdown_label.setText(tr("afk.countdown", secs=secs))
            self.countdown_label.setStyleSheet(f"color: {TOKENS.ink_secondary};")
        elif "ожидание активного окна Roblox" in message or "waiting for active Roblox window" in message:
            self.countdown_label.setText(tr("afk.waiting_roblox"))
            self.countdown_label.setStyleSheet(f"color: {TOKENS.ink_secondary};")
        elif "окно RobloxPlayerBeta.exe не найдено" in message or "RobloxPlayerBeta.exe window not found" in message:
            self.countdown_label.setText(tr("afk.roblox_not_found"))
            self.countdown_label.setStyleSheet(f"color: {TOKENS.ink_secondary};")

    def _on_afk_action(self, label: str, hold_sec: float, wait_sec: float) -> None:
        self.hero_btn.trigger_pulse()
        self.append_log(tr("afk.log_action", label=label, hold=hold_sec, wait=wait_sec))

    def _on_uipi_blocked(self) -> None:
        self.append_log(tr("afk.log_uipi"))

    def _update_inactivity_timer(self, elapsed: float) -> None:
        mins, secs = divmod(int(elapsed), 60)
        self.timer_label.setText(f"{mins:02d}:{secs:02d} / 20:00")
        self.hero_btn.set_inactivity(elapsed, float(AFK_KICK_LIMIT_SEC))
        if elapsed >= 18 * 60:
            self.timer_label.setStyleSheet(f"color: {TOKENS.signal_record};")
        elif self.service.is_afk_running:
            self.timer_label.setStyleSheet(f"color: {TOKENS.signal_active};")
        else:
            self.timer_label.setStyleSheet(f"color: {TOKENS.ink_secondary};")

    def append_log(self, text: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        entry = f"[{ts}] {text}"
        self._log_history.append(entry)
        if len(self._log_history) > 100:
            self._log_history = self._log_history[-100:]
        self.last_event_lbl.setText(entry)
        self.last_event_lbl.setToolTip("\n".join(self._log_history[-8:]))
