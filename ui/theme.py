"""Centralized Design DNA tokens and QSS generator for RobloxMacroSuite2.

Archetype: Calm Obsidian Minimalism (Matte Graphite Surfaces + Hairline Separation + Live Status Discipline).
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QFont


@dataclass(frozen=True)
class DesignTokens:
    # 1. Surfaces (Calm Obsidian Matte Graphite)
    surface_recessed: str = "#111215"
    surface_chassis: str = "#111215"
    surface_section: str = "#181A1F"
    surface_elevated: str = "#22252C"
    surface_hover: str = "#2A2E37"
    surface_pressed: str = "#1A1C22"
    surface_active_fill: str = "#323743"
    surface_scrim: str = "rgba(10, 11, 14, 212)"
    surface_hud: str = "rgba(17, 18, 21, 232)"

    # 2. Ink (Soft Monochrome Hierarchy)
    ink_primary: str = "#ECEEF2"
    ink_secondary: str = "#7E8594"
    ink_muted: str = "#555B66"
    ink_disabled: str = "#3F444E"
    ink_on_accent: str = "#111215"
    ink_on_signal: str = "#071711"

    # 3. Monochrome Accent & Strict Live Status Signals
    accent_primary: str = "#ECEEF2"
    accent_hover: str = "#FFFFFF"
    accent_pressed: str = "#D0D4DC"
    accent_dim: str = "rgba(236, 238, 242, 22)"

    signal_active: str = "#10B981"
    signal_active_hover: str = "#22C78F"
    signal_active_pressed: str = "#0D9468"
    signal_active_dim: str = "rgba(16, 185, 129, 30)"

    signal_record: str = "#EF4444"
    signal_record_hover: str = "#F55C5C"
    signal_record_pressed: str = "#C93232"
    signal_record_dim: str = "rgba(239, 68, 68, 32)"

    signal_warn: str = "#7E8594"
    signal_warn_border: str = "rgba(255, 255, 255, 0.10)"
    signal_info: str = "#7E8594"

    danger_bg: str = "rgba(239, 68, 68, 20)"
    danger_bg_hover: str = "rgba(239, 68, 68, 38)"
    danger_border: str = "rgba(239, 68, 68, 45)"
    danger_border_hover: str = "rgba(239, 68, 68, 95)"
    danger_text: str = "#F5A3A3"

    # 4. Subtle Hairline Contours (90% fewer visible borders)
    border_slot: str = "rgba(255, 255, 255, 0.06)"
    border_bevel: str = "rgba(255, 255, 255, 0.06)"
    border_bevel_hover: str = "rgba(255, 255, 255, 0.14)"
    border_keycap_btm: str = "rgba(0, 0, 0, 0.0)"
    grid_line: str = "#111215"

    # 5. Typography Stacks
    font_display: str = '"Segoe UI Variable Display", "Segoe UI", sans-serif'
    font_sans: str = '"Segoe UI Variable Text", "Segoe UI", sans-serif'
    font_mono: str = '"Cascadia Mono", "JetBrains Mono", "Consolas", monospace'

    # 6. Geometry (Calm 8px Soft Radius)
    radius_window: int = 12
    radius_section: int = 8
    radius_control: int = 8
    radius_keycap: int = 8
    radius_none: int = 0

    # 7. Kinetics (ms)
    dur_snap: int = 90
    dur_switch: int = 140
    dur_tab: int = 160
    dur_swipe: int = 240
    dur_pulse: int = 650
    dur_toast: int = 150


TOKENS = DesignTokens()


def make_ui_font(point_size: int = 9, bold: bool = False) -> QFont:
    font = QFont("Segoe UI Variable Text", point_size)
    if not font.exactMatch():
        font = QFont("Segoe UI", point_size)
    font.setBold(bold)
    return font


def make_display_font(point_size: int = 9, bold: bool = True) -> QFont:
    font = QFont("Segoe UI Variable Display", point_size)
    if not font.exactMatch():
        font = QFont("Segoe UI", point_size)
    font.setBold(bold)
    return font


def make_mono_font(point_size: int = 9, bold: bool = False) -> QFont:
    for family in ("Cascadia Mono", "JetBrains Mono", "Consolas"):
        font = QFont(family, point_size)
        if font.exactMatch():
            font.setBold(bold)
            return font
    font = QFont("Consolas", point_size)
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setBold(bold)
    return font


def refresh_style(widget: object) -> None:
    """Re-polish widget after dynamic QSS property change."""
    style = widget.style()  # type: ignore[attr-defined]
    style.unpolish(widget)
    style.polish(widget)


def build_qss(arrow_down_token: str = "__ARROW_DOWN__") -> str:
    """Generate complete QSS stylesheet directly from DesignTokens."""
    t = TOKENS
    return f"""/* Calm Obsidian Minimalism Stylesheet — generated from ui/theme.py */

