"""Utilities tab: AutoClicker / Hold Engine and Reconnect Watchdog configuration."""

from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from backend.qt_bridge import BackendController
from core.autoclicker import ACTION_HOLD, ACTION_SPAM, ACTIVATION_HOLD, ACTIVATION_TOGGLE
from core.i18n import language_changed, tr
from core.roblox_uri import is_roblox_share_url, parse_roblox_launch_uri
from ui.theme import TOKENS, make_mono_font, refresh_style
from ui.widgets import AnimatedToggleSwitch, HotkeyBadgeButton, PanelSection


class UtilitiesTab(QWidget):
    """Compact Utilities tab for AutoClicker/Hold Engine and Reconnect Watchdog."""

    def __init__(self, controller: BackendController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.service = controller.service
        self._syncing = False

        self._build_ui()
        self.controller.stateChanged.connect(self.sync_from_service)
        language_changed.connect(self.retranslate_ui)
        self.sync_from_service()
        self.retranslate_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 2, 10, 4)
        root.setSpacing(8)

        # ---- 1. AutoClicker / Hold Engine Band ----
        ac_sec = PanelSection(self)
        ac_lay = QVBoxLayout(ac_sec)
        ac_lay.setContentsMargins(10, 9, 10, 9)
        ac_lay.setSpacing(7)

        ac_hdr = QHBoxLayout()
        ac_hdr.setSpacing(6)
        self._ac_title = QLabel(tr("util.ac_title"), ac_sec)
        self._ac_title.setObjectName("sectionTitle")
        ac_hdr.addWidget(self._ac_title, 1)

        self.ac_hotkey_badge = HotkeyBadgeButton(self.service.hotkeys.get("autoclicker", "f9"), ac_sec)
        self.ac_hotkey_badge.setFixedWidth(68)
        self.ac_hotkey_badge.captureStarted.connect(self.controller.pause_hotkeys)
        self.ac_hotkey_badge.captureCancelled.connect(self.controller.resume_hotkeys)
        self.ac_hotkey_badge.captureFinished.connect(self._on_ac_hotkey_changed)
        ac_hdr.addWidget(self.ac_hotkey_badge)

        self.ac_switch = AnimatedToggleSwitch(
            ac_sec,
            checked=False,
            track_off=TOKENS.surface_elevated,
            track_on=TOKENS.signal_active,
            width=38,
            height=19,
        )
        self.ac_switch.toggled.connect(self._on_ac_toggled)
        ac_hdr.addWidget(self.ac_switch)
        ac_lay.addLayout(ac_hdr)

        # Target row
        target_row = QHBoxLayout()
        target_row.setSpacing(6)
        self._target_lbl = QLabel(tr("util.target_lbl"), ac_sec)
        self._target_lbl.setObjectName("mutedLabel")
        target_row.addWidget(self._target_lbl)

        self.target_combo = QComboBox(ac_sec)
        self.target_combo.setToolTip(tr("util.target_tip"))
        self.target_combo.addItem(tr("util.target_left"), "left")
        self.target_combo.addItem(tr("util.target_right"), "right")
        self.target_combo.addItem(tr("util.target_middle"), "middle")
        self.target_combo.addItem(tr("util.target_x1"), "x1")
        self.target_combo.addItem(tr("util.target_x2"), "x2")
        self.target_combo.addItem(tr("util.target_key"), "key")
        self.target_combo.currentIndexChanged.connect(self._on_ac_settings_changed)
        target_row.addWidget(self.target_combo, 1)

        self.key_edit = QLineEdit("e", ac_sec)
        self.key_edit.setFont(make_mono_font(9, bold=True))
        self.key_edit.setFixedWidth(78)
        self.key_edit.setPlaceholderText(tr("util.key_placeholder"))
        self.key_edit.setToolTip(tr("util.key_tip"))
        self.key_edit.editingFinished.connect(self._on_ac_settings_changed)
        target_row.addWidget(self.key_edit)
        ac_lay.addLayout(target_row)

        # Action mode rail + Interval row
        mode_row = QHBoxLayout()
        mode_row.setSpacing(6)

        mode_rail = QFrame(ac_sec)
        mode_rail.setObjectName("segmentRail")
        rail_lay = QHBoxLayout(mode_rail)
        rail_lay.setContentsMargins(0, 0, 0, 0)
        rail_lay.setSpacing(0)

        self.btn_spam = QPushButton(tr("util.spam"), mode_rail)
        self.btn_spam.setObjectName("segmentChip")
        self.btn_spam.setToolTip(tr("util.spam_tip"))
        self.btn_spam.setCheckable(True)
        self.btn_spam.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_spam.clicked.connect(lambda: self._set_action_mode(ACTION_SPAM))
        rail_lay.addWidget(self.btn_spam)

        self.btn_hold = QPushButton(tr("util.hold"), mode_rail)
        self.btn_hold.setObjectName("segmentChip")
        self.btn_hold.setToolTip(tr("util.hold_tip"))
        self.btn_hold.setProperty("last", True)
        self.btn_hold.setCheckable(True)
        self.btn_hold.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_hold.clicked.connect(lambda: self._set_action_mode(ACTION_HOLD))
        rail_lay.addWidget(self.btn_hold)
        mode_row.addWidget(mode_rail)

        mode_row.addStretch(1)

        self.min_ms_spin = QSpinBox(ac_sec)
        self.min_ms_spin.setRange(10, 5000)
        self.min_ms_spin.setValue(45)
        self.min_ms_spin.setFixedWidth(52)
        self.min_ms_spin.setToolTip(tr("util.min_ms_tip"))
        self.min_ms_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.min_ms_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.min_ms_spin.editingFinished.connect(self._on_ac_settings_changed)
        mode_row.addWidget(self.min_ms_spin)

        dash = QLabel("–", ac_sec)
        dash.setObjectName("mutedLabel")
        mode_row.addWidget(dash)

        self.max_ms_spin = QSpinBox(ac_sec)
        self.max_ms_spin.setRange(10, 5000)
        self.max_ms_spin.setValue(85)
        self.max_ms_spin.setSuffix(tr("util.ms_suffix"))
        self.max_ms_spin.setFixedWidth(66)
        self.max_ms_spin.setToolTip(tr("util.max_ms_tip"))
        self.max_ms_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.max_ms_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.max_ms_spin.editingFinished.connect(self._on_ac_settings_changed)
        mode_row.addWidget(self.max_ms_spin)
        ac_lay.addLayout(mode_row)

        # Activation mode rail + Only Roblox row
        act_row = QHBoxLayout()
        act_row.setSpacing(6)

        act_rail = QFrame(ac_sec)
        act_rail.setObjectName("segmentRail")
        act_rail_lay = QHBoxLayout(act_rail)
        act_rail_lay.setContentsMargins(0, 0, 0, 0)
        act_rail_lay.setSpacing(0)

        self.btn_toggle_act = QPushButton(tr("util.toggle_act"), act_rail)
        self.btn_toggle_act.setObjectName("segmentChip")
        self.btn_toggle_act.setToolTip(tr("util.toggle_act_tip"))
        self.btn_toggle_act.setCheckable(True)
        self.btn_toggle_act.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_act.clicked.connect(lambda: self._set_activation_mode(ACTIVATION_TOGGLE))
        act_rail_lay.addWidget(self.btn_toggle_act)

        self.btn_hold_act = QPushButton(tr("util.hold_act"), act_rail)
        self.btn_hold_act.setObjectName("segmentChip")
        self.btn_hold_act.setToolTip(tr("util.hold_act_tip"))
        self.btn_hold_act.setProperty("last", True)
        self.btn_hold_act.setCheckable(True)
        self.btn_hold_act.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_hold_act.clicked.connect(lambda: self._set_activation_mode(ACTIVATION_HOLD))
        act_rail_lay.addWidget(self.btn_hold_act)
        act_row.addWidget(act_rail)

        act_row.addStretch(1)

        self._only_lbl = QLabel(tr("util.only_roblox"), ac_sec)
        self._only_lbl.setObjectName("mutedLabel")
        self._only_lbl.setToolTip(tr("util.only_roblox_tip"))
        act_row.addWidget(self._only_lbl)

        self.ac_only_roblox_switch = AnimatedToggleSwitch(
            ac_sec, checked=True, track_on=TOKENS.accent_primary, width=34, height=18
        )
        self.ac_only_roblox_switch.setToolTip(tr("util.only_roblox_tip"))
        self.ac_only_roblox_switch.toggled.connect(self._on_ac_settings_changed)
        act_row.addWidget(self.ac_only_roblox_switch)
        ac_lay.addLayout(act_row)

        root.addWidget(ac_sec)

        # ---- 2. Reconnect Watchdog Band ----
        wd_sec = PanelSection(self, flush=True)
        wd_lay = QVBoxLayout(wd_sec)
        wd_lay.setContentsMargins(10, 9, 10, 9)
        wd_lay.setSpacing(6)

        wd_hdr = QHBoxLayout()
        wd_hdr.setSpacing(6)
        self._wd_title = QLabel(tr("util.wd_title"), wd_sec)
        self._wd_title.setObjectName("sectionTitle")
        wd_hdr.addWidget(self._wd_title, 1)

        self.wd_switch = AnimatedToggleSwitch(
            wd_sec,
            checked=False,
            track_off=TOKENS.surface_elevated,
            track_on=TOKENS.accent_primary,
            width=38,
            height=19,
        )
        self.wd_switch.toggled.connect(self._on_wd_settings_changed)
        wd_hdr.addWidget(self.wd_switch)
        wd_lay.addLayout(wd_hdr)

        # Auto-relaunch on crash / VIP reconnect toggle
        relaunch_row = QHBoxLayout()
        relaunch_row.setSpacing(6)
        self._relaunch_lbl = QLabel(tr("util.relaunch_lbl"), wd_sec)
        self._relaunch_lbl.setObjectName("mutedLabel")
        self._relaunch_lbl.setToolTip(tr("util.relaunch_tip"))
        relaunch_row.addWidget(self._relaunch_lbl, 1)

        self.wd_relaunch_switch = AnimatedToggleSwitch(
            wd_sec, checked=False, track_on=TOKENS.accent_primary, width=34, height=18
        )
        self.wd_relaunch_switch.setToolTip(tr("util.relaunch_tip"))
        self.wd_relaunch_switch.toggled.connect(self._on_wd_settings_changed)
        relaunch_row.addWidget(self.wd_relaunch_switch)
        wd_lay.addLayout(relaunch_row)

        # Place / VIP server URL input + validation warning
        url_row = QHBoxLayout()
        url_row.setSpacing(6)
        self._vip_url_lbl = QLabel(tr("util.vip_url_lbl"), wd_sec)
        self._vip_url_lbl.setObjectName("mutedLabel")
        url_row.addWidget(self._vip_url_lbl)

        self.vip_url_edit = QLineEdit(wd_sec)
        self.vip_url_edit.setFont(make_mono_font(9))
        self.vip_url_edit.setPlaceholderText(tr("util.vip_url_ph"))
        self.vip_url_edit.setToolTip(tr("util.vip_url_tip"))
        self.vip_url_edit.textChanged.connect(self._on_vip_url_text_changed)
        self.vip_url_edit.editingFinished.connect(self._on_wd_settings_changed)
        url_row.addWidget(self.vip_url_edit, 1)
        wd_lay.addLayout(url_row)

        self.vip_url_hint_lbl = QLabel("", wd_sec)
        self.vip_url_hint_lbl.setObjectName("warnLabel")
        self.vip_url_hint_lbl.setWordWrap(True)
        self.vip_url_hint_lbl.setVisible(False)
        wd_lay.addWidget(self.vip_url_hint_lbl)

        # World load delay (5-120s, default 20s) + Soft Reconnect click
        delay_row = QHBoxLayout()
        delay_row.setSpacing(6)
        self._delay_lbl = QLabel(tr("util.relaunch_delay_lbl"), wd_sec)
        self._delay_lbl.setObjectName("mutedLabel")
        delay_row.addWidget(self._delay_lbl)

        self.relaunch_delay_spin = QSpinBox(wd_sec)
        self.relaunch_delay_spin.setRange(5, 120)
        self.relaunch_delay_spin.setValue(20)
        self.relaunch_delay_spin.setSuffix(tr("afk.sec_suffix"))
        self.relaunch_delay_spin.setFixedWidth(54)
        self.relaunch_delay_spin.setToolTip(tr("util.relaunch_delay_tip"))
        self.relaunch_delay_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.relaunch_delay_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.relaunch_delay_spin.editingFinished.connect(self._on_wd_settings_changed)
        delay_row.addWidget(self.relaunch_delay_spin)

        delay_row.addStretch(1)

        self._soft_lbl = QLabel(tr("util.soft_reconnect"), wd_sec)
        self._soft_lbl.setObjectName("mutedLabel")
        self._soft_lbl.setToolTip(tr("util.soft_reconnect_tip"))
        delay_row.addWidget(self._soft_lbl)
        self.wd_soft_switch = AnimatedToggleSwitch(
            wd_sec, checked=True, track_on=TOKENS.accent_primary, width=34, height=18
        )
        self.wd_soft_switch.setToolTip(tr("util.soft_reconnect_tip"))
        self.wd_soft_switch.toggled.connect(self._on_wd_settings_changed)
        delay_row.addWidget(self.wd_soft_switch)
        wd_lay.addLayout(delay_row)

        auto_row1 = QHBoxLayout()
        auto_row1.setSpacing(6)
        self._afk_lbl = QLabel(tr("util.auto_afk"), wd_sec)
        self._afk_lbl.setObjectName("mutedLabel")
        auto_row1.addWidget(self._afk_lbl, 1)
        self.wd_afk_switch = AnimatedToggleSwitch(
            wd_sec, checked=True, track_on=TOKENS.accent_primary, width=34, height=18
        )
        self.wd_afk_switch.setToolTip(tr("util.auto_afk_tip"))
        self.wd_afk_switch.toggled.connect(self._on_wd_settings_changed)
        auto_row1.addWidget(self.wd_afk_switch)
        wd_lay.addLayout(auto_row1)

        auto_row2 = QHBoxLayout()
        auto_row2.setSpacing(6)
        self._macro_lbl = QLabel(tr("util.auto_macro"), wd_sec)
        self._macro_lbl.setObjectName("mutedLabel")
        auto_row2.addWidget(self._macro_lbl)

        self.wd_macro_combo = QComboBox(wd_sec)
        self.wd_macro_combo.setToolTip(tr("util.auto_macro_combo_tip"))
        self.wd_macro_combo.currentIndexChanged.connect(self._on_wd_settings_changed)
        auto_row2.addWidget(self.wd_macro_combo, 1)

        self.wd_macro_switch = AnimatedToggleSwitch(
            wd_sec, checked=False, track_on=TOKENS.accent_primary, width=34, height=18
        )
        self.wd_macro_switch.setToolTip(tr("util.auto_macro_sw_tip"))
        self.wd_macro_switch.toggled.connect(self._on_wd_settings_changed)
        auto_row2.addWidget(self.wd_macro_switch)
        wd_lay.addLayout(auto_row2)

        self.wd_status_lbl = QLabel(tr("util.wd_status", status=tr("wd.off")), wd_sec)
        self.wd_status_lbl.setObjectName("dimLabel")
        self.wd_status_lbl.setWordWrap(True)
        self.wd_status_lbl.setToolTip(tr("util.wd_status_tip"))
        wd_lay.addWidget(self.wd_status_lbl)

        root.addWidget(wd_sec)
        root.addStretch(1)

    def retranslate_ui(self, _lang: str | None = None) -> None:
        self._ac_title.setText(tr("util.ac_title"))
        self._target_lbl.setText(tr("util.target_lbl"))
        self.target_combo.setToolTip(tr("util.target_tip"))
        with QSignalBlocker(self.target_combo):
            for idx, key in enumerate(
                ("util.target_left", "util.target_right", "util.target_middle", "util.target_x1", "util.target_x2", "util.target_key")
            ):
                self.target_combo.setItemText(idx, tr(key))
        self.key_edit.setPlaceholderText(tr("util.key_placeholder"))
        self.key_edit.setToolTip(tr("util.key_tip"))
        self.btn_spam.setText(tr("util.spam"))
        self.btn_spam.setToolTip(tr("util.spam_tip"))
        self.btn_hold.setText(tr("util.hold"))
        self.btn_hold.setToolTip(tr("util.hold_tip"))
        self.min_ms_spin.setToolTip(tr("util.min_ms_tip"))
        with QSignalBlocker(self.max_ms_spin):
            self.max_ms_spin.setSuffix(tr("util.ms_suffix"))
        self.max_ms_spin.setToolTip(tr("util.max_ms_tip"))
        self.btn_toggle_act.setText(tr("util.toggle_act"))
        self.btn_toggle_act.setToolTip(tr("util.toggle_act_tip"))
        self.btn_hold_act.setText(tr("util.hold_act"))
        self.btn_hold_act.setToolTip(tr("util.hold_act_tip"))
        self._only_lbl.setText(tr("util.only_roblox"))
        self._only_lbl.setToolTip(tr("util.only_roblox_tip"))
        self.ac_only_roblox_switch.setToolTip(tr("util.only_roblox_tip"))

        self._wd_title.setText(tr("util.wd_title"))
        self._relaunch_lbl.setText(tr("util.relaunch_lbl"))
        self._relaunch_lbl.setToolTip(tr("util.relaunch_tip"))
        self.wd_relaunch_switch.setToolTip(tr("util.relaunch_tip"))
        self._vip_url_lbl.setText(tr("util.vip_url_lbl"))
        self.vip_url_edit.setPlaceholderText(tr("util.vip_url_ph"))
        self.vip_url_edit.setToolTip(tr("util.vip_url_tip"))
        self._delay_lbl.setText(tr("util.relaunch_delay_lbl"))
        with QSignalBlocker(self.relaunch_delay_spin):
            self.relaunch_delay_spin.setSuffix(tr("afk.sec_suffix"))
        self.relaunch_delay_spin.setToolTip(tr("util.relaunch_delay_tip"))
        self._soft_lbl.setText(tr("util.soft_reconnect"))
        self._soft_lbl.setToolTip(tr("util.soft_reconnect_tip"))
        self.wd_soft_switch.setToolTip(tr("util.soft_reconnect_tip"))
        self._afk_lbl.setText(tr("util.auto_afk"))
        self.wd_afk_switch.setToolTip(tr("util.auto_afk_tip"))
        self._macro_lbl.setText(tr("util.auto_macro"))
        self.wd_macro_combo.setToolTip(tr("util.auto_macro_combo_tip"))
        with QSignalBlocker(self.wd_macro_combo):
            if self.wd_macro_combo.count() > 0 and self.wd_macro_combo.itemData(0) is None:
                self.wd_macro_combo.setItemText(0, tr("util.current_profile"))
        self.wd_macro_switch.setToolTip(tr("util.auto_macro_sw_tip"))
        self.wd_status_lbl.setToolTip(tr("util.wd_status_tip"))
        self._update_vip_url_validation()
        self.set_watchdog_status(self.service.watchdog.status_summary)

    def set_watchdog_status(self, status_text: str) -> None:
        self.wd_status_lbl.setText(tr("util.wd_status", status=status_text))

    def sync_from_service(self) -> None:
        self._syncing = True
        try:
            ac = self.service.autoclicker_config
            running = self.service.is_autoclicker_running
            self.ac_switch.setChecked(running)
            self.ac_hotkey_badge.set_hotkey(self.service.hotkeys.get("autoclicker", "f9"))

            target = str(ac.get("target", "left"))
            idx = self.target_combo.findData(target)
            if idx >= 0:
                self.target_combo.setCurrentIndex(idx)
                self.key_edit.setVisible(False)
            else:
                self.target_combo.setCurrentIndex(self.target_combo.findData("key"))
                self.key_edit.setText(target)
                self.key_edit.setVisible(True)

            action_mode = str(ac.get("action_mode", ACTION_SPAM))
            self.btn_spam.setChecked(action_mode == ACTION_SPAM)
            self.btn_hold.setChecked(action_mode == ACTION_HOLD)
            self.min_ms_spin.setEnabled(action_mode == ACTION_SPAM)
            self.max_ms_spin.setEnabled(action_mode == ACTION_SPAM)
            self.min_ms_spin.setValue(int(ac.get("min_ms", 45)))
            self.max_ms_spin.setValue(int(ac.get("max_ms", 85)))

            act_mode = str(ac.get("activation_mode", ACTIVATION_TOGGLE))
            self.btn_toggle_act.setChecked(act_mode == ACTIVATION_TOGGLE)
            self.btn_hold_act.setChecked(act_mode == ACTIVATION_HOLD)
            self.ac_only_roblox_switch.setChecked(bool(ac.get("only_roblox", True)))

            # Watchdog
            wd = self.service.reconnect_config
            with QSignalBlocker(self.wd_switch):
                self.wd_switch.setChecked(bool(wd.get("enabled", False)))
            with QSignalBlocker(self.wd_relaunch_switch):
                self.wd_relaunch_switch.setChecked(bool(wd.get("auto_relaunch_enabled", False)))
            with QSignalBlocker(self.vip_url_edit):
                if not self.vip_url_edit.hasFocus():
                    self.vip_url_edit.setText(str(wd.get("vip_server_url", "")))
            with QSignalBlocker(self.relaunch_delay_spin):
                self.relaunch_delay_spin.setValue(int(wd.get("relaunch_load_delay", 20)))
            with QSignalBlocker(self.wd_afk_switch):
                self.wd_afk_switch.setChecked(bool(wd.get("auto_start_afk", True)))
            with QSignalBlocker(self.wd_macro_switch):
                self.wd_macro_switch.setChecked(bool(wd.get("auto_start_macro", False)))
            with QSignalBlocker(self.wd_soft_switch):
                self.wd_soft_switch.setChecked(bool(wd.get("soft_reconnect", True)))
            self._update_vip_url_validation()
            self.set_watchdog_status(self.service.watchdog.status_summary)

            profiles = self.service.list_profiles()
            self.wd_macro_combo.blockSignals(True)
            self.wd_macro_combo.clear()
            self.wd_macro_combo.addItem(tr("util.current_profile"), None)
            for name in profiles:
                self.wd_macro_combo.addItem(name, name)
            sel_prof = wd.get("macro_profile")
            p_idx = self.wd_macro_combo.findData(sel_prof)
            self.wd_macro_combo.setCurrentIndex(p_idx if p_idx >= 0 else 0)
            self.wd_macro_combo.blockSignals(False)
        finally:
            self._syncing = False

    def _on_ac_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        if checked and not self.service.is_autoclicker_running:
            if not self.service.start_autoclicker():
                self.sync_from_service()
        elif not checked and self.service.is_autoclicker_running:
            self.service.stop_autoclicker()

    def _on_ac_hotkey_changed(self, new_spec: str) -> None:
        ok, msg = self.service.update_hotkey("autoclicker", new_spec)
        self.controller.resume_hotkeys()
        self.controller.toastRequested.emit(msg, "success" if ok else "error")

    def _set_action_mode(self, mode: str) -> None:
        if self._syncing:
            return
        self.service.update_autoclicker_config({"action_mode": mode})

    def _set_activation_mode(self, mode: str) -> None:
        if self._syncing:
            return
        self.service.update_autoclicker_config({"activation_mode": mode})

    def _on_ac_settings_changed(self) -> None:
        if self._syncing:
            return
        sel_data = self.target_combo.currentData()
        if sel_data == "key":
            self.key_edit.setVisible(True)
            target = self.key_edit.text().strip().lower() or "e"
        else:
            self.key_edit.setVisible(False)
            target = str(sel_data or "left")

        min_ms = int(self.min_ms_spin.value())
        max_ms = max(min_ms, int(self.max_ms_spin.value()))
        if max_ms != int(self.max_ms_spin.value()):
            self.max_ms_spin.blockSignals(True)
            self.max_ms_spin.setValue(max_ms)
            self.max_ms_spin.blockSignals(False)
        self.service.update_autoclicker_config(
            {
                "target": target,
                "min_ms": min_ms,
                "max_ms": max_ms,
                "only_roblox": self.ac_only_roblox_switch.isChecked(),
            }
        )

    def _update_vip_url_validation(self) -> tuple[bool, str | None, str]:
        raw = self.vip_url_edit.text().strip()
        if not raw:
            self.vip_url_edit.setProperty("valid", "")
            refresh_style(self.vip_url_edit)
            self.vip_url_hint_lbl.setVisible(False)
            self.vip_url_hint_lbl.setText("")
            return True, None, ""
        parsed_uri = parse_roblox_launch_uri(raw)
        if parsed_uri is not None:
            self.vip_url_edit.setProperty("valid", "true")
            refresh_style(self.vip_url_edit)
            self.vip_url_hint_lbl.setVisible(False)
            self.vip_url_hint_lbl.setText("")
            return True, parsed_uri, ""
        warn_msg = (
            tr("util.vip_url_share_warn")
            if is_roblox_share_url(raw)
            else tr("util.vip_url_invalid")
        )
        self.vip_url_edit.setProperty("valid", "false")
        refresh_style(self.vip_url_edit)
        self.vip_url_hint_lbl.setText(warn_msg)
        self.vip_url_hint_lbl.setVisible(True)
        return False, None, warn_msg

    def _on_vip_url_text_changed(self, _text: str) -> None:
        if self._syncing:
            return
        self._update_vip_url_validation()

    def _on_wd_settings_changed(self) -> None:
        if self._syncing:
            return
        vip_url = self.vip_url_edit.text().strip()
        is_valid, parsed_uri, warn_msg = self._update_vip_url_validation()
        enabled = self.wd_switch.isChecked()
        auto_relaunch = self.wd_relaunch_switch.isChecked()
        soft_reconnect = self.wd_soft_switch.isChecked()
        relaunch_delay = int(self.relaunch_delay_spin.value())

        if vip_url and not is_valid and warn_msg:
            self.controller.toastRequested.emit(warn_msg, "warning")

        if enabled and not soft_reconnect and (not auto_relaunch or parsed_uri is None):
            self.controller.toastRequested.emit(tr("util.wd_need_url_or_soft"), "warning")
            enabled = False

        place_id = ""
        link_code = ""
        if parsed_uri is not None:
            from urllib.parse import parse_qs

            qs = parse_qs(parsed_uri.split("://", 1)[1], keep_blank_values=False)
            place_id = (qs.get("placeId") or [""])[0]
            link_code = (qs.get("linkCode") or [""])[0]

        self.service.update_reconnect_config(
            {
                "enabled": enabled,
                "vip_server_url": vip_url,
                "auto_relaunch_enabled": auto_relaunch,
                "relaunch_load_delay": relaunch_delay,
                "place_id": place_id,
                "link_code": link_code,
                "load_delay_sec": float(relaunch_delay),
                "auto_start_afk": self.wd_afk_switch.isChecked(),
                "auto_start_macro": self.wd_macro_switch.isChecked(),
                "macro_profile": self.wd_macro_combo.currentData(),
                "soft_reconnect": soft_reconnect,
            }
        )
