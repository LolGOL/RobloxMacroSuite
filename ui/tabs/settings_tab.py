"""Settings tab: rebindable global hotkeys, tray behavior, Always-on-Top, and HKCU autostart."""

from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from backend.qt_bridge import BackendController
from core.i18n import get_language, language_changed, tr
from core.paths import get_app_dir
from ui.theme import TOKENS, make_mono_font
from ui.widgets import AnimatedToggleSwitch, HotkeyBadgeButton, PanelSection


class SettingsTab(QWidget):
    """Settings tab with global hotkey badges, tray/window behavior, and autostart."""

    alwaysOnTopChanged = Signal(bool)
    hudOverlayChanged = Signal(bool)

    def __init__(self, controller: BackendController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.service = controller.service
        self._syncing = False
        self._hotkey_badges: dict[str, HotkeyBadgeButton] = {}
        self._hotkey_labels: dict[str, tuple[QLabel, str]] = {}
        self._toggle_rows: list[tuple[QLabel, AnimatedToggleSwitch, str, str]] = []

        self._build_ui()
        self.controller.stateChanged.connect(self.sync_from_service)
        language_changed.connect(self.retranslate_ui)
        self.sync_from_service()
        self.retranslate_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 2, 10, 4)
        root.setSpacing(8)

        # 1. Global hotkeys band
        hk_sec = PanelSection(self)
        hk_lay = QVBoxLayout(hk_sec)
        hk_lay.setContentsMargins(10, 9, 10, 9)
        hk_lay.setSpacing(7)

        hk_hdr = QHBoxLayout()
        self._hk_title = QLabel(tr("set.hk_title"), hk_sec)
        self._hk_title.setObjectName("sectionTitle")
        hk_hdr.addWidget(self._hk_title)
        hk_hdr.addStretch(1)

        self._reset_btn = QPushButton(tr("set.hk_reset"), hk_sec)
        self._reset_btn.setObjectName("presetBtn")
        self._reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._reset_btn.clicked.connect(self._reset_hotkeys)
        hk_hdr.addWidget(self._reset_btn)
        hk_lay.addLayout(hk_hdr)

        for action_id, title_key in (
            ("record", "set.hk_record"),
            ("play", "set.hk_play"),
            ("stop", "set.hk_stop"),
            ("anti_afk", "set.hk_anti_afk"),
        ):
            row = QHBoxLayout()
            row.setSpacing(8)
            lbl = QLabel(tr(title_key), hk_sec)
            row.addWidget(lbl, 1)
            self._hotkey_labels[action_id] = (lbl, title_key)

            badge = HotkeyBadgeButton(self.service.hotkeys.get(action_id, "f6"), hk_sec)
            badge.captureStarted.connect(self._on_capture_started)
            badge.captureFinished.connect(
                lambda spec, act=action_id: self._on_capture_finished(act, spec)
            )
            badge.captureCancelled.connect(self._on_capture_cancelled)
            row.addWidget(badge)
            self._hotkey_badges[action_id] = badge
            hk_lay.addLayout(row)

        self._hk_hint = QLabel(tr("set.hk_hint"), hk_sec)
        self._hk_hint.setObjectName("dimLabel")
        hk_lay.addWidget(self._hk_hint)
        root.addWidget(hk_sec)

        # 2. Window & tray behavior band
        win_sec = PanelSection(self)
        win_lay = QVBoxLayout(win_sec)
        win_lay.setContentsMargins(10, 9, 10, 9)
        win_lay.setSpacing(8)

        self._win_title = QLabel(tr("set.win_title"), win_sec)
        self._win_title.setObjectName("sectionTitle")
        win_lay.addWidget(self._win_title)

        self.topmost_switch = self._add_toggle_row(
            win_lay, win_sec, "set.always_on_top", self._on_topmost_toggled,
            tooltip_key="set.always_on_top_tip",
        )
        self.close_tray_switch = self._add_toggle_row(
            win_lay, win_sec, "set.close_to_tray", self._on_close_tray_toggled,
            tooltip_key="set.close_to_tray_tip",
        )
        self.start_min_switch = self._add_toggle_row(
            win_lay, win_sec, "set.start_minimized", self._on_start_min_toggled,
            tooltip_key="set.start_minimized_tip",
        )
        self.hud_overlay_switch = self._add_toggle_row(
            win_lay, win_sec, "set.hud_overlay", self._on_hud_overlay_toggled,
            tooltip_key="set.hud_overlay_tip",
        )
        root.addWidget(win_sec)

        # 3. System & integration band
        sys_sec = PanelSection(self, flush=True)
        sys_lay = QVBoxLayout(sys_sec)
        sys_lay.setContentsMargins(10, 9, 10, 9)
        sys_lay.setSpacing(8)

        self._sys_title = QLabel(tr("set.sys_title"), sys_sec)
        self._sys_title.setObjectName("sectionTitle")
        sys_lay.addWidget(self._sys_title)

        self.only_roblox_switch = self._add_toggle_row(
            sys_lay, sys_sec, "set.only_roblox", self._on_only_roblox_toggled,
            tooltip_key="set.only_roblox_tip",
        )
        self.autostart_switch = self._add_toggle_row(
            sys_lay, sys_sec, "set.autostart", self._on_autostart_toggled,
            tooltip_key="set.autostart_tip",
        )

        # Language switcher row (Calm Obsidian segmented RU / EN pill)
        lang_row = QHBoxLayout()
        lang_row.setSpacing(8)
        self._lang_lbl = QLabel(tr("set.language"), sys_sec)
        self._lang_lbl.setToolTip(tr("set.language_tip"))
        lang_row.addWidget(self._lang_lbl, 1)

        lang_rail = QFrame(sys_sec)
        lang_rail.setObjectName("segmentRail")
        lang_rail.setFixedHeight(24)
        lang_rail_lay = QHBoxLayout(lang_rail)
        lang_rail_lay.setContentsMargins(0, 0, 0, 0)
        lang_rail_lay.setSpacing(0)

        self.btn_lang_ru = QPushButton("RU", lang_rail)
        self.btn_lang_ru.setObjectName("segmentChip")
        self.btn_lang_ru.setCheckable(True)
        self.btn_lang_ru.setFixedWidth(36)
        self.btn_lang_ru.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_lang_ru.setToolTip(tr("set.language_tip"))
        self.btn_lang_ru.clicked.connect(lambda: self._select_language("ru"))
        lang_rail_lay.addWidget(self.btn_lang_ru)

        self.btn_lang_en = QPushButton("EN", lang_rail)
        self.btn_lang_en.setObjectName("segmentChip")
        self.btn_lang_en.setProperty("last", True)
        self.btn_lang_en.setCheckable(True)
        self.btn_lang_en.setFixedWidth(36)
        self.btn_lang_en.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_lang_en.setToolTip(tr("set.language_tip"))
        self.btn_lang_en.clicked.connect(lambda: self._select_language("en"))
        lang_rail_lay.addWidget(self.btn_lang_en)

        lang_row.addWidget(lang_rail)
        sys_lay.addLayout(lang_row)

        app_dir_str = str(get_app_dir())
        self._app_dir_str = app_dir_str
        self.path_btn = QPushButton(tr("set.data_btn", path=app_dir_str), sys_sec)
        self.path_btn.setFlat(True)
        self.path_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.path_btn.setFont(make_mono_font(8))
        self.path_btn.setStyleSheet(
            f"QPushButton {{ color: {TOKENS.ink_muted}; text-align: left; border: none; padding: 1px 0; background: transparent; }}"
            f"QPushButton:hover {{ color: {TOKENS.ink_primary}; text-decoration: underline; }}"
        )
        self.path_btn.setToolTip(tr("set.data_tip", path=app_dir_str))
        self.path_btn.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.path_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(app_dir_str)))
        sys_lay.addWidget(self.path_btn)

        root.addWidget(sys_sec)
        root.addStretch(1)

    def _add_toggle_row(
        self,
        parent_layout: QVBoxLayout,
        parent: QWidget,
        label_key: str,
        slot: object,
        tooltip_key: str = "",
    ) -> AnimatedToggleSwitch:
        row = QHBoxLayout()
        row.setSpacing(8)
        lbl = QLabel(tr(label_key), parent)
        tip = tr(tooltip_key) if tooltip_key else ""
        if tip:
            lbl.setToolTip(tip)
        row.addWidget(lbl, 1)
        sw = AnimatedToggleSwitch(
            parent,
            checked=False,
            track_off=TOKENS.surface_elevated,
            track_on=TOKENS.accent_primary,
            width=34,
            height=18,
        )
        if tip:
            sw.setToolTip(tip)
        sw.toggled.connect(slot)  # type: ignore[arg-type]
        row.addWidget(sw)
        parent_layout.addLayout(row)
        self._toggle_rows.append((lbl, sw, label_key, tooltip_key))
        return sw

    def retranslate_ui(self, _lang: str | None = None) -> None:
        self._hk_title.setText(tr("set.hk_title"))
        self._reset_btn.setText(tr("set.hk_reset"))
        for _act, (lbl, key) in self._hotkey_labels.items():
            lbl.setText(tr(key))
        self._hk_hint.setText(tr("set.hk_hint"))
        self._win_title.setText(tr("set.win_title"))
        self._sys_title.setText(tr("set.sys_title"))
        for lbl, sw, label_key, tooltip_key in self._toggle_rows:
            lbl.setText(tr(label_key))
            tip = tr(tooltip_key) if tooltip_key else ""
            lbl.setToolTip(tip)
            sw.setToolTip(tip)
        self._lang_lbl.setText(tr("set.language"))
        self._lang_lbl.setToolTip(tr("set.language_tip"))
        self.btn_lang_ru.setToolTip(tr("set.language_tip"))
        self.btn_lang_en.setToolTip(tr("set.language_tip"))
        self.path_btn.setText(tr("set.data_btn", path=self._app_dir_str))
        self.path_btn.setToolTip(tr("set.data_tip", path=self._app_dir_str))
        lang = get_language()
        with QSignalBlocker(self.btn_lang_ru), QSignalBlocker(self.btn_lang_en):
            self.btn_lang_ru.setChecked(lang == "ru")
            self.btn_lang_en.setChecked(lang == "en")

    def _select_language(self, lang: str) -> None:
        self.service.update_app_setting("language", lang)
        self.btn_lang_ru.setChecked(get_language() == "ru")
        self.btn_lang_en.setChecked(get_language() == "en")

    def sync_from_service(self) -> None:
        self._syncing = True
        try:
            for action_id, badge in self._hotkey_badges.items():
                badge.set_hotkey(self.service.hotkeys.get(action_id, "f6"))

            app_cfg = self.service.app_config
            self.topmost_switch.setChecked(bool(app_cfg.get("always_on_top", False)))
            self.close_tray_switch.setChecked(bool(app_cfg.get("close_to_tray", True)))
            self.start_min_switch.setChecked(bool(app_cfg.get("start_minimized", False)))
            self.hud_overlay_switch.setChecked(bool(app_cfg.get("hud_overlay", False)))
            self.autostart_switch.setChecked(bool(app_cfg.get("autostart", False)))
            self.only_roblox_switch.setChecked(bool(self.service.afk_config.get("only_roblox", True)))
            lang = get_language()
            self.btn_lang_ru.setChecked(lang == "ru")
            self.btn_lang_en.setChecked(lang == "en")
        finally:
            self._syncing = False

    def _on_capture_started(self) -> None:
        self.controller.pause_hotkeys()

    def _on_capture_finished(self, action_id: str, spec: str) -> None:
        ok, msg = self.service.update_hotkey(action_id, spec)
        self.controller.resume_hotkeys()
        self.controller.toastRequested.emit(msg, "success" if ok else "error")

    def _on_capture_cancelled(self) -> None:
        self.controller.resume_hotkeys()

    def _reset_hotkeys(self) -> None:
        self.service.reset_hotkeys()
        self.controller.toastRequested.emit(tr("set.hk_reset_toast"), "info")

    def _on_topmost_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        self.service.update_app_setting("always_on_top", checked)
        self.alwaysOnTopChanged.emit(checked)

    def _on_close_tray_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        self.service.update_app_setting("close_to_tray", checked)

    def _on_start_min_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        self.service.update_app_setting("start_minimized", checked)

    def _on_hud_overlay_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        self.service.update_app_setting("hud_overlay", checked)
        self.hudOverlayChanged.emit(checked)

    def _on_only_roblox_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        self.service.update_afk_config({"only_roblox": checked})

    def _on_autostart_toggled(self, checked: bool) -> None:
        if self._syncing:
            return
        ok, msg = self.service.update_app_setting("autostart", checked)
        self.controller.toastRequested.emit(msg, "success" if ok else "error")