QWidget {{
    font-family: {t.font_sans};
    font-size: 12px;
    color: {t.ink_primary};
    background: transparent;
}}

/* Window Container */
#rootContainer {{
    background-color: {t.surface_chassis};
    border: 1px solid {t.border_slot};
    border-radius: {t.radius_window}px;
}}

#titleBar {{
    background-color: {t.surface_chassis};
    border-top-left-radius: {t.radius_window - 1}px;
    border-top-right-radius: {t.radius_window - 1}px;
    border-bottom: none;
}}

#appTitleLabel {{
    font-family: {t.font_display};
    font-size: 11px;
    font-weight: 600;
    color: {t.ink_primary};
    letter-spacing: 0.3px;
}}

#bottomNavBar {{
    background-color: {t.surface_chassis};
    border-bottom-left-radius: {t.radius_window - 1}px;
    border-bottom-right-radius: {t.radius_window - 1}px;
    border-top: none;
}}

QFrame#afkDock {{
    background-color: {t.surface_section};
    border: 1px solid {t.border_slot};
    border-radius: {t.radius_section}px;
}}

QFrame#heroEventLine {{
    background-color: {t.surface_section};
    border: 1px solid {t.border_slot};
    border-radius: {t.radius_control}px;
}}

/* Tonal Section Cards */
QFrame#panelSection,
QFrame#panelSectionFlush {{
    background-color: {t.surface_section};
    border: 1px solid {t.border_slot};
    border-radius: {t.radius_section}px;
}}

QFrame#recessedBay {{
    background-color: {t.surface_recessed};
    border: 1px solid {t.border_slot};
    border-radius: {t.radius_control}px;
}}

/* Typography Roles */
QLabel#sectionTitle {{
    font-family: {t.font_display};
    font-size: 10px;
    font-weight: 600;
    color: {t.ink_secondary};
    text-transform: uppercase;
    letter-spacing: 0.8px;
}}

QLabel#mutedLabel {{
    color: {t.ink_secondary};
    font-size: 11px;
}}

QLabel#dimLabel {{
    color: {t.ink_muted};
    font-size: 10px;
}}

QLabel#warnLabel {{
    color: {t.danger_text};
    font-size: 10px;
}}

QLabel#monoLabel {{
    font-family: {t.font_mono};
    font-size: 11px;
    color: {t.ink_secondary};
}}

QLabel#monoTitle {{
    font-family: {t.font_mono};
    font-size: 12px;
    font-weight: 600;
    color: {t.ink_primary};
}}

QLabel#valueBadge {{
    background-color: {t.surface_elevated};
    border: none;
    border-radius: {t.radius_control}px;
    padding: 2px 8px;
    font-family: {t.font_mono};
    font-size: 10px;
    font-weight: 600;
    color: {t.ink_secondary};
}}

/* Base Matte Buttons */
QPushButton {{
    background-color: {t.surface_elevated};
    border: none;
    border-radius: {t.radius_control}px;
    color: {t.ink_primary};
    font-size: 11px;
    font-weight: 600;
    padding: 5px 10px;
}}

QPushButton:hover {{
    background-color: {t.surface_hover};
}}

QPushButton:pressed {{
    background-color: {t.surface_pressed};
}}

QPushButton:disabled {{
    background-color: {t.surface_section};
    color: {t.ink_disabled};
}}

QPushButton:focus {{
    border: 1px solid {t.border_bevel_hover};
}}

/* Primary Monochrome CTA (Modal Confirm / Picker) */
QPushButton#accentBtn {{
    background-color: {t.accent_primary};
    border: none;
    border-radius: {t.radius_control}px;
    color: {t.ink_on_accent};
    font-weight: 700;
}}

QPushButton#accentBtn:hover {{
    background-color: {t.accent_hover};
}}

QPushButton#accentBtn:pressed {{
    background-color: {t.accent_pressed};
}}

/* Transport Controls (Record / Play / Stop) */
QPushButton#recordBtn,
QPushButton#playBtn,
QPushButton#stopBtn {{
    font-family: {t.font_mono};
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.2px;
    background-color: {t.surface_elevated};
    border: none;
    border-radius: {t.radius_control}px;
    padding: 5px 10px;
}}

QPushButton#recordBtn {{
    color: {t.ink_primary};
}}

QPushButton#recordBtn:hover {{
    background-color: {t.signal_record_dim};
    color: {t.signal_record_hover};
}}

QPushButton#recordBtn[recording="true"] {{
    background-color: {t.signal_record};
    color: #FFFFFF;
}}

QPushButton#playBtn {{
    background-color: {t.signal_active_dim};
    color: {t.signal_active};
}}

QPushButton#playBtn:hover {{
    background-color: rgba(16, 185, 129, 48);
    color: {t.signal_active_hover};
}}

