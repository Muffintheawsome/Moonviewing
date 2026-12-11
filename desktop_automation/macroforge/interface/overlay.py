"""The always-visible "automation is running" badge.

A small pill at the top of the primary screen, on top of every window, that
tells anyone looking at the screen that MacroForge is controlling the mouse
and keyboard and how to stop it.  It ignores the mouse completely (clicks go
straight through it) so it can never intercept the macro's own clicks.
"""
from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QPainter
from PySide6.QtWidgets import QWidget


class RunningBadge(QWidget):
    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                         Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._text = ""
        self._color = QColor("#ef4444")
        self._blink = True
        self.setFixedHeight(40)

    def show_state(self, state: str, name: str, stop_hint: str, countdown: int | None = None) -> None:
        label = {"preflight": "waiting for approval", "countdown": f"starting in {countdown or ''}".strip(),
                 "running": "running", "paused": "PAUSED", "stopping": "stopping"}.get(state, state)
        self._color = QColor("#f59e0b" if state in ("paused", "preflight", "countdown") else "#ef4444")
        self._text = f"MacroForge automation {label}  ·  {name}  ·  {stop_hint} to stop"
        font = QFont(self.font())
        font.setPointSize(10)
        font.setBold(True)
        self.setFont(font)
        width = QFontMetrics(font).horizontalAdvance(self._text) + 64
        self.setFixedWidth(min(max(width, 320), 900))
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.move(geo.x() + (geo.width() - self.width()) // 2, geo.y() + 6)
        if not self.isVisible():
            self.show()
        self.raise_()
        self.update()

    def show_text(self, text: str, color: str = "#ef4444") -> None:
        """A custom message (used by the recorder)."""
        self._color = QColor(color)
        self._text = text
        font = QFont(self.font())
        font.setPointSize(10)
        font.setBold(True)
        self.setFont(font)
        self.setFixedWidth(min(max(QFontMetrics(font).horizontalAdvance(text) + 64, 320), 900))
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            self.move(geo.x() + (geo.width() - self.width()) // 2, geo.y() + 6)
        if not self.isVisible():
            self.show()
        self.update()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(14, 17, 23, 235))
        p.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 20, 20)
        p.setBrush(self._color)
        p.drawEllipse(16, self.height() // 2 - 6, 12, 12)
        p.setPen(QColor("white"))
        p.drawText(QRect(38, 0, self.width() - 48, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self._text)
        p.end()
