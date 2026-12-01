"""Custom PySide6 hardware widgets for Tactile Field Sequencer UI."""

from __future__ import annotations

import ctypes
import logging
import sys
import time
from typing import Callable

from PySide6.QtCore import (
    QEvent,
    QEasingCurve,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSignalBlocker,
    QSize,
    Qt,
    QTimer,
    Property,
    Signal,
)
from PySide6.QtGui import QColor, QIcon, QImage, QKeyEvent, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollBar,
    QSlider,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from backend.hotkeys import format_hotkey_badge, normalize_hotkey
from core.i18n import language_changed, tr
from ui.snipper import RegionSnipperOverlay
from ui.theme import TOKENS, make_display_font, make_mono_font, refresh_style


def create_vector_icon(kind: str, color: str = TOKENS.ink_secondary, size: int = 16) -> QIcon:
    """Render crisp geometric hardware vector icons with uniform 1.5px stroke."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(
        QColor(color),
        1.5,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    painter.setPen(pen)

    m = 3.0
    w = float(size) - 2 * m
    if kind == "pin":
        painter.drawLine(QPoint(int(size * 0.5), int(size * 0.62)), QPoint(int(size * 0.5), int(size * 0.86)))
        painter.drawLine(QPoint(int(size * 0.28), int(size * 0.62)), QPoint(int(size * 0.72), int(size * 0.62)))
        painter.drawRect(QRectF(size * 0.34, size * 0.22, size * 0.32, size * 0.38))
    elif kind == "minimize":
        painter.drawLine(QPoint(int(size * 0.24), int(size * 0.58)), QPoint(int(size * 0.76), int(size * 0.58)))
    elif kind == "close":
        painter.drawLine(QPoint(int(size * 0.28), int(size * 0.28)), QPoint(int(size * 0.72), int(size * 0.72)))
        painter.drawLine(QPoint(int(size * 0.72), int(size * 0.28)), QPoint(int(size * 0.28), int(size * 0.72)))
    elif kind == "plus":
        painter.drawLine(QPoint(int(size * 0.5), int(m + 1)), QPoint(int(size * 0.5), int(size - m - 1)))
        painter.drawLine(QPoint(int(m + 1), int(size * 0.5)), QPoint(int(size - m - 1), int(size * 0.5)))
    elif kind == "save":
        painter.drawRect(QRectF(m, m, w, w))
        painter.drawRect(QRectF(m + 2.5, m, w - 5, 4.0))
        painter.drawRect(QRectF(m + 2.5, size - m - 4.5, w - 5, 4.5))
    elif kind == "edit":
        painter.drawLine(QPoint(int(size * 0.24), int(size * 0.76)), QPoint(int(size * 0.72), int(size * 0.28)))
        painter.drawLine(QPoint(int(size * 0.60), int(size * 0.22)), QPoint(int(size * 0.78), int(size * 0.40)))
        painter.drawLine(QPoint(int(size * 0.20), int(size * 0.80)), QPoint(int(size * 0.34), int(size * 0.76)))
    elif kind == "trash":
        painter.drawLine(QPoint(int(m), int(m + 2.5)), QPoint(int(size - m), int(m + 2.5)))
        painter.drawLine(QPoint(int(size * 0.38), int(m)), QPoint(int(size * 0.62), int(m)))
        painter.drawRect(QRectF(m + 1.5, m + 2.5, w - 3, w - 2.5))
    elif kind == "chev_left":
        painter.drawLine(QPointF(size * 0.62, size * 0.24), QPointF(size * 0.36, size * 0.50))
        painter.drawLine(QPointF(size * 0.36, size * 0.50), QPointF(size * 0.62, size * 0.76))
    elif kind == "chev_right":
        painter.drawLine(QPointF(size * 0.38, size * 0.24), QPointF(size * 0.64, size * 0.50))
        painter.drawLine(QPointF(size * 0.64, size * 0.50), QPointF(size * 0.38, size * 0.76))
    elif kind == "import":
        painter.drawLine(QPointF(size * 0.5, size * 0.18), QPointF(size * 0.5, size * 0.64))
        painter.drawLine(QPointF(size * 0.32, size * 0.46), QPointF(size * 0.5, size * 0.64))
        painter.drawLine(QPointF(size * 0.68, size * 0.46), QPointF(size * 0.5, size * 0.64))
        painter.drawLine(QPointF(m, size * 0.78), QPointF(size - m, size * 0.78))
    elif kind == "export":
        painter.drawLine(QPointF(size * 0.5, size * 0.64), QPointF(size * 0.5, size * 0.18))
        painter.drawLine(QPointF(size * 0.32, size * 0.36), QPointF(size * 0.5, size * 0.18))
        painter.drawLine(QPointF(size * 0.68, size * 0.36), QPointF(size * 0.5, size * 0.18))
        painter.drawLine(QPointF(m, size * 0.78), QPointF(size - m, size * 0.78))
    painter.end()
    return QIcon(pix)


class PanelSection(QFrame):
    """Flat structural chassis section separated by 1px hardware slot borders."""

    def __init__(
        self,
        parent: QWidget | None = None,
        object_name: str = "panelSection",
        flush: bool = False,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("panelSectionFlush" if flush else object_name)


# Backward-compatible alias for imports
HoverCard = PanelSection


class AnimatedToggleSwitch(QAbstractButton):
    """Minimal pill toggle switch with smooth OutCubic thumb interpolation."""

    def __init__(
        self,
        parent: QWidget | None = None,
        checked: bool = False,
        track_off: str = TOKENS.surface_elevated,
        track_on: str = TOKENS.accent_primary,
        width: int = 34,
        height: int = 18,
    ) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(width, height)

        self._off_color = QColor(track_off)
        self._on_color = QColor(track_on)
        self._progress = 1.0 if checked else 0.0
        self._hovered = False

        self._anim = QPropertyAnimation(self, b"progress", self)
        self._anim.setDuration(TOKENS.dur_switch)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate_to_state)

    def get_progress(self) -> float:
        return self._progress

    def set_progress(self, value: float) -> None:
        self._progress = float(value)
        self.update()

    progress = Property(float, get_progress, set_progress)

    def setChecked(self, checked: bool) -> None:
        was = self.isChecked()
        super().setChecked(checked)
        if was == checked:
            self._progress = 1.0 if checked else 0.0
            self.update()

    def _animate_to_state(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._progress)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def enterEvent(self, event: object) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)  # type: ignore[arg-type]

    def leaveEvent(self, event: object) -> None:
        self._hovered = False
        self.update()
        super().leaveEvent(event)  # type: ignore[arg-type]

    def paintEvent(self, _event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())
        p = max(0.0, min(1.0, self._progress))
        radius = h / 2.0

        off_c = QColor(TOKENS.surface_elevated)
        on_c = QColor(self._on_color)
        r = int(off_c.red() + (on_c.red() - off_c.red()) * p)
        g = int(off_c.green() + (on_c.green() - off_c.green()) * p)
        b = int(off_c.blue() + (on_c.blue() - off_c.blue()) * p)
        track_color = QColor(r, g, b)
        if not self.isEnabled():
            track_color.setAlpha(100)

        border_color = QColor(255, 255, 255, 26 if self._hovered else 15)
        if p > 0.5:
            border_color = QColor(0, 0, 0, 0)

        painter.setBrush(track_color)
        painter.setPen(QPen(border_color, 1.0) if border_color.alpha() > 0 else Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), radius, radius)

        margin = 2.5
        thumb_d = h - 2.0 * margin
        thumb_x = margin + p * (w - thumb_d - 2.0 * margin)

        if p > 0.5:
            thumb_color = QColor(TOKENS.ink_on_accent)
        else:
            thumb_color = QColor(TOKENS.ink_primary if self.isEnabled() else TOKENS.ink_muted)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(thumb_color)
        painter.drawEllipse(QRectF(thumb_x, margin, thumb_d, thumb_d))


class PulseStatusIndicator(QWidget):
    """Square-LED hardware telemetry readout for titlebar state."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._pulse = 0.0
        self._active = False
        self._active_names: list[str] = []
        self._color = QColor(TOKENS.ink_muted)
        self._text = "IDLE"

        self.setFixedHeight(20)
        self.setFixedWidth(66)

        self._anim = QPropertyAnimation(self, b"pulse", self)
        self._anim.setDuration(1200)
        self._anim.setStartValue(0.0)
        self._anim.setKeyValueAt(0.5, 1.0)
        self._anim.setEndValue(0.0)
        self._anim.setLoopCount(-1)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutSine)
        language_changed.connect(self.retranslate_ui)

    def retranslate_ui(self, _lang: str | None = None) -> None:
        tooltip = (
            tr("pulse.active_modules", modules=", ".join(self._active_names))
            if self._active_names
            else tr("pulse.no_modules")
        )
        self.setToolTip(tooltip)

    def get_pulse(self) -> float:
        return self._pulse

    def set_pulse(self, value: float) -> None:
        self._pulse = float(value)
        self.update()

    pulse = Property(float, get_pulse, set_pulse)

    def set_state(self, mode: str) -> None:
        """Update LED readout: 'idle', 'recording', 'playing', 'afk', or 'autoclicker'."""
        mapping = {
            "idle": (False, TOKENS.ink_muted, "IDLE"),
            "recording": (True, TOKENS.signal_record, "REC"),
            "playing": (True, TOKENS.signal_active, "PLAY"),
            "afk": (True, TOKENS.signal_active, "AFK: ON"),
            "autoclicker": (True, TOKENS.signal_active, "CLK: ON"),
        }
        active, hex_color, label = mapping.get(mode, mapping["idle"])
        self._apply_telemetry(active, hex_color, label, "")

    def set_modules(
        self,
        *,
        afk: bool = False,
        recording: bool = False,
        playing: bool = False,
        autoclicker: bool = False,
    ) -> None:
        """Show persistent telemetry across all screens, reflecting active background modules."""
        active_names: list[str] = []
        if recording:
            active_names.append("REC")
        if playing:
            active_names.append("PLAY")
        if afk:
            active_names.append("AFK")
        if autoclicker:
            active_names.append("CLK")

        if recording:
            label = "REC"
            hex_color = TOKENS.signal_record
        elif playing:
            label = "PLAY+" if afk or autoclicker else "PLAY"
            hex_color = TOKENS.signal_active
        elif afk and autoclicker:
            label = "AFK+CLK"
            hex_color = TOKENS.signal_active
        elif afk:
            label = "AFK: ON"
            hex_color = TOKENS.signal_active
        elif autoclicker:
            label = "CLK: ON"
            hex_color = TOKENS.signal_active
        else:
            label = "IDLE"
            hex_color = TOKENS.ink_muted

        self._active_names = list(active_names)
        tooltip = (
            tr("pulse.active_modules", modules=", ".join(active_names))
            if active_names
            else tr("pulse.no_modules")
        )
        self._apply_telemetry(bool(active_names), hex_color, label, tooltip)

    def _apply_telemetry(self, active: bool, hex_color: str, label: str, tooltip: str) -> None:
        self._active = active
        self._color = QColor(hex_color)
        self._text = label
        if tooltip:
            self.setToolTip(tooltip)
        text_w = self.fontMetrics().horizontalAdvance(label)
        target_w = max(56, min(80, text_w + 26))
        if self.width() != target_w:
            self.setFixedWidth(target_w)
        if active:
            if self._anim.state() != QPropertyAnimation.State.Running:
                self._anim.start()
        else:
            self._anim.stop()
            self._pulse = 0.0
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(self.width(), 20)

    def paintEvent(self, _event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(0.5, 0.5, self.width() - 1.0, self.height() - 1.0)
        bg = QColor(TOKENS.surface_section)
        if self._active:
            border = QColor(self._color)
            border.setAlpha(70)
        else:
            border = QColor(255, 255, 255, 15)
        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(rect, 10.0, 10.0)

        led_size = 6.0
        lx = 7.0
        ly = (self.height() - led_size) / 2.0
        if self._active:
            halo = QColor(self._color)
            halo.setAlpha(int(95 * (1.0 - self._pulse * 0.7)))
            expand = 1.0 + 2.2 * self._pulse
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(halo)
            painter.drawEllipse(
                QRectF(lx - expand, ly - expand, led_size + expand * 2, led_size + expand * 2)
            )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color)
        painter.drawEllipse(QRectF(lx, ly, led_size, led_size))

        painter.setPen(QColor(TOKENS.ink_primary if self._active else TOKENS.ink_secondary))
        painter.setFont(make_mono_font(8, bold=True))
        painter.drawText(
            QRectF(17, 0, self.width() - 21, self.height()),
            Qt.AlignmentFlag.AlignCenter,
            self._text,
        )