QPushButton#playBtn:pressed {{
    background-color: {t.signal_active};
    color: {t.ink_on_signal};
}}

QPushButton#playBtn:disabled {{
    background-color: {t.surface_recessed};
    color: {t.ink_disabled};
}}

QPushButton#stopBtn {{
    color: {t.ink_secondary};
}}

QPushButton#stopBtn:hover {{
    background-color: {t.surface_hover};
    color: {t.ink_primary};
}}

/* Danger Action */
QPushButton#dangerBtn {{
    background-color: {t.danger_bg};
    border: none;
    border-radius: {t.radius_control}px;
    color: {t.danger_text};
}}

QPushButton#dangerBtn:hover {{
    background-color: {t.danger_bg_hover};
    color: #FFD6D6;
}}

/* Compact Tool & Titlebar Buttons */
QPushButton#iconBtn {{
    background-color: {t.surface_elevated};
    border: none;
    border-radius: {t.radius_control}px;
    padding: 3px 5px;
    color: {t.ink_secondary};
}}

QPushButton#iconBtn:hover {{
    background-color: {t.surface_hover};
    color: {t.ink_primary};
}}

QPushButton#iconBtn[dirty="true"] {{
    background-color: {t.surface_active_fill};
    color: {t.ink_primary};
}}

QPushButton#titleBtn,
QPushButton#closeBtn {{
    background-color: transparent;
    border: none;
    border-radius: 6px;
    padding: 0px;
}}

QPushButton#titleBtn:hover {{
    background-color: {t.surface_elevated};
}}

QPushButton#titleBtn[pinned="true"] {{
    background-color: {t.surface_active_fill};
}}

QPushButton#closeBtn:hover {{
    background-color: {t.signal_record_dim};
}}

/* Mode Segment Rail (Borderless Pill Container) */
QFrame#segmentRail {{
    background-color: {t.surface_recessed};
    border: 1px solid {t.border_slot};
    border-radius: {t.radius_control}px;
    padding: 2px;
}}

QPushButton#segmentChip {{
    background-color: transparent;
    border: none;
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 11px;
    font-weight: 600;
    color: {t.ink_secondary};
}}

QPushButton#segmentChip:hover {{
    background-color: rgba(255, 255, 255, 0.04);
    color: {t.ink_primary};
}}

QPushButton#segmentChip:checked {{
    background-color: {t.surface_active_fill};
    color: {t.ink_primary};
}}

QPushButton#segmentChip:disabled {{
    color: {t.ink_disabled};
}}

/* Calm Keycaps (W A S D Space) */
QPushButton#keycapBtn {{
    background-color: {t.surface_elevated};
    border: none;
    border-radius: {t.radius_keycap}px;
    padding: 4px 8px;
    font-family: {t.font_mono};
    font-size: 11px;
    font-weight: 600;
    color: {t.ink_secondary};
}}

QPushButton#keycapBtn:hover {{
    background-color: {t.surface_hover};
    color: {t.ink_primary};
}}

QPushButton#keycapBtn:checked {{
    background-color: {t.surface_active_fill};
    color: {t.ink_primary};
}}

QPushButton#keycapBtn:pressed {{
    background-color: {t.surface_pressed};
}}

QPushButton#keycapBtn:disabled {{
    background-color: {t.surface_recessed};
    color: {t.ink_disabled};
}}

/* Quick Preset Micro-Chips */
QPushButton#presetBtn {{
    background-color: {t.surface_elevated};
    border: none;
    border-radius: {t.radius_control}px;
    padding: 3px 8px;
    font-family: {t.font_mono};
    font-size: 10px;
    font-weight: 600;
    color: {t.ink_secondary};
}}

QPushButton#presetBtn:hover {{
    background-color: {t.surface_hover};
    color: {t.ink_primary};
}}

/* Hotkey Badges (F6..F9) */
QPushButton#hotkeyBadge {{
    background-color: {t.surface_elevated};
    border: none;
    border-radius: {t.radius_keycap}px;
    padding: 4px 10px;
    font-family: {t.font_mono};
    font-size: 11px;
    font-weight: 600;
    color: {t.ink_primary};
    min-width: 72px;
}}

QPushButton#hotkeyBadge:hover {{
    background-color: {t.surface_hover};
}}

QPushButton#hotkeyBadge[capturing="true"] {{
    background-color: {t.accent_primary};
    color: {t.ink_on_accent};
}}

/* Numeric & Text Inputs */
QLineEdit, QComboBox {{
    background-color: {t.surface_recessed};
    border: 1px solid {t.border_slot};
    border-radius: {t.radius_control}px;
    padding: 4px 8px;
    color: {t.ink_primary};
    font-size: 11px;
    selection-background-color: {t.surface_active_fill};
    selection-color: {t.ink_primary};
}}

