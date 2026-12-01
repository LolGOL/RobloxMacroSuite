"""Custom frameless hardware titlebar with dragging, LED status, Always-on-Top, tray, and close."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from core.i18n import language_changed, tr
from core.paths import resource_path
from core.version import APP_VERSION
from ui.theme import TOKENS, make_mono_font, refresh_style
from ui.widgets import PulseStatusIndicator, create_vector_icon


class CustomTitleBar(QFrame):
    """Compact frameless instrument titlebar supporting drag-move and live telemetry."""

    pinToggled = Signal(bool)
    minimizeRequested = Signal()
    closeRequested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("titleBar")
        self.setFixedHeight(36)
        self._drag_offset: QPoint | None = None
        self._roblox_state: str = "NOT_RUNNING"

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 0, 6, 0)
        layout.setSpacing(6)

        self._icon_label = QLabel(self)
        self._icon_label.setFixedSize(14, 14)
        icon_file = resource_path("assets/icon.png")
        if icon_file.is_file():
            src = QPixmap(str(icon_file)).scaled(
                14,
                14,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            mono = QPixmap(src.size())
            mono.fill(Qt.GlobalColor.transparent)
            p = QPainter(mono)
            p.drawPixmap(0, 0, src)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            p.fillRect(mono.rect(), QColor(TOKENS.ink_secondary))
            p.end()
            self._icon_label.setPixmap(mono)
        layout.addWidget(self._icon_label)

        self._title_lbl = QLabel(tr("titlebar.app_name"), self)
        self._title_lbl.setObjectName("appTitleLabel")
        layout.addWidget(self._title_lbl)

        self.roblox_status_lbl = QLabel(tr("titlebar.roblox_offline"), self)
        self.roblox_status_lbl.setFont(make_mono_font(7, bold=True))
        self.roblox_status_lbl.setStyleSheet(f"color: {TOKENS.ink_muted};")
        self.roblox_status_lbl.setToolTip(tr("titlebar.roblox_watch_tip"))
        layout.addWidget(self.roblox_status_lbl)

        layout.addStretch(1)

        self.status_pill = PulseStatusIndicator(self)
        layout.addWidget(self.status_pill)

        self.pin_btn = QPushButton(self)
        self.pin_btn.setObjectName("titleBtn")
        self.pin_btn.setCheckable(True)
        self.pin_btn.setFixedSize(22, 22)
        self.pin_btn.setIconSize(QSize(12, 12))
        self.pin_btn.setIcon(create_vector_icon("pin", TOKENS.ink_secondary, 12))
        self.pin_btn.setToolTip("Поверх всех окон (Always on Top)")
        self.pin_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pin_btn.toggled.connect(self._on_pin_toggled)
        layout.addWidget(self.pin_btn)

        self.tray_btn = QPushButton(self)
        self.tray_btn.setObjectName("titleBtn")
        self.tray_btn.setFixedSize(22, 22)
        self.tray_btn.setIconSize(QSize(12, 12))
        self.tray_btn.setIcon(create_vector_icon("minimize", TOKENS.ink_secondary, 12))
        self.tray_btn.setToolTip("Свернуть в трей")
        self.tray_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.tray_btn.clicked.connect(self.minimizeRequested.emit)
        layout.addWidget(self.tray_btn)

        self.close_btn = QPushButton(self)
        self.close_btn.setObjectName("closeBtn")
        self.close_btn.setFixedSize(22, 22)
        self.close_btn.setIconSize(QSize(12, 12))
        self.close_btn.setIcon(create_vector_icon("close", TOKENS.ink_primary, 12))
        self.close_btn.setToolTip("Закрыть")
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.clicked.connect(self.closeRequested.emit)
        layout.addWidget(self.close_btn)

        language_changed.connect(self.retranslate_ui)
        self.retranslate_ui()

    def set_pinned(self, pinned: bool) -> None:
        self.pin_btn.blockSignals(True)
        self.pin_btn.setChecked(pinned)
        self.pin_btn.blockSignals(False)
        self._apply_pin_visual(pinned)

    def _on_pin_toggled(self, checked: bool) -> None:
        self._apply_pin_visual(checked)
        self.pinToggled.emit(checked)

    def _apply_pin_visual(self, pinned: bool) -> None:
        self.pin_btn.setProperty("pinned", pinned)
        self.pin_btn.setIcon(
            create_vector_icon("pin", TOKENS.ink_primary if pinned else TOKENS.ink_secondary, 12)
        )
        refresh_style(self.pin_btn)

    def retranslate_ui(self, _lang: str | None = None) -> None:
        self._title_lbl.setText(tr("titlebar.app_name"))
        self._title_lbl.setToolTip(f"{tr('app.title')} v{APP_VERSION}")
        self.pin_btn.setToolTip(tr("titlebar.pin_tip"))
        self.tray_btn.setToolTip(tr("titlebar.tray_tip"))
        self.close_btn.setToolTip(tr("titlebar.close_tip"))
        self.set_roblox_state(self._roblox_state)

    def set_roblox_state(self, state: str) -> None:
        self._roblox_state = state
        if state == "FOREGROUND":
            self.roblox_status_lbl.setText(tr("titlebar.roblox_active"))
            self.roblox_status_lbl.setStyleSheet(f"color: {TOKENS.signal_active};")
            self.roblox_status_lbl.setToolTip(tr("titlebar.roblox_active_tip"))
        elif state == "BACKGROUND":
            self.roblox_status_lbl.setText(tr("titlebar.roblox_bg"))
            self.roblox_status_lbl.setStyleSheet(f"color: {TOKENS.ink_secondary};")
            self.roblox_status_lbl.setToolTip(tr("titlebar.roblox_bg_tip"))
        else:
            self.roblox_status_lbl.setText(tr("titlebar.roblox_offline"))
            self.roblox_status_lbl.setStyleSheet(f"color: {TOKENS.ink_muted};")
            self.roblox_status_lbl.setToolTip(tr("titlebar.roblox_offline_tip"))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            win = self.window()
            if win is not None:
                self._drag_offset = event.globalPosition().toPoint() - win.frameGeometry().topLeft()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            win = self.window()
            if win is not None:
                win.move(event.globalPosition().toPoint() - self._drag_offset)
                event.accept()
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)
