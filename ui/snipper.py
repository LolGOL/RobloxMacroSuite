"""Calm Obsidian fullscreen region snipper overlay for capturing image templates."""

from __future__ import annotations

import logging

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QApplication, QWidget

from core import pixel_trigger, vision
from core.i18n import tr
from ui.theme import TOKENS, make_mono_font, make_ui_font

logger = logging.getLogger(__name__)


def _capture_virtual_desktop_with_monitors() -> tuple[QImage, QRect, list[QRect]]:
    """Capture the virtual desktop as (QImage, physical_virtual_rect, per_monitor_physical_rects)."""
    try:
        sct = pixel_trigger._get_sct()
        mon = sct.monitors[0]
        left = int(mon["left"])
        top = int(mon["top"])
        width = max(1, int(mon["width"]))
        height = max(1, int(mon["height"]))
        rgb_arr, _ = vision.capture_region_rgb((left, top, left + width, top + height))
        qimg = vision.rgb_array_to_qimage(rgb_arr)
        per_mon = [
            QRect(int(m["left"]), int(m["top"]), max(1, int(m["width"])), max(1, int(m["height"])))
            for m in sct.monitors[1:]
        ]
        return qimg, QRect(left, top, width, height), per_mon
    except Exception as exc:
        logger.warning("mss virtual desktop capture failed, falling back to Qt grabWindow: %s", exc)
        screens = QGuiApplication.screens()
        if not screens:
            primary = QGuiApplication.primaryScreen()
            if primary is None:
                raise RuntimeError("No screen available for region capture") from exc
            screens = [primary]

        screen_captures: list[tuple[QRect, QImage]] = []
        min_x: int | None = None
        min_y: int | None = None
        max_x: int | None = None
        max_y: int | None = None
        for scr in screens:
            geom = scr.geometry()
            dpr = float(scr.devicePixelRatio() or 1.0)
            pw = max(1, int(round(geom.width() * dpr)))
            ph = max(1, int(round(geom.height() * dpr)))
            px = int(round(geom.x() * dpr))
            py = int(round(geom.y() * dpr))
            pix = scr.grabWindow(0)
            s_img = pix.toImage()
            if not s_img.isNull():
                pw = s_img.width()
                ph = s_img.height()
            rect = QRect(px, py, pw, ph)
            screen_captures.append((rect, s_img))
            min_x = px if min_x is None else min(min_x, px)
            min_y = py if min_y is None else min(min_y, py)
            max_x = px + pw if max_x is None else max(max_x, px + pw)
            max_y = py + ph if max_y is None else max(max_y, py + ph)

        assert min_x is not None and min_y is not None and max_x is not None and max_y is not None
        total_rect = QRect(min_x, min_y, max(1, max_x - min_x), max(1, max_y - min_y))
        canvas = QImage(total_rect.size(), QImage.Format.Format_RGB888)
        canvas.fill(QColor(TOKENS.surface_chassis))
        painter = QPainter(canvas)
        try:
            for rect, s_img in screen_captures:
                if not s_img.isNull():
                    painter.drawImage(rect.topLeft() - total_rect.topLeft(), s_img)
        finally:
            painter.end()
        return canvas, total_rect, [rect for rect, _ in screen_captures]
    finally:
        pixel_trigger.close_thread_sct()


def capture_virtual_desktop_qimage() -> tuple[QImage, QRect]:
    """Capture the entire virtual desktop via mss as (QImage, physical_virtual_rect)."""
    qimg, phys_rect, _ = _capture_virtual_desktop_with_monitors()
    return qimg, phys_rect


