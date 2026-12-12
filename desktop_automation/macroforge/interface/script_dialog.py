"""Paste (or edit) macro code: type or paste text, see what it will do, create the macro.

Two modes:

* ``create`` - a new macro is made from the code (Saved Macros -> Paste code...);
* ``edit``   - the code of the macro being edited is shown and can be changed or copied (Macro Editor -> Code...).

Nothing here runs anything.  Pasted code only ever becomes a macro; running it still needs START and the
usual safety review.
"""
from __future__ import annotations

from html import escape

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QPlainTextEdit, QPushButton, QSplitter, QTextBrowser, QVBoxLayout, QWidget)

from ..core.macro import Macro
from ..core.script import EXAMPLES, ParsedScript, help_text, parse_script
from ..editor import action_manager as am
from ..services import Services
from .theme import palette
from .widgets import muted, style_kind

PLACEHOLDER = """Paste code here, or pick an example above. For instance:

open website google.com
wait for screen to settle
type weather today
press enter
"""


class CodeHelpDialog(QDialog):
    """Everything that can be written, with an example for each line."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("What can I write?")
        self.resize(640, 620)
        box = QPlainTextEdit(help_text())
        box.setReadOnly(True)
        box.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        copy = QPushButton("Copy")
        copy.clicked.connect(lambda: QApplication.clipboard().setText(box.toPlainText()))
        close = style_kind(QPushButton("Close"), "primary")
        close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addWidget(copy)
        row.addStretch(1)
        row.addWidget(close)
        lay = QVBoxLayout(self)
        lay.addWidget(box, 1)
        lay.addLayout(row)


class ScriptDialog(QDialog):
    def __init__(self, services: Services, parent: QWidget | None = None, *, mode: str = "create",
                 text: str = "", name: str = ""):
        super().__init__(parent)
        self.services = services
        self.mode = mode
        self.parsed: ParsedScript | None = None
        self.open_editor = False
        self._original = text
        self.setWindowTitle("Paste macro code" if mode == "create" else "Macro code")
        self.resize(940, 640)
        self._colors = palette(services.config.theme)

        # ---------------------------------------------------------------- top row
        intro = muted("Write or paste your steps, one per line. Nothing runs when you create the macro - you press START "
                      "later and approve the safety review. Only paste code from people you trust, and read it first."
                      if mode == "create" else
                      "This is the macro as text. Change it, copy it to share, or paste new code over it, then press Apply.")
        self.examples = QComboBox()
        self.examples.addItem("Examples - pick one to try…", None)
        for ex in EXAMPLES:
            self.examples.addItem(ex.title, ex.code)
            self.examples.setItemData(self.examples.count() - 1, ex.about, Qt.ToolTipRole)
        self.examples.activated.connect(self._load_example)
        self.name_edit = QLineEdit(name)
        self.name_edit.setPlaceholderText("Name (optional - or use a first line like  @name My macro )")
        self.name_edit.setMaxLength(120)
        top = QHBoxLayout()
        if mode == "create":
            top.addWidget(self.name_edit, 1)
        else:
            top.addStretch(1)
        top.addWidget(self.examples)
        help_btn = QPushButton("?  What can I write?")
        help_btn.clicked.connect(lambda: CodeHelpDialog(self).exec())
        top.addWidget(help_btn)

        # ---------------------------------------------------------------- code + preview
        self.code = QPlainTextEdit()
        self.code.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.code.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.code.setPlaceholderText(PLACEHOLDER)
        self.code.setPlainText(text)
        self.code.setAcceptDrops(True)
        self.preview = QListWidget()
        self.preview.setSelectionMode(QListWidget.NoSelection)
        self.preview.setFocusPolicy(Qt.NoFocus)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(8, 0, 0, 0)
        rl.addWidget(muted("WHAT THIS WILL DO"))
        rl.addWidget(self.preview, 1)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 8, 0)
        ll.addWidget(muted("YOUR CODE"))
        ll.addWidget(self.code, 1)
        split = QSplitter(Qt.Horizontal)
        split.addWidget(left)
        split.addWidget(right)
        split.setStretchFactor(0, 5)
        split.setStretchFactor(1, 4)

        self.problems = QTextBrowser()
        self.problems.setMaximumHeight(118)
        self.problems.setOpenLinks(False)
        self.status = QLabel("")
        self.status.setWordWrap(True)

        # ---------------------------------------------------------------- buttons
        copy_btn = QPushButton("Copy code")
        copy_btn.clicked.connect(self._copy)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        row = QHBoxLayout()
        row.addWidget(copy_btn)
        row.addWidget(self.status, 1)
        row.addWidget(cancel)
        if mode == "create":
            self.create_btn = style_kind(QPushButton("Create macro"), "primary")
            self.create_edit_btn = QPushButton("Create and open in editor")
            self.create_btn.clicked.connect(lambda: self._finish(False))
            self.create_edit_btn.clicked.connect(lambda: self._finish(True))
            row.addWidget(self.create_edit_btn)
            row.addWidget(self.create_btn)
            self._ok_buttons = (self.create_btn, self.create_edit_btn)
        else:
            self.apply_btn = style_kind(QPushButton("Apply to this macro"), "primary")
            self.apply_btn.clicked.connect(lambda: self._finish(False))
            row.addWidget(self.apply_btn)
            self._ok_buttons = (self.apply_btn,)

        lay = QVBoxLayout(self)
        lay.addWidget(intro)
        lay.addLayout(top)
        lay.addWidget(split, 1)
        lay.addWidget(self.problems)
        lay.addLayout(row)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(220)
        self._timer.timeout.connect(self._reparse)
        self.code.textChanged.connect(self._timer.start)
        self.name_edit.textChanged.connect(lambda *_: self._timer.start())
        self._reparse()

    # ================================================================== reading the code
    def text(self) -> str:
        return self.code.toPlainText()

    def _reparse(self) -> None:
        self._timer.stop()
        text = self.text()
        self.parsed = parse_script(text, name=self.name_edit.text().strip() or None)
        p = self.parsed
        self.preview.clear()
        for row in am.describe(p.macro):
            warn = "⚠ " if row["problems"] else ""
            self.preview.addItem("      " * row["depth"] + f"{warn}{row['icon']}  {row['summary']}")
        c = self._colors
        if p.problems:
            lines = []
            for prob in p.problems:
                color, mark = (c["stop"], "✖") if prob.level == "error" else (c["warn"], "⚠")
                lines.append(f'<span style="color:{color}">{mark} {escape(str(prob))}</span>')
            self.problems.setHtml("<br>".join(lines))
        else:
            self.problems.setHtml(f'<span style="color:{c["go"]}">✔ No problems found.</span>')
        n = len(p.macro.actions)
        ready = p.ok and n > 0
        for b in self._ok_buttons:
            b.setEnabled(ready)
        errors, warnings = len(p.errors), len(p.warnings)
        if not text.strip():
            self.status.setText("")
        elif errors:
            self.status.setText(f"{errors} problem{'s' if errors != 1 else ''} to fix first")
        else:
            self.status.setText(f"{n} step{'s' if n != 1 else ''}" + (f" · {warnings} to look at" if warnings else ""))

    def _load_example(self, index: int) -> None:
        code = self.examples.itemData(index)
        if code:
            self.code.setPlainText(code)
        self.examples.setCurrentIndex(0)

    def _copy(self) -> None:
        QApplication.clipboard().setText(self.text())
        self.status.setText("Code copied to the clipboard.")

    # ================================================================== result
    def _finish(self, open_editor: bool) -> None:
        self._reparse()
        if self.parsed is None or not self.parsed.ok or not self.parsed.macro.actions:
            return
        self.open_editor = open_editor
        self.accept()

    def build_macro(self) -> Macro:
        """The new macro for ``create`` mode (named, with the user's default speed unless the code sets one)."""
        assert self.parsed is not None
        macro = self.parsed.macro
        wanted = self.name_edit.text().strip() or macro.name
        macro.name = self.services.macros.unique_name(wanted)
        if not self.parsed.has_speed:
            macro.settings.speed_mode = self.services.config.speed_mode
        return macro

    def changed(self) -> bool:
        return self.text().strip() != self._original.strip()
