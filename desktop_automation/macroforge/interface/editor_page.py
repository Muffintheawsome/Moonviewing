"""Macro Editor: build and change macros without touching JSON.

Left: the list of actions (indented for If / Repeat blocks, drag to reorder).
Right: the selected action's properties - generated from the action's
specification - and the macro's own settings.  All structural rules live in
``editor/action_manager.py`` (shared with the phone app); this module only
connects them to widgets.
"""
from __future__ import annotations

import copy

from PySide6.QtCore import QModelIndex, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox,
                               QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QSplitter, QTabWidget,
                               QToolButton, QVBoxLayout, QWidget)

from ..core.actions import ACTION_SPECS, PRESETS, Action
from ..core.execution_manager import RunOptions
from ..core.macro import Macro
from ..core.safety import scan_risks
from ..core.script import macro_to_script
from ..core.validation import validate_macro
from ..editor import action_manager as am
from ..services import Services
from ..storage.macro_manager import MacroNotFound
from .field_form import ActionForm
from .script_dialog import ScriptDialog
from .widgets import Page, muted, style_kind

CATEGORY_ORDER = ["Open", "Mouse", "Keyboard", "Timing", "Screen", "Logic", "Flow", "Other"]


class EditorPage(Page):
    saved = Signal(str)                       # macro id - the library/dashboard refresh their lists
    show_dashboard = Signal(str)              # macro id to select there

    def __init__(self, services: Services, parent: QWidget | None = None):
        super().__init__("Macro Editor", "Create a macro, add actions, test steps, save. "
                         "Everything here is also stored as readable JSON you can export.", scroll=False, parent=parent)
        self.services = services
        self.macro: Macro | None = None
        self.dirty = False
        self._undo: list[dict] = []
        self._form: ActionForm | None = None
        self._form_checkpointed = False
        self._loading = False
        self._rows: list[dict] = []

        # ------------------------------------------------------------ top bar
        self.picker = QComboBox()
        self.picker.setMinimumWidth(280)
        self.picker.activated.connect(self._picked)
        new_btn = QPushButton("New macro")
        new_btn.clicked.connect(self.new_macro)
        self.save_btn = style_kind(QPushButton("Save"), "primary")
        self.save_btn.clicked.connect(self.save)
        self.undo_btn = QPushButton("Undo")
        self.undo_btn.clicked.connect(self.undo)
        code_btn = QPushButton("Code…")
        code_btn.setToolTip("See this macro as plain-text code - copy it, share it, or paste new code over it")
        code_btn.clicked.connect(self._edit_code)
        self.code_btn = code_btn
        validate_btn = QPushButton("Check")
        validate_btn.setToolTip("Validate the macro and list anything that would stop it from running")
        validate_btn.clicked.connect(lambda: self._show_validation(popup=True))
        run_btn = QPushButton("Open on Dashboard")
        run_btn.setToolTip("Save, then select this macro on the Dashboard (you press START there)")
        run_btn.clicked.connect(self._to_dashboard)
        bar = QHBoxLayout()
        bar.addWidget(QLabel("Macro"))
        bar.addWidget(self.picker)
        bar.addWidget(new_btn)
        bar.addStretch(1)
        for b in (self.undo_btn, code_btn, validate_btn, run_btn, self.save_btn):
            bar.addWidget(b)
        self.body.addLayout(bar)

        # ------------------------------------------------------------ action list
        self.list = QListWidget()
        self.list.setDragDropMode(QAbstractItemView.InternalMove)
        self.list.setDefaultDropAction(Qt.MoveAction)
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.setUniformItemSizes(False)
        self.list.currentRowChanged.connect(self._selected)
        self.list.model().rowsMoved.connect(self._rows_moved)
        self.add_btn = style_kind(QToolButton(), "primary")
        self.add_btn.setText("＋ Add action")
        self.add_btn.setMinimumWidth(130)
        self.add_btn.setPopupMode(QToolButton.InstantPopup)
        self.add_btn.setMenu(self._build_add_menu())
        self.up_btn = QPushButton("▲")
        self.down_btn = QPushButton("▼")
        for b in (self.up_btn, self.down_btn):
            b.setFixedWidth(40)
            b.setToolTip("Move up" if b is self.up_btn else "Move down")
        self.dup_btn = QPushButton("Duplicate")
        self.del_btn = style_kind(QPushButton("Delete"), "danger")
        self.test_btn = QPushButton("Test step")
        self.test_btn.setToolTip("Run only the selected action (after the usual countdown)")
        self.up_btn.clicked.connect(lambda: self._move(-1))
        self.down_btn.clicked.connect(lambda: self._move(1))
        self.dup_btn.clicked.connect(self._duplicate)
        self.del_btn.clicked.connect(self._delete)
        self.test_btn.clicked.connect(self._test_step)
        tools = QHBoxLayout()
        tools.setSpacing(6)
        tools.addWidget(self.add_btn)
        for b in (self.up_btn, self.down_btn, self.dup_btn, self.del_btn):
            tools.addWidget(b)
        tools.addStretch(1)
        tools.addWidget(self.test_btn)
        self.validation = QLabel("")
        self.validation.setWordWrap(True)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 8, 0)
        ll.addLayout(tools)
        ll.addWidget(self.list, 1)
        ll.addWidget(self.validation)

        # ------------------------------------------------------------ inspector
        self.tabs = QTabWidget()
        self.action_tab = QWidget()
        self.action_layout = QVBoxLayout(self.action_tab)
        self.action_layout.setContentsMargins(4, 8, 4, 4)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(self.action_tab)
        self.tabs.addTab(scroll, "Action")
        self.tabs.addTab(self._build_settings_tab(), "Macro settings")
        self.tabs.setMinimumWidth(420)

        split = QSplitter(Qt.Horizontal)
        split.addWidget(left)
        split.addWidget(self.tabs)
        split.setStretchFactor(0, 5)
        split.setStretchFactor(1, 4)
        self.body.addWidget(split, 1)

        for seq, fn in ((QKeySequence.Save, self.save), (QKeySequence.Undo, self.undo)):
            sc = QShortcut(seq, self, activated=fn)
            sc.setContext(Qt.WidgetWithChildrenShortcut)      # only while this page has the focus
        self._refresh_picker()
        self._show_inspector_empty()
        self._sync_buttons()

    # ================================================================== menus
    def _build_add_menu(self) -> QMenu:
        menu = QMenu(self)
        quick = menu.addMenu("Quick add")
        for label, atype, params in PRESETS:
            quick.addAction(label, lambda t=atype, p=params: self._add(t, p))
        menu.addSeparator()
        by_cat: dict[str, list] = {}
        for spec in ACTION_SPECS.values():
            if spec.block in ("close",):
                continue
            by_cat.setdefault(spec.category, []).append(spec)
        for cat in sorted(by_cat, key=lambda c: CATEGORY_ORDER.index(c) if c in CATEGORY_ORDER else 99):
            sub = menu.addMenu(cat)
            for spec in by_cat[cat]:
                sub.addAction(f"{spec.icon}  {spec.label}", lambda t=spec.type: self._add(t))
        return menu

    # ================================================================== macro loading
    def _refresh_picker(self) -> None:
        current = self.macro.id if self.macro else None
        self.picker.blockSignals(True)
        self.picker.clear()
        self.picker.addItem("- choose a macro -", "")
        for info in self.services.macros.list_macros():
            self.picker.addItem(info.name, info.id)
        idx = self.picker.findData(current) if current else 0
        self.picker.setCurrentIndex(max(0, idx))
        self.picker.blockSignals(False)

    def on_show(self) -> None:
        self._refresh_picker()

    def can_leave(self) -> bool:
        if not self.dirty or self.macro is None:
            return True
        box = QMessageBox(QMessageBox.Question, "Unsaved changes",
                          f"Save the changes to '{self.macro.name}'?",
                          QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, self)
        box.setDefaultButton(QMessageBox.Save)
        choice = box.exec()
        if choice == QMessageBox.Save:
            return self.save()
        if choice == QMessageBox.Discard:
            self.dirty = False
            return True
        return False

    def _picked(self, _index: int) -> None:
        mid = self.picker.currentData()
        if not mid:
            return
        if self.macro and mid == self.macro.id:
            return
        if not self.can_leave():
            self._refresh_picker()
            return
        self.open_macro(mid)

    def open_macro(self, macro_id: str) -> bool:
        if self.macro and self.macro.id != macro_id and not self.can_leave():
            return False
        try:
            macro = self.services.macros.load(macro_id)
        except (MacroNotFound, ValueError) as exc:
            QMessageBox.warning(self, "Cannot open", str(exc))
            return False
        self._set_macro(macro)
        self._refresh_picker()
        return True

    def new_macro(self) -> None:
        if not self.can_leave():
            return
        name, ok = QInputDialog.getText(self, "New macro", "Name:", text=self.services.macros.unique_name("New macro"))
        if not ok or not name.strip():
            return
        macro = self.services.macros.create(self.services.macros.unique_name(name.strip()))
        macro.settings.speed_mode = self.services.config.speed_mode
        self.services.macros.save(macro)
        self._set_macro(macro)
        self._refresh_picker()
        self.saved.emit(macro.id)

    def _set_macro(self, macro: Macro) -> None:
        self.macro = macro
        self.dirty = False
        self._undo.clear()
        self._loading_settings = True
        self._load_settings()
        self.refresh_list(select=0 if macro.actions else None)
        self._sync_buttons()

    # ================================================================== undo / dirty
    def _checkpoint(self) -> None:
        if self.macro is None:
            return
        self._undo.append(copy.deepcopy(self.macro.to_dict()))
        del self._undo[:-60]

    def undo(self) -> None:
        if self.macro is None or not self._undo:
            return
        keep = self.list.currentRow()
        restored = Macro.from_dict(self._undo.pop())
        restored.id = self.macro.id
        self.macro = restored
        self._mark_dirty()
        self._load_settings()
        self.refresh_list(select=min(keep, len(restored.actions) - 1) if restored.actions else None)

    def _edit_code(self) -> None:
        if self.macro is None:
            return
        original = macro_to_script(self.macro)
        dlg = ScriptDialog(self.services, self, mode="edit", text=original)
        if dlg.exec() != QDialog.Accepted or dlg.text().strip() == original.strip() or dlg.parsed is None:
            return
        parsed = dlg.parsed
        self._checkpoint()
        self.macro.actions = parsed.macro.actions
        if parsed.has_name:
            self.macro.name = parsed.macro.name
        if parsed.has_description:
            self.macro.description = parsed.macro.description
        if parsed.has_speed:
            self.macro.settings.speed_mode = parsed.macro.settings.speed_mode
        if parsed.has_repeat:
            self.macro.settings.repeat.mode = "count"
            self.macro.settings.repeat.count = parsed.macro.settings.repeat.count
        self._mark_dirty()
        self._load_settings()
        self.refresh_list(select=0 if self.macro.actions else None)

    def _mark_dirty(self) -> None:
        self.dirty = True
        self._sync_buttons()

    def _sync_buttons(self) -> None:
        has = self.macro is not None
        for w in (self.add_btn, self.save_btn, self.tabs, self.code_btn):
            w.setEnabled(has)
        self.undo_btn.setEnabled(bool(self._undo))
        row = self.list.currentRow()
        sel = has and 0 <= row < len(self.macro.actions)
        spec = self.macro.actions[row].spec if sel else None
        marker = bool(spec and spec.block in ("middle", "close"))
        self.up_btn.setEnabled(bool(sel and not marker))
        self.down_btn.setEnabled(bool(sel and not marker))
        self.dup_btn.setEnabled(bool(sel and not marker))
        self.del_btn.setEnabled(bool(sel))
        self.test_btn.setEnabled(bool(sel and spec and not spec.block))
        self.save_btn.setText("Save *" if self.dirty else "Save")

    # ================================================================== list
    def refresh_list(self, select: int | None = None) -> None:
        self._loading = True
        self.list.clear()
        if self.macro is not None:
            self._rows = am.describe(self.macro)
            for row in self._rows:
                self.list.addItem(self._make_item(row))
        self._loading = False
        if select is not None and 0 <= select < self.list.count():
            self.list.setCurrentRow(select)
        else:
            self._selected(-1)
        self._show_validation()
        self._sync_buttons()

    def _make_item(self, row: dict) -> QListWidgetItem:
        indent = "        " * row["depth"]
        flags = ""
        if row["confirm"]:
            flags += "   [asks first]"
        if not row["enabled"]:
            flags += "   [off]"
        warn = "⚠ " if row["problems"] else ""
        text = f"{indent}{warn}{row['icon']}  {row['summary']}{flags}"
        if row["note"]:
            text += f"      # {row['note']}"
        item = QListWidgetItem(text)
        font = QFont(item.font())
        if row["marker"]:
            font.setItalic(True)
            item.setForeground(QBrush(QColor("#8f9ab0")))
        if not row["enabled"]:
            font.setStrikeOut(True)
            item.setForeground(QBrush(QColor("#8f9ab0")))
        if row["problems"]:
            item.setForeground(QBrush(QColor("#ef4444")))
            item.setToolTip("\n".join(row["problems"]))
        item.setFont(font)
        return item

    def _update_row(self, index: int) -> None:
        if self.macro is None or not 0 <= index < len(self.macro.actions):
            return
        self._rows = am.describe(self.macro)
        new = self._make_item(self._rows[index])
        item = self.list.item(index)
        item.setText(new.text())
        item.setFont(new.font())
        item.setForeground(new.foreground())
        item.setToolTip(new.toolTip())
        self._show_validation()

    def _rows_moved(self, _parent, start: int, _end: int, _dest, row: int) -> None:
        if self._loading or self.macro is None:
            return
        target = row if row <= start else row - 1
        self._checkpoint()
        new = am.move_to(self.macro, start, target)
        if new is None:
            self._undo.pop()
        else:
            self._mark_dirty()
        QTimer.singleShot(0, lambda: self.refresh_list(select=new if new is not None else start))

    # ================================================================== operations
    def _insert_after(self) -> int | None:
        row = self.list.currentRow()
        return row if row >= 0 else None

    def _add(self, action_type: str, params: dict | None = None) -> None:
        if self.macro is None:
            return
        self._checkpoint()
        try:
            created = am.add_action(self.macro, action_type, self._insert_after(), params)
        except ValueError as exc:
            self._undo.pop()
            QMessageBox.information(self, "Cannot add here", str(exc))
            return
        self._mark_dirty()
        first = self.macro.actions.index(created[0])
        self.refresh_list(select=first)

    def _move(self, delta: int) -> None:
        row = self.list.currentRow()
        if self.macro is None or row < 0:
            return
        self._checkpoint()
        new = am.move_action(self.macro, row, delta)
        if new is None:
            self._undo.pop()
            return
        self._mark_dirty()
        self.refresh_list(select=new)

    def _duplicate(self) -> None:
        row = self.list.currentRow()
        if self.macro is None or row < 0:
            return
        self._checkpoint()
        try:
            copies = am.duplicate_action(self.macro, row)
        except ValueError as exc:
            self._undo.pop()
            QMessageBox.information(self, "Cannot duplicate", str(exc))
            return
        self._mark_dirty()
        self.refresh_list(select=self.macro.actions.index(copies[0]))

    def _delete(self) -> None:
        row = self.list.currentRow()
        if self.macro is None or row < 0:
            return
        spec = self.macro.actions[row].spec
        if spec and spec.block:
            if QMessageBox.question(self, "Delete block markers",
                                    "This removes the If/Repeat/Else markers but keeps the actions inside. Continue?"
                                    ) != QMessageBox.Yes:
                return
        self._checkpoint()
        am.delete_action(self.macro, row)
        self._mark_dirty()
        self.refresh_list(select=min(row, len(self.macro.actions) - 1) if self.macro.actions else None)

    def _test_step(self) -> None:
        row = self.list.currentRow()
        if self.macro is None or row < 0:
            return
        action = self.macro.actions[row]
        if action.spec is None or action.spec.block:
            return
        if not self.services.macros.exists(self.macro.id) and self.save() is False:
            return
        probe = Macro(name=f"Test step: {action.summary()[:60]}")
        probe.id = self.macro.id                      # so image templates are found
        probe.settings.speed_mode = self.macro.settings.speed_mode
        step = action.clone()
        step.enabled, step.confirm = True, False
        probe.actions = [step]
        result = self.services.manager.start(probe, RunOptions(source="desktop", countdown_s=3))
        if not result.ok:
            QMessageBox.warning(self, "Cannot test", result.message)
            return
        self.show_dashboard.emit(self.macro.id)

    # ================================================================== inspector
    def _clear_inspector(self) -> None:
        while self.action_layout.count():
            item = self.action_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._form = None

    def _show_inspector_empty(self) -> None:
        self._clear_inspector()
        self.action_layout.addWidget(muted("Select an action on the left to edit it, or add one with “＋ Add action”."))
        self.action_layout.addStretch(1)

    def _selected(self, row: int) -> None:
        self._sync_buttons()
        if self._loading:
            return
        self._form_checkpointed = False
        if self.macro is None or not 0 <= row < len(self.macro.actions):
            self._show_inspector_empty()
            return
        action = self.macro.actions[row]
        spec = action.spec
        self._clear_inspector()
        if spec is None:
            self.action_layout.addWidget(muted(f"Unknown action type '{action.type}'. Delete it or upgrade MacroForge."))
            self.action_layout.addStretch(1)
            return
        title = QLabel(f"{spec.icon}  {spec.label}")
        title.setStyleSheet("font-size: 17px; font-weight: 700;")
        self.action_layout.addWidget(title)
        self._form = ActionForm(spec, action.params, self.services, lambda: self.macro.id if self.macro else "")
        self._form.changed.connect(lambda: self._form_changed(row))
        self.action_layout.addWidget(self._form)
        if spec.risk == "caution":
            warn = QLabel("⚠ This action is listed in the safety review shown before the macro runs.")
            warn.setProperty("warn", True)
            warn.setWordWrap(True)
            self.action_layout.addWidget(warn)
        if not spec.block:
            self.action_layout.addWidget(self._common_box(action, row))
        self.action_layout.addStretch(1)

    def _common_box(self, action: Action, row: int) -> QWidget:
        box = QWidget()
        form = QFormLayout(box)
        form.setContentsMargins(0, 8, 0, 0)
        enabled = QCheckBox("Enabled (untick to skip this action without deleting it)")
        enabled.setChecked(action.enabled)
        confirm = QCheckBox("Ask me before this step runs")
        confirm.setChecked(action.confirm)
        custom = QCheckBox("Custom pause after this action")
        custom.setChecked(action.delay_after_ms is not None)
        delay = QSpinBox()
        delay.setRange(0, 3_600_000)
        delay.setSuffix(" ms")
        delay.setValue(action.delay_after_ms or 0)
        delay.setEnabled(custom.isChecked())
        note = QLineEdit(action.note)
        note.setPlaceholderText("Optional note shown in the list")
        note.setMaxLength(500)

        def apply():
            self._checkpoint_once()
            am.update_action(self.macro, row, note=note.text(), confirm=confirm.isChecked(),
                             enabled=enabled.isChecked(),
                             delay_after_ms=delay.value() if custom.isChecked() else None)
            delay.setEnabled(custom.isChecked())
            self._mark_dirty()
            self._update_row(row)

        for w, sig in ((enabled, enabled.toggled), (confirm, confirm.toggled), (custom, custom.toggled),
                       (delay, delay.valueChanged), (note, note.textEdited)):
            sig.connect(lambda *_: apply())
        form.addRow(enabled)
        form.addRow(confirm)
        form.addRow(custom, delay)
        form.addRow("Note", note)
        return box

    def _checkpoint_once(self) -> None:
        if not self._form_checkpointed:
            self._checkpoint()
            self._form_checkpointed = True

    def _form_changed(self, row: int) -> None:
        if self.macro is None or self._form is None or not 0 <= row < len(self.macro.actions):
            return
        self._checkpoint_once()
        am.update_action(self.macro, row, params=self._form.values())
        self._mark_dirty()
        self._update_row(row)

    # ================================================================== macro settings tab
    def _build_settings_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.setContentsMargins(8, 12, 8, 8)
        form.setVerticalSpacing(10)
        self.s_name = QLineEdit()
        self.s_name.setMaxLength(120)
        self.s_desc = QPlainTextEdit()
        self.s_desc.setFixedHeight(80)
        self.s_speed = QComboBox()
        for v, t in (("fast", "Fast - quick, for forgiving apps"), ("normal", "Normal"),
                     ("precision", "Precision - slow and verified")):
            self.s_speed.addItem(t, v)
        self.s_mode = QComboBox()
        for v, t in (("count", "Repeat a number of times"), ("infinite", "Repeat until I stop it"),
                     ("duration", "Repeat for a length of time")):
            self.s_mode.addItem(t, v)
        self.s_count = QSpinBox()
        self.s_count.setRange(1, 1_000_000)
        self.s_max = QSpinBox()
        self.s_max.setRange(0, 7 * 24 * 3600)
        self.s_max.setSuffix(" s")
        self.s_max.setSpecialValueText("No limit")
        self.s_delay = QDoubleSpinBox()
        self.s_delay.setRange(0, 3600)
        self.s_delay.setSuffix(" s")
        self.s_delay.setDecimals(2)
        self.s_unbounded = QCheckBox("Allow “until stopped” with no time limit")
        self.s_onerror = QComboBox()
        self.s_onerror.addItem("Stop the macro", "stop")
        self.s_onerror.addItem("Skip it and carry on", "continue")
        self.s_confirm = QCheckBox("Always ask me before this macro starts")
        self.s_note = muted("")
        form.addRow("Name", self.s_name)
        form.addRow("Description", self.s_desc)
        form.addRow("Speed mode", self.s_speed)
        form.addRow("Repeat", self.s_mode)
        form.addRow("Times", self.s_count)
        form.addRow("Maximum duration", self.s_max)
        form.addRow("Delay between runs", self.s_delay)
        form.addRow("", self.s_unbounded)
        form.addRow("If an action fails", self.s_onerror)
        form.addRow("", self.s_confirm)
        form.addRow(self.s_note)
        self._settings_widgets = (self.s_name, self.s_desc, self.s_speed, self.s_mode, self.s_count, self.s_max,
                                  self.s_delay, self.s_unbounded, self.s_onerror, self.s_confirm)
        self.s_name.textEdited.connect(self._settings_changed)
        self.s_desc.textChanged.connect(self._settings_changed)
        for c in (self.s_speed, self.s_mode, self.s_onerror):
            c.currentIndexChanged.connect(self._settings_changed)
        for s in (self.s_count, self.s_max, self.s_delay):
            s.valueChanged.connect(self._settings_changed)
        for c in (self.s_unbounded, self.s_confirm):
            c.toggled.connect(self._settings_changed)
        self._loading_settings = False
        return w

    def _load_settings(self) -> None:
        m = self.macro
        self._loading_settings = True
        try:
            if m is None:
                return
            self.s_name.setText(m.name)
            self.s_desc.setPlainText(m.description)
            self.s_speed.setCurrentIndex(max(0, self.s_speed.findData(m.settings.speed_mode)))
            r = m.settings.repeat
            self.s_mode.setCurrentIndex(max(0, self.s_mode.findData(r.mode)))
            self.s_count.setValue(max(1, r.count))
            self.s_max.setValue(r.max_duration_s)
            self.s_delay.setValue(r.delay_between_s)
            self.s_unbounded.setChecked(r.allow_unbounded)
            self.s_onerror.setCurrentIndex(max(0, self.s_onerror.findData(m.settings.on_error)))
            self.s_confirm.setChecked(m.settings.require_confirmation)
            self._sync_repeat_widgets()
        finally:
            self._loading_settings = False

    def _sync_repeat_widgets(self) -> None:
        mode = self.s_mode.currentData()
        self.s_count.setEnabled(mode == "count")
        self.s_max.setEnabled(mode != "count")
        self.s_unbounded.setEnabled(mode == "infinite")
        if mode == "infinite" and not self.s_max.value() and not self.s_unbounded.isChecked():
            self.s_note.setText("“Until stopped” needs a maximum duration - or tick the box above to allow it with "
                                "no limit. You can always stop it with the STOP button or the shortcut.")
        elif mode == "duration" and not self.s_max.value():
            self.s_note.setText("Set a maximum duration for this mode.")
        else:
            self.s_note.setText("")

    def _settings_changed(self, *_args) -> None:
        if self._loading_settings or self.macro is None:
            return
        self._checkpoint_once()
        m = self.macro
        m.name = self.s_name.text().strip()[:120] or m.name
        m.description = self.s_desc.toPlainText()[:2000]
        m.settings.speed_mode = self.s_speed.currentData()
        r = m.settings.repeat
        r.mode = self.s_mode.currentData()
        r.count = self.s_count.value()
        r.max_duration_s = self.s_max.value()
        r.delay_between_s = self.s_delay.value()
        r.allow_unbounded = self.s_unbounded.isChecked()
        m.settings.on_error = self.s_onerror.currentData()
        m.settings.require_confirmation = self.s_confirm.isChecked()
        self._sync_repeat_widgets()
        self._mark_dirty()
        self._show_validation()

    # ================================================================== validation / saving
    def _report(self):
        mid = self.macro.id
        return validate_macro(self.macro, asset_exists=lambda n: self.services.macros.asset_exists(mid, n))

    def _show_validation(self, popup: bool = False) -> None:
        if self.macro is None:
            self.validation.setText("")
            return
        report = self._report()
        risks = scan_risks(self.macro)
        if report.ok:
            msg = "✔ This macro can run."
            if report.warnings:
                msg += "  Notes: " + "; ".join(str(w) for w in report.warnings[:3])
            self.validation.setStyleSheet("color: #22c55e;")
        else:
            msg = "✖ Cannot run yet: " + "; ".join(str(e) for e in report.errors[:3])
            if len(report.errors) > 3:
                msg += f"  (+{len(report.errors) - 3} more)"
            self.validation.setStyleSheet("color: #ef4444;")
        if risks:
            msg += f"\n⚠ {len(risks)} item(s) will be shown in the safety review before it runs."
        self.validation.setText(msg)
        if popup:
            lines = [str(i) for i in report.issues] + [str(r) for r in risks]
            QMessageBox.information(self, "Check", "\n".join(lines) if lines else "No problems found.")

    def save(self) -> bool:
        if self.macro is None:
            return False
        try:
            self.services.macros.save(self.macro)
            self.services.macros.prune_assets(self.macro)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, "Could not save", str(exc))
            return False
        self.dirty = False
        self._sync_buttons()
        self._refresh_picker()
        self.saved.emit(self.macro.id)
        return True

    def _to_dashboard(self) -> None:
        if self.macro is None:
            return
        if self.dirty and not self.save():
            return
        self.show_dashboard.emit(self.macro.id)