def _build_screen_segments(
    screens: list[Any],
    virtual_rect: QRect,
    phys_rect: QRect,
    mon_phys_rects: list[QRect],
) -> list[tuple[QRect, QRect]]:
    """Pair Qt logical QScreens with physical mss monitor rects for mixed-DPI multi-monitor."""
    if len(screens) <= 1 or len(mon_phys_rects) != len(screens):
        return []

    ordered_screens = sorted(
        screens,
        key=lambda s: (s.geometry().center().x(), s.geometry().center().y()),
    )
    remaining = list(mon_phys_rects)
    segments: list[tuple[QRect, QRect]] = []
    for scr in ordered_screens:
        lrect = scr.geometry()
        dpr = float(scr.devicePixelRatio() or 1.0)
        exp_w = max(1, int(round(lrect.width() * dpr)))
        exp_h = max(1, int(round(lrect.height() * dpr)))
        best_idx = 0
        best_score: tuple[int, int] | None = None
        for idx, mrect in enumerate(remaining):
            size_diff = abs(mrect.width() - exp_w) + abs(mrect.height() - exp_h)
            pos_diff = abs(mrect.center().x() - int(round(lrect.center().x() * dpr))) + abs(
                mrect.center().y() - int(round(lrect.center().y() * dpr))
            )
            score = (size_diff, pos_diff)
            if best_score is None or score < best_score:
                best_score = score
                best_idx = idx
        matched_phys = remaining.pop(best_idx)
        w_sub = lrect.translated(-virtual_rect.topLeft())
        img_sub = matched_phys.translated(-phys_rect.topLeft())
        if w_sub.width() > 0 and w_sub.height() > 0 and img_sub.width() > 0 and img_sub.height() > 0:
            segments.append((w_sub, img_sub))
    return segments


