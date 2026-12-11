"""Shows the engine's questions (confirmations, text entry) as dialogs.

The engine asks from its worker thread through :class:`PromptBroker`.  This
module receives the question on the GUI thread (through Qt signals, which are
queued across threads) and shows a dialog that does *not* block the main
window - so the STOP button keeps working while a question is open.

Safety details
--------------
* The default button of a confirmation is **Decline**; pressing Enter or
  Escape never approves anything.
* If the engine stops (or the question is answered on the phone) the dialog
  closes by itself.
* Text/secret prompts are only ever answered here, never over the network.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QVBoxLayout, QWidget)

from ..core.prompts import Confirmation, PromptBroker, PromptRequest


class PromptBridge(QObject):
    """Thread-safe adapter between PromptBroker callbacks and Qt signals."""

    prompt = Signal(object)       # PromptRequest
    resolved = Signal(str)        # prompt id
    notify = Signal(object)       # {"title","message","level"}

    def __init__(self, broker: PromptBroker, parent: QObject | None = None):
        super().__init__(parent)
        self.broker = broker
        self._unsubscribe = broker.subscribe(self._on_event, "desktop")

    def _on_event(self, event: str, payload) -> None:      # called from any thread
        if event == "prompt":
            self.prompt.emit(payload)
        elif event == "resolved":
            self.resolved.emit(payload)
        elif event == "notify":
            self.notify.emit(payload)

    def close(self) -> None:
        self._unsubscribe()


class _PromptDialog(QDialog):
    def __init__(self, req: PromptRequest, parent: QWidget | None):
        super().__init__(parent, Qt.Dialog | Qt.WindowStaysOnTopHint | Qt.WindowTitleHint | Qt.CustomizeWindowHint)
        self.req = req
        self.setWindowTitle(req.title or "MacroForge")
        self.setMinimumWidth(460)
        self.setModal(False)                 # never freeze the main window / its STOP button
        self.answered = False


class ConfirmDialog(_PromptDialog):
    def __init__(self, req: PromptRequest, broker: PromptBroker, parent: QWidget | None):
        super().__init__(req, parent)
        self.broker = broker
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        title = QLabel(req.title)
        title.setStyleSheet("font-size: 17px; font-weight: 700;")
        lay.addWidget(title)
        msg = QLabel(req.message)
        msg.setWordWrap(True)
        lay.addWidget(msg)
        for line in req.details:
            d = QLabel("•  " + line)
            d.setWordWrap(True)
            d.setProperty("warn", True)
            lay.addWidget(d)
        self.trust = QCheckBox("Don't ask again for this macro (until it is changed)")
        self.trust.setVisible(req.offer_trust)
        lay.addWidget(self.trust)
        row = QHBoxLayout()
        self.decline = QPushButton("Decline")
        self.decline.setProperty("kind", "stop")
        self.decline.setStyleSheet("font-size: 14px; padding: 10px 18px;")
        self.approve = QPushButton("Approve and continue")
        self.approve.setProperty("kind", "primary")
        self.approve.setStyleSheet("font-size: 14px; padding: 10px 18px;")
        row.addStretch(1)
        row.addWidget(self.decline)
        row.addWidget(self.approve)
        lay.addLayout(row)
        self.decline.setDefault(True)
        self.decline.setFocus()
        self.decline.clicked.connect(lambda: self._answer(False))
        self.approve.clicked.connect(lambda: self._answer(True))

    def _answer(self, ok: bool) -> None:
        self.answered = True
        self.broker.answer(self.req.id, Confirmation(ok, bool(ok and self.trust.isChecked())))
        self.close()

    def reject(self) -> None:               # Esc or the window close button = decline
        if not self.answered:
            self._answer(False)
        super().reject()

    def closeEvent(self, event) -> None:
        if not self.answered:
            self.answered = True
            self.broker.answer(self.req.id, Confirmation(False))
        super().closeEvent(event)


class TextDialog(_PromptDialog):
    def __init__(self, req: PromptRequest, broker: PromptBroker, parent: QWidget | None):
        super().__init__(req, parent)
        self.broker = broker
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        title = QLabel(req.title)
        title.setStyleSheet("font-size: 17px; font-weight: 700;")
        lay.addWidget(title)
        msg = QLabel(req.message)
        msg.setWordWrap(True)
        lay.addWidget(msg)
        self.edit = QLineEdit()
        if req.secret:
            self.edit.setEchoMode(QLineEdit.Password)
            hint = QLabel("What you type is used once and is never saved or logged.")
            hint.setProperty("muted", True)
            lay.addWidget(self.edit)
            lay.addWidget(hint)
        else:
            lay.addWidget(self.edit)
        row = QHBoxLayout()
        cancel = QPushButton("Cancel")
        ok = QPushButton("OK")
        ok.setProperty("kind", "primary")
        row.addStretch(1)
        row.addWidget(cancel)
        row.addWidget(ok)
        lay.addLayout(row)
        ok.setDefault(True)
        cancel.clicked.connect(lambda: self._answer(None))
        ok.clicked.connect(lambda: self._answer(self.edit.text()))
        self.edit.returnPressed.connect(lambda: self._answer(self.edit.text()))
        self.edit.setFocus()

    def _answer(self, value) -> None:
        self.answered = True
        self.broker.answer(self.req.id, value)      # None = cancelled
        self.edit.clear()
        self.close()

    def reject(self) -> None:
        if not self.answered:
            self._answer(None)
        super().reject()

    def closeEvent(self, event) -> None:
        if not self.answered:
            self.answered = True
            self.broker.answer(self.req.id, None)
        super().closeEvent(event)


class PromptPresenter(QObject):
    """Opens a dialog for each question and closes it when the question is over."""

    def __init__(self, bridge: PromptBridge, parent_window: QWidget):
        super().__init__(parent_window)
        self.bridge = bridge
        self.window = parent_window
        self._open: dict[str, _PromptDialog] = {}
        bridge.prompt.connect(self._show)
        bridge.resolved.connect(self._close)
        # questions that were already waiting when the window was created
        for req in bridge.broker.pending():
            self._show(req)

    def _show(self, req: PromptRequest) -> None:
        if req.id in self._open:
            return
        cls = TextDialog if req.kind == "text" else ConfirmDialog
        dlg = cls(req, self.bridge.broker, None)       # no parent: stays visible if the main window is minimised
        self._open[req.id] = dlg
        dlg.finished.connect(lambda _=0, i=req.id: self._open.pop(i, None))
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _close(self, prompt_id: str) -> None:
        dlg = self._open.pop(prompt_id, None)
        if dlg is not None:
            dlg.answered = True                 # answered elsewhere (phone) or cancelled: don't answer again
            dlg.close()
