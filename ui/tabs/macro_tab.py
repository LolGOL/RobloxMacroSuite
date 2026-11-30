"""Macros tab: profile management, recording, playback, timing options, and step editor."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from backend.hotkeys import format_hotkey_badge
from backend.qt_bridge import BackendController
from backend.service import STEP_TYPE_LABELS, format_step_params
from ui.theme import TOKENS, make_mono_font, refresh_style
from ui.widgets import (
    AnimatedToggleSwitch,
    InlineModalOverlay,
    ManualStepOverlay,
    PanelSection,
    create_vector_icon,
)


class MacroTab(QWidget):
    """Compact Macro Recorder & Player tab."""

    def __init__(
        self,
        controller: BackendController,
        modal: InlineModalOverlay,
        manual_modal: ManualStepOverlay | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.controller = controller
        self.service = controller.service
        self.modal = modal
        self.manual_modal = manual_modal
        self._syncing = False
        self._last_synced_revision = -1

        self._build_ui()
        self._connect_signals()
        self.refresh_profiles()
        self.sync_from_service()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 2, 10, 4)
        root.setSpacing(6)

        # 1. Profile selector band
        profile_sec = PanelSection(self)
        prof_lay = QHBoxLayout(profile_sec)
        prof_lay.setContentsMargins(10, 5, 10, 5)
        prof_lay.setSpacing(4)

        prof_lbl = QLabel("ПРОФИЛЬ", profile_sec)
        prof_lbl.setObjectName("sectionTitle")
        prof_lay.addWidget(prof_lbl)

        self.profile_combo = QComboBox(profile_sec)
        self.profile_combo.setMinimumWidth(72)
        self.profile_combo.setToolTip("Выбрать сохранённый профиль макроса")
        self.profile_combo.currentTextChanged.connect(self._on_profile_selected)
        prof_lay.addWidget(self.profile_combo, 1)

        self.dirty_lbl = QLabel("*", profile_sec)
        self.dirty_lbl.setFont(make_mono_font(10, bold=True))
        self.dirty_lbl.setStyleSheet(f"color: {TOKENS.ink_primary}; padding: 0 2px;")
        self.dirty_lbl.setToolTip("Есть несохранённые изменения профиля")
        self.dirty_lbl.hide()
        prof_lay.addWidget(self.dirty_lbl)

        self.btn_create = self._make_icon_btn("plus", "Создать профиль", self._create_profile, profile_sec)
        self.btn_save = self._make_icon_btn("save", "Сохранить профиль (Ctrl+S)", self._save_profile, profile_sec)
        self.btn_rename = self._make_icon_btn("edit", "Переименовать профиль", self._rename_profile, profile_sec)
        self.btn_import = self._make_icon_btn("import", "Импорт профиля (.json)", self._import_profile, profile_sec)
        self.btn_export = self._make_icon_btn("export", "Экспорт профиля (.json)", self._export_profile, profile_sec)
        self.btn_delete = self._make_icon_btn("trash", "Удалить профиль", self._delete_profile, profile_sec, danger=True)

        for btn in (self.btn_create, self.btn_save, self.btn_rename, self.btn_import, self.btn_export, self.btn_delete):
            prof_lay.addWidget(btn)
        root.addWidget(profile_sec)

        # 2. Transport Controls
        transport_sec = PanelSection(self)
        actions_row = QHBoxLayout(transport_sec)
        actions_row.setContentsMargins(10, 5, 10, 5)
        actions_row.setSpacing(6)

        self.btn_record = QPushButton("Запись [F6]", transport_sec)
        self.btn_record.setObjectName("recordBtn")
        self.btn_record.setToolTip("Начать или остановить запись действий клавиатуры и мыши")
        self.btn_record.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_record.setFixedHeight(30)
        self.btn_record.clicked.connect(self.controller.toggle_recording)
        actions_row.addWidget(self.btn_record, 1)

        self.btn_play = QPushButton("Пуск [F7]", transport_sec)
        self.btn_play.setObjectName("playBtn")
        self.btn_play.setToolTip("Запустить воспроизведение шагов текущего макроса")
        self.btn_play.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_play.setFixedHeight(30)
        self.btn_play.clicked.connect(self.controller.start_playback)
        actions_row.addWidget(self.btn_play, 1)

        self.btn_stop = QPushButton("Стоп [F8]", transport_sec)
        self.btn_stop.setObjectName("stopBtn")
        self.btn_stop.setToolTip("Остановить запись, воспроизведение, Anti-AFK и автокликер")
        self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop.setFixedHeight(30)
        self.btn_stop.clicked.connect(self.controller.stop_all)
        actions_row.addWidget(self.btn_stop)
        root.addWidget(transport_sec)

        # 3. Playback & recorder options band
        opts_sec = PanelSection(self)
        opts_lay = QVBoxLayout(opts_sec)
        opts_lay.setContentsMargins(10, 5, 10, 5)
        opts_lay.setSpacing(5)

        line1 = QHBoxLayout()
        line1.setSpacing(6)
        line1.addWidget(self._muted_lbl("Повторы", opts_sec))

        self.loops_spin = QSpinBox(opts_sec)
        self.loops_spin.setRange(1, 9999)
        self.loops_spin.setValue(1)
        self.loops_spin.setFixedWidth(52)
        self.loops_spin.setToolTip("Количество циклов воспроизведения макроса")
        self.loops_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.loops_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.loops_spin.editingFinished.connect(self._on_options_edited)
        line1.addWidget(self.loops_spin)

        self.infinite_switch = AnimatedToggleSwitch(opts_sec, checked=False, width=34, height=18)
        self.infinite_switch.setToolTip("Бесконечный повтор до ручной остановки")
        self.infinite_switch.toggled.connect(self._on_infinite_toggled)
        line1.addWidget(self.infinite_switch)
        line1.addWidget(self._muted_lbl("∞", opts_sec))

        line1.addStretch(1)
        line1.addWidget(self._muted_lbl("Скорость", opts_sec))
        self.speed_spin = QDoubleSpinBox(opts_sec)
        self.speed_spin.setRange(0.1, 10.0)
        self.speed_spin.setDecimals(2)
        self.speed_spin.setSingleStep(0.1)
        self.speed_spin.setValue(1.0)
        self.speed_spin.setFixedWidth(54)
        self.speed_spin.setToolTip("Множитель скорости воспроизведения (1.0 = оригинал)")
        self.speed_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.speed_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.speed_spin.editingFinished.connect(self._on_options_edited)
        line1.addWidget(self.speed_spin)
        line1.addWidget(self._muted_lbl("x", opts_sec))
        opts_lay.addLayout(line1)

        line2 = QHBoxLayout()
        line2.setSpacing(4)

        self.randomize_switch = AnimatedToggleSwitch(opts_sec, checked=True, width=30, height=17)
        self.randomize_switch.setToolTip("Случайный разброс задержек ±15% (анти-детект)")
        self.randomize_switch.toggled.connect(self._on_options_edited)
        line2.addWidget(self.randomize_switch)
        line2.addWidget(self._muted_lbl("±15%", opts_sec))

        line2.addSpacing(3)
        self.record_move_switch = AnimatedToggleSwitch(opts_sec, checked=True, width=30, height=17)
        self.record_move_switch.setToolTip("Записывать движения курсора мыши")
        self.record_move_switch.toggled.connect(self._on_options_edited)
        line2.addWidget(self.record_move_switch)
        line2.addWidget(self._muted_lbl("Мышь", opts_sec))

        line2.addSpacing(3)
        self.relative_mouse_switch = AnimatedToggleSwitch(opts_sec, checked=False, width=30, height=17)
        self.relative_mouse_switch.setToolTip("Относительное смещение мыши (для 3D-камеры в Roblox)")
        self.relative_mouse_switch.toggled.connect(self._on_options_edited)
        line2.addWidget(self.relative_mouse_switch)
        rel_lbl = self._muted_lbl("Отн.", opts_sec)
        rel_lbl.setToolTip("Относительное смещение мыши (для 3D-камеры в Roblox)")
        line2.addWidget(rel_lbl)

        line2.addSpacing(3)
        smooth_tip = "Плавное движение курсора по кубической кривой Безье при воспроизведении"
        self.smooth_mouse_switch = AnimatedToggleSwitch(opts_sec, checked=False, width=30, height=17)
        self.smooth_mouse_switch.setToolTip(smooth_tip)
        self.smooth_mouse_switch.toggled.connect(self._on_options_edited)
        line2.addWidget(self.smooth_mouse_switch)
        smooth_lbl = self._muted_lbl("Плавн. мышь", opts_sec)
        smooth_lbl.setToolTip(smooth_tip)
        line2.addWidget(smooth_lbl)

        line2.addStretch(1)
        opts_lay.addLayout(line2)

        root.addWidget(opts_sec)

        # 4. Steps table & step tools
        table_sec = PanelSection(self, flush=True)
        table_lay = QVBoxLayout(table_sec)
        table_lay.setContentsMargins(10, 6, 10, 6)
        table_lay.setSpacing(5)

        self.steps_table = QTableWidget(0, 4, table_sec)
        self.steps_table.setMinimumHeight(180)
        self.steps_table.setHorizontalHeaderLabels(["#", "ДЕЙСТВИЕ", "ПАРАМЕТРЫ", "ЗАД. (С)"])
        self.steps_table.verticalHeader().setVisible(False)
        self.steps_table.verticalHeader().setDefaultSectionSize(21)
        self.steps_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.steps_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.steps_table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked)
        self.steps_table.setShowGrid(False)

        header = self.steps_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.steps_table.setColumnWidth(0, 32)
        self.steps_table.setColumnWidth(1, 84)
        self.steps_table.setColumnWidth(3, 66)
        self.steps_table.itemSelectionChanged.connect(self._on_step_selected)
        self.steps_table.cellDoubleClicked.connect(self._on_cell_double_clicked)
        self.steps_table.itemChanged.connect(self._on_table_item_changed)
        self.steps_table.setToolTip("Двойной клик по задержке — быстрая правка; по шагу — редактор. Del, Ctrl+D, Alt+↑/↓")

        QShortcut(QKeySequence(Qt.Key.Key_Delete), self.steps_table, self._delete_selected_steps, context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence("Ctrl+D"), self.steps_table, self._duplicate_selected_steps, context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence("Alt+Up"), self.steps_table, lambda: self._move_selected_step(-1), context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence("Alt+Down"), self.steps_table, lambda: self._move_selected_step(1), context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence("Ctrl+S"), self, self._save_profile, context=Qt.ShortcutContext.WidgetWithChildrenShortcut)

        table_lay.addWidget(self.steps_table, 1)

        edit_row = QHBoxLayout()
        edit_row.setSpacing(3)
        edit_row.addWidget(self._muted_lbl("Зад.:", table_sec))

        self.delay_spin = QDoubleSpinBox(table_sec)
        self.delay_spin.setRange(0.0, 3600.0)
        self.delay_spin.setDecimals(4)
        self.delay_spin.setSingleStep(0.05)
        self.delay_spin.setValue(0.05)
        self.delay_spin.setFixedWidth(56)
        self.delay_spin.setToolTip("Новая задержка (в секундах) для выбранных шагов")
        self.delay_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.delay_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        edit_row.addWidget(self.delay_spin)

        self.btn_apply_delay = QPushButton("Прим.", table_sec)
        self.btn_apply_delay.setToolTip("Применить задержку к выбранным шагам")
        self.btn_apply_delay.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_apply_delay.setFixedHeight(25)
        self.btn_apply_delay.clicked.connect(self._apply_delay_edit)
        edit_row.addWidget(self.btn_apply_delay)

        self.btn_move_up = QPushButton("↑", table_sec)
        self.btn_move_up.setToolTip("Переместить выбранные шаги вверх (Alt+↑)")
        self.btn_move_up.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_move_up.setFixedSize(24, 25)
        self.btn_move_up.clicked.connect(lambda: self._move_selected_step(-1))
        edit_row.addWidget(self.btn_move_up)

        self.btn_move_down = QPushButton("↓", table_sec)
        self.btn_move_down.setToolTip("Переместить выбранные шаги вниз (Alt+↓)")
        self.btn_move_down.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_move_down.setFixedSize(24, 25)
        self.btn_move_down.clicked.connect(lambda: self._move_selected_step(1))
        edit_row.addWidget(self.btn_move_down)

        self.btn_insert_step = QPushButton("+ Шаг", table_sec)
        self.btn_insert_step.setToolTip("Добавить шаг вручную (пауза, клавиша, клик)")
        self.btn_insert_step.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_insert_step.setFixedHeight(25)
        self.btn_insert_step.clicked.connect(self._insert_manual_step)
        edit_row.addWidget(self.btn_insert_step)

        edit_row.addStretch(1)
        self.steps_badge = QLabel("0 ШАГ.", table_sec)
        self.steps_badge.setObjectName("valueBadge")
        edit_row.addWidget(self.steps_badge)
        table_lay.addLayout(edit_row)

        tools_row = QHBoxLayout()
        tools_row.setSpacing(5)

        self.btn_scale_delays = QPushButton("×t Задержки", table_sec)
        self.btn_scale_delays.setToolTip("Масштабировать задержки выбранных (или всех) шагов")
        self.btn_scale_delays.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_scale_delays.setFixedHeight(25)
        self.btn_scale_delays.clicked.connect(self._scale_delays)
        tools_row.addWidget(self.btn_scale_delays)

        self.btn_prune_mouse = QPushButton("Опт. мышь", table_sec)
        self.btn_prune_mouse.setToolTip("Удалить лишние движения мыши (< 8 px) с сохранением тайминга")
        self.btn_prune_mouse.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_prune_mouse.setFixedHeight(25)
        self.btn_prune_mouse.clicked.connect(self._prune_mouse_moves)
        tools_row.addWidget(self.btn_prune_mouse)

        tools_row.addStretch(1)

        self.btn_del_step = QPushButton("Удалить", table_sec)
        self.btn_del_step.setToolTip("Удалить выбранные шаги (Del)")
        self.btn_del_step.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_del_step.setFixedHeight(25)
        self.btn_del_step.clicked.connect(self._delete_selected_steps)
        tools_row.addWidget(self.btn_del_step)

        self.btn_clear_steps = QPushButton("Очистить", table_sec)
        self.btn_clear_steps.setObjectName("dangerBtn")
        self.btn_clear_steps.setToolTip("Удалить все шаги текущего макроса")
        self.btn_clear_steps.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_steps.setFixedHeight(25)
        self.btn_clear_steps.clicked.connect(self._clear_steps)
        tools_row.addWidget(self.btn_clear_steps)
        table_lay.addLayout(tools_row)

        root.addWidget(table_sec, 1)

    @staticmethod
    def _muted_lbl(text: str, parent: QWidget) -> QLabel:
        lbl = QLabel(text, parent)
        lbl.setObjectName("mutedLabel")
        return lbl

    @staticmethod
    def _make_icon_btn(
        icon_kind: str,
        tooltip: str,
        slot: object,
        parent: QWidget,
        danger: bool = False,
    ) -> QPushButton:
        btn = QPushButton(parent)
        btn.setObjectName("dangerBtn" if danger else "iconBtn")
        btn.setFixedSize(26, 26)
        btn.setIconSize(QSize(13, 13))
        btn.setIcon(create_vector_icon(icon_kind, TOKENS.danger_text if danger else TOKENS.ink_secondary, 13))
        btn.setToolTip(tooltip)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(slot)  # type: ignore[arg-type]
        return btn

    def _connect_signals(self) -> None:
        self.controller.recordedStepsBatch.connect(self._on_recorded_batch)
        self.controller.recordingFinished.connect(self._on_recording_finished)
        self.controller.playbackStep.connect(self._on_playback_step)
        self.controller.playbackFinished.connect(self.sync_from_service)
        self.controller.stateChanged.connect(self.sync_from_service)

    def refresh_profiles(self, select_name: str | None = None) -> None:
        names = self.service.list_profiles()
        self.profile_combo.blockSignals(True)
        self.profile_combo.clear()
        if not names:
            self.profile_combo.addItem("(нет профилей)")
            self.profile_combo.setCurrentIndex(0)
        else:
            self.profile_combo.addItems(names)
            target = select_name or self.service.current_profile_name
            if target in names:
                self.profile_combo.setCurrentText(target)
        self.profile_combo.blockSignals(False)

    def sync_from_service(self) -> None:
        self._syncing = True
        try:
            self.refresh_profiles(self.service.current_profile_name)

            dirty = self.service.is_dirty
            self.dirty_lbl.setVisible(dirty)
            self.btn_save.setProperty("dirty", dirty)
            refresh_style(self.btn_save)

            ms = self.service.macro_settings
            self.loops_spin.setValue(int(ms.get("loops", 1)))
            infinite = bool(ms.get("infinite", False))
            self.infinite_switch.setChecked(infinite)
            self.loops_spin.setEnabled(not infinite)

            self.speed_spin.setValue(float(ms.get("speed", 1.0)))
            self.randomize_switch.setChecked(bool(ms.get("randomize_timing", True)))
            self.record_move_switch.setChecked(bool(ms.get("record_mouse_move", True)))
            self.relative_mouse_switch.setChecked(bool(ms.get("relative_mouse_mode", False)))
            self.smooth_mouse_switch.setChecked(bool(ms.get("smooth_mouse", False)))

            rec_badge = format_hotkey_badge(self.service.hotkeys.get("record", "f6"))
            play_badge = format_hotkey_badge(self.service.hotkeys.get("play", "f7"))
            stop_badge = format_hotkey_badge(self.service.hotkeys.get("stop", "f8"))

            is_rec = self.service.is_recording
            is_play = self.service.is_playing
            busy = is_rec or is_play

            self.btn_record.setText(f"Стоп [{rec_badge}]" if is_rec else f"Запись [{rec_badge}]")
            self.btn_record.setProperty("recording", is_rec)
            refresh_style(self.btn_record)

            self.btn_play.setText(f"Пуск [{play_badge}]")
            self.btn_play.setEnabled(not is_play and not is_rec)
            self.btn_stop.setText(f"Стоп [{stop_badge}]")

            for w in (
                self.profile_combo,
                self.btn_create,
                self.btn_save,
                self.btn_rename,
                self.btn_import,
                self.btn_export,
                self.btn_delete,
                self.btn_apply_delay,
                self.btn_move_up,
                self.btn_move_down,
                self.btn_insert_step,
                self.btn_scale_delays,
                self.btn_prune_mouse,
                self.btn_del_step,
                self.btn_clear_steps,
                self.delay_spin,
            ):
                w.setEnabled(not busy)

            rev = self.service.state_revision
            if not is_rec and (rev != self._last_synced_revision or self.steps_table.rowCount() != len(self.service.steps)):
                self._last_synced_revision = rev
                self.rebuild_steps_table()
            elif not is_play and not is_rec:
                self.steps_badge.setText(f"{len(self.service.steps)} ШАГ.")
        finally:
            self._syncing = False

    def _on_profile_selected(self, name: str) -> None:
        if self._syncing or not name or name == "(нет профилей)":
            return
        if name == self.service.current_profile_name:
            return

        def _do_load() -> None:
            try:
                self.service.load_profile(name)
                self._last_synced_revision = self.service.state_revision
                self.rebuild_steps_table()
            except Exception as exc:
                self.controller.toastRequested.emit(f"Ошибка загрузки: {exc}", "error")
                self.refresh_profiles(self.service.current_profile_name)

        if self.service.is_dirty:
            self.modal.ask_confirm(
                "Несохранённые изменения",
                f"Переключиться на «{name}» без сохранения текущего профиля?",
                ok_text="Переключить",
                danger=True,
                on_confirm=_do_load,
            )
            # Restore combo immediately until user confirms
            self.refresh_profiles(self.service.current_profile_name)
            return

        _do_load()

    def _create_profile(self) -> None:
        def _submit(name: str) -> None:
            try:
                safe = self.service.create_profile(name)
                self.refresh_profiles(safe)
                self.controller.toastRequested.emit(f"Профиль «{safe}» создан", "success")
            except Exception as exc:
                self.controller.toastRequested.emit(str(exc), "warning")

        self.modal.ask_text(
            "Создать профиль",
            "Введите имя нового макроса:",
            ok_text="Создать",
            on_submit=_submit,
        )

    def _save_profile(self) -> None:
        if not self.service.current_profile_name:
            self._create_profile()
            return
        try:
            name = self.service.save_current_profile()
            self.controller.toastRequested.emit(f"Профиль «{name}» сохранён", "success")
        except Exception as exc:
            self.controller.toastRequested.emit(str(exc), "error")

    def _rename_profile(self) -> None:
        current = self.service.current_profile_name
        if not current:
            self.controller.toastRequested.emit("Нет активного профиля для переименования", "warning")
            return

        def _submit(new_name: str) -> None:
            try:
                safe = self.service.rename_profile(new_name)
                self.refresh_profiles(safe)
                self.controller.toastRequested.emit(f"Переименовано в «{safe}»", "success")
            except Exception as exc:
                self.controller.toastRequested.emit(str(exc), "error")

        self.modal.ask_text(
            "Переименовать профиль",
            f"Новое имя для «{current}»:",
            initial=current,
            ok_text="Сохранить",
            on_submit=_submit,
        )

    def _delete_profile(self) -> None:
        current = self.service.current_profile_name
        if not current:
            return

        def _confirm() -> None:
            try:
                deleted = self.service.delete_current_profile()
                self.service.load_initial_profile()
                self.rebuild_steps_table()
                self.refresh_profiles()
                self.controller.toastRequested.emit(f"Профиль «{deleted}» удалён", "info")
            except Exception as exc:
                self.controller.toastRequested.emit(str(exc), "error")

        self.modal.ask_confirm(
            "Удалить профиль",
            f"Удалить профиль «{current}» без возможности восстановления?",
            ok_text="Удалить",
            danger=True,
            on_confirm=_confirm,
        )

    def _export_profile(self) -> None:
        if not self.service.steps and not self.service.current_profile_name:
            self.controller.toastRequested.emit("Нет данных для экспорта", "warning")
            return
        default_name = f"{self.service.current_profile_name or 'macro'}.json"
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Экспорт профиля макроса",
            default_name,
            "JSON профили (*.json)",
        )
        if not path:
            return
        try:
            dest = self.service.export_profile(path)
            self.controller.toastRequested.emit(f"Экспортировано: {dest.name}", "success")
        except Exception as exc:
            self.controller.toastRequested.emit(f"Ошибка экспорта: {exc}", "error")

    def _import_profile(self) -> None:
        if self.service.is_recording or self.service.is_playing:
            self.controller.toastRequested.emit("Остановите запись или воспроизведение", "warning")
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Импорт профиля макроса",
            "",
            "JSON профили (*.json)",
        )
        if not path:
            return
        try:
            name = self.service.import_profile(path)
            self._last_synced_revision = self.service.state_revision
            self.refresh_profiles(name)
            self.rebuild_steps_table()
            self.controller.toastRequested.emit(f"Импортирован профиль «{name}»", "success")
        except Exception as exc:
            self.controller.toastRequested.emit(f"Ошибка импорта: {exc}", "error")

    def _on_infinite_toggled(self, checked: bool) -> None:
        self.loops_spin.setEnabled(not checked)
        self._on_options_edited()

    def _on_options_edited(self) -> None:
        if self._syncing:
            return
        self.service.update_macro_settings(
            loops=int(self.loops_spin.value()),
            infinite=self.infinite_switch.isChecked(),
            speed=float(self.speed_spin.value()),
            randomize_timing=self.randomize_switch.isChecked(),
            record_mouse_move=self.record_move_switch.isChecked(),
            relative_mouse_mode=self.relative_mouse_switch.isChecked(),
            smooth_mouse=self.smooth_mouse_switch.isChecked(),
        )

    def _append_row(self, idx: int, step: dict[str, Any]) -> None:
        row = self.steps_table.rowCount()
        self.steps_table.insertRow(row)

        ro_flags = Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled
        num_item = QTableWidgetItem(str(idx + 1))
        num_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        num_item.setFlags(ro_flags)

        act_item = QTableWidgetItem(STEP_TYPE_LABELS.get(str(step.get("type")), str(step.get("type"))))
        act_item.setFlags(ro_flags)

        param_item = QTableWidgetItem(format_step_params(step))
        param_item.setFlags(ro_flags)

        delay_item = QTableWidgetItem(f"{float(step.get('delay', 0.0)):.4f}")
        delay_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        delay_item.setFlags(ro_flags | Qt.ItemFlag.ItemIsEditable)

        self.steps_table.setItem(row, 0, num_item)
        self.steps_table.setItem(row, 1, act_item)
        self.steps_table.setItem(row, 2, param_item)
        self.steps_table.setItem(row, 3, delay_item)

    def rebuild_steps_table(self) -> None:
        prev_syncing = self._syncing
        self._syncing = True
        self.steps_table.setUpdatesEnabled(False)
        try:
            self.steps_table.setRowCount(0)
            for idx, step in enumerate(self.service.steps):
                self._append_row(idx, step)
        finally:
            self.steps_table.setUpdatesEnabled(True)
            self._syncing = prev_syncing
        self.steps_badge.setText(f"{len(self.service.steps)} ШАГ.")

    def _on_recorded_batch(self, batch: list[dict[str, Any]]) -> None:
        if not batch:
            return
        self.steps_table.setUpdatesEnabled(False)
        try:
            for step in batch:
                idx = self.steps_table.rowCount()
                self._append_row(idx, step)
        finally:
            self.steps_table.setUpdatesEnabled(True)
        self.steps_badge.setText(f"{self.steps_table.rowCount()} ШАГ.")
        self.steps_table.scrollToBottom()

    def _on_recording_finished(self, _steps: list[dict[str, Any]]) -> None:
        self._last_synced_revision = self.service.state_revision
        self.rebuild_steps_table()
        self.sync_from_service()

    def _on_playback_step(self, step_idx: int, cycle: int) -> None:
        total = len(self.service.steps)
        if 0 <= step_idx < self.steps_table.rowCount():
            self.steps_table.selectRow(step_idx)
        infinite = bool(self.service.macro_settings.get("infinite", False))
        loops = int(self.service.macro_settings.get("loops", 1))
        cyc_txt = f"∞#{cycle}" if infinite else f"{cycle}/{loops}"
        self.steps_badge.setText(f"Ц {cyc_txt} • {step_idx + 1}/{total}")

    def _selected_indices(self) -> list[int]:
        return sorted({idx.row() for idx in self.steps_table.selectionModel().selectedRows()})

    def _on_step_selected(self) -> None:
        rows = self._selected_indices()
        if not rows:
            return
        idx = rows[0]
        if 0 <= idx < len(self.service.steps):
            self.delay_spin.setValue(float(self.service.steps[idx].get("delay", 0.0)))

    def _apply_delay_edit(self) -> None:
        rows = self._selected_indices()
        if not rows:
            self.controller.toastRequested.emit("Выберите шаг(и) в таблице", "warning")
            return
        raw_val = float(self.delay_spin.value())
        updated = self.service.update_step_delay(rows, raw_val)
        self._syncing = True
        try:
            for row in rows:
                item = self.steps_table.item(row, 3)
                if item is not None:
                    item.setText(f"{updated:.4f}")
        finally:
            self._syncing = False
        self.controller.toastRequested.emit(f"Задержка обновлена: {updated:.4f} с", "success")

    def _on_cell_double_clicked(self, row: int, column: int) -> None:
        if column == 3:
            return
        if self.service.is_recording or self.service.is_playing:
            self.controller.toastRequested.emit("Остановите запись или воспроизведение", "warning")
            return
        if self.manual_modal is None or not (0 <= row < len(self.service.steps)):
            return
        step = self.service.steps[row]
        if str(step.get("type")) not in ("wait", "key_down", "key_up", "mouse_down", "mouse_up", "mouse_move", "wait_pixel"):
            self.controller.toastRequested.emit("Редактирование этого типа шага не поддерживается", "info")
            return

        def _on_submit(updated_steps: list[dict[str, object]]) -> None:
            if not updated_steps:
                return
            if self.service.update_step(row, dict(updated_steps[0])):
                self.rebuild_steps_table()
                self.steps_table.selectRow(row)
                self.controller.toastRequested.emit("Шаг обновлён", "success")

        self.manual_modal.open_edit_dialog(step, _on_submit)

    def _on_table_item_changed(self, item: QTableWidgetItem) -> None:
        if self._syncing or item.column() != 3:
            return
        row = item.row()
        if not (0 <= row < len(self.service.steps)):
            return
        raw_text = item.text().replace(",", ".").strip()
        try:
            val = float(raw_text)
            if val < 0:
                raise ValueError
        except ValueError:
            val = float(self.service.steps[row].get("delay", 0.0))
        updated = self.service.update_step_delay([row], val)
        self._syncing = True
        try:
            item.setText(f"{updated:.4f}")
        finally:
            self._syncing = False
        self.delay_spin.setValue(updated)

    def _move_selected_step(self, direction: int) -> None:
        rows = self._selected_indices()
        if not rows:
            self.controller.toastRequested.emit("Выберите шаг(и) для перемещения", "warning")
            return
        moved = self.service.move_steps(rows, direction)
        if moved:
            self.rebuild_steps_table()
            for r in moved:
                if 0 <= r < self.steps_table.rowCount():
                    self.steps_table.selectRow(r)

    def _duplicate_selected_steps(self) -> None:
        rows = self._selected_indices()
        if not rows:
            return
        created = self.service.duplicate_steps(rows)
        if created:
            self.rebuild_steps_table()
            for r in created:
                if 0 <= r < self.steps_table.rowCount():
                    self.steps_table.selectRow(r)
            self.controller.toastRequested.emit(f"Дублировано шагов: {len(created)}", "success")

    def _insert_manual_step(self) -> None:
        if self.manual_modal is None:
            return
        rows = self._selected_indices()
        insert_pos = (rows[-1] + 1) if rows else None

        def _on_submit(new_steps: list[dict[str, object]]) -> None:
            pos = insert_pos
            last_inserted = None
            for st in new_steps:
                res = self.service.insert_step(pos, st)
                if res is not None:
                    last_inserted = res
                    if pos is not None:
                        pos += 1
            self.rebuild_steps_table()
            if last_inserted is not None:
                self.steps_table.selectRow(last_inserted)
            self.controller.toastRequested.emit("Шаг добавлен", "success")

        self.manual_modal.open_dialog(_on_submit)

    def _scale_delays(self) -> None:
        rows = self._selected_indices()

        def _submit(val_str: str) -> None:
            try:
                factor = float(val_str.replace(",", ".").strip())
                if factor <= 0:
                    raise ValueError
            except ValueError:
                self.controller.toastRequested.emit("Введите положительный множитель (например 0.5)", "error")
                return
            if self.service.scale_delays(factor, rows or None):
                self.rebuild_steps_table()
                self.controller.toastRequested.emit(f"Задержки изменены (×{factor:g})", "success")

        scope = f"выбранных ({len(rows)})" if rows else "всех"
        self.modal.ask_text(
            "Масштаб задержек",
            f"Множитель задержек для {scope} шагов (например 0.5 или 2.0):",
            initial="1.0",
            ok_text="Применить",
            on_submit=_submit,
        )

    def _prune_mouse_moves(self) -> None:
        removed = self.service.prune_mouse_moves(min_distance=8)
        if removed > 0:
            self.rebuild_steps_table()
            self.controller.toastRequested.emit(f"Удалено лишних движений: {removed}", "success")
        else:
            self.controller.toastRequested.emit("Лишних движений мыши не найдено", "info")

    def _delete_selected_steps(self) -> None:
        rows = self._selected_indices()
        if not rows:
            return
        if self.service.delete_steps(rows):
            self.rebuild_steps_table()

    def _clear_steps(self) -> None:
        if self.service.is_recording or self.service.is_playing:
            self.controller.toastRequested.emit("Остановите запись или воспроизведение", "warning")
            return
        if not self.service.steps:
            return

        def _do_clear() -> None:
            if self.service.clear_steps():
                self.rebuild_steps_table()
                self.controller.toastRequested.emit("Список шагов очищен", "info")

        if self.service.is_dirty:
            self.modal.ask_confirm(
                "Очистить шаги",
                "Удалить все несохранённые шаги текущего макроса?",
                ok_text="Очистить",
                danger=True,
                on_confirm=_do_clear,
            )
            return
        _do_clear()
