"""Settings tab: rebindable global hotkeys, tray behavior, Always-on-Top, and HKCU autostart."""

from __future__ import annotations

from html import escape
import logging

from PySide6.QtCore import QSignalBlocker, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from backend.qt_bridge import BackendController
from core.i18n import get_language, language_changed, tr
from core.paths import get_app_dir, is_frozen, resource_path
from core.updater import (
    UpdateCheckWorker,
    UpdateDownloadWorker,
    UpdateInfo,
    VerifiedUpdate,
)
from core.version import APP_VERSION, GITHUB_REPO
from core.windows_update import (
    MissingRuntimeError,
    VC_RUNTIME_URL,
    apply_windows_update_and_restart,
    update_log_path,
)
from ui.theme import TOKENS, make_mono_font
from ui.widgets import AnimatedToggleSwitch, HotkeyBadgeButton, PanelSection

logger = logging.getLogger(__name__)


class SettingsTab(QWidget):
    """Settings tab with global hotkey badges, tray/window behavior, autostart, and updater."""

    alwaysOnTopChanged = Signal(bool)
    hudOverlayChanged = Signal(bool)
    restartRequested = Signal()

    def __init__(self, controller: BackendController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.service = controller.service
        self._syncing = False
        self._hotkey_badges: dict[str, HotkeyBadgeButton] = {}
        self._hotkey_labels: dict[str, tuple[QLabel, str]] = {}
        self._toggle_rows: list[tuple[QLabel, AnimatedToggleSwitch, str, str]] = []

        self._check_worker: UpdateCheckWorker | None = None
        self._download_worker: UpdateDownloadWorker | None = None
        self._update_state: str = "idle"
        self._last_update_info: UpdateInfo | None = None
        self._last_update_error: str = ""
        self._runtime_missing = False
        self._download_pct: int = 0

        self._build_ui()
        self.controller.stateChanged.connect(self.sync_from_service)
        language_changed.connect(self.retranslate_ui)
        self.sync_from_service()
        self.retranslate_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 2, 10, 2)
        root.setSpacing(6)

        # 1. Global hotkeys band
        hk_sec = PanelSection(self)
        hk_lay = QVBoxLayout(hk_sec)
        hk_lay.setContentsMargins(10, 6, 10, 6)
        hk_lay.setSpacing(4)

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
        win_lay.setContentsMargins(10, 6, 10, 6)
        win_lay.setSpacing(5)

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
        sys_lay.setContentsMargins(10, 6, 10, 6)
        sys_lay.setSpacing(5)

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
        self.path_btn = QPushButton("", sys_sec)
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
        self._refresh_path_btn_text()
        sys_lay.addWidget(self.path_btn)

        root.addWidget(sys_sec)

        # 4. About & updates band
        about_sec = PanelSection(self)
        about_lay = QVBoxLayout(about_sec)
        about_lay.setContentsMargins(10, 5, 10, 5)
        about_lay.setSpacing(4)

        about_hdr = QHBoxLayout()
        about_hdr.setSpacing(6)
        self._about_title = QLabel(tr("set.about_title"), about_sec)
        self._about_title.setObjectName("sectionTitle")
        about_hdr.addWidget(self._about_title, 1)

        self._update_log_btn = QPushButton(tr("set.upd_log"), about_sec)
        self._update_log_btn.setObjectName("presetBtn")
        self._update_log_btn.clicked.connect(self._open_update_log)
        about_hdr.addWidget(self._update_log_btn)

        self._licenses = QPushButton(tr("set.licenses"), about_sec)
        self._licenses.setObjectName("presetBtn")
        self._licenses.clicked.connect(self._show_licenses)
        about_hdr.addWidget(self._licenses)

        self.version_badge = QLabel(f"v{APP_VERSION}", about_sec)
        self.version_badge.setObjectName("valueBadge")
        self.version_badge.setToolTip(tr("set.version_tip", repo=GITHUB_REPO))
        about_hdr.addWidget(self.version_badge)
        about_lay.addLayout(about_hdr)

        upd_row = QHBoxLayout()
        upd_row.setSpacing(6)
        self.update_status_lbl = QLabel(tr("set.upd_idle"), about_sec)
        self.update_status_lbl.setObjectName("mutedLabel")
        self.update_status_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.update_status_lbl.setOpenExternalLinks(True)
        self.update_status_lbl.setWordWrap(True)
        self.update_status_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        upd_row.addWidget(self.update_status_lbl, 1)

        self.check_update_btn = QPushButton(tr("set.upd_check"), about_sec)
        self.check_update_btn.setObjectName("presetBtn")
        self.check_update_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check_update_btn.clicked.connect(self.check_for_updates)
        upd_row.addWidget(self.check_update_btn)
        about_lay.addLayout(upd_row)

        self._install_row_widget = QWidget(about_sec)
        install_row = QHBoxLayout(self._install_row_widget)
        install_row.setContentsMargins(0, 0, 0, 0)
        install_row.setSpacing(8)

        self.install_update_btn = QPushButton(tr("set.upd_install"), self._install_row_widget)
        self.install_update_btn.setObjectName("playBtn")
        self.install_update_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.install_update_btn.clicked.connect(self.download_and_install_update)
        install_row.addWidget(self.install_update_btn)

        self.update_progress_bar = QProgressBar(self._install_row_widget)
        self.update_progress_bar.setRange(0, 100)
        self.update_progress_bar.setValue(0)
        self.update_progress_bar.setTextVisible(False)
        self.update_progress_bar.setFixedHeight(6)
        install_row.addWidget(self.update_progress_bar, 1)

        self._install_row_widget.hide()
        about_lay.addWidget(self._install_row_widget)

        root.addWidget(about_sec)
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

    def _refresh_path_btn_text(self) -> None:
        full_text = tr("set.data_btn", path=self._app_dir_str)
        elided = self.path_btn.fontMetrics().elidedText(full_text, Qt.TextElideMode.ElideMiddle, 344)
        self.path_btn.setText(elided)

    def _show_licenses(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("set.licenses"))
        dialog.resize(760, 540)
        layout = QVBoxLayout(dialog)
        selector = QComboBox(dialog)
        viewer = QPlainTextEdit(dialog)
        viewer.setReadOnly(True)
        layout.addWidget(selector)
        layout.addWidget(viewer, 1)
        root = resource_path("licenses")
        files = [resource_path("THIRD_PARTY_NOTICES.txt")]
        files.extend(sorted(path for path in root.rglob("*") if path.is_file()))
        selector.addItems([path.relative_to(root.parent).as_posix() for path in files])

        def show_file(index: int) -> None:
            try:
                viewer.setPlainText(files[index].read_text(encoding="utf-8", errors="replace"))
            except OSError as error:
                viewer.setPlainText(str(error))

        selector.currentIndexChanged.connect(show_file)
        show_file(0)
        dialog.exec()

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
        self._refresh_path_btn_text()
        self.path_btn.setToolTip(tr("set.data_tip", path=self._app_dir_str))
        self._about_title.setText(tr("set.about_title"))
        self._licenses.setText(tr("set.licenses"))
        self.version_badge.setToolTip(tr("set.version_tip", repo=GITHUB_REPO))
        self.check_update_btn.setText(tr("set.upd_check"))
        self.install_update_btn.setText(tr("set.upd_install"))
        self._refresh_update_status_text()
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

    def _refresh_update_status_text(self) -> None:
        state = self._update_state
        info = self._last_update_info
        if state == "checking":
            text = tr("set.upd_checking")
            color = TOKENS.ink_secondary
        elif state == "latest":
            text = tr("set.upd_latest", version=APP_VERSION)
            color = TOKENS.signal_active
        elif state == "available" and info is not None:
            text = tr("set.upd_available", version=info.tag_name)
            color = TOKENS.signal_active
        elif state == "downloading":
            text = tr("set.upd_downloading", pct=self._download_pct)
            color = TOKENS.ink_primary
        elif state == "restarting":
            text = tr("set.upd_restarting")
            color = TOKENS.ink_primary
        elif state == "exe_only":
            text = tr("set.upd_exe_only")
            color = TOKENS.ink_secondary
        elif state == "error":
            text = tr("set.upd_error", err=self._last_update_error)
            color = TOKENS.danger_text
        else:
            text = tr("set.upd_idle")
            color = TOKENS.ink_secondary

        show_runtime_link = state == "error" and self._runtime_missing
        if show_runtime_link:
            link = f'<a href="{VC_RUNTIME_URL}">{escape(tr("set.upd_runtime_link"))}</a>'
            self.update_status_lbl.setTextFormat(Qt.TextFormat.RichText)
            self.update_status_lbl.setText(escape(text).replace(VC_RUNTIME_URL, link))
        else:
            self.update_status_lbl.setTextFormat(Qt.TextFormat.PlainText)
            self.update_status_lbl.setText(text)
        self.update_status_lbl.setStyleSheet(f"color: {color};")
        tip = info.changelog if (state == "available" and info is not None and info.changelog) else text
        self.update_status_lbl.setToolTip(tip)
        self._update_log_btn.setText(tr("set.upd_log"))
        self._update_log_btn.setVisible(is_frozen() and update_log_path().is_file())

    def _open_update_log(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(update_log_path())))

    def check_for_updates(self) -> None:
        if self._check_worker is not None or self._download_worker is not None:
            return

        self._last_update_info = None
        self._update_state = "checking"
        self._last_update_error = ""
        self._runtime_missing = False
        self.check_update_btn.setEnabled(False)
        self._install_row_widget.hide()
        self._refresh_update_status_text()

        worker = UpdateCheckWorker(parent=None)
        worker.update_available.connect(self._on_update_available)
        worker.up_to_date.connect(self._on_up_to_date)
        worker.check_failed.connect(self._on_check_failed)
        worker.finished.connect(self._on_check_worker_finished)
        worker.finished.connect(worker.deleteLater)
        self._check_worker = worker
        worker.start()

    def _on_update_available(self, info: UpdateInfo) -> None:
        self._last_update_info = info
        self._update_state = "available"
        self.update_progress_bar.setValue(0)
        self.update_progress_bar.hide()
        self.install_update_btn.setEnabled(True)
        self.install_update_btn.setToolTip(info.changelog or info.tag_name)
        self._install_row_widget.show()
        self._refresh_update_status_text()

    def _on_up_to_date(self, _latest_tag: str) -> None:
        self._last_update_info = None
        self._update_state = "latest"
        self._install_row_widget.hide()
        self._refresh_update_status_text()

    def _on_check_failed(self, err: str) -> None:
        self._last_update_info = None
        self._last_update_error = err
        self._update_state = "error"
        self._install_row_widget.hide()
        self._refresh_update_status_text()

    def _on_check_worker_finished(self) -> None:
        self.check_update_btn.setEnabled(True)
        self._check_worker = None

    def download_and_install_update(self) -> None:
        info = self._last_update_info
        if info is None or not info.download_url:
            return
        if self._download_worker is not None:
            return
        if not is_frozen():
            self._update_state = "exe_only"
            self._refresh_update_status_text()
            self.controller.toastRequested.emit(tr("set.upd_exe_only"), "info")
            return

        self._download_pct = 0
        self._runtime_missing = False
        self._update_state = "downloading"
        self.check_update_btn.setEnabled(False)
        self.install_update_btn.setEnabled(False)
        self.update_progress_bar.setValue(0)
        self.update_progress_bar.show()
        self._install_row_widget.show()
        self._refresh_update_status_text()

        worker = UpdateDownloadWorker(
            download_url=info.download_url,
            expected_size=info.asset_size,
            parent=None,
            asset_digest=info.asset_digest,
            checksum_url=info.checksum_url,
        )
        worker.progress_changed.connect(self._on_download_progress)
        worker.download_finished.connect(self._on_download_finished)
        worker.download_failed.connect(self._on_download_failed)
        worker.finished.connect(self._on_download_worker_finished)
        worker.finished.connect(worker.deleteLater)
        self._download_worker = worker
        worker.start()

    def _on_download_progress(self, pct: int) -> None:
        self._download_pct = max(0, min(100, int(pct)))
        self.update_progress_bar.setValue(self._download_pct)
        self._refresh_update_status_text()

    def _on_download_finished(self, update: VerifiedUpdate) -> None:
        worker = self._download_worker
        if worker is None or not worker.take_verified_update(update):
            return
        try:
            apply_windows_update_and_restart(update)
        except MissingRuntimeError as exc:
            self._runtime_missing = True
            self._on_download_failed(str(exc))
            return
        except Exception as exc:
            logger.exception("Failed to stage Windows update restart: %s", exc)
            self._on_download_failed(str(exc) or type(exc).__name__)
            return
        self._update_state = "restarting"
        self._refresh_update_status_text()
        self.controller.toastRequested.emit(tr("set.upd_restarting"), "info")
        self.restartRequested.emit()

    def _on_download_failed(self, err: str) -> None:
        self._last_update_error = err
        self._update_state = "error"
        self.install_update_btn.setEnabled(True)
        self.update_progress_bar.hide()
        self._refresh_update_status_text()
        self.controller.toastRequested.emit(tr("set.upd_error", err=err), "error")

    def _on_download_worker_finished(self) -> None:
        self.check_update_btn.setEnabled(True)
        self._download_worker = None

    def shutdown_workers(self) -> None:
        for worker in (self._check_worker, self._download_worker):
            if worker is None:
                continue
            for sig in (worker.finished,):
                try:
                    sig.disconnect()
                except Exception:
                    pass
            worker.finished.connect(worker.deleteLater)
            worker.cancel()
            if worker.isRunning():
                worker.wait(1500)
        self._check_worker = None
        self._download_worker = None
