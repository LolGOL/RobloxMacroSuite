"""Settings tab: rebindable global hotkeys, tray behavior, Always-on-Top, and HKCU autostart."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from backend.qt_bridge import BackendController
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

        self._build_ui()
        self.controller.stateChanged.connect(self.sync_from_service)
        self.sync_from_service()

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
        hk_title = QLabel("ГЛОБАЛЬНЫЕ ХОТКЕИ", hk_sec)
        hk_title.setObjectName("sectionTitle")
        hk_hdr.addWidget(hk_title)
        hk_hdr.addStretch(1)

        reset_btn = QPushButton("Сброс", hk_sec)
        reset_btn.setObjectName("presetBtn")
        reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_btn.clicked.connect(self._reset_hotkeys)
        hk_hdr.addWidget(reset_btn)
        hk_lay.addLayout(hk_hdr)

        for action_id, title in (
            ("record", "Запись / Стоп записи"),
            ("play", "Запуск макроса"),
            ("stop", "Остановить всё"),
        ):
            row = QHBoxLayout()
            row.setSpacing(8)
            lbl = QLabel(title, hk_sec)
            row.addWidget(lbl, 1)

            badge = HotkeyBadgeButton(self.service.hotkeys.get(action_id, "f6"), hk_sec)
            badge.captureStarted.connect(self._on_capture_started)
            badge.captureFinished.connect(
                lambda spec, act=action_id: self._on_capture_finished(act, spec)
            )
            badge.captureCancelled.connect(self._on_capture_cancelled)
            row.addWidget(badge)
            self._hotkey_badges[action_id] = badge
            hk_lay.addLayout(row)

        hint = QLabel("Нажмите на кейкап и выберите клавишу (Esc — отмена)", hk_sec)
        hint.setObjectName("dimLabel")
        hk_lay.addWidget(hint)
        root.addWidget(hk_sec)

        # 2. Window & tray behavior band
        win_sec = PanelSection(self)
        win_lay = QVBoxLayout(win_sec)
        win_lay.setContentsMargins(10, 9, 10, 9)
        win_lay.setSpacing(8)

        win_title = QLabel("ОКНО И СИСТЕМНЫЙ ТРЕЙ", win_sec)
        win_title.setObjectName("sectionTitle")
        win_lay.addWidget(win_title)

        self.topmost_switch = self._add_toggle_row(
            win_lay, win_sec, "Поверх всех окон (Always on Top)", self._on_topmost_toggled
        )
        self.close_tray_switch = self._add_toggle_row(
            win_lay, win_sec, "Сворачивать в трей при закрытии", self._on_close_tray_toggled
        )
        self.start_min_switch = self._add_toggle_row(
            win_lay, win_sec, "Запускать свёрнутым в трей", self._on_start_min_toggled
        )
        self.hud_overlay_switch = self._add_toggle_row(
            win_lay, win_sec, "Мини-виджет поверх игры (HUD)", self._on_hud_overlay_toggled
        )
        root.addWidget(win_sec)

        # 3. System & integration band
        sys_sec = PanelSection(self, flush=True)
        sys_lay = QVBoxLayout(sys_sec)
        sys_lay.setContentsMargins(10, 9, 10, 9)
        sys_lay.setSpacing(8)

        sys_title = QLabel("СИСТЕМА И ПОВЕДЕНИЕ", sys_sec)
        sys_title.setObjectName("sectionTitle")
        sys_lay.addWidget(sys_title)

        self.only_roblox_switch = self._add_toggle_row(
            sys_lay, sys_sec, "Только при активном RobloxPlayerBeta.exe", self._on_only_roblox_toggled
        )
        self.autostart_switch = self._add_toggle_row(
            sys_lay, sys_sec, "Автозапуск с Windows (HKCU)", self._on_autostart_toggled
        )

        app_dir_str = str(get_app_dir())
        path_lbl = QLabel(f"ДАННЫЕ: {app_dir_str}", sys_sec)
        path_lbl.setFont(make_mono_font(8))
        path_lbl.setStyleSheet(f"color: {TOKENS.ink_muted};")
        path_lbl.setToolTip(f"Каталог для config.json и profiles:\n{app_dir_str}")
        path_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        sys_lay.addWidget(path_lbl)

        root.addWidget(sys_sec)
        root.addStretch(1)

    @staticmethod
    def _add_toggle_row(
        parent_layout: QVBoxLayout,
        parent: QWidget,
        label_text: str,
        slot: object,
    ) -> AnimatedToggleSwitch:
        row = QHBoxLayout()
        row.setSpacing(8)
        lbl = QLabel(label_text, parent)
        row.addWidget(lbl, 1)
        sw = AnimatedToggleSwitch(
            parent,
            checked=False,
            track_off=TOKENS.surface_elevated,
            track_on=TOKENS.accent_primary,
            width=34,
            height=18,
        )
        sw.toggled.connect(slot)  # type: ignore[arg-type]
        row.addWidget(sw)
        parent_layout.addLayout(row)
        return sw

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
        self.controller.toastRequested.emit("Хоткеи сброшены: F6 / F7 / F8", "info")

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
