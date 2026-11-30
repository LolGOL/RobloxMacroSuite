"""Utilities tab: AutoClicker / Hold Engine and Reconnect Watchdog configuration."""

from __future__ import annotations

from PySide6.QtCore import QRegularExpression, QSignalBlocker, Qt
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QComboBox,
    QDoubleSpinBox,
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
from ui.theme import TOKENS, make_mono_font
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
        wd_lay.setSpacing(7)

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

        # Place ID + Load delay
        place_row = QHBoxLayout()
        place_row.setSpacing(6)
        self._place_lbl = QLabel(tr("util.place_id"), wd_sec)
        self._place_lbl.setObjectName("mutedLabel")
        place_row.addWidget(self._place_lbl)

        self.place_id_edit = QLineEdit(wd_sec)
        self.place_id_edit.setFont(make_mono_font(9))
        self.place_id_edit.setPlaceholderText(tr("util.place_id_ph"))
        self.place_id_edit.setValidator(QRegularExpressionValidator(QRegularExpression(r"^\d*$"), self.place_id_edit))
        self.place_id_edit.setToolTip(tr("util.place_id_tip"))
        self.place_id_edit.editingFinished.connect(self._on_wd_settings_changed)
        place_row.addWidget(self.place_id_edit, 1)

        self._delay_lbl = QLabel(tr("util.load_delay"), wd_sec)
        self._delay_lbl.setObjectName("mutedLabel")
        place_row.addWidget(self._delay_lbl)

        self.load_delay_spin = QDoubleSpinBox(wd_sec)
        self.load_delay_spin.setRange(3.0, 120.0)
        self.load_delay_spin.setDecimals(0)
        self.load_delay_spin.setValue(15.0)
        self.load_delay_spin.setSuffix(tr("afk.sec_suffix"))
        self.load_delay_spin.setFixedWidth(56)
        self.load_delay_spin.setToolTip(tr("util.load_delay_tip"))
        self.load_delay_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.load_delay_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.load_delay_spin.editingFinished.connect(self._on_wd_settings_changed)
        place_row.addWidget(self.load_delay_spin)
        wd_lay.addLayout(place_row)

        link_row = QHBoxLayout()
        link_row.setSpacing(6)
        self._link_lbl = QLabel(tr("util.link_code"), wd_sec)
        self._link_lbl.setObjectName("mutedLabel")
        link_row.addWidget(self._link_lbl)

        self.link_code_edit = QLineEdit(wd_sec)
        self.link_code_edit.setFont(make_mono_font(9))
        self.link_code_edit.setPlaceholderText(tr("util.link_code_ph"))
        self.link_code_edit.setToolTip(tr("util.link_code_tip"))
        self.link_code_edit.editingFinished.connect(self._on_wd_settings_changed)
        link_row.addWidget(self.link_code_edit, 1)
        wd_lay.addLayout(link_row)

        # Post-reconnect & soft click actions
        soft_row = QHBoxLayout()
        soft_row.setSpacing(6)
        self._soft_lbl = QLabel(tr("util.soft_reconnect"), wd_sec)
        self._soft_lbl.setObjectName("mutedLabel")
        self._soft_lbl.setToolTip(tr("util.soft_reconnect_tip"))
        soft_row.addWidget(self._soft_lbl, 1)
        self.wd_soft_switch = AnimatedToggleSwitch(
            wd_sec, checked=True, track_on=TOKENS.accent_primary, width=34, height=18
        )
        self.wd_soft_switch.setToolTip(tr("util.soft_reconnect_tip"))
        self.wd_soft_switch.toggled.connect(self._on_wd_settings_changed)
        soft_row.addWidget(self.wd_soft_switch)
        wd_lay.addLayout(soft_row)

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
        self._place_lbl.setText(tr("util.place_id"))
        self.place_id_edit.setPlaceholderText(tr("util.place_id_ph"))
        self.place_id_edit.setToolTip(tr("util.place_id_tip"))
        self._delay_lbl.setText(tr("util.load_delay"))
        with QSignalBlocker(self.load_delay_spin):
            self.load_delay_spin.setSuffix(tr("afk.sec_suffix"))
        self.load_delay_spin.setToolTip(tr("util.load_delay_tip"))
        self._link_lbl.setText(tr("util.link_code"))
        self.link_code_edit.setPlaceholderText(tr("util.link_code_ph"))
        self.link_code_edit.setToolTip(tr("util.link_code_tip"))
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
            self.wd_switch.setChecked(bool(wd.get("enabled", False)))
            self.place_id_edit.setText(str(wd.get("place_id", "")))
            self.link_code_edit.setText(str(wd.get("link_code", "")))
            self.load_delay_spin.setValue(float(wd.get("load_delay_sec", 15.0)))
            self.wd_afk_switch.setChecked(bool(wd.get("auto_start_afk", True)))
            self.wd_macro_switch.setChecked(bool(wd.get("auto_start_macro", False)))
            self.wd_soft_switch.setChecked(bool(wd.get("soft_reconnect", True)))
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

    def _on_wd_settings_changed(self) -> None:
        if self._syncing:
            return
        place_id = "".join(ch for ch in self.place_id_edit.text() if ch.isdigit())
        enabled = self.wd_switch.isChecked()
        soft_reconnect = self.wd_soft_switch.isChecked()
        if enabled and not place_id and not soft_reconnect:
            self.controller.toastRequested.emit(tr("util.wd_need_place_id"), "warning")
            enabled = False
        self.service.update_reconnect_config(
            {
                "enabled": enabled,
                "place_id": place_id,
                "link_code": self.link_code_edit.text().strip(),
                "load_delay_sec": float(self.load_delay_spin.value()),
                "auto_start_afk": self.wd_afk_switch.isChecked(),
                "auto_start_macro": self.wd_macro_switch.isChecked(),
                "macro_profile": self.wd_macro_combo.currentData(),
                "soft_reconnect": soft_reconnect,
            }
        )