class SwipeCarouselWidget(QWidget):
    """Horizontal swipe deck with 240ms OutCubic slide animation and background drag-to-swipe."""

    currentChanged = Signal(int)
    dragProgressChanged = Signal(float)

    _INTERACTIVE_TYPES = (
        QAbstractButton,
        QAbstractSpinBox,
        QLineEdit,
        QComboBox,
        QAbstractItemView,
        QScrollBar,
        QSlider,
        QPlainTextEdit,
        QTextEdit,
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._pages: list[QWidget] = []
        self._current_index = 0
        self._offset = 0.0

        self._tracking_drag = False
        self._dragging = False
        self._press_global_x = 0.0
        self._press_global_y = 0.0
        self._drag_start_x = 0.0
        self._drag_start_offset = 0.0
        self._press_time = 0.0

        self._anim = QPropertyAnimation(self, b"offset", self)
        self._anim.setDuration(TOKENS.dur_swipe)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(self._on_anim_finished)

        self.installEventFilter(self)

    def get_offset(self) -> float:
        return self._offset

    def set_offset(self, value: float) -> None:
        self._offset = float(value)
        self._relayout_pages()
        w = float(self.width())
        if w > 0:
            self.dragProgressChanged.emit(self._offset / w)

    offset = Property(float, get_offset, set_offset)

    def count(self) -> int:
        return len(self._pages)

    def currentIndex(self) -> int:
        return self._current_index

    def current_index(self) -> int:
        return self._current_index

    def widget(self, index: int) -> QWidget | None:
        if 0 <= index < len(self._pages):
            return self._pages[index]
        return None

    def addWidget(self, page: QWidget) -> int:
        idx = len(self._pages)
        page.setParent(self)
        self._pages.append(page)
        self._install_filter_recursive(page)
        if idx == self._current_index:
            page.show()
        else:
            page.hide()
        self._relayout_pages()
        return idx

    def _install_filter_recursive(self, widget: QWidget) -> None:
        widget.installEventFilter(self)
        for child in widget.findChildren(QWidget):
            child.installEventFilter(self)

    def _is_interactive_widget(self, obj: object) -> bool:
        cur = obj if isinstance(obj, QWidget) else None
        while cur is not None and cur is not self:
            if isinstance(cur, self._INTERACTIVE_TYPES):
                return True
            if isinstance(cur, QLabel) and cur.cursor().shape() == Qt.CursorShape.PointingHandCursor:
                return True
            cur = cur.parentWidget()
        return False

    def switch_to(self, next_index: int, animate: bool = True) -> None:
        if not self._pages:
            return
        clamped = max(0, min(len(self._pages) - 1, int(next_index)))
        changed = clamped != self._current_index
        self._current_index = clamped
        target_offset = float(clamped * max(0, self.width()))

        self._anim.stop()
        if not animate or self.width() <= 0:
            self._offset = target_offset
            self._relayout_pages()
            self._sync_page_visibility(show_all=False)
            if self.width() > 0:
                self.dragProgressChanged.emit(float(clamped))
        else:
            self._sync_page_visibility(show_all=True)
            if abs(self._offset - target_offset) < 0.5:
                self._offset = target_offset
                self._relayout_pages()
                self._sync_page_visibility(show_all=False)
                self.dragProgressChanged.emit(float(clamped))
            else:
                self._anim.setStartValue(self._offset)
                self._anim.setEndValue(target_offset)
                self._anim.start()

        if changed:
            self.currentChanged.emit(clamped)

    def setCurrentIndex(self, index: int) -> None:
        self.switch_to(index, animate=True)

    def next_page(self) -> None:
        if self._current_index < len(self._pages) - 1:
            self.switch_to(self._current_index + 1, animate=True)

    def prev_page(self) -> None:
        if self._current_index > 0:
            self.switch_to(self._current_index - 1, animate=True)

    def _on_anim_finished(self) -> None:
        self._sync_page_visibility(show_all=False)
        self.dragProgressChanged.emit(float(self._current_index))

    def _sync_page_visibility(self, show_all: bool) -> None:
        for idx, page in enumerate(self._pages):
            if show_all or idx == self._current_index:
                if not page.isVisible():
                    page.show()
            else:
                if page.isVisible():
                    page.hide()

    def _relayout_pages(self) -> None:
        w = self.width()
        h = self.height()
        if w <= 0 or h <= 0:
            return
        for idx, page in enumerate(self._pages):
            x = int(round(idx * w - self._offset))
            page.setGeometry(x, 0, w, h)

    def resizeEvent(self, event: object) -> None:
        super().resizeEvent(event)  # type: ignore[arg-type]
        if self._anim.state() != QPropertyAnimation.State.Running and not self._dragging:
            self._offset = float(self._current_index * max(0, self.width()))
        self._relayout_pages()

    def eventFilter(self, watched: object, event: QEvent) -> bool:
        etype = event.type()
        if etype == QEvent.Type.ChildAdded:
            child = getattr(event, "child", lambda: None)()
            if isinstance(child, QWidget):
                self._install_filter_recursive(child)
            return False

        if len(self._pages) <= 1 or self.width() <= 0:
            return False

        if etype == QEvent.Type.MouseButtonPress:
            me = event  # type: ignore[assignment]
            if hasattr(me, "button") and me.button() == Qt.MouseButton.LeftButton:
                if not self._is_interactive_widget(watched):
                    gpos = me.globalPosition()
                    self._tracking_drag = True
                    self._dragging = False
                    self._press_global_x = float(gpos.x())
                    self._press_global_y = float(gpos.y())
                    self._press_time = time.monotonic()
            return False

        if etype == QEvent.Type.MouseMove and self._tracking_drag:
            me = event  # type: ignore[assignment]
            if not (me.buttons() & Qt.MouseButton.LeftButton):
                self._tracking_drag = False
                if self._dragging:
                    self._finish_drag(float(me.globalPosition().x()))
                    return True
                return False

            gpos = me.globalPosition()
            cur_x = float(gpos.x())
            cur_y = float(gpos.y())
            dx = cur_x - self._press_global_x
            dy = cur_y - self._press_global_y

            if not self._dragging:
                if abs(dx) > 8.0 and abs(dx) > abs(dy) * 1.15:
                    self._dragging = True
                    self._anim.stop()
                    self._sync_page_visibility(show_all=True)
                    self._drag_start_x = cur_x
                    self._drag_start_offset = self._offset
                    return True
                if abs(dy) > 14.0 and abs(dy) > abs(dx) * 1.3:
                    self._tracking_drag = False
                return False

            max_offset = float((len(self._pages) - 1) * self.width())
            raw_offset = self._drag_start_offset - (cur_x - self._drag_start_x)
            if raw_offset < 0.0:
                raw_offset *= 0.22
            elif raw_offset > max_offset:
                raw_offset = max_offset + (raw_offset - max_offset) * 0.22
            self.set_offset(raw_offset)
            return True

        if etype == QEvent.Type.MouseButtonRelease and self._tracking_drag:
            me = event  # type: ignore[assignment]
            was_dragging = self._dragging
            self._tracking_drag = False
            if was_dragging:
                self._finish_drag(float(me.globalPosition().x()))
                return True

        return False

    def _finish_drag(self, release_x: float) -> None:
        self._dragging = False
        w = float(max(1, self.width()))
        dt = max(0.016, time.monotonic() - self._press_time)
        total_dx = release_x - self._press_global_x
        velocity = total_dx / dt  # px/sec: >0 means dragged right (prev page)

        target = int(round(self._offset / w))
        if abs(velocity) > 320.0:
            if velocity < 0 and self._current_index < len(self._pages) - 1:
                target = self._current_index + 1
            elif velocity > 0 and self._current_index > 0:
                target = self._current_index - 1
        elif abs(total_dx) > w * 0.22:
            if total_dx < 0 and self._current_index < len(self._pages) - 1:
                target = self._current_index + 1
            elif total_dx > 0 and self._current_index > 0:
                target = self._current_index - 1

        target = max(0, min(len(self._pages) - 1, target))
        self.switch_to(target, animate=True)


class PageDotsTrack(QWidget):
    """Interactive pill/dot indicators showing active carousel page and live drag progress."""

    pageClicked = Signal(int)

    def __init__(self, count: int = 4, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._count = max(1, count)
        self._progress = 0.0
        self._hovered_idx = -1
        self.setFixedHeight(20)
        self.setFixedWidth(self._count * 14 + 20)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_progress(self, progress: float) -> None:
        self._progress = max(0.0, min(float(self._count - 1), float(progress)))
        self.update()

    def _item_rects(self) -> list[QRectF]:
        dot_w = 6.0
        pill_w = 18.0
        gap = 7.0
        h = 5.0
        y = (self.height() - h) / 2.0

        weights: list[float] = []
        for idx in range(self._count):
            dist = min(1.0, abs(self._progress - float(idx)))
            weights.append(1.0 - dist)

        widths = [dot_w + (pill_w - dot_w) * w for w in weights]
        total_w = sum(widths) + gap * (self._count - 1)
        x = (self.width() - total_w) / 2.0
        rects: list[QRectF] = []
        for w in widths:
            rects.append(QRectF(x, y, w, h))
            x += w + gap
        return rects

    def mouseMoveEvent(self, event: object) -> None:
        pos = event.position()  # type: ignore[attr-defined]
        hit = -1
        for idx, rect in enumerate(self._item_rects()):
            if rect.adjusted(-3, -6, 3, 6).contains(pos):
                hit = idx
                break
        if hit != self._hovered_idx:
            self._hovered_idx = hit
            self.update()
        super().mouseMoveEvent(event)  # type: ignore[arg-type]

    def leaveEvent(self, event: object) -> None:
        self._hovered_idx = -1
        self.update()
        super().leaveEvent(event)  # type: ignore[arg-type]

    def mousePressEvent(self, event: object) -> None:
        if event.button() == Qt.MouseButton.LeftButton:  # type: ignore[attr-defined]
            pos = event.position()  # type: ignore[attr-defined]
            for idx, rect in enumerate(self._item_rects()):
                if rect.adjusted(-4, -7, 4, 7).contains(pos):
                    self.pageClicked.emit(idx)
                    event.accept()  # type: ignore[attr-defined]
                    return
        super().mousePressEvent(event)  # type: ignore[arg-type]

    def paintEvent(self, _event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        inactive_c = QColor(TOKENS.ink_muted)
        hover_c = QColor(TOKENS.ink_secondary)
        active_c = QColor(TOKENS.ink_primary)

        for idx, rect in enumerate(self._item_rects()):
            weight = max(0.0, 1.0 - min(1.0, abs(self._progress - float(idx))))
            base_c = hover_c if idx == self._hovered_idx else inactive_c
            r = int(base_c.red() + (active_c.red() - base_c.red()) * weight)
            g = int(base_c.green() + (active_c.green() - base_c.green()) * weight)
            b = int(base_c.blue() + (active_c.blue() - base_c.blue()) * weight)
            painter.setBrush(QColor(r, g, b))
            painter.drawRoundedRect(rect, 2.5, 2.5)


class PageIndicatorBar(QFrame):
    """Minimal bottom navigation bar with centered clickable page indicator dots."""

    pageSelected = Signal(int)

    def __init__(self, labels: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("bottomNavBar")
        self.setFixedHeight(28)
        self._labels = list(labels)
        self._current_index = 0

        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 4)
        lay.setSpacing(0)

        lay.addStretch(1)
        self.dots = PageDotsTrack(len(self._labels), self)
        self.dots.pageClicked.connect(self._on_dot_clicked)
        lay.addWidget(self.dots)
        lay.addStretch(1)

    def _on_dot_clicked(self, index: int) -> None:
        self.pageSelected.emit(index)

    def set_current_index(self, index: int) -> None:
        if 0 <= index < len(self._labels):
            self._current_index = index
            self.dots.set_progress(float(index))

    def set_drag_progress(self, progress: float) -> None:
        self.dots.set_progress(progress)

    def set_labels(self, labels: list[str]) -> None:
        self._labels = list(labels)


class HeroAfkCoreButton(QAbstractButton):
    """Minimalist circular Anti-AFK button with smooth inactivity ring and soft active glow."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(172, 172)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._running = False
        self._hovered = False
        self._pressed = False
        self._elapsed_sec = 0.0
        self._max_sec = 1200.0
        self._pulse_progress = 0.0

        self._pulse_anim = QPropertyAnimation(self, b"pulseProgress", self)
        self._pulse_anim.setDuration(TOKENS.dur_pulse)
        self._pulse_anim.setStartValue(0.0)
        self._pulse_anim.setEndValue(1.0)
        self._pulse_anim.setEasingCurve(QEasingCurve.Type.OutQuad)
        language_changed.connect(self.update)

    def get_pulse_progress(self) -> float:
        return self._pulse_progress

    def set_pulse_progress(self, val: float) -> None:
        self._pulse_progress = float(val)
        self.update()

    pulseProgress = Property(float, get_pulse_progress, set_pulse_progress)

    def set_running(self, running: bool) -> None:
        if self._running != running:
            self._running = running
            self.update()

    def set_inactivity(self, elapsed_sec: float, max_sec: float = 1200.0) -> None:
        self._elapsed_sec = max(0.0, float(elapsed_sec))
        self._max_sec = max(1.0, float(max_sec))
        self.update()

    def trigger_pulse(self) -> None:
        self._pulse_anim.stop()
        self._pulse_progress = 0.0
        self._pulse_anim.start()

    def enterEvent(self, event: object) -> None:
        self._hovered = True
        self.update()
        super().enterEvent(event)  # type: ignore[arg-type]

    def leaveEvent(self, event: object) -> None:
        self._hovered = False
        self._pressed = False
        self.update()
        super().leaveEvent(event)  # type: ignore[arg-type]

    def mousePressEvent(self, event: object) -> None:
        if event.button() == Qt.MouseButton.LeftButton:  # type: ignore[attr-defined]
            self._pressed = True
            self.update()
        super().mousePressEvent(event)  # type: ignore[arg-type]

    def mouseReleaseEvent(self, event: object) -> None:
        self._pressed = False
        self.update()
        super().mouseReleaseEvent(event)  # type: ignore[arg-type]

    def _ring_color(self) -> QColor:
        if self._elapsed_sec >= 18 * 60:
            return QColor(TOKENS.signal_record)
        return QColor(TOKENS.signal_active)

    def paintEvent(self, _event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        cx = self.width() / 2.0
        cy = self.height() / 2.0
        ring_r = 66.0
        ring_rect = QRectF(cx - ring_r, cy - ring_r, ring_r * 2.0, ring_r * 2.0)

        # 1. Soft radial glow when active
        if self._running:
            glow_r = 84.0
            grad = QRadialGradient(QPointF(cx, cy), glow_r)
            c0 = QColor(TOKENS.signal_active)
            c0.setAlpha(46 if self._hovered else 36)
            c1 = QColor(TOKENS.signal_active)
            c1.setAlpha(14)
            c2 = QColor(TOKENS.signal_active)
            c2.setAlpha(0)
            grad.setColorAt(0.0, c0)
            grad.setColorAt(0.62, c1)
            grad.setColorAt(1.0, c2)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(grad)
            painter.drawEllipse(QPointF(cx, cy), glow_r, glow_r)

        # 2. Single smooth progress ring track
        track_color = QColor(255, 255, 255, 16)
        track_pen = QPen(track_color, 3.5)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(track_pen)
        painter.drawEllipse(ring_rect)

        # 3. Smooth inactivity progress arc (00:00 / 20:00)
        ratio = max(0.0, min(1.0, self._elapsed_sec / self._max_sec))
        ring_color = self._ring_color()
        if self._running or ratio > 0.005:
            span = -ratio * 360.0
            if self._running and ratio < 0.015:
                span = -6.0
            arc_pen = QPen(ring_color, 3.5)
            arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(arc_pen)
            painter.drawArc(ring_rect, 90 * 16, int(span * 16))

        # 4. Expanding circular action pulse wave
        if self._pulse_anim.state() == QPropertyAnimation.State.Running and self._pulse_progress < 1.0:
            p = self._pulse_progress
            wave_r = 54.0 + p * 26.0
            wave_color = QColor(TOKENS.signal_active if self._running else TOKENS.ink_primary)
            wave_color.setAlpha(int(130 * (1.0 - p)))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(wave_color, 1.8 - 0.8 * p))
            painter.drawEllipse(QPointF(cx, cy), wave_r, wave_r)

        # 5. Clean circular core button
        core_r = 54.0 if not self._pressed else 52.5
        if self._running:
            fill_c = QColor("#172A23" if self._hovered else "#13221D")
            border_c = QColor(TOKENS.signal_active)
            border_c.setAlpha(190 if self._hovered else 130)
            icon_c = QColor(TOKENS.signal_active)
            title_txt = tr("hero.stop") if self._hovered else tr("hero.active")
            sub_txt = tr("hero.click") if self._hovered else tr("hero.sub")
            title_c = QColor(TOKENS.signal_active)
        else:
            if self._pressed:
                fill_c = QColor(TOKENS.surface_pressed)
            elif self._hovered:
                fill_c = QColor(TOKENS.surface_elevated)
            else:
                fill_c = QColor(TOKENS.surface_section)
            border_c = QColor(255, 255, 255, 38 if self._hovered else 16)
            icon_c = QColor(TOKENS.ink_primary if self._hovered else TOKENS.ink_secondary)
            title_txt = tr("hero.start")
            sub_txt = tr("hero.sub")
            title_c = QColor(TOKENS.ink_primary)

        painter.setBrush(fill_c)
        painter.setPen(QPen(border_c, 1.2))
        painter.drawEllipse(QPointF(cx, cy), core_r, core_r)

        # Power / Stop glyph
        gy = cy - 13.0
        painter.setPen(QPen(icon_c, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if self._running and self._hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(icon_c)
            painter.drawRoundedRect(QRectF(cx - 5.5, gy - 5.5, 11.0, 11.0), 2.5, 2.5)
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawArc(QRectF(cx - 8.0, gy - 8.0, 16.0, 16.0), 130 * 16, 280 * 16)
            painter.drawLine(QPointF(cx, gy - 10.5), QPointF(cx, gy - 2.0))

        # Core labels
        painter.setPen(title_c)
        painter.setFont(make_display_font(11, bold=True))
        painter.drawText(
            QRectF(cx - 42.0, cy + 4.0, 84.0, 18.0),
            Qt.AlignmentFlag.AlignCenter,
            title_txt,
        )

        painter.setPen(QColor(TOKENS.ink_secondary))
        painter.setFont(make_mono_font(7, bold=False))
        painter.drawText(
            QRectF(cx - 42.0, cy + 22.0, 84.0, 14.0),
            Qt.AlignmentFlag.AlignCenter,
            sub_txt,
        )


_QT_KEY_NAME_MAP: dict[int, str] = {
    Qt.Key.Key_Escape: "esc",
    Qt.Key.Key_Return: "enter",
    Qt.Key.Key_Enter: "enter",
    Qt.Key.Key_Tab: "tab",
    Qt.Key.Key_Space: "space",
    Qt.Key.Key_Backspace: "backspace",
    Qt.Key.Key_Insert: "insert",
    Qt.Key.Key_Delete: "delete",
    Qt.Key.Key_Home: "home",
    Qt.Key.Key_End: "end",
    Qt.Key.Key_PageUp: "page_up",
    Qt.Key.Key_PageDown: "page_down",
    Qt.Key.Key_Up: "up",
    Qt.Key.Key_Down: "down",
    Qt.Key.Key_Left: "left",
    Qt.Key.Key_Right: "right",
    Qt.Key.Key_CapsLock: "caps_lock",
    Qt.Key.Key_NumLock: "num_lock",
    Qt.Key.Key_ScrollLock: "scroll_lock",
    Qt.Key.Key_Pause: "pause",
    Qt.Key.Key_Print: "print_screen",
    Qt.Key.Key_F1: "f1",
    Qt.Key.Key_F2: "f2",
    Qt.Key.Key_F3: "f3",
    Qt.Key.Key_F4: "f4",
    Qt.Key.Key_F5: "f5",
    Qt.Key.Key_F6: "f6",
    Qt.Key.Key_F7: "f7",
    Qt.Key.Key_F8: "f8",
    Qt.Key.Key_F9: "f9",
    Qt.Key.Key_F10: "f10",
    Qt.Key.Key_F11: "f11",
    Qt.Key.Key_F12: "f12",
}

_MODIFIER_ONLY_KEYS = {
    Qt.Key.Key_Control,
    Qt.Key.Key_Shift,
    Qt.Key.Key_Alt,
    Qt.Key.Key_AltGr,
    Qt.Key.Key_Meta,
    Qt.Key.Key_Super_L,
    Qt.Key.Key_Super_R,
}


def qt_event_to_hotkey(event: QKeyEvent, include_modifiers: bool = True) -> str | None:
    """Convert a QKeyEvent into a normalized hotkey string, or None for modifier-only presses."""
    key = Qt.Key(event.key())
    if key in _MODIFIER_ONLY_KEYS:
        return None

    key_name = _QT_KEY_NAME_MAP.get(key)
    if key_name is None:
        if Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
            key_name = chr(key).lower()
        elif Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
            key_name = chr(key)
        else:
            txt = event.text().strip().lower()
            if len(txt) == 1 and 33 <= ord(txt) <= 126:
                key_name = txt
    if not key_name:
        return None

    if not include_modifiers:
        return key_name

    mods: list[str] = []
    qmods = event.modifiers()
    if qmods & Qt.KeyboardModifier.ControlModifier:
        mods.append("ctrl")
    if qmods & Qt.KeyboardModifier.AltModifier:
        mods.append("alt")
    if qmods & Qt.KeyboardModifier.ShiftModifier:
        mods.append("shift")
    return normalize_hotkey("+".join([*mods, key_name]))


class HotkeyBadgeButton(QPushButton):
    """Clickable hardware keycap badge that captures a new shortcut."""

    captureStarted = Signal()
    captureFinished = Signal(str)
    captureCancelled = Signal()

    def __init__(
        self,
        spec: str = "f6",
        parent: QWidget | None = None,
        single_key: bool = False,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("hotkeyBadge")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._single_key = bool(single_key)
        self._spec = normalize_hotkey(spec) or "f6"
        self._capturing = False
        self.setText(format_hotkey_badge(self._spec))
        self.clicked.connect(self._begin_capture)

    def hotkey(self) -> str:
        return self._spec

    def set_hotkey(self, spec: str) -> None:
        self._spec = normalize_hotkey(spec) or self._spec
        if not self._capturing:
            self.setText(format_hotkey_badge(self._spec))

    def _begin_capture(self) -> None:
        if self._capturing:
            self._cancel_capture()
            return
        self._capturing = True
        self.setProperty("capturing", True)
        refresh_style(self)
        self.setText("KEY...")
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self.grabKeyboard()
        self.captureStarted.emit()

    def _finish_capture(self, new_spec: str) -> None:
        self._end_capture_state()
        self._spec = new_spec
        self.setText(format_hotkey_badge(self._spec))
        self.captureFinished.emit(new_spec)

    def _cancel_capture(self) -> None:
        if not self._capturing:
            return
        self._end_capture_state()
        self.setText(format_hotkey_badge(self._spec))
        self.captureCancelled.emit()

    def _end_capture_state(self) -> None:
        self._capturing = False
        try:
            self.releaseKeyboard()
        except Exception as exc:
            logging.getLogger(__name__).debug("releaseKeyboard failed: %s", exc)
        self.setProperty("capturing", False)
        refresh_style(self)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self._capturing:
            super().keyPressEvent(event)
            return
        event.accept()
        if event.key() == Qt.Key.Key_Escape:
            self._cancel_capture()
            return
        parsed = qt_event_to_hotkey(event, include_modifiers=not self._single_key)
        if parsed is None:
            return
        self._finish_capture(parsed)

    def event(self, event: QEvent) -> bool:
        if getattr(self, "_capturing", False) and event.type() == QEvent.Type.ShortcutOverride:
            event.accept()
            return True
        return super().event(event)

    def focusOutEvent(self, event: object) -> None:
        if self._capturing:
            self._cancel_capture()
        super().focusOutEvent(event)  # type: ignore[arg-type]

    def hideEvent(self, event: object) -> None:
        if self._capturing:
            self._cancel_capture()
        super().hideEvent(event)  # type: ignore[arg-type]


class ToastBanner(QFrame):
    """Non-blocking crisp hardware status banner inside main chassis."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("toastBanner")
        self.hide()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(9, 6, 11, 6)
        layout.setSpacing(8)

        self._dot = QFrame(self)
        self._dot.setFixedSize(6, 6)
        self._dot.setStyleSheet(f"background-color: {TOKENS.ink_primary}; border-radius: 3px; border: none;")
        layout.addWidget(self._dot)

        self._label = QLabel(self)
        self._label.setWordWrap(True)
        self._label.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {TOKENS.ink_primary};")
        layout.addWidget(self._label, 1)

        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(0.0)
        self.setGraphicsEffect(self._effect)

        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(TOKENS.dur_toast)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.finished.connect(self._on_anim_finished)
        self._hiding = False

        from PySide6.QtCore import QTimer

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.dismiss)

    def show_toast(self, message: str, level: str = "info", duration_ms: int = 2700) -> None:
        colors = {
            "info": (TOKENS.ink_primary, TOKENS.border_bevel_hover),
            "success": (TOKENS.signal_active, TOKENS.signal_active),
            "warning": (TOKENS.ink_secondary, TOKENS.border_bevel_hover),
            "error": (TOKENS.signal_record, TOKENS.signal_record),
        }
        dot_color, border_color = colors.get(level, colors["info"])
        self._dot.setStyleSheet(f"background-color: {dot_color}; border-radius: 3px; border: none;")
        self.setStyleSheet(
            f"QFrame#toastBanner {{ background-color: {TOKENS.surface_section}; "
            f"border: 1px solid {border_color}; "
            f"border-radius: {TOKENS.radius_control}px; }}"
        )
        self._label.setText(message)
        self.adjustSize()

        parent = self.parentWidget()
        if parent is not None:
            max_w = max(220, parent.width() - 28)
            self.setMaximumWidth(max_w)
            self.adjustSize()
            x = (parent.width() - self.width()) // 2
            y = parent.height() - self.height() - 42
            self.move(x, y)

        self._hiding = False
        self._hide_timer.stop()
        self.show()
        self.raise_()
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._hide_timer.start(duration_ms)

    def dismiss(self) -> None:
        if not self.isVisible() or self._hiding:
            return
        self._hiding = True
        self._anim.stop()
        self._anim.setStartValue(self._effect.opacity())
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _on_anim_finished(self) -> None:
        if self._hiding:
            self.hide()
            self._hiding = False


class InlineModalOverlay(QFrame):
    """Dark in-window modal overlay replacing OS message boxes and input dialogs."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("scrimOverlay")
        self.setStyleSheet(
            f"#scrimOverlay {{ background-color: {TOKENS.surface_scrim}; border-radius: {TOKENS.radius_window}px; }}"
        )
        self.hide()
        self._on_submit: Callable[[str], None] | None = None
        self._on_confirm: Callable[[], None] | None = None
        self._is_input = False

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame(self)
        card.setObjectName("modalCard")
        card.setFixedWidth(314)
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(14, 12, 14, 12)
        card_lay.setSpacing(10)

        self._title_lbl = QLabel(card)
        self._title_lbl.setFont(make_display_font(10, bold=True))
        self._title_lbl.setStyleSheet(f"color: {TOKENS.ink_primary}; letter-spacing: 0.4px;")
        card_lay.addWidget(self._title_lbl)

        self._desc_lbl = QLabel(card)
        self._desc_lbl.setWordWrap(True)
        self._desc_lbl.setStyleSheet(f"font-size: 11px; color: {TOKENS.ink_secondary};")
        card_lay.addWidget(self._desc_lbl)

        self._input = QLineEdit(card)
        self._input.returnPressed.connect(self._accept)
        card_lay.addWidget(self._input)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)
        btn_row.addStretch(1)

        self._cancel_btn = QPushButton(tr("modal.cancel"), card)
        self._cancel_btn.clicked.connect(self.close_overlay)
        btn_row.addWidget(self._cancel_btn)

        self._ok_btn = QPushButton(tr("modal.confirm"), card)
        self._ok_btn.setObjectName("accentBtn")
        self._ok_btn.clicked.connect(self._accept)
        btn_row.addWidget(self._ok_btn)
        card_lay.addLayout(btn_row)

        outer.addWidget(card)
        language_changed.connect(self.retranslate_ui)

    def retranslate_ui(self, _lang: str | None = None) -> None:
        self._cancel_btn.setText(tr("modal.cancel"))

    def ask_text(
        self,
        title: str,
        prompt: str,
        initial: str = "",
        ok_text: str = "Сохранить",
        on_submit: Callable[[str], None] | None = None,
    ) -> None:
        self._is_input = True
        self._on_submit = on_submit
        self._on_confirm = None
        self._title_lbl.setText(title.upper())
        self._desc_lbl.setText(prompt)
        self._input.setText(initial)
        self._input.show()
        self._ok_btn.setObjectName("accentBtn")
        self._ok_btn.setText(ok_text)
        refresh_style(self._ok_btn)
        self._open()
        self._input.setFocus()
        self._input.selectAll()

    def ask_confirm(
        self,
        title: str,
        message: str,
        ok_text: str = "Удалить",
        danger: bool = True,
        on_confirm: Callable[[], None] | None = None,
    ) -> None:
        self._is_input = False
        self._on_confirm = on_confirm
        self._on_submit = None
        self._title_lbl.setText(title.upper())
        self._desc_lbl.setText(message)
        self._input.hide()
        self._ok_btn.setObjectName("dangerBtn" if danger else "accentBtn")
        self._ok_btn.setText(ok_text)
        refresh_style(self._ok_btn)
        self._open()

    def _open(self) -> None:
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(0, 0, parent.width(), parent.height())
        self.show()
        self.raise_()

    def close_overlay(self) -> None:
        self.hide()
        self._on_submit = None
        self._on_confirm = None

    def _accept(self) -> None:
        if self._is_input:
            cb = self._on_submit
            text = self._input.text().strip()
            self.close_overlay()
            if cb is not None and text:
                cb(text)
        else:
            cb_confirm = self._on_confirm
            self.close_overlay()
            if cb_confirm is not None:
                cb_confirm()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close_overlay()
            event.accept()


class PixelPickerOverlay(QFrame):
    """Floating cursor-tracking preview for picking screen coordinates and RGB color."""

    colorPicked = Signal(int, int, int, int, int)
    cancelled = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setObjectName("pixelPicker")
        self.setStyleSheet(
            f"QFrame#pixelPicker {{ background-color: {TOKENS.surface_hud}; "
            f"border: 1px solid {TOKENS.border_bevel_hover}; border-radius: {TOKENS.radius_control}px; }}"
        )

        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 5, 9, 5)
        lay.setSpacing(8)

        self._swatch = QFrame(self)
        self._swatch.setFixedSize(20, 20)
        self._swatch.setStyleSheet(
            f"background-color: #FFFFFF; border: 1px solid {TOKENS.border_bevel}; border-radius: 1px;"
        )
        lay.addWidget(self._swatch)

        col = QVBoxLayout()
        col.setSpacing(1)
        self._coord_lbl = QLabel("X: 0  Y: 0  |  RGB(0, 0, 0)", self)
        self._coord_lbl.setFont(make_mono_font(9, bold=True))
        self._coord_lbl.setStyleSheet(f"color: {TOKENS.ink_primary};")
        col.addWidget(self._coord_lbl)

        self._hint_lbl = QLabel(tr("picker.hint"), self)
        self._hint_lbl.setStyleSheet(f"font-size: 10px; color: {TOKENS.ink_secondary};")
        col.addWidget(self._hint_lbl)
        lay.addLayout(col)
        language_changed.connect(self.retranslate_ui)

        from PySide6.QtCore import QTimer

        self._timer = QTimer(self)
        self._timer.setInterval(30)
        self._timer.timeout.connect(self._poll)
        self._armed = False
        self._tick_count = 0
        self._cached_client_rect: tuple[int, int, int, int] | None = None

    def retranslate_ui(self, _lang: str | None = None) -> None:
        self._hint_lbl.setText(tr("picker.hint"))

    def start_picking(self) -> None:
        from core import roblox_detector

        self._armed = False
        self._tick_count = 0
        self._cached_client_rect = roblox_detector.get_roblox_client_rect()
        self.adjustSize()
        self.show()
        self.raise_()
        self._timer.start()

    def stop_picking(self) -> None:
        from core import pixel_trigger

        self._timer.stop()
        self.hide()
        pixel_trigger.close_thread_sct()

    def _poll(self) -> None:
        from core import pixel_trigger, roblox_detector, win_input

        lmb_down = bool(win_input.user32.GetAsyncKeyState(0x01) & 0x8000)
        space_down = bool(win_input.user32.GetAsyncKeyState(0x20) & 0x8000)
        enter_down = bool(win_input.user32.GetAsyncKeyState(0x0D) & 0x8000)
        esc_down = bool(win_input.user32.GetAsyncKeyState(0x1B) & 0x8000)

        if not self._armed:
            if not lmb_down and not space_down and not enter_down:
                self._armed = True
            return

        if esc_down:
            self.stop_picking()
            self.cancelled.emit()
            return

        x, y = win_input.get_cursor_pos()
        if self._tick_count % 5 == 0:
            self._cached_client_rect = roblox_detector.get_roblox_client_rect()
        self._tick_count += 1

        try:
            r, g, b = pixel_trigger.get_pixel_rgb(x, y)
        except Exception as exc:
            logging.getLogger(__name__).debug("PixelPicker capture error at (%s, %s): %s", x, y, exc)
            r, g, b = 0, 0, 0

        self._swatch.setStyleSheet(
            f"background-color: rgb({r}, {g}, {b}); border: 1px solid {TOKENS.ink_primary}; border-radius: 1px;"
        )
        rect = self._cached_client_rect
        if rect is not None and roblox_detector.is_point_in_rect(x, y, rect):
            rx, ry = roblox_detector.screen_to_window_rel(x, y, rect)
            coord_txt = f"X: {x}  Y: {y} ({rx * 100:.1f}%, {ry * 100:.1f}% {tr('step.coord_win_tag')})"
        else:
            coord_txt = f"X: {x}  Y: {y}"
        self._coord_lbl.setText(f"{coord_txt}  |  RGB({r}, {g}, {b})")
        self.adjustSize()

        cursor_pos = self._logical_cursor_pos()
        self.move(cursor_pos.x() + 18, cursor_pos.y() + 18)

        if lmb_down or space_down or enter_down:
            self.stop_picking()
            self.colorPicked.emit(x, y, r, g, b)

    @staticmethod
    def _logical_cursor_pos() -> QPoint:
        from PySide6.QtGui import QCursor

        return QCursor.pos()


class ManualStepOverlay(QFrame):
    """In-window overlay for inserting or editing a manual macro step."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("scrimOverlay")
        self.setStyleSheet(
            f"#scrimOverlay {{ background-color: {TOKENS.surface_scrim}; border-radius: {TOKENS.radius_window}px; }}"
        )
        self.hide()
        self._on_submit: Callable[[list[dict[str, object]]], None] | None = None
        self._edit_step_type: str | None = None
        self._picker = PixelPickerOverlay()
        self._picker.colorPicked.connect(self._on_pixel_picked)
        self._picker.cancelled.connect(self._on_picker_cancelled)
        self._snipper = RegionSnipperOverlay()
        self._snipper.regionCaptured.connect(self._on_region_captured)
        self._snipper.regionScaled.connect(self._on_region_scaled)
        self._snipper.cancelled.connect(self._on_snipper_cancelled)
        self._img_template_b64 = ""
        self._img_template_size = [0, 0]
        self._img_scaled_note = ""

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame(self)
        card.setObjectName("modalCard")
        card.setFixedWidth(340)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        self._title_lbl = QLabel(tr("step_dlg.add_title"), card)
        self._title_lbl.setFont(make_display_font(10, bold=True))
        self._title_lbl.setStyleSheet(f"color: {TOKENS.ink_primary}; letter-spacing: 0.5px;")
        lay.addWidget(self._title_lbl)

        self._type_combo = QComboBox(card)
        self._type_combo.addItem(tr("step_dlg.type_wait"), "wait")
        self._type_combo.addItem(tr("step_dlg.type_key"), "key")
        self._type_combo.addItem(tr("step_dlg.type_click"), "click")
        self._type_combo.addItem(tr("step_dlg.type_wait_pixel"), "wait_pixel")
        self._type_combo.addItem(tr("step_dlg.type_click_image"), "click_image")
        self._type_combo.addItem(tr("step_dlg.type_wait_image"), "wait_image")
        self._type_combo.currentIndexChanged.connect(self._on_type_changed)
        lay.addWidget(self._type_combo)

        # Key input (single-key capture badge)
        self._key_row = QWidget(card)
        key_lay = QHBoxLayout(self._key_row)
        key_lay.setContentsMargins(0, 0, 0, 0)
        key_lay.setSpacing(6)
        self._key_lbl = QLabel(tr("step_dlg.key_lbl"), self._key_row)
        self._key_lbl.setObjectName("mutedLabel")
        key_lay.addWidget(self._key_lbl)
        self._key_badge = HotkeyBadgeButton("space", self._key_row, single_key=True)
        self._key_badge.setToolTip(tr("step_dlg.key_tip"))
        key_lay.addWidget(self._key_badge, 1)
        lay.addWidget(self._key_row)

        # Click / mouse input
        self._click_row = QWidget(card)
        click_outer = QVBoxLayout(self._click_row)
        click_outer.setContentsMargins(0, 0, 0, 0)
        click_outer.setSpacing(5)

        click_top = QHBoxLayout()
        click_top.setSpacing(5)
        self._btn_combo = QComboBox(self._click_row)
        self._btn_combo.addItems(["left", "right", "middle", "x1", "x2"])
        click_top.addWidget(self._btn_combo)
        self._click_mode_combo = self._make_coord_mode_combo(self._click_row)
        click_top.addWidget(self._click_mode_combo, 1)
        click_outer.addLayout(click_top)

        click_xy = QHBoxLayout()
        click_xy.setSpacing(5)
        self._x_spin = self._make_abs_spin("X:", self._click_row)
        self._y_spin = self._make_abs_spin("Y:", self._click_row)
        self._rel_x_spin = self._make_rel_spin("X:", self._click_row)
        self._rel_y_spin = self._make_rel_spin("Y:", self._click_row)
        click_xy.addWidget(self._x_spin, 1)
        click_xy.addWidget(self._y_spin, 1)
        click_xy.addWidget(self._rel_x_spin, 1)
        click_xy.addWidget(self._rel_y_spin, 1)
        click_outer.addLayout(click_xy)
        self._click_mode_combo.currentIndexChanged.connect(
            lambda: self._on_coord_mode_changed(
                self._click_mode_combo,
                self._x_spin,
                self._y_spin,
                self._rel_x_spin,
                self._rel_y_spin,
                convert=True,
            )
        )
        lay.addWidget(self._click_row)

        # Wait Pixel input
        self._pixel_box = QWidget(card)
        px_lay = QVBoxLayout(self._pixel_box)
        px_lay.setContentsMargins(0, 0, 0, 0)
        px_lay.setSpacing(6)

        pick_row = QHBoxLayout()
        pick_row.setSpacing(6)
        self._pick_btn = QPushButton(tr("step_dlg.pick_btn"), self._pixel_box)
        self._pick_btn.setObjectName("accentBtn")
        self._pick_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pick_btn.clicked.connect(self._start_pixel_picker)
        pick_row.addWidget(self._pick_btn, 1)

        self._px_swatch = QFrame(self._pixel_box)
        self._px_swatch.setFixedSize(26, 26)
        self._px_swatch.setStyleSheet(
            f"background-color: #FFFFFF; border: 1px solid {TOKENS.border_bevel}; border-radius: {TOKENS.radius_control}px;"
        )
        pick_row.addWidget(self._px_swatch)
        px_lay.addLayout(pick_row)

        self._px_mode_combo = self._make_coord_mode_combo(self._pixel_box)
        px_lay.addWidget(self._px_mode_combo)

        xy_row = QHBoxLayout()
        xy_row.setSpacing(5)
        self._px_x_spin = self._make_abs_spin("X:", self._pixel_box)
        self._px_y_spin = self._make_abs_spin("Y:", self._pixel_box)
        self._px_rel_x_spin = self._make_rel_spin("X:", self._pixel_box)
        self._px_rel_y_spin = self._make_rel_spin("Y:", self._pixel_box)
        xy_row.addWidget(self._px_x_spin, 1)
        xy_row.addWidget(self._px_y_spin, 1)
        xy_row.addWidget(self._px_rel_x_spin, 1)
        xy_row.addWidget(self._px_rel_y_spin, 1)
        px_lay.addLayout(xy_row)
        self._px_mode_combo.currentIndexChanged.connect(
            lambda: self._on_coord_mode_changed(
                self._px_mode_combo,
                self._px_x_spin,
                self._px_y_spin,
                self._px_rel_x_spin,
                self._px_rel_y_spin,
                convert=True,
            )
        )

        rgb_row = QHBoxLayout()
        rgb_row.setSpacing(4)
        self._px_r_spin = QSpinBox(self._pixel_box)
        self._px_r_spin.setRange(0, 255)
        self._px_r_spin.setPrefix("R:")
        self._px_r_spin.setValue(255)
        self._px_r_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._px_r_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._px_r_spin.valueChanged.connect(self._refresh_pixel_swatch)
        rgb_row.addWidget(self._px_r_spin, 1)

        self._px_g_spin = QSpinBox(self._pixel_box)
        self._px_g_spin.setRange(0, 255)
        self._px_g_spin.setPrefix("G:")
        self._px_g_spin.setValue(255)
        self._px_g_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._px_g_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._px_g_spin.valueChanged.connect(self._refresh_pixel_swatch)
        rgb_row.addWidget(self._px_g_spin, 1)

        self._px_b_spin = QSpinBox(self._pixel_box)
        self._px_b_spin.setRange(0, 255)
        self._px_b_spin.setPrefix("B:")
        self._px_b_spin.setValue(255)
        self._px_b_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._px_b_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._px_b_spin.valueChanged.connect(self._refresh_pixel_swatch)
        rgb_row.addWidget(self._px_b_spin, 1)
        px_lay.addLayout(rgb_row)

        cond_row = QHBoxLayout()
        cond_row.setSpacing(5)
        self._px_cond_combo = QComboBox(self._pixel_box)
        self._px_cond_combo.addItem(tr("step_dlg.cond_match"), "match")
        self._px_cond_combo.addItem(tr("step_dlg.cond_mismatch"), "mismatch")
        cond_row.addWidget(self._px_cond_combo, 1)

        self._px_tol_spin = QSpinBox(self._pixel_box)
        self._px_tol_spin.setRange(0, 50)
        self._px_tol_spin.setValue(15)
        self._px_tol_spin.setPrefix("±")
        self._px_tol_spin.setFixedWidth(64)
        self._px_tol_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._px_tol_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cond_row.addWidget(self._px_tol_spin)
        px_lay.addLayout(cond_row)

        tout_row = QHBoxLayout()
        tout_row.setSpacing(5)
        self._px_timeout_spin = QDoubleSpinBox(self._pixel_box)
        self._px_timeout_spin.setRange(0.0, 3600.0)
        self._px_timeout_spin.setDecimals(1)
        self._px_timeout_spin.setValue(10.0)
        self._px_timeout_spin.setSuffix(tr("afk.sec_suffix"))
        self._px_timeout_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._px_timeout_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tout_row.addWidget(self._px_timeout_spin, 1)

        self._px_ontimeout_combo = QComboBox(self._pixel_box)
        self._px_ontimeout_combo.addItem(tr("step_dlg.timeout_continue"), "continue")
        self._px_ontimeout_combo.addItem(tr("step_dlg.timeout_stop"), "stop")
        tout_row.addWidget(self._px_ontimeout_combo, 1)
        px_lay.addLayout(tout_row)

        lay.addWidget(self._pixel_box)

        # Image template input (click_image / wait_image)
        self._image_box = QWidget(card)
        img_lay = QVBoxLayout(self._image_box)
        img_lay.setContentsMargins(0, 0, 0, 0)
        img_lay.setSpacing(6)

        img_top = QHBoxLayout()
        img_top.setSpacing(8)

        self._img_preview = QLabel(self._image_box)
        self._img_preview.setFixedSize(72, 52)
        self._img_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img_preview.setStyleSheet(
            f"background-color: {TOKENS.surface_recessed}; "
            f"border: 1px solid {TOKENS.border_bevel}; "
            f"border-radius: {TOKENS.radius_control}px; color: {TOKENS.ink_muted};"
        )
        img_top.addWidget(self._img_preview)

        img_ctrl_col = QVBoxLayout()
        img_ctrl_col.setSpacing(4)
        self._img_snip_btn = QPushButton(tr("step_dlg.snip_btn"), self._image_box)
        self._img_snip_btn.setObjectName("accentBtn")
        self._img_snip_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._img_snip_btn.clicked.connect(self._start_region_snipper)
        img_ctrl_col.addWidget(self._img_snip_btn)

        self._img_info_lbl = QLabel(tr("step_dlg.img_empty"), self._image_box)
        self._img_info_lbl.setFont(make_mono_font(8, bold=False))
        self._img_info_lbl.setStyleSheet(f"color: {TOKENS.ink_secondary};")
        img_ctrl_col.addWidget(self._img_info_lbl)
        img_top.addLayout(img_ctrl_col, 1)
        img_lay.addLayout(img_top)

        thr_row = QHBoxLayout()
        thr_row.setSpacing(6)
        self._img_thr_lbl = QLabel(tr("step_dlg.img_threshold_lbl"), self._image_box)
        self._img_thr_lbl.setObjectName("mutedLabel")
        thr_row.addWidget(self._img_thr_lbl)

        self._img_thr_slider = QSlider(Qt.Orientation.Horizontal, self._image_box)
        self._img_thr_slider.setRange(50, 100)
        self._img_thr_slider.setValue(85)
        self._img_thr_slider.setToolTip(tr("step_dlg.img_threshold_tip"))
        thr_row.addWidget(self._img_thr_slider, 1)

        self._img_thr_spin = QSpinBox(self._image_box)
        self._img_thr_spin.setRange(50, 100)
        self._img_thr_spin.setValue(85)
        self._img_thr_spin.setSuffix("%")
        self._img_thr_spin.setFixedWidth(54)
        self._img_thr_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._img_thr_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img_thr_spin.setToolTip(tr("step_dlg.img_threshold_tip"))
        thr_row.addWidget(self._img_thr_spin)
        self._img_thr_slider.valueChanged.connect(self._img_thr_spin.setValue)
        self._img_thr_spin.valueChanged.connect(self._img_thr_slider.setValue)
        img_lay.addLayout(thr_row)

        img_tout_row = QHBoxLayout()
        img_tout_row.setSpacing(6)
        self._img_timeout_lbl = QLabel(tr("step_dlg.img_timeout_lbl"), self._image_box)
        self._img_timeout_lbl.setObjectName("mutedLabel")
        img_tout_row.addWidget(self._img_timeout_lbl)

        self._img_timeout_spin = QDoubleSpinBox(self._image_box)
        self._img_timeout_spin.setRange(0.5, 300.0)
        self._img_timeout_spin.setDecimals(1)
        self._img_timeout_spin.setSingleStep(0.5)
        self._img_timeout_spin.setValue(10.0)
        self._img_timeout_spin.setSuffix(tr("afk.sec_suffix"))
        self._img_timeout_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._img_timeout_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img_timeout_spin.setToolTip(tr("step_dlg.img_timeout_tip"))
        img_tout_row.addWidget(self._img_timeout_spin, 1)
        img_lay.addLayout(img_tout_row)

        self._click_img_opts = QWidget(self._image_box)
        click_img_lay = QVBoxLayout(self._click_img_opts)
        click_img_lay.setContentsMargins(0, 0, 0, 0)
        click_img_lay.setSpacing(6)

        img_act_row = QHBoxLayout()
        img_act_row.setSpacing(6)
        self._img_action_lbl = QLabel(tr("step_dlg.img_action_lbl"), self._click_img_opts)
        self._img_action_lbl.setObjectName("mutedLabel")
        img_act_row.addWidget(self._img_action_lbl)

        self._img_action_combo = QComboBox(self._click_img_opts)
        self._img_action_combo.addItem(tr("step_dlg.img_action_click"), "click")
        self._img_action_combo.addItem(tr("step_dlg.img_action_key"), "key")
        self._img_action_combo.currentIndexChanged.connect(self._on_img_action_changed)
        img_act_row.addWidget(self._img_action_combo, 1)

        self._img_key_badge = HotkeyBadgeButton("e", self._click_img_opts, single_key=True)
        self._img_key_badge.setFixedWidth(74)
        self._img_key_badge.setToolTip(tr("step_dlg.img_key_tip"))
        self._img_key_badge.setVisible(False)
        img_act_row.addWidget(self._img_key_badge)
        click_img_lay.addLayout(img_act_row)

        img_fast_row = QHBoxLayout()
        img_fast_row.setSpacing(6)
        self._img_fast_switch = AnimatedToggleSwitch(self._click_img_opts, checked=False, width=30, height=17)
        self._img_fast_switch.setToolTip(tr("step_dlg.img_fast_tip"))
        img_fast_row.addWidget(self._img_fast_switch)

        self._img_fast_lbl = QLabel(tr("step_dlg.img_fast_lbl"), self._click_img_opts)
        self._img_fast_lbl.setObjectName("mutedLabel")
        self._img_fast_lbl.setToolTip(tr("step_dlg.img_fast_tip"))
        img_fast_row.addWidget(self._img_fast_lbl)
        img_fast_row.addStretch(1)
        click_img_lay.addLayout(img_fast_row)

        img_lay.addWidget(self._click_img_opts)

        lay.addWidget(self._image_box)

        # Delay input
        delay_row = QHBoxLayout()
        delay_row.setSpacing(6)
        self._delay_lbl = QLabel(tr("step_dlg.delay_lbl"), card)
        self._delay_lbl.setObjectName("mutedLabel")
        delay_row.addWidget(self._delay_lbl)
        self._delay_spin = QDoubleSpinBox(card)
        self._delay_spin.setRange(0.0, 3600.0)
        self._delay_spin.setDecimals(3)
        self._delay_spin.setSingleStep(0.1)
        self._delay_spin.setValue(0.25)
        self._delay_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._delay_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        delay_row.addWidget(self._delay_spin, 1)
        lay.addLayout(delay_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)
        btn_row.addStretch(1)
        self._cancel_btn = QPushButton(tr("modal.cancel"), card)
        self._cancel_btn.clicked.connect(self.close_overlay)
        btn_row.addWidget(self._cancel_btn)
        self._ok_btn = QPushButton(tr("modal.add"), card)
        self._ok_btn.setObjectName("accentBtn")
        self._ok_btn.clicked.connect(self._accept)
        btn_row.addWidget(self._ok_btn)
        lay.addLayout(btn_row)

        outer.addWidget(card)
        self._on_type_changed()
        language_changed.connect(self.retranslate_ui)

    def retranslate_ui(self, _lang: str | None = None) -> None:
        is_edit = self._edit_step_type is not None
        self._title_lbl.setText(tr("step_dlg.edit_title") if is_edit else tr("step_dlg.add_title"))
        self._ok_btn.setText(tr("modal.save") if is_edit else tr("modal.add"))
        with (
            QSignalBlocker(self._type_combo),
            QSignalBlocker(self._click_mode_combo),
            QSignalBlocker(self._px_mode_combo),
            QSignalBlocker(self._px_cond_combo),
            QSignalBlocker(self._px_ontimeout_combo),
            QSignalBlocker(self._px_timeout_spin),
            QSignalBlocker(self._img_timeout_spin),
            QSignalBlocker(self._img_action_combo),
        ):
            self._type_combo.setItemText(0, tr("step_dlg.type_wait"))
            self._type_combo.setItemText(1, tr("step_dlg.type_key"))
            self._type_combo.setItemText(2, tr("step_dlg.type_click"))
            self._type_combo.setItemText(3, tr("step_dlg.type_wait_pixel"))
            self._type_combo.setItemText(4, tr("step_dlg.type_click_image"))
            self._type_combo.setItemText(5, tr("step_dlg.type_wait_image"))
            for combo in (self._click_mode_combo, self._px_mode_combo):
                combo.setItemText(0, tr("step_dlg.coord_screen"))
                combo.setItemText(1, tr("step_dlg.coord_window"))
                combo.setToolTip(tr("step_dlg.coord_mode_tip"))
            self._px_cond_combo.setItemText(0, tr("step_dlg.cond_match"))
            self._px_cond_combo.setItemText(1, tr("step_dlg.cond_mismatch"))
            self._px_timeout_spin.setSuffix(tr("afk.sec_suffix"))
            self._px_ontimeout_combo.setItemText(0, tr("step_dlg.timeout_continue"))
            self._px_ontimeout_combo.setItemText(1, tr("step_dlg.timeout_stop"))
            self._img_timeout_spin.setSuffix(tr("afk.sec_suffix"))
            self._img_action_combo.setItemText(0, tr("step_dlg.img_action_click"))
            self._img_action_combo.setItemText(1, tr("step_dlg.img_action_key"))
        self._key_lbl.setText(tr("step_dlg.key_lbl"))
        self._key_badge.setToolTip(tr("step_dlg.key_tip"))
        self._pick_btn.setText(tr("step_dlg.pick_btn"))
        self._img_snip_btn.setText(
            tr("step_dlg.snip_again_btn") if self._img_template_b64 else tr("step_dlg.snip_btn")
        )
        self._img_thr_lbl.setText(tr("step_dlg.img_threshold_lbl"))
        self._img_thr_slider.setToolTip(tr("step_dlg.img_threshold_tip"))
        self._img_thr_spin.setToolTip(tr("step_dlg.img_threshold_tip"))
        self._img_timeout_lbl.setText(tr("step_dlg.img_timeout_lbl"))
        self._img_timeout_spin.setToolTip(tr("step_dlg.img_timeout_tip"))
        self._img_action_lbl.setText(tr("step_dlg.img_action_lbl"))
        self._img_key_badge.setToolTip(tr("step_dlg.img_key_tip"))
        self._img_fast_lbl.setText(tr("step_dlg.img_fast_lbl"))
        self._img_fast_lbl.setToolTip(tr("step_dlg.img_fast_tip"))
        self._img_fast_switch.setToolTip(tr("step_dlg.img_fast_tip"))
        if not self._img_template_b64:
            self._img_info_lbl.setText(tr("step_dlg.img_empty"))
        elif self._img_scaled_note:
            self._img_info_lbl.setText(self._img_scaled_note)
        else:
            w, h = self._img_template_size
            self._img_info_lbl.setText(tr("step_dlg.img_size_info", w=w, h=h))
        self._delay_lbl.setText(tr("step_dlg.delay_lbl"))
        self._cancel_btn.setText(tr("modal.cancel"))

    @staticmethod
    def _make_coord_mode_combo(parent: QWidget) -> QComboBox:
        from core.roblox_detector import COORD_MODE_SCREEN_ABS, COORD_MODE_WINDOW_REL

        combo = QComboBox(parent)
        combo.addItem(tr("step_dlg.coord_screen"), COORD_MODE_SCREEN_ABS)
        combo.addItem(tr("step_dlg.coord_window"), COORD_MODE_WINDOW_REL)
        combo.setToolTip(tr("step_dlg.coord_mode_tip"))
        return combo

    @staticmethod
    def _make_abs_spin(prefix: str, parent: QWidget) -> QSpinBox:
        spin = QSpinBox(parent)
        spin.setRange(-10000, 10000)
        spin.setPrefix(prefix)
        spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return spin

    @staticmethod
    def _make_rel_spin(prefix: str, parent: QWidget) -> QDoubleSpinBox:
        spin = QDoubleSpinBox(parent)
        spin.setRange(0.0, 100.0)
        spin.setDecimals(3)
        spin.setSingleStep(0.5)
        spin.setPrefix(prefix)
        spin.setSuffix("%")
        spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        spin.hide()
        return spin

    @staticmethod
    def _on_coord_mode_changed(
        mode_combo: QComboBox,
        x_spin: QSpinBox,
        y_spin: QSpinBox,
        rel_x_spin: QDoubleSpinBox,
        rel_y_spin: QDoubleSpinBox,
        *,
        convert: bool,
    ) -> None:
        from core import roblox_detector

        is_rel = mode_combo.currentData() == roblox_detector.COORD_MODE_WINDOW_REL
        x_spin.setVisible(not is_rel)
        y_spin.setVisible(not is_rel)
        rel_x_spin.setVisible(is_rel)
        rel_y_spin.setVisible(is_rel)
        if not convert:
            return
        client_rect = roblox_detector.get_roblox_client_rect()
        if client_rect is None:
            return
        if is_rel:
            rx, ry = roblox_detector.screen_to_window_rel(x_spin.value(), y_spin.value(), client_rect)
            rel_x_spin.setValue(rx * 100.0)
            rel_y_spin.setValue(ry * 100.0)
        else:
            px, py = roblox_detector.window_rel_to_screen(
                rel_x_spin.value() / 100.0,
                rel_y_spin.value() / 100.0,
                client_rect,
            )
            x_spin.setValue(px)
            y_spin.setValue(py)

    @staticmethod
    def _populate_coord_widgets(
        step: dict[str, object],
        mode_combo: QComboBox,
        x_spin: QSpinBox,
        y_spin: QSpinBox,
        rel_x_spin: QDoubleSpinBox,
        rel_y_spin: QDoubleSpinBox,
    ) -> None:
        from core import roblox_detector

        mode = roblox_detector.get_step_coord_mode(step)  # type: ignore[arg-type]
        x_spin.setValue(int(step.get("x", 0) or 0))
        y_spin.setValue(int(step.get("y", 0) or 0))
        if mode == roblox_detector.COORD_MODE_WINDOW_REL:
            rel_x_spin.setValue(float(step.get("rel_x", 0.0) or 0.0) * 100.0)
            rel_y_spin.setValue(float(step.get("rel_y", 0.0) or 0.0) * 100.0)
        else:
            rel_x_spin.setValue(0.0)
            rel_y_spin.setValue(0.0)
        with QSignalBlocker(mode_combo):
            idx = mode_combo.findData(mode)
            mode_combo.setCurrentIndex(max(0, idx))
        ManualStepOverlay._on_coord_mode_changed(
            mode_combo, x_spin, y_spin, rel_x_spin, rel_y_spin, convert=False
        )

    @staticmethod
    def _collect_coord_fields(
        mode_combo: QComboBox,
        x_spin: QSpinBox,
        y_spin: QSpinBox,
        rel_x_spin: QDoubleSpinBox,
        rel_y_spin: QDoubleSpinBox,
    ) -> dict[str, object]:
        from core import roblox_detector

        if mode_combo.currentData() == roblox_detector.COORD_MODE_WINDOW_REL:
            rel_x = round(max(0.0, min(1.0, rel_x_spin.value() / 100.0)), 5)
            rel_y = round(max(0.0, min(1.0, rel_y_spin.value() / 100.0)), 5)
            client_rect = roblox_detector.get_roblox_client_rect()
            if client_rect is not None:
                fx, fy = roblox_detector.window_rel_to_screen(rel_x, rel_y, client_rect)
            else:
                fx, fy = int(x_spin.value()), int(y_spin.value())
            return {
                "coord_mode": roblox_detector.COORD_MODE_WINDOW_REL,
                "rel_x": rel_x,
                "rel_y": rel_y,
                "x": fx,
                "y": fy,
            }
        return {
            "coord_mode": roblox_detector.COORD_MODE_SCREEN_ABS,
            "x": int(x_spin.value()),
            "y": int(y_spin.value()),
        }

    def _on_type_changed(self) -> None:
        kind = self._type_combo.currentData()
        self._key_row.setVisible(kind == "key")
        self._click_row.setVisible(kind == "click")
        self._pixel_box.setVisible(kind == "wait_pixel")
        self._image_box.setVisible(kind in ("click_image", "wait_image"))
        self._click_img_opts.setVisible(kind == "click_image")

    def _on_img_action_changed(self) -> None:
        self._img_key_badge.setVisible(self._img_action_combo.currentData() == "key")

    def _set_image_preview(self, image: QImage | None, *, scaled_note: str = "") -> None:
        from core import vision

        self._img_scaled_note = scaled_note
        if image is None or image.isNull():
            self._img_template_b64 = ""
            self._img_template_size = [0, 0]
            self._img_preview.clear()
            self._img_preview.setText("—")
            self._img_info_lbl.setStyleSheet(f"color: {TOKENS.ink_secondary};")
            self._img_info_lbl.setText(tr("step_dlg.img_empty"))
            self._img_snip_btn.setText(tr("step_dlg.snip_btn"))
            return

        self._img_template_b64 = vision.qimage_to_base64(image, max_size=vision.MAX_TEMPLATE_SIZE)
        self._img_template_size = [image.width(), image.height()]
        pix = QPixmap.fromImage(image).scaled(
            self._img_preview.width() - 4,
            self._img_preview.height() - 4,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._img_preview.setText("")
        self._img_preview.setPixmap(pix)
        self._img_info_lbl.setStyleSheet(
            f"color: {'#F59E0B' if scaled_note else TOKENS.signal_active};"
        )
        self._img_info_lbl.setText(
            scaled_note or tr("step_dlg.img_size_info", w=image.width(), h=image.height())
        )
        self._img_snip_btn.setText(tr("step_dlg.snip_again_btn"))

    def _start_region_snipper(self) -> None:
        self._img_scaled_note = ""
        win = self.window()
        if win is not None and win.isVisible():
            win.showMinimized()
            QTimer.singleShot(160, self._snipper.start_snipping)
        else:
            self._snipper.start_snipping()

    def _on_region_scaled(self, orig_w: int, orig_h: int, new_w: int, new_h: int) -> None:
        self._img_scaled_note = tr(
            "step_dlg.img_scaled_warn", w=new_w, h=new_h, ow=orig_w, oh=orig_h
        )

    def _on_region_captured(self, image: QImage) -> None:
        self._set_image_preview(image, scaled_note=self._img_scaled_note)
        win = self.window()
        if win is not None:
            win.showNormal()
            win.activateWindow()
            win.raise_()

    def _on_snipper_cancelled(self) -> None:
        win = self.window()
        if win is not None:
            win.showNormal()
            win.activateWindow()
            win.raise_()

    def _refresh_pixel_swatch(self) -> None:
        r = self._px_r_spin.value()
        g = self._px_g_spin.value()
        b = self._px_b_spin.value()
        self._px_swatch.setStyleSheet(
            f"background-color: rgb({r}, {g}, {b}); border: 1px solid {TOKENS.border_bevel}; "
            f"border-radius: {TOKENS.radius_control}px;"
        )

    def _start_pixel_picker(self) -> None:
        win = self.window()
        if win is not None:
            win.showMinimized()
        self._picker.start_picking()

    def _on_pixel_picked(self, x: int, y: int, r: int, g: int, b: int) -> None:
        from core import roblox_detector

        encoded = roblox_detector.encode_point_for_step(x, y, roblox_detector.get_roblox_client_rect())
        self._populate_coord_widgets(
            encoded,
            self._px_mode_combo,
            self._px_x_spin,
            self._px_y_spin,
            self._px_rel_x_spin,
            self._px_rel_y_spin,
        )
        self._px_r_spin.setValue(r)
        self._px_g_spin.setValue(g)
        self._px_b_spin.setValue(b)
        self._refresh_pixel_swatch()
        win = self.window()
        if win is not None:
            win.showNormal()
            win.activateWindow()
            win.raise_()

    def _on_picker_cancelled(self) -> None:
        win = self.window()
        if win is not None:
            win.showNormal()
            win.activateWindow()
            win.raise_()

    def open_dialog(self, on_submit: Callable[[list[dict[str, object]]], None]) -> None:
        from core.roblox_detector import COORD_MODE_SCREEN_ABS

        self._edit_step_type = None
        self._title_lbl.setText(tr("step_dlg.add_title"))
        self._ok_btn.setText(tr("modal.add"))
        self._type_combo.setEnabled(True)
        self._btn_combo.setEnabled(True)
        self._set_image_preview(None)
        self._img_thr_spin.setValue(85)
        self._img_timeout_spin.setValue(10.0)
        self._img_action_combo.setCurrentIndex(0)
        self._img_key_badge.set_hotkey("e")
        self._img_fast_switch.setChecked(False)
        self._on_img_action_changed()
        self._populate_coord_widgets(
            {"coord_mode": COORD_MODE_SCREEN_ABS, "x": 0, "y": 0},
            self._click_mode_combo,
            self._x_spin,
            self._y_spin,
            self._rel_x_spin,
            self._rel_y_spin,
        )
        self._populate_coord_widgets(
            {"coord_mode": COORD_MODE_SCREEN_ABS, "x": 0, "y": 0},
            self._px_mode_combo,
            self._px_x_spin,
            self._px_y_spin,
            self._px_rel_x_spin,
            self._px_rel_y_spin,
        )
        self._on_submit = on_submit
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(0, 0, parent.width(), parent.height())
        self.show()
        self.raise_()

    def open_image_dialog(
        self,
        on_submit: Callable[[list[dict[str, object]]], None],
        *,
        kind: str = "click_image",
        start_snipper: bool = True,
    ) -> None:
        """Open overlay pre-selected for image template step and optionally launch snipper."""
        self.open_dialog(on_submit)
        idx = self._type_combo.findData(kind)
        self._type_combo.setCurrentIndex(max(0, idx))
        self._delay_spin.setValue(0.0)
        self._on_type_changed()
        if start_snipper:
            self._start_region_snipper()

    def open_edit_dialog(
        self,
        step: dict[str, object],
        on_submit: Callable[[list[dict[str, object]]], None],
    ) -> None:
        """Open overlay pre-populated with an existing step for editing."""
        stype = str(step.get("type", "wait"))
        self._edit_step_type = stype
        self._title_lbl.setText(tr("step_dlg.edit_title"))
        self._ok_btn.setText(tr("modal.save"))
        self._type_combo.setEnabled(False)
        try:
            delay_val = max(0.0, float(step.get("delay") if step.get("delay") is not None else 0.0))
        except (TypeError, ValueError):
            delay_val = 0.0
        self._delay_spin.setValue(delay_val)

        if stype in ("key_down", "key_up"):
            idx = self._type_combo.findData("key")
            self._type_combo.setCurrentIndex(max(0, idx))
            self._key_badge.set_hotkey(str(step.get("key") or "space"))
        elif stype in ("mouse_down", "mouse_up", "mouse_move"):
            idx = self._type_combo.findData("click")
            self._type_combo.setCurrentIndex(max(0, idx))
            btn = str(step.get("button", "left"))
            if stype == "mouse_move":
                self._btn_combo.setEnabled(False)
            else:
                self._btn_combo.setEnabled(True)
                b_idx = self._btn_combo.findText(btn)
                if b_idx >= 0:
                    self._btn_combo.setCurrentIndex(b_idx)
            self._populate_coord_widgets(
                step,
                self._click_mode_combo,
                self._x_spin,
                self._y_spin,
                self._rel_x_spin,
                self._rel_y_spin,
            )
        elif stype == "wait_pixel":
            idx = self._type_combo.findData("wait_pixel")
            self._type_combo.setCurrentIndex(max(0, idx))
            self._populate_coord_widgets(
                step,
                self._px_mode_combo,
                self._px_x_spin,
                self._px_y_spin,
                self._px_rel_x_spin,
                self._px_rel_y_spin,
            )
            rgb = step.get("rgb") or [255, 255, 255]
            if isinstance(rgb, (list, tuple)) and len(rgb) >= 3:
                try:
                    self._px_r_spin.setValue(max(0, min(255, int(rgb[0]))))
                    self._px_g_spin.setValue(max(0, min(255, int(rgb[1]))))
                    self._px_b_spin.setValue(max(0, min(255, int(rgb[2]))))
                except (TypeError, ValueError):
                    self._px_r_spin.setValue(255)
                    self._px_g_spin.setValue(255)
                    self._px_b_spin.setValue(255)
                self._refresh_pixel_swatch()
            try:
                tol_val = int(step.get("tolerance") if step.get("tolerance") is not None else 15)
            except (TypeError, ValueError):
                tol_val = 15
            self._px_tol_spin.setValue(max(0, min(50, tol_val)))
            cond_idx = self._px_cond_combo.findData(str(step.get("condition", "match")))
            if cond_idx >= 0:
                self._px_cond_combo.setCurrentIndex(cond_idx)
            try:
                px_tout = float(step.get("timeout_sec") if step.get("timeout_sec") is not None else 10.0)
            except (TypeError, ValueError):
                px_tout = 10.0
            self._px_timeout_spin.setValue(max(0.5, min(300.0, px_tout)))
            tout_idx = self._px_ontimeout_combo.findData(str(step.get("on_timeout", "continue")))
            if tout_idx >= 0:
                self._px_ontimeout_combo.setCurrentIndex(tout_idx)
        elif stype in ("click_image", "wait_image"):
            from core import vision

            idx = self._type_combo.findData(stype)
            self._type_combo.setCurrentIndex(max(0, idx))
            try:
                thr_val = float(step.get("threshold") if step.get("threshold") is not None else 0.85)
            except (TypeError, ValueError):
                thr_val = 0.85
            try:
                img_tout = float(step.get("timeout_sec") if step.get("timeout_sec") is not None else 10.0)
            except (TypeError, ValueError):
                img_tout = 10.0
            self._img_thr_spin.setValue(max(50, min(100, int(round(thr_val * 100.0)))))
            self._img_timeout_spin.setValue(max(0.5, min(300.0, img_tout)))
            if stype == "click_image":
                act = str(step.get("action_type") or "click").strip().lower()
                act_idx = self._img_action_combo.findData(act if act in ("click", "key") else "click")
                self._img_action_combo.setCurrentIndex(max(0, act_idx))
                self._img_key_badge.set_hotkey(str(step.get("key_name") or "").strip().lower() or "e")
                self._img_fast_switch.setChecked(bool(step.get("fast_mode", False)))
            else:
                self._img_action_combo.setCurrentIndex(0)
                self._img_key_badge.set_hotkey("e")
                self._img_fast_switch.setChecked(False)
            self._on_img_action_changed()
            b64 = str(step.get("template_b64") or "")
            if b64:
                try:
                    self._set_image_preview(vision.base64_to_qimage(b64))
                except Exception as exc:
                    logging.getLogger(__name__).debug("Failed to decode image preview: %s", exc)
                    self._set_image_preview(None)
            else:
                self._set_image_preview(None)
        else:
            idx = self._type_combo.findData("wait")
            self._type_combo.setCurrentIndex(max(0, idx))

        self._on_type_changed()
        self._on_submit = on_submit
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(0, 0, parent.width(), parent.height())
        self.show()
        self.raise_()

    def close_overlay(self) -> None:
        self._picker.stop_picking()
        self._snipper.stop_snipping()
        self.hide()
        self._on_submit = None
        self._edit_step_type = None

    def _accept(self) -> None:
        kind = self._type_combo.currentData()
        delay = round(float(self._delay_spin.value()), 4)
        steps: list[dict[str, object]] = []
        edit_type = self._edit_step_type

        if kind in ("click_image", "wait_image"):
            if not self._img_template_b64:
                self._img_info_lbl.setStyleSheet(f"color: {TOKENS.signal_record};")
                self._img_info_lbl.setText(tr("step_dlg.img_need_capture"))
                return
            step_data: dict[str, object] = {
                "type": str(kind),
                "template_b64": self._img_template_b64,
                "template_size": list(self._img_template_size),
                "threshold": round(float(self._img_thr_spin.value()) / 100.0, 2),
                "timeout_sec": round(float(self._img_timeout_spin.value()), 2),
                "delay": delay,
            }
            if kind == "click_image":
                action_type = str(self._img_action_combo.currentData() or "click")
                step_data["fast_mode"] = bool(self._img_fast_switch.isChecked())
                step_data["action_type"] = action_type
                step_data["key_name"] = (self._img_key_badge.hotkey().strip().lower() or "e") if action_type == "key" else ""
            steps.append(step_data)
        elif kind == "wait":
            steps.append({"type": "wait", "delay": delay})
        elif kind == "key":
            from core.win_input import resolve_scan_code

            key_name = self._key_badge.hotkey().strip().lower() or "space"
            scan, ext = resolve_scan_code(key_name=key_name)
            if edit_type in ("key_down", "key_up"):
                steps.append({"type": edit_type, "key": key_name, "scan_code": scan, "extended": ext, "delay": delay})
            else:
                steps.append({"type": "key_down", "key": key_name, "scan_code": scan, "extended": ext, "delay": delay})
                steps.append({"type": "key_up", "key": key_name, "scan_code": scan, "extended": ext, "delay": 0.05})
        elif kind == "click":
            btn = self._btn_combo.currentText()
            coords = self._collect_coord_fields(
                self._click_mode_combo,
                self._x_spin,
                self._y_spin,
                self._rel_x_spin,
                self._rel_y_spin,
            )
            if edit_type == "mouse_move":
                steps.append({"type": "mouse_move", **coords, "delay": delay})
            elif edit_type in ("mouse_down", "mouse_up"):
                steps.append({"type": edit_type, "button": btn, **coords, "delay": delay})
            else:
                steps.append({"type": "mouse_down", "button": btn, **coords, "delay": delay})
                steps.append({"type": "mouse_up", "button": btn, **coords, "delay": 0.04})
        elif kind == "wait_pixel":
            coords = self._collect_coord_fields(
                self._px_mode_combo,
                self._px_x_spin,
                self._px_y_spin,
                self._px_rel_x_spin,
                self._px_rel_y_spin,
            )
            steps.append(
                {
                    "type": "wait_pixel",
                    **coords,
                    "rgb": [
                        int(self._px_r_spin.value()),
                        int(self._px_g_spin.value()),
                        int(self._px_b_spin.value()),
                    ],
                    "tolerance": int(self._px_tol_spin.value()),
                    "condition": str(self._px_cond_combo.currentData() or "match"),
                    "timeout_sec": round(float(self._px_timeout_spin.value()), 2),
                    "on_timeout": str(self._px_ontimeout_combo.currentData() or "continue"),
                    "delay": delay,
                }
            )

        cb = self._on_submit
        self.close_overlay()
        if cb is not None and steps:
            cb(steps)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close_overlay()
            event.accept()


class HudOverlayWidget(QFrame):
    """Compact interactive hardware HUD telemetry strip shown on top of Roblox without stealing focus."""

    toggleAfkRequested = Signal()
    stopRequested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("hudOverlay")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedHeight(28)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(9, 3, 6, 3)
        lay.setSpacing(6)

        self._dot = QFrame(self)
        self._dot.setFixedSize(6, 6)
        self._dot.setStyleSheet(f"background-color: {TOKENS.ink_muted}; border-radius: 3px; border: none;")
        lay.addWidget(self._dot)

        self._label = QLabel(tr("hud.idle"), self)
        self._label.setFont(make_mono_font(8, bold=True))
        self._label.setStyleSheet(f"color: {TOKENS.ink_primary};")
        lay.addWidget(self._label)

        self.afk_btn = QPushButton(tr("hud.afk_btn"), self)
        self.afk_btn.setFixedHeight(18)
        self.afk_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.afk_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.afk_btn.setToolTip(tr("hud.afk_btn_tip"))
        self.afk_btn.setStyleSheet(
            f"QPushButton {{ background: {TOKENS.surface_elevated}; color: {TOKENS.ink_secondary}; "
            f"border: 1px solid {TOKENS.border_bevel}; border-radius: 5px; padding: 0 6px; font-size: 9px; font-weight: 700; }}"
            f"QPushButton:hover {{ color: {TOKENS.ink_primary}; border-color: {TOKENS.border_bevel_hover}; }}"
        )
        self.afk_btn.clicked.connect(self.toggleAfkRequested.emit)
        lay.addWidget(self.afk_btn)

        self.stop_btn = QPushButton("■", self)
        self.stop_btn.setFixedSize(20, 18)
        self.stop_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.stop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stop_btn.setToolTip(tr("hud.stop_btn_tip"))
        self.stop_btn.setStyleSheet(
            f"QPushButton {{ background: {TOKENS.surface_elevated}; color: {TOKENS.ink_secondary}; "
            f"border: 1px solid {TOKENS.border_bevel}; border-radius: 5px; font-size: 9px; }}"
            f"QPushButton:hover {{ color: {TOKENS.signal_record}; border-color: {TOKENS.signal_record}; }}"
        )
        self.stop_btn.clicked.connect(self.stopRequested.emit)
        lay.addWidget(self.stop_btn)

        self.setStyleSheet(
            f"QFrame#hudOverlay {{ background-color: {TOKENS.surface_hud}; "
            f"border: 1px solid {TOKENS.border_bevel_hover}; border-radius: {TOKENS.radius_control}px; }}"
        )
        self._hud_state = "idle"
        language_changed.connect(self.retranslate_ui)
        self.reposition()

    def retranslate_ui(self, _lang: str | None = None) -> None:
        self.afk_btn.setText(tr("hud.afk_btn"))
        self.afk_btn.setToolTip(tr("hud.afk_btn_tip"))
        self.stop_btn.setToolTip(tr("hud.stop_btn_tip"))
        if self._hud_state == "idle":
            self._label.setText(tr("hud.idle"))
        self.reposition()

    def showEvent(self, event: object) -> None:
        super().showEvent(event)  # type: ignore[arg-type]
        if sys.platform == "win32":
            try:
                from core import win_input

                hwnd = int(self.winId())
                GWL_EXSTYLE = -20
                WS_EX_NOACTIVATE = 0x08000000
                WS_EX_TOOLWINDOW = 0x00000080
                ex_style = win_input.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                win_input.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex_style | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW)
            except Exception as exc:
                logging.getLogger(__name__).debug("Failed to apply HUD extended window style: %s", exc)

    def reposition(self) -> None:
        self.adjustSize()
        screen = QApplication.primaryScreen()
        if screen is not None:
            geom = screen.availableGeometry()
            self.move(geom.right() - self.width() - 16, geom.top() + 14)

    def update_hud(self, state: str, text: str) -> None:
        self._hud_state = state
        colors = {
            "idle": TOKENS.ink_muted,
            "recording": TOKENS.signal_record,
            "playing": TOKENS.signal_active,
            "afk": TOKENS.signal_active,
            "autoclicker": TOKENS.signal_active,
        }
        dot_color = colors.get(state, TOKENS.ink_muted)
        self._dot.setStyleSheet(f"background-color: {dot_color}; border-radius: 3px; border: none;")
        self._label.setText(text)
        self.stop_btn.setEnabled(state != "idle")
        self.reposition()
