"""PySide6 main window for Roblox Macro & Anti-AFK Suite."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QCloseEvent, QIcon, QKeySequence, QShortcut, QShowEvent
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QMainWindow,
    QMenu,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from backend.qt_bridge import BackendController
from core import win_input
from core.i18n import language_changed, tr
from core.paths import resource_path
from core.version import APP_VERSION
from ui.tabs.afk_tab import AntiAfkTab
from ui.tabs.macro_tab import MacroTab
from ui.tabs.settings_tab import SettingsTab
from ui.tabs.utilities_tab import UtilitiesTab
from ui.theme import TOKENS
from ui.titlebar import CustomTitleBar
from ui.widgets import (
    HudOverlayWidget,
    InlineModalOverlay,
    ManualStepOverlay,
    PageIndicatorBar,
    SwipeCarouselWidget,
    ToastBanner,
)


class RobloxMacroApp(QMainWindow):
    """Frameless Modern Dark Gaming desktop window with system tray and animated UI."""

    def __init__(self, controller: BackendController | None = None) -> None:
        super().__init__()
        self.controller = controller if controller is not None else BackendController()
        self.service = self.controller.service
        self._force_quit = False
        self._tray_notified_once = False
        self._has_shown = False

        self._setup_window_flags()
        self._build_ui()
        self._setup_tray()
        self._connect_signals()

        self.controller.start()
        self._apply_always_on_top(bool(self.service.app_config.get("always_on_top", False)))
        self._apply_hud_overlay(bool(self.service.app_config.get("hud_overlay", False)))
        self._update_status_indicators()

    def _setup_window_flags(self) -> None:
        self.setWindowTitle(f"{tr('app.title')} v{APP_VERSION}")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(412, 576)

        icon_path = resource_path("assets/icon.ico")
        if not icon_path.is_file():
            icon_path = resource_path("assets/icon.png")
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))

    def _build_ui(self) -> None:
        outer_host = QWidget(self)
        outer_host.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        outer_lay = QVBoxLayout(outer_host)
        outer_lay.setContentsMargins(6, 6, 6, 6)
        outer_lay.setSpacing(0)

        self.root_container = QFrame(outer_host)
        self.root_container.setObjectName("rootContainer")
        root_lay = QVBoxLayout(self.root_container)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # Custom frameless titlebar (strictly owns window drag-move)
        self.titlebar = CustomTitleBar(self.root_container)
        root_lay.addWidget(self.titlebar)

        # Swipe Carousel Viewport (4 screens, starting on Anti-AFK Hero Core)
        self.carousel = SwipeCarouselWidget(self.root_container)
        self.stack = self.carousel
        self.modal_overlay = InlineModalOverlay(self.root_container)
        self.manual_overlay = ManualStepOverlay(self.root_container)
        self.hud_overlay = HudOverlayWidget()

        self.afk_tab = AntiAfkTab(self.controller, self.carousel)
        self.macro_tab = MacroTab(self.controller, self.modal_overlay, self.manual_overlay, self.carousel)
        self.utilities_tab = UtilitiesTab(self.controller, self.carousel)
        self.settings_tab = SettingsTab(self.controller, self.carousel)

        self.carousel.addWidget(self.afk_tab)
        self.carousel.addWidget(self.macro_tab)
        self.carousel.addWidget(self.utilities_tab)
        self.carousel.addWidget(self.settings_tab)
        root_lay.addWidget(self.carousel, 1)

        # Bottom interactive page indicator bar (dots/pills + side chevrons)
        self.nav_bar = PageIndicatorBar(
            [tr("nav.afk"), tr("nav.macro"), tr("nav.utilities"), tr("nav.settings")],
            self.root_container,
        )
        root_lay.addWidget(self.nav_bar)

        # Keyboard navigation shortcuts (Ctrl+Left / Ctrl+Right)
        self._shortcut_prev = QShortcut(QKeySequence("Ctrl+Left"), self)
        self._shortcut_prev.setContext(Qt.ShortcutContext.WindowShortcut)
        self._shortcut_prev.activated.connect(self.carousel.prev_page)

        self._shortcut_next = QShortcut(QKeySequence("Ctrl+Right"), self)
        self._shortcut_next.setContext(Qt.ShortcutContext.WindowShortcut)
        self._shortcut_next.activated.connect(self.carousel.next_page)

        # Toast banner floating inside root_container
        self.toast = ToastBanner(self.root_container)

        outer_lay.addWidget(self.root_container)
        self.setCentralWidget(outer_host)

    def _setup_tray(self) -> None:
        icon_file = resource_path("assets/icon.ico")
        if not icon_file.is_file():
            icon_file = resource_path("assets/icon.png")
        tray_icon = QIcon(str(icon_file)) if icon_file.is_file() else self.windowIcon()

        self.tray_icon = QSystemTrayIcon(tray_icon, self)
        self.tray_icon.setToolTip(f"{tr('app.title')} v{APP_VERSION}")

        menu = QMenu()
        menu.setStyleSheet(
            f"""
            QMenu {{
                background-color: {TOKENS.surface_section};
                color: {TOKENS.ink_primary};
                border: 1px solid {TOKENS.border_bevel_hover};
                border-radius: {TOKENS.radius_control}px;
                padding: 4px;
            }}
            QMenu::item {{
                padding: 5px 14px;
                border-radius: 6px;
            }}
            QMenu::item:selected {{
                background-color: {TOKENS.surface_active_fill};
                color: {TOKENS.ink_primary};
            }}
            QMenu::separator {{
                height: 1px;
                background: {TOKENS.border_slot};
                margin: 3px 6px;
            }}
            """
        )

        self._act_show = QAction(tr("tray.show"), menu)
        self._act_show.triggered.connect(self.restore_from_tray)
        menu.addAction(self._act_show)
        menu.addSeparator()

        self._act_play = QAction(tr("tray.play"), menu)
        self._act_play.triggered.connect(self.controller.start_playback)
        menu.addAction(self._act_play)

        self._act_afk = QAction(tr("tray.afk_start"), menu)
        self._act_afk.triggered.connect(self.controller.toggle_anti_afk)
        menu.addAction(self._act_afk)

        self._act_stop = QAction(tr("tray.stop"), menu)
        self._act_stop.triggered.connect(self.controller.stop_all)
        menu.addAction(self._act_stop)
        menu.addSeparator()

        self._act_quit = QAction(tr("tray.quit"), menu)
        self._act_quit.triggered.connect(self.quit_application)
        menu.addAction(self._act_quit)

        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray_icon.show()

    def _connect_signals(self) -> None:
        self.carousel.currentChanged.connect(self.nav_bar.set_current_index)
        self.carousel.dragProgressChanged.connect(self.nav_bar.set_drag_progress)
        self.nav_bar.pageSelected.connect(self.carousel.switch_to)

        self.titlebar.pinToggled.connect(self._on_pin_toggled)
        self.titlebar.minimizeRequested.connect(self.hide_to_tray)
        self.titlebar.closeRequested.connect(self.close)
        self.settings_tab.alwaysOnTopChanged.connect(self._apply_always_on_top)
        self.settings_tab.hudOverlayChanged.connect(self._apply_hud_overlay)
        self.settings_tab.restartRequested.connect(self.quit_application)
        self.hud_overlay.toggleAfkRequested.connect(self.controller.toggle_anti_afk)
        self.hud_overlay.stopRequested.connect(self.controller.stop_all)

        self.controller.statusChanged.connect(self._set_status_text)
        self.controller.toastRequested.connect(self.toast.show_toast)
        self.controller.recordingConfirmationRequested.connect(self._confirm_recording)
        self.controller.stateChanged.connect(self._update_status_indicators)
        self.controller.playbackStep.connect(self._on_hud_playback_step)
        self.controller.inactivityUpdated.connect(self._on_hud_inactivity)
        self.controller.robloxStateChanged.connect(self._on_roblox_state_changed)
        self.controller.watchdogStatusChanged.connect(self.utilities_tab.set_watchdog_status)
        self.controller.uipiBlocked.connect(self._on_uipi_blocked)
        language_changed.connect(self.retranslate_ui)

    def _confirm_recording(self, revision: int) -> None:
        if not self.isVisible() or self.isMinimized():
            self.restore_from_tray()
        self.modal_overlay.ask_confirm(
            tr("macro.dlg_unsaved_title"),
            tr("macro.dlg_record_replace_msg"),
            ok_text=tr("macro.dlg_record_replace_ok"),
            on_confirm=lambda: self.controller.start_recording(revision),
        )

    def retranslate_ui(self, _lang: str | None = None) -> None:
        self.setWindowTitle(f"{tr('app.title')} v{APP_VERSION}")
        self.nav_bar.set_labels([tr("nav.afk"), tr("nav.macro"), tr("nav.utilities"), tr("nav.settings")])
        self._act_show.setText(tr("tray.show"))
        self._act_play.setText(tr("tray.play"))
        self._act_stop.setText(tr("tray.stop"))
        self._act_quit.setText(tr("tray.quit"))
        self._update_status_indicators()

    def _set_status_text(self, message: str) -> None:
        self.nav_bar.setToolTip(message)

    def _on_roblox_state_changed(self, state: str) -> None:
        self.titlebar.set_roblox_state(state)

    def _on_uipi_blocked(self) -> None:
        msg = tr("svc.uipi_blocked")
        self._set_status_text(msg)
        self.toast.show_toast(msg, "error", 3600)

    def _update_status_indicators(self) -> None:
        is_rec = self.service.is_recording
        is_play = self.service.is_playing
        is_afk = self.service.is_afk_running
        is_clk = self.service.is_autoclicker_running

        if is_rec:
            tray_tip = tr("tray.tip_recording")
        elif is_play:
            tray_tip = tr("tray.tip_playing")
        elif is_afk:
            tray_tip = tr("tray.tip_afk")
        elif is_clk:
            tray_tip = tr("tray.tip_autoclicker")
        else:
            tray_tip = tr("tray.tip_idle")

        self.titlebar.status_pill.set_modules(
            afk=is_afk,
            recording=is_rec,
            playing=is_play,
            autoclicker=is_clk,
        )
        self.tray_icon.setToolTip(tray_tip)
        self._act_afk.setText(tr("tray.afk_stop") if is_afk else tr("tray.afk_start"))
        self._act_play.setEnabled(not is_play)
        self._refresh_hud_state()

    def _apply_hud_overlay(self, enabled: bool) -> None:
        if enabled:
            self._refresh_hud_state()
            self.hud_overlay.show()
        else:
            self.hud_overlay.hide()

    def _refresh_hud_state(self) -> None:
        if not self.service.app_config.get("hud_overlay", False):
            return
        if self.service.is_recording:
            self.hud_overlay.update_hud("recording", tr("hud.recording"))
        elif self.service.is_playing:
            self.hud_overlay.update_hud("playing", tr("hud.playing"))
        elif self.service.is_afk_running:
            mins, secs = divmod(int(self.service.get_inactivity_elapsed()), 60)
            self.hud_overlay.update_hud("afk", tr("hud.afk", mins=mins, secs=secs))
        elif self.service.is_autoclicker_running:
            self.hud_overlay.update_hud("autoclicker", tr("hud.autoclicker"))
        else:
            self.hud_overlay.update_hud("idle", tr("hud.idle"))

    def _on_hud_playback_step(self, step_idx: int, cycle: int) -> None:
        if not self.service.app_config.get("hud_overlay", False):
            return
        total = len(self.service.steps)
        infinite = bool(self.service.macro_settings.get("infinite", False))
        loops = int(self.service.macro_settings.get("loops", 1))
        cyc_txt = f"∞#{cycle}" if infinite else f"{cycle}/{loops}"
        self.hud_overlay.update_hud("playing", tr("hud.playing_step", cycle=cyc_txt, step=step_idx + 1, total=total))

    def _on_hud_inactivity(self, elapsed: float) -> None:
        if not self.service.app_config.get("hud_overlay", False):
            return
        if self.service.is_afk_running and not self.service.is_playing and not self.service.is_recording:
            mins, secs = divmod(int(elapsed), 60)
            self.hud_overlay.update_hud("afk", tr("hud.afk", mins=mins, secs=secs))

    def _on_pin_toggled(self, checked: bool) -> None:
        self.service.update_app_setting("always_on_top", checked)
        self._apply_always_on_top(checked)

    def _apply_always_on_top(self, enabled: bool) -> None:
        self.titlebar.set_pinned(enabled)
        if sys.platform == "win32" and self._has_shown:
            win_input.set_window_topmost(int(self.winId()), enabled)
            return

        was_visible = self.isVisible()
        current_topmost = bool(self.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        if current_topmost != enabled:
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
            if was_visible:
                self.show()

    def showEvent(self, event: QShowEvent) -> None:
        self._has_shown = True
        super().showEvent(event)

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self.isVisible() and not self.isMinimized():
                self.hide_to_tray()
            else:
                self.restore_from_tray()

    def hide_to_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.showMinimized()
            return
        self.hide()
        if not self._tray_notified_once:
            self._tray_notified_once = True
            self.tray_icon.showMessage(
                tr("tray.minimized_title"),
                tr("tray.minimized_msg"),
                QSystemTrayIcon.MessageIcon.Information,
                1800,
            )

    def restore_from_tray(self) -> None:
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def start_visibility(self) -> None:
        """Show main window or start silently in tray based on config."""
        if self.service.app_config.get("start_minimized") and QSystemTrayIcon.isSystemTrayAvailable():
            self.hide()
        else:
            self.show()

    def quit_application(self) -> None:
        self._force_quit = True
        self.close()

    def closeEvent(self, event: QCloseEvent) -> None:
        if (
            not self._force_quit
            and self.service.app_config.get("close_to_tray", True)
            and QSystemTrayIcon.isSystemTrayAvailable()
        ):
            event.ignore()
            self.hide_to_tray()
            return

        if hasattr(self, "manual_overlay"):
            self.manual_overlay.close_overlay()
            self.manual_overlay._picker.close()
            self.manual_overlay._snipper.close()
        self.settings_tab.shutdown_workers()
        self.controller.shutdown()
        if hasattr(self, "hud_overlay"):
            self.hud_overlay.hide()
            self.hud_overlay.close()
        if hasattr(self, "tray_icon"):
            self.tray_icon.hide()
        event.accept()
        app = QApplication.instance()
        if app is not None:
            app.quit()
