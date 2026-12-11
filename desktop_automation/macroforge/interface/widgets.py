"""Small reusable pieces shared by the pages."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from ..core.emergency_controller import parse_hotkey


def pretty_hotkey(text: str) -> str:
    """``<ctrl>+<alt>+s`` -> ``Ctrl + Alt + S``."""
    out = []
    for t in parse_hotkey(text):
        out.append(t.upper() if len(t) == 1 else t.replace("_", " ").title().replace("Ctrl", "Ctrl"))
    return " + ".join(out)


def style_kind(button: QPushButton, kind: str) -> QPushButton:
    button.setProperty("kind", kind)
    button.style().unpolish(button)
    button.style().polish(button)
    return button


def heading(text: str) -> QLabel:
    label = QLabel(text.upper())
    label.setProperty("heading", True)
    return label


def muted(text: str, wrap: bool = True) -> QLabel:
    label = QLabel(text)
    label.setProperty("muted", True)
    label.setWordWrap(wrap)
    return label


class Card(QFrame):
    def __init__(self, title: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(18, 16, 18, 16)
        self.layout_.setSpacing(10)
        if title:
            self.layout_.addWidget(heading(title))

    def add(self, widget_or_layout):
        if isinstance(widget_or_layout, QWidget):
            self.layout_.addWidget(widget_or_layout)
        else:
            self.layout_.addLayout(widget_or_layout)
        return widget_or_layout


class Page(QWidget):
    """A page with a title block and a vertical body; optionally scrollable."""

    def __init__(self, title: str, subtitle: str = "", scroll: bool = True, parent: QWidget | None = None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(28, 22, 28, 18)
        outer.setSpacing(4)
        t = QLabel(title)
        t.setObjectName("pageTitle")
        outer.addWidget(t)
        if subtitle:
            s = QLabel(subtitle)
            s.setObjectName("pageSubtitle")
            s.setWordWrap(True)
            outer.addWidget(s)
        outer.addSpacing(10)
        body = QWidget()
        self.body = QVBoxLayout(body)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(14)
        if scroll:
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setFrameShape(QFrame.NoFrame)
            area.setWidget(body)
            body.setObjectName("scrollBody")
            outer.addWidget(area, 1)
        else:
            outer.addWidget(body, 1)

    def on_show(self) -> None:         # called by the window whenever the page becomes visible
        pass

    def can_leave(self) -> bool:       # called before navigating away (unsaved changes...)
        return True


class StatusPill(QLabel):
    COLORS = {"idle": "#8f9ab0", "preflight": "#f59e0b", "countdown": "#f59e0b", "running": "#22c55e",
              "paused": "#f59e0b", "stopping": "#ef4444", "finished": "#22c55e", "stopped": "#f59e0b",
              "failed": "#ef4444"}
    LABELS = {"idle": "Ready", "preflight": "Waiting for your approval", "countdown": "Starting soon",
              "running": "Running", "paused": "Paused", "stopping": "Stopping", "finished": "Finished",
              "stopped": "Stopped", "failed": "Failed"}

    def __init__(self):
        super().__init__("Ready")
        self.set_state("idle")

    def set_state(self, state: str, text: str | None = None) -> None:
        color = self.COLORS.get(state, "#8f9ab0")
        self.setText("●  " + (text or self.LABELS.get(state, state.title())))
        self.setStyleSheet(
            f"color: {color}; background: transparent; border: 1px solid {color}; border-radius: 13px;"
            "padding: 5px 14px; font-weight: 700; font-size: 13px;")
        self.setSizePolicy(self.sizePolicy().horizontalPolicy(), self.sizePolicy().verticalPolicy())
