"""Pick a point or a rectangle directly from a picture of the screen.

How it works: the app hides its own window, takes a screenshot of the whole
virtual desktop, shows it full-screen and lets you click/drag on it.  Because
the screenshot and the overlay cover exactly the same area, a position on the
overlay maps proportionally to a real screen pixel - this stays correct on
scaled (125 %/150 %) and mixed-DPI multi-monitor setups.

Returned coordinates are in the same pixel space the engine uses (monitor 0 =
the whole virtual desktop).
"""
from __future__ import annotations

import sys
from typing import Callable

from PIL import Image
from PySide6.QtCore import QEventLoop, QPoint, QPointF, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QKeyEvent, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from ..utils.screens import Monitor, virtual_bounds


class CaptureError(RuntimeError):
    pass


def grab_desktop(monitors: list[Monitor]) -> tuple[Image.Image, tuple[int, int]]:
    """Screenshot of the whole virtual desktop and its top-left corner (in screen pixels)."""
    try:
        from PIL import ImageGrab
    except Exception as exc:                       # pragma: no cover
        raise CaptureError(f"Screenshots are unavailable: {exc}") from exc
    left, top, w, h = virtual_bounds(monitors)
    try:
        if sys.platform.startswith("win"):
            img = ImageGrab.grab(bbox=(left, top, left + w, top + h), all_screens=True)
        else:
            img = ImageGrab.grab(bbox=(left, top, left + w, top + h))
    except Exception as exc:
        raise CaptureError(
            f"Could not take a screenshot ({exc}). On Linux this needs an X11 session; "
            "on macOS grant Screen Recording permission.") from exc
    return img.convert("RGB"), (left, top)


def _to_qimage(img: Image.Image) -> QImage:
    data = img.tobytes("raw", "RGB")
    qimg = QImage(data, img.width, img.height, img.width * 3, QImage.Format_RGB888)
    return qimg.copy()            # detach from the Python bytes buffer


