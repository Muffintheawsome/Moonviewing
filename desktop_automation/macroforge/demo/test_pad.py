"""MacroForge Test Pad - a harmless window for trying out automation.

It contains a text box, three click targets, a draggable handle and a scroll
area, and counts what it receives.  It never touches files (except the
optional ``--report`` file you name yourself) and has no network access, so a
macro that misbehaves here cannot damage anything.

Run it directly:   python test_pad.py --pos 100,100
The demo macro in MacroForge starts it for you with ``{testpad}``.

The window is frameless and every control has a fixed position, so the demo
macro's coordinates are exact on every platform and window manager.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "0")   # 1 Qt pixel == 1 screen pixel

from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtWidgets import (QApplication, QFrame, QLabel, QLineEdit, QPlainTextEdit,  # noqa: E402
                               QPushButton, QWidget)

TITLE = "MacroForge Test Pad"
SIZE = (520, 360)


class Pad(QWidget):
    def __init__(self, pos: tuple[int, int], report: str | None):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setWindowTitle(TITLE)
        self.setFixedSize(*SIZE)
        self.move(*pos)
        self.report = report
        self.state = {"text": "", "clicks": 0, "doubles": 0, "rights": 0, "handle_x": 22,
                      "scroll": 0, "keys": [], "closed": False}
        self.setStyleSheet("""
            QWidget { background: #20242d; color: #e8ebf2; font-family: 'Segoe UI', 'DejaVu Sans', sans-serif;
                      font-size: 13px; }
            QPushButton { background: #3b6ef5; border: none; border-radius: 6px; color: white; }
            QPushButton:hover { background: #5a86ff; }
            QLineEdit, QPlainTextEdit { background: #151820; border: 1px solid #3a4150; border-radius: 6px;
                                        padding: 2px 6px; }
        """)
        QLabel("MacroForge Test Pad  -  a safe place to try automation", self).setGeometry(20, 14, 480, 24)
        QLabel("Nothing here can change your files or settings.", self).setGeometry(20, 34, 480, 18)

        self.name = QLineEdit(self)
        self.name.setGeometry(20, 60, 300, 32)
        self.name.setPlaceholderText("Type here")
        self.name.textChanged.connect(lambda t: self._set(text=t))

        self.btn = QPushButton("Click me", self)
        self.btn.setGeometry(340, 60, 160, 32)
        self.btn.clicked.connect(lambda: self._bump("clicks", "Single click"))

        self.dbl = QPushButton("Double-click me", self)
        self.dbl.setGeometry(340, 110, 160, 32)
        self.dbl.installEventFilter(self)

        self.right = QPushButton("Right-click me", self)
        self.right.setGeometry(340, 160, 160, 32)
        self.right.installEventFilter(self)

        track = QFrame(self)
        track.setGeometry(20, 130, 300, 40)
        track.setStyleSheet("background: #151820; border: 1px solid #3a4150; border-radius: 6px;")
        QLabel("drag the handle  ->", self).setGeometry(120, 140, 180, 20)
        self.handle = QFrame(self)
        self.handle.setGeometry(22, 132, 36, 36)
        self.handle.setStyleSheet("background: #2ecc71; border-radius: 6px;")
        self.handle.installEventFilter(self)
        self._drag_from = None

        self.counts = QLabel(self)
        self.counts.setGeometry(20, 190, 480, 20)
        self.log = QPlainTextEdit(self)
        self.log.setGeometry(20, 218, 480, 92)
        self.log.setReadOnly(True)

        self.scroll_area = QLabel("scroll the wheel over me", self)
        self.scroll_area.setGeometry(20, 320, 300, 28)
        self.scroll_area.setStyleSheet("background: #151820; border: 1px solid #3a4150; border-radius: 6px;"
                                       "padding-left: 8px;")
        self.scroll_area.installEventFilter(self)

        close = QPushButton("Close test pad", self)
        close.setGeometry(380, 320, 120, 28)
        close.setStyleSheet("background: #d64550;")
        close.clicked.connect(self.close)
        self._refresh()

    # ----------------------------------------------------------------- state
    def _say(self, text: str) -> None:
        self.log.appendPlainText(text)

    def _set(self, **kw) -> None:
        self.state.update(kw)
        self._refresh()

    def _bump(self, key: str, what: str) -> None:
        self.state[key] += 1
        self._say(what)
        self._refresh()

    def _refresh(self) -> None:
        s = self.state
        self.counts.setText(f"Clicks: {s['clicks']}   Double: {s['doubles']}   Right: {s['rights']}   "
                            f"Handle: {s['handle_x'] - 22}   Scroll: {s['scroll']}")
        self._write()

    def _write(self) -> None:
        if self.report:
            try:
                with open(self.report, "w", encoding="utf-8") as fh:
                    json.dump(self.state, fh)
            except OSError:
                pass

    # ----------------------------------------------------------------- events
    def eventFilter(self, obj, ev):
        t = ev.type()
        if obj is self.dbl and t == QEvent.MouseButtonDblClick:
            self._bump("doubles", "Double click")
        elif obj is self.right and t == QEvent.MouseButtonPress and ev.button() == Qt.RightButton:
            self._bump("rights", "Right click")
        elif obj is self.scroll_area and t == QEvent.Wheel:
            self._bump("scroll", f"Scroll {ev.angleDelta().y()}")
        elif obj is self.handle:
            if t == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
                self._drag_from = (ev.globalPosition().x(), self.handle.x())
                return True
            if t == QEvent.MouseMove and self._drag_from is not None:
                gx0, hx0 = self._drag_from
                x = max(22, min(282, int(hx0 + ev.globalPosition().x() - gx0)))
                self.handle.move(x, self.handle.y())
                self._set(handle_x=x)
                return True
            if t == QEvent.MouseButtonRelease:
                if self._drag_from is not None:
                    self._say(f"Handle dropped at {self.state['handle_x'] - 22}")
                self._drag_from = None
                return True
        return super().eventFilter(obj, ev)

    def keyPressEvent(self, ev):
        self.state["keys"].append(ev.text() or str(ev.key()))
        self.state["keys"] = self.state["keys"][-50:]
        self._write()
        super().keyPressEvent(ev)

    def closeEvent(self, ev):
        self.state["closed"] = True
        self._write()
        super().closeEvent(ev)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=TITLE)
    ap.add_argument("--pos", default="100,100", help="window position x,y in screen pixels")
    ap.add_argument("--report", default=None, help="write the pad's state to this JSON file as it changes")
    args = ap.parse_args(argv)
    try:
        x, y = (int(v) for v in args.pos.split(","))
    except ValueError:
        ap.error("--pos must look like 100,100")
    app = QApplication.instance() or QApplication(sys.argv[:1])
    pad = Pad((x, y), args.report)
    pad.show()
    pad.raise_()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
