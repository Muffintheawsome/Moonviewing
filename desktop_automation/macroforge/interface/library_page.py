"""Saved Macros: browse, search, open, duplicate, rename, delete, import and export."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMessageBox, QPushButton, QWidget)

from ..core.script import macro_to_script
from ..services import Services
from ..storage.macro_manager import MacroImportError, MacroNotFound
from .script_dialog import ScriptDialog
from .widgets import Page, muted, style_kind


class LibraryPage(Page):
    changed = Signal(str)             # the library changed (id of the affected macro, may be "")
    edit_requested = Signal(str)
    dashboard_requested = Signal(str)

    def __init__(self, services: Services, parent: QWidget | None = None):
        super().__init__("Saved Macros", "Everything you have created, recorded or imported.", scroll=False, parent=parent)
        self.services = services
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search macros…")
        self.search.textChanged.connect(self.refresh)
        self.list = QListWidget()
        self.list.itemSelectionChanged.connect(self._sync)
        self.list.itemDoubleClicked.connect(lambda _i: self._edit())
        self.detail = muted("")
        self.detail.setMinimumHeight(48)

        self.run_btn = style_kind(QPushButton("Open on Dashboard"), "primary")
        self.edit_btn = QPushButton("Edit")
        self.dup_btn = QPushButton("Duplicate")
        self.rename_btn = QPushButton("Rename")
        self.export_btn = QPushButton("Export…")
        self.copy_code_btn = QPushButton("Copy code")
        self.copy_code_btn.setToolTip("Copy this macro as plain-text code that can be pasted into MacroForge anywhere")
        self.delete_btn = style_kind(QPushButton("Delete"), "danger")
        new_btn = QPushButton("New macro")
        paste_btn = style_kind(QPushButton("Paste code…"), "primary")
        paste_btn.setToolTip("Make a macro from text code - easy to write, copy and share")
        self.paste_btn = paste_btn
        import_btn = QPushButton("Import…")
        self.run_btn.clicked.connect(self._to_dashboard)
        self.edit_btn.clicked.connect(self._edit)
        self.dup_btn.clicked.connect(self._duplicate)
        self.rename_btn.clicked.connect(self._rename)
        self.export_btn.clicked.connect(self._export)
        self.copy_code_btn.clicked.connect(self._copy_code)
        self.delete_btn.clicked.connect(self._delete)
        new_btn.clicked.connect(self._new)
        paste_btn.clicked.connect(self._paste_code)
        import_btn.clicked.connect(self._import)

        top = QHBoxLayout()
        top.addWidget(self.search, 1)
        top.addWidget(new_btn)
        top.addWidget(paste_btn)
        top.addWidget(import_btn)
        actions = QHBoxLayout()
        for b in (self.run_btn, self.edit_btn, self.dup_btn, self.rename_btn, self.copy_code_btn, self.export_btn):
            actions.addWidget(b)
        actions.addStretch(1)
        actions.addWidget(self.delete_btn)
        self.body.addLayout(top)
        self.body.addWidget(self.list, 1)
        self.body.addWidget(self.detail)
        self.body.addLayout(actions)
        self.refresh()

    # ------------------------------------------------------------------ list
    def on_show(self) -> None:
        self.refresh()

    def refresh(self, *_args, select: str | None = None) -> None:
        wanted = select or self.current_id()
        q = self.search.text().strip().lower()
        self.list.clear()
        for info in self.services.macros.list_macros():
            if q and q not in info.name.lower() and q not in info.description.lower():
                continue
            item = QListWidgetItem(f"{info.name}\n{info.action_count} action{'' if info.action_count == 1 else 's'} · {info.speed_mode} · "
                                   f"edited {info.modified.replace('T', ' ').rstrip('Z')[:16]}")
            item.setData(Qt.UserRole, info.id)
            item.setData(Qt.UserRole + 1, info.description)
            self.list.addItem(item)
            if info.id == wanted:
                self.list.setCurrentItem(item)
        if self.list.currentItem() is None and self.list.count():
            self.list.setCurrentRow(0)
        self._sync()

    def current_id(self) -> str:
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item else ""

    def _sync(self) -> None:
        has = bool(self.current_id())
        for b in (self.run_btn, self.edit_btn, self.dup_btn, self.rename_btn, self.copy_code_btn, self.export_btn,
                  self.delete_btn):
            b.setEnabled(has)
        item = self.list.currentItem()
        self.detail.setText((item.data(Qt.UserRole + 1) or "No description.") if item else
                            ("No macros match." if self.search.text() else "No macros yet."))

    # ------------------------------------------------------------------ commands
    def _new(self) -> None:
        name, ok = QInputDialog.getText(self, "New macro", "Name:", text=self.services.macros.unique_name("New macro"))
        if ok and name.strip():
            macro = self.services.macros.create(self.services.macros.unique_name(name.strip()))
            macro.settings.speed_mode = self.services.config.speed_mode
            self.services.macros.save(macro)
            self.changed.emit(macro.id)
            self.refresh(select=macro.id)
            self.edit_requested.emit(macro.id)

    def _paste_code(self) -> None:
        dlg = ScriptDialog(self.services, self, mode="create")
        if dlg.exec() != QDialog.Accepted:
            return
        macro = dlg.build_macro()
        try:
            self.services.macros.save(macro)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Cannot create the macro", str(exc))
            return
        self.changed.emit(macro.id)
        self.refresh(select=macro.id)
        if dlg.open_editor:
            self.edit_requested.emit(macro.id)

    def _copy_code(self) -> None:
        try:
            macro = self.services.macros.load(self.current_id())
        except (MacroNotFound, ValueError) as exc:
            QMessageBox.warning(self, "Cannot copy", str(exc))
            return
        QApplication.clipboard().setText(macro_to_script(macro))
        self.detail.setText(f"The code for “{macro.name}” is on your clipboard. Paste it into a message, or into "
                            "Saved Macros → Paste code… on any computer.")

    def _edit(self) -> None:
        if self.current_id():
            self.edit_requested.emit(self.current_id())

    def _to_dashboard(self) -> None:
        if self.current_id():
            self.dashboard_requested.emit(self.current_id())

    def _duplicate(self) -> None:
        try:
            copy = self.services.macros.duplicate(self.current_id())
        except (MacroNotFound, ValueError, OSError) as exc:
            QMessageBox.warning(self, "Cannot duplicate", str(exc))
            return
        self.changed.emit(copy.id)
        self.refresh(select=copy.id)

    def _rename(self) -> None:
        mid = self.current_id()
        try:
            macro = self.services.macros.load(mid)
        except (MacroNotFound, ValueError) as exc:
            QMessageBox.warning(self, "Cannot rename", str(exc))
            return
        name, ok = QInputDialog.getText(self, "Rename macro", "New name:", text=macro.name)
        if ok and name.strip():
            self.services.macros.rename(mid, name.strip())
            self.changed.emit(mid)
            self.refresh(select=mid)

    def _delete(self) -> None:
        mid = self.current_id()
        item = self.list.currentItem()
        if not mid:
            return
        name = item.text().split("\n")[0]
        if QMessageBox.question(self, "Delete macro", f"Delete “{name}”?\nIt moves to the trash folder and is "
                                "kept for 30 days.", QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            self.services.macros.delete(mid)
        except (MacroNotFound, OSError) as exc:
            QMessageBox.warning(self, "Cannot delete", str(exc))
            return
        self.changed.emit(mid)
        self.refresh()

    def _export(self) -> None:
        mid = self.current_id()
        name = self.list.currentItem().text().split("\n")[0] if mid else "macro"
        safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in name).strip() or "macro"
        path, _ = QFileDialog.getSaveFileName(self, "Export macro", f"{safe}.macroforge.json", "MacroForge macro (*.json)")
        if not path:
            return
        try:
            self.services.macros.export_macro(mid, Path(path))
        except (MacroNotFound, OSError, ValueError) as exc:
            QMessageBox.warning(self, "Export failed", str(exc))
            return
        QMessageBox.information(self, "Exported", f"Saved to {path}")

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import macro", "", "MacroForge macro (*.json)")
        if not path:
            return
        try:
            macro = self.services.macros.import_macro(Path(path))
        except MacroImportError as exc:
            QMessageBox.warning(self, "Cannot import", str(exc))
            return
        self.changed.emit(macro.id)
        self.refresh(select=macro.id)
        QMessageBox.information(self, "Imported", f"Imported “{macro.name}”.\n\nImported macros always show a safety "
                                "review before they run for the first time - read it before approving.")