class _Overlay(QWidget):
    def __init__(self, image: Image.Image, origin: tuple[int, int], mode: str, hint: str):
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_DeleteOnClose, False)
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.mode = mode
        self.hint = hint
        self.image = image
        self.origin = origin
        self.pixmap = QPixmap.fromImage(_to_qimage(image))
        self.result = None
        self.cursor_pos = QPoint(0, 0)
        self.drag_start: QPoint | None = None
        self.loop = QEventLoop(self)
        screens = QGuiApplication.screens()
        geo = screens[0].virtualGeometry() if screens else QRect(0, 0, image.width, image.height)
        self.setGeometry(geo)

    # -- coordinate mapping: widget pixel -> real screen pixel
    def to_screen(self, p: QPoint | QPointF) -> tuple[int, int]:
        sx = self.image.width / max(1, self.width())
        sy = self.image.height / max(1, self.height())
        return (self.origin[0] + int(round(p.x() * sx)), self.origin[1] + int(round(p.y() * sy)))

    def to_image(self, p: QPoint) -> tuple[int, int]:
        sx = self.image.width / max(1, self.width())
        sy = self.image.height / max(1, self.height())
        return (max(0, min(self.image.width, int(round(p.x() * sx)))),
                max(0, min(self.image.height, int(round(p.y() * sy)))))

    def run(self):
        self.showFullScreen() if len(QGuiApplication.screens()) <= 1 else self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()
        self.loop.exec()
        return self.result

    def _finish(self, result) -> None:
        self.result = result
        self.hide()
        self.loop.quit()

    # -- events
    def keyPressEvent(self, e: QKeyEvent) -> None:
        if e.key() == Qt.Key_Escape:
            self._finish(None)

    def mouseMoveEvent(self, e) -> None:
        self.cursor_pos = e.position().toPoint()
        self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.RightButton:
            self._finish(None)
            return
        if e.button() != Qt.LeftButton:
            return
        self.cursor_pos = e.position().toPoint()
        if self.mode == "point":
            self._finish(self.to_screen(e.position()))
        else:
            self.drag_start = e.position().toPoint()

    def mouseReleaseEvent(self, e) -> None:
        if self.mode == "point" or self.drag_start is None or e.button() != Qt.LeftButton:
            return
        a, b = self.drag_start, e.position().toPoint()
        self.drag_start = None
        x0, y0 = self.to_image(QPoint(min(a.x(), b.x()), min(a.y(), b.y())))
        x1, y1 = self.to_image(QPoint(max(a.x(), b.x()), max(a.y(), b.y())))
        if x1 - x0 < 4 or y1 - y0 < 4:
            self.update()
            return                                   # a stray click, not a selection
        crop = self.image.crop((x0, y0, x1, y1))
        self._finish((crop, (self.origin[0] + x0, self.origin[1] + y0, x1 - x0, y1 - y0)))

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.drawPixmap(self.rect(), self.pixmap)
        p.fillRect(self.rect(), QColor(0, 0, 0, 90))
        if self.drag_start is not None:
            r = QRect(self.drag_start, self.cursor_pos).normalized()
            p.drawPixmap(r, self.pixmap, QRectF(
                r.x() * self.pixmap.width() / self.width(), r.y() * self.pixmap.height() / self.height(),
                r.width() * self.pixmap.width() / self.width(), r.height() * self.pixmap.height() / self.height()))
            p.setPen(QPen(QColor("#4c8dff"), 2))
            p.drawRect(r)
            sx, sy = self.to_screen(r.topLeft())
            ex, ey = self.to_screen(r.bottomRight())
            label = f"{sx}, {sy}   {ex - sx} x {ey - sy}"
        else:
            sx, sy = self.to_screen(self.cursor_pos)
            label = f"{sx}, {sy}"
        p.setPen(QPen(QColor(76, 141, 255, 200), 1))
        p.drawLine(self.cursor_pos.x(), 0, self.cursor_pos.x(), self.height())
        p.drawLine(0, self.cursor_pos.y(), self.width(), self.cursor_pos.y())
        font = QFont()
        font.setPointSize(11)
        font.setBold(True)
        p.setFont(font)
        box = QRect(self.cursor_pos.x() + 16, self.cursor_pos.y() + 16, 200, 26)
        if box.right() > self.width():
            box.moveLeft(self.cursor_pos.x() - 216)
        if box.bottom() > self.height():
            box.moveTop(self.cursor_pos.y() - 42)
        p.fillRect(box, QColor(14, 17, 23, 230))
        p.setPen(QColor("white"))
        p.drawText(box.adjusted(8, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, label)
        banner = QRect(0, 0, self.width(), 40)
        p.fillRect(banner, QColor(14, 17, 23, 235))
        p.drawText(banner.adjusted(16, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft,
                   self.hint + "     (Esc or right-click to cancel)")
        p.end()


def _run(window: QWidget | None, monitors: list[Monitor], mode: str, hint: str):
    """Hide ``window``, show the overlay, restore ``window`` and return the overlay's result."""
    top = window.window() if window is not None else None
    was_visible = bool(top and top.isVisible() and not top.isMinimized())
    if was_visible:
        top.hide()
        loop = QEventLoop()
        QTimer.singleShot(350, loop.quit)          # give the compositor time to remove the window
        loop.exec()
    try:
        image, origin = grab_desktop(monitors)
        return _Overlay(image, origin, mode, hint).run()
    finally:
        if was_visible:
            top.show()
            top.raise_()
            top.activateWindow()


def pick_point(window: QWidget | None, monitors: list[Monitor], hint: str = "Click the position you want") -> tuple[int, int] | None:
    return _run(window, monitors, "point", hint)


def pick_region(window: QWidget | None, monitors: list[Monitor],
                hint: str = "Drag a rectangle") -> tuple[Image.Image, tuple[int, int, int, int]] | None:
    """Returns ``(cropped screenshot, (x, y, w, h))`` or None."""
    return _run(window, monitors, "region", hint)