QSpinBox, QDoubleSpinBox {{
    background-color: {t.surface_recessed};
    border: 1px solid {t.border_slot};
    border-radius: {t.radius_control}px;
    padding: 3px 2px;
    color: {t.ink_primary};
    font-family: {t.font_mono};
    font-size: 11px;
    font-weight: 600;
    selection-background-color: {t.surface_active_fill};
    selection-color: {t.ink_primary};
}}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: {t.border_bevel_hover};
}}

QLineEdit[valid="true"] {{
    border-color: rgba(16, 185, 129, 130);
}}

QLineEdit[valid="false"] {{
    border-color: rgba(239, 68, 68, 170);
}}

QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{
    background-color: {t.surface_section};
    color: {t.ink_disabled};
    border-color: {t.border_slot};
}}

/* Completely hide spinbox step buttons to prevent empty gray rectangles */
QSpinBox::up-button, QSpinBox::down-button,
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
    subcontrol-origin: border;
    width: 0px;
    height: 0px;
    border: none;
    background: transparent;
}}

QComboBox::drop-down {{
    border: none;
    width: 20px;
    background: transparent;
}}

QComboBox::down-arrow {{
    image: url("{arrow_down_token}");
    width: 9px;
    height: 9px;
}}

QComboBox QAbstractItemView {{
    background-color: {t.surface_section};
    border: 1px solid {t.border_bevel_hover};
    border-radius: {t.radius_control}px;
    selection-background-color: {t.surface_active_fill};
    selection-color: {t.ink_primary};
    outline: none;
    padding: 3px;
}}

/* Steps Table & Logs */
QTableWidget {{
    background-color: {t.surface_recessed};
    border: 1px solid {t.border_slot};
    border-radius: {t.radius_control}px;
    gridline-color: rgba(255, 255, 255, 0.03);
    outline: none;
    font-family: {t.font_mono};
    font-size: 11px;
    selection-background-color: {t.surface_active_fill};
    selection-color: {t.ink_primary};
}}

QTableWidget::item {{
    padding: 2px 6px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.03);
}}

QTableWidget::item:selected {{
    background-color: {t.surface_active_fill};
    color: {t.ink_primary};
}}

QHeaderView::section {{
    background-color: {t.surface_section};
    color: {t.ink_secondary};
    font-family: {t.font_display};
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.5px;
    text-transform: uppercase;
    padding: 4px 6px;
    border: none;
    border-bottom: 1px solid {t.border_slot};
}}

QPlainTextEdit {{
    background-color: {t.surface_recessed};
    border: 1px solid {t.border_slot};
    border-radius: {t.radius_control}px;
    padding: 6px;
    color: {t.ink_secondary};
    font-family: {t.font_mono};
    font-size: 10px;
}}

/* Minimal Scrollbars */
QScrollBar:vertical {{
    background: transparent;
    width: 6px;
    margin: 2px 0px;
}}

QScrollBar::handle:vertical {{
    background: rgba(255, 255, 255, 0.12);
    border-radius: 3px;
    min-height: 20px;
}}

QScrollBar::handle:vertical:hover {{
    background: rgba(255, 255, 255, 0.24);
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
    height: 0px;
}}

/* Progress Bar */
QProgressBar {{
    background-color: {t.surface_recessed};
    border: none;
    border-radius: 3px;
    height: 6px;
    text-align: center;
}}

QProgressBar::chunk {{
    background-color: {t.signal_active};
    border-radius: 3px;
}}

/* Calm Obsidian Horizontal Slider */
QSlider::groove:horizontal {{
    background-color: {t.surface_recessed};
    border: 1px solid {t.border_slot};
    height: 4px;
    border-radius: 2px;
}}

QSlider::sub-page:horizontal {{
    background-color: {t.signal_active};
    border-radius: 2px;
}}

QSlider::handle:horizontal {{
    background-color: {t.ink_primary};
    border: none;
    width: 12px;
    height: 12px;
    margin: -4px 0;
    border-radius: 6px;
}}

QSlider::handle:horizontal:hover {{
    background-color: {t.accent_hover};
}}

/* Toast, Modal & Tooltips */
QFrame#toastBanner {{
    background-color: {t.surface_section};
    border: 1px solid {t.border_bevel_hover};
    border-radius: {t.radius_control}px;
}}

QFrame#modalCard {{
    background-color: {t.surface_section};
    border: 1px solid {t.border_bevel_hover};
    border-radius: {t.radius_window}px;
}}

QToolTip {{
    background-color: {t.surface_section};
    color: {t.ink_primary};
    border: 1px solid {t.border_bevel_hover};
    border-radius: {t.radius_control}px;
    padding: 4px 8px;
    font-size: 11px;
}}
"""