class RegionSnipperOverlay(QWidget):
    """Fullscreen frozen-frame screen snipper in Calm Obsidian style."""

    regionCaptured = Signal(QImage)
    regionScaled = Signal(int, int, int, int)
    cancelled = Signal()

    MIN_SIZE = vision.MIN_TEMPLATE_SIZE
    MAX_SIZE = vision.MAX_TEMPLATE_SIZE

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        self._frozen_image = QImage()
        self._frozen_pixmap = QPixmap()
        self._virtual_rect = QRect()
        self._phys_rect = QRect()
        self._screen_segments: list[tuple[QRect, QRect]] = []
        self._dragging = False
        self._origin = QPoint()
        self._current = QPoint()
        self._cursor_pos = QPoint(40, 40)
        self._warning_text = ""

    def start_snipping(self, frozen_image: QImage | None = None) -> None:
        """Freeze the current screen and show the fullscreen selection overlay."""
        self._screen_segments = []
        if frozen_image is not None and not frozen_image.isNull():
            self._frozen_image = frozen_image.copy()
            screen = QGuiApplication.primaryScreen()
            self._virtual_rect = screen.geometry() if screen is not None else QRect(0, 0, frozen_image.width(), frozen_image.height())
            self._phys_rect = self._frozen_image.rect()
        else:
            self._frozen_image, self._phys_rect, mon_rects = _capture_virtual_desktop_with_monitors()
            app = QApplication.instance()
            screens = app.screens() if app is not None else []
            if screens:
                vgeom = screens[0].geometry()
                for scr in screens[1:]:
                    vgeom = vgeom.united(scr.geometry())
                self._virtual_rect = vgeom
                self._screen_segments = _build_screen_segments(
                    screens,
                    self._virtual_rect,
                    self._phys_rect,
                    mon_rects,
                )
            else:
                self._virtual_rect = QRect(0, 0, self._frozen_image.width(), self._frozen_image.height())

        self._frozen_pixmap = QPixmap.fromImage(self._frozen_image)
        self._dragging = False
        self._origin = QPoint()
        self._current = QPoint()
        self._warning_text = ""

        self.setGeometry(self._virtual_rect)
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.FocusReason.ActiveWindowFocusReason)
        self.update()

    def stop_snipping(self) -> None:
        """Hide and reset snipper state."""
        self._dragging = False
        self._warning_text = ""
        self._screen_segments = []
        self._frozen_image = QImage()
        self._frozen_pixmap = QPixmap()
        self.hide()

    def _selection_widget_rect(self) -> QRect:
        if not self._dragging:
            return QRect()
        return QRect(self._origin, self._current).normalized()

    def _widget_rect_to_image_rect(self, widget_rect: QRect) -> QRect:
        if self._frozen_image.isNull() or self.width() <= 0 or self.height() <= 0:
            return QRect()

        if self._screen_segments:
            best_seg: tuple[QRect, QRect] | None = None
            best_area = -1
            for w_sub, img_sub in self._screen_segments:
                inter = widget_rect.intersected(w_sub)
                area = inter.width() * inter.height() if inter.isValid() else 0
                if area > best_area:
                    best_area = area
                    best_seg = (w_sub, img_sub)
            if best_seg is not None and best_area > 0:
                w_sub, img_sub = best_seg
                clipped = widget_rect.intersected(w_sub)
                sx = float(img_sub.width()) / float(w_sub.width())
                sy = float(img_sub.height()) / float(w_sub.height())
                x = img_sub.x() + int(round((clipped.x() - w_sub.x()) * sx))
                y = img_sub.y() + int(round((clipped.y() - w_sub.y()) * sy))
                w = max(0, int(round(clipped.width() * sx)))
                h = max(0, int(round(clipped.height() * sy)))
                x = max(0, min(self._frozen_image.width(), x))
                y = max(0, min(self._frozen_image.height(), y))
                x2 = min(self._frozen_image.width(), x + w)
                y2 = min(self._frozen_image.height(), y + h)
                return QRect(x, y, max(0, x2 - x), max(0, y2 - y))

        sx = float(self._frozen_image.width()) / float(self.width())
        sy = float(self._frozen_image.height()) / float(self.height())
        x = max(0, int(round(widget_rect.x() * sx)))
        y = max(0, int(round(widget_rect.y() * sy)))
        w = max(0, int(round(widget_rect.width() * sx)))
        h = max(0, int(round(widget_rect.height() * sy)))
        x2 = min(self._frozen_image.width(), x + w)
        y2 = min(self._frozen_image.height(), y + h)
        return QRect(x, y, max(0, x2 - x), max(0, y2 - y))

    def _finalize_selection(self, widget_rect: QRect) -> None:
        img_rect = self._widget_rect_to_image_rect(widget_rect)
        w = img_rect.width()
        h = img_rect.height()

        if w < self.MIN_SIZE or h < self.MIN_SIZE:
            self._dragging = False
            self._origin = QPoint()
            self._current = QPoint()
            self._warning_text = tr("snipper.too_small", min_size=self.MIN_SIZE)
            self.update()
            return

        cropped = self._frozen_image.copy(img_rect)
        orig_w, orig_h = cropped.width(), cropped.height()
        final_img, was_scaled = vision.clamp_qimage_size(cropped, max_size=self.MAX_SIZE)
        self.stop_snipping()
        if was_scaled:
            self.regionScaled.emit(orig_w, orig_h, final_img.width(), final_img.height())
        self.regionCaptured.emit(final_img)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            event.accept()
            self.stop_snipping()
            self.cancelled.emit()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            self._dragging = True
            self._origin = pos
            self._current = pos
            self._cursor_pos = pos
            self._warning_text = ""
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        self._cursor_pos = pos
        if self._dragging:
            self._current = pos
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._current = event.position().toPoint()
            sel = self._selection_widget_rect()
            self._dragging = False
            self._finalize_selection(sel)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            event.accept()
            self.stop_snipping()
            self.cancelled.emit()
            return
        super().keyPressEvent(event)

    def paintEvent(self, _event: object) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        if not self._frozen_pixmap.isNull():
            if self._screen_segments:
                painter.fillRect(self.rect(), QColor(TOKENS.surface_chassis))
                for w_sub, img_sub in self._screen_segments:
                    painter.drawPixmap(w_sub, self._frozen_pixmap, img_sub)
            else:
                painter.drawPixmap(self.rect(), self._frozen_pixmap)
        else:
            painter.fillRect(self.rect(), QColor(TOKENS.surface_chassis))

        scrim = QColor(10, 11, 14, 158)
        sel = self._selection_widget_rect()

        if sel.isValid() and sel.width() > 0 and sel.height() > 0:
            w, h = self.width(), self.height()
            # Paint scrim in 4 bands around selection so selected pixels stay crisp
            painter.fillRect(0, 0, w, sel.top(), scrim)
            painter.fillRect(0, sel.bottom() + 1, w, max(0, h - sel.bottom() - 1), scrim)
            painter.fillRect(0, sel.top(), sel.left(), sel.height(), scrim)
            painter.fillRect(sel.right() + 1, sel.top(), max(0, w - sel.right() - 1), sel.height(), scrim)

            img_rect = self._widget_rect_to_image_rect(sel)
            iw, ih = img_rect.width(), img_rect.height()
            too_small = iw < self.MIN_SIZE or ih < self.MIN_SIZE
            too_large = iw > self.MAX_SIZE or ih > self.MAX_SIZE

            if too_small:
                accent = QColor(TOKENS.signal_record)
                badge_text = f"{iw} × {ih} px  •  {tr('snipper.too_small', min_size=self.MIN_SIZE)}"
            elif too_large:
                accent = QColor("#F59E0B")
                badge_text = f"{iw} × {ih} px  •  {tr('snipper.too_large', max_size=self.MAX_SIZE)}"
            else:
                accent = QColor(TOKENS.signal_active)
                badge_text = f"{iw} × {ih} px"

            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(accent, 1.5))
            painter.drawRect(QRectF(sel).adjusted(0.5, 0.5, -0.5, -0.5))

            # Subtle Calm Obsidian corner brackets
            tick = min(10, max(4, min(sel.width(), sel.height()) // 3))
            painter.setPen(QPen(QColor(TOKENS.ink_primary), 2.0))
            l, t, r, b = sel.left(), sel.top(), sel.right(), sel.bottom()
            for cx, cy, dx, dy in (
                (l, t, 1, 1),
                (r, t, -1, 1),
                (l, b, 1, -1),
                (r, b, -1, -1),
            ):
                painter.drawLine(cx, cy, cx + dx * tick, cy)
                painter.drawLine(cx, cy, cx, cy + dy * tick)

            self._draw_hud_pill(painter, badge_text, accent, anchor_rect=sel)
        else:
            painter.fillRect(self.rect(), scrim)
            top_text = self._warning_text or tr("snipper.hint")
            pill_color = QColor(TOKENS.signal_record) if self._warning_text else QColor(TOKENS.ink_primary)
            self._draw_top_banner(painter, top_text, pill_color)

    def _draw_top_banner(self, painter: QPainter, text: str, border_color: QColor) -> None:
        painter.setFont(make_ui_font(10, bold=True))
        fm = painter.fontMetrics()
        pad_x = 16
        pad_y = 8
        tw = fm.horizontalAdvance(text) + pad_x * 2
        th = fm.height() + pad_y * 2
        bx = (self.width() - tw) // 2
        by = 22
        box = QRectF(bx, by, tw, th)
        painter.setBrush(QColor(TOKENS.surface_hud))
        painter.setPen(QPen(border_color, 1.0))
        painter.drawRoundedRect(box, TOKENS.radius_control, TOKENS.radius_control)
        painter.setPen(QColor(TOKENS.ink_primary))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    def _draw_hud_pill(
        self,
        painter: QPainter,
        text: str,
        accent: QColor,
        anchor_rect: QRect,
    ) -> None:
        painter.setFont(make_mono_font(9, bold=True))
        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(text) + 18
        th = fm.height() + 10
        x = min(max(8, anchor_rect.left()), max(8, self.width() - tw - 8))
        y = anchor_rect.top() - th - 8
        if y < 8:
            y = min(self.height() - th - 8, anchor_rect.bottom() + 8)
        box = QRectF(x, y, tw, th)
        painter.setBrush(QColor(TOKENS.surface_hud))
        painter.setPen(QPen(accent, 1.0))
        painter.drawRoundedRect(box, TOKENS.radius_control, TOKENS.radius_control)
        painter.setPen(QColor(TOKENS.ink_primary))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
