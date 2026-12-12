"""A form generated from an action's :class:`ActionSpec`.

The same specification drives validation, the engine, the phone editor and
this desktop form, so a new action type needs no GUI code at all.  Extras the
spec only hints at ("picker") are implemented here: point / region / image
capture straight from the screen.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QHBoxLayout, QLabel,
                               QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout,
                               QWidget)

from ..core.actions import ActionSpec, FieldSpec
from ..core.validation import action_param_problems
from ..recognition.screen_detection import ScreenDetector
from ..services import Services
from .key_capture import capture_key
from .screen_picker import CaptureError, grab_desktop, pick_point, pick_region


class _ScreenshotBackend:
    """The one thing :class:`ScreenDetector` needs from a backend."""

    def __init__(self, monitors_provider):
        self._monitors = monitors_provider

    def screenshot(self, region):
        x, y, w, h = region
        image, (ox, oy) = grab_desktop(self._monitors())
        return image.crop((x - ox, y - oy, x - ox + w, y - oy + h))


class ActionForm(QWidget):
    """Edits the parameters of one action.  ``changed`` fires after every edit."""

    changed = Signal()

    def __init__(self, spec: ActionSpec, params: dict, services: Services,
                 macro_id: Callable[[], str], parent: QWidget | None = None):
        super().__init__(parent)
        self.spec = spec
        self.services = services
        self._macro_id = macro_id
        self._values: dict = {f.name: params.get(f.name, f.default) for f in spec.fields}
        self._rows: dict[str, QWidget] = {}
        self._widgets: dict[str, QWidget] = {}
        self._setters: dict[str, Callable] = {}
        self._building = True
        self._preview: QLabel | None = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        desc = QLabel(spec.description)
        desc.setWordWrap(True)
        desc.setProperty("muted", True)
        lay.addWidget(desc)
        for f in spec.fields:
            row = self._build_field(f)
            self._rows[f.name] = row
            lay.addWidget(row)
        self.problems = QLabel("")
        self.problems.setWordWrap(True)
        self.problems.setProperty("bad", True)
        lay.addWidget(self.problems)
        self._building = False
        self._refresh()

    # ------------------------------------------------------------------ build
    def _set(self, name: str, value) -> None:
        self._values[name] = value
        if not self._building:
            self._refresh()
            self.changed.emit()

    def _push(self, name: str, value) -> None:
        """Set a value from code (a picker) and update its widget."""
        self._values[name] = value
        setter = self._setters.get(name)
        if setter:
            self._building = True
            setter(value)
            self._building = False

    def _build_field(self, f: FieldSpec) -> QWidget:
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        current = self._values[f.name]
        k = f.kind
        if k == "bool":
            w = QCheckBox(f.label)
            w.setChecked(bool(current))
            w.toggled.connect(lambda val, n=f.name: self._set(n, bool(val)))
            self._setters[f.name] = lambda val, w=w: w.setChecked(bool(val))
            v.addWidget(w)
        else:
            label = QLabel(f.label)
            v.addWidget(label)
            if k in ("int", "float", "coord"):
                if k == "int":
                    w = QSpinBox()
                    w.setRange(int(f.min if f.min is not None else -2**31), int(f.max if f.max is not None else 2**31 - 1))
                    w.setSingleStep(int(f.step or 1))
                    w.setValue(int(current or 0))
                else:
                    w = QDoubleSpinBox()
                    w.setDecimals(3 if k == "coord" else 2)
                    w.setRange(f.min if f.min is not None else -1e9, f.max if f.max is not None else 1e9)
                    w.setSingleStep(f.step or 1)
                    w.setValue(float(current or 0))
                if f.suffix:
                    w.setSuffix(f.suffix)
                w.setGroupSeparatorShown(False)
                w.setKeyboardTracking(False)
                w.valueChanged.connect(lambda val, n=f.name, kind=k: self._set(
                    n, (int(val) if kind == "int" or float(val).is_integer() else round(float(val), 3))))
                self._setters[f.name] = lambda val, w=w: w.setValue(val)
                v.addWidget(w)
            elif k == "choice":
                w = QComboBox()
                for value, text in f.choices:
                    w.addItem(text, value)
                idx = w.findData(current)
                w.setCurrentIndex(max(0, idx))
                w.currentIndexChanged.connect(lambda _i, n=f.name, w=w: self._set(n, w.currentData()))
                self._setters[f.name] = lambda val, w=w: w.setCurrentIndex(max(0, w.findData(val)))
                v.addWidget(w)
            elif k == "suggest":
                # free text with a drop-down of ready-made suggestions (for example app names)
                w = QComboBox()
                w.setEditable(True)
                w.setInsertPolicy(QComboBox.NoInsert)
                for value, text in f.choices:
                    w.addItem(text, value)
                w.setEditText(str(current or ""))
                w.editTextChanged.connect(lambda val, n=f.name: self._set(n, val))
                # picking a suggestion stores its short name ("chrome"), not the long label
                w.activated.connect(lambda i, w=w: w.setEditText(str(w.itemData(i) or "")))
                self._setters[f.name] = lambda val, w=w: w.setEditText(str(val or ""))
                v.addWidget(w)
            elif k == "multiline":
                w = QPlainTextEdit()
                w.setPlainText(str(current or ""))
                w.setFixedHeight(110)
                w.textChanged.connect(lambda n=f.name, w=w: self._set(n, w.toPlainText()))
                self._setters[f.name] = lambda val, w=w: w.setPlainText(str(val or ""))
                v.addWidget(w)
            elif k in ("key", "combo"):
                w = QLineEdit(str(current or ""))
                w.textChanged.connect(lambda val, n=f.name: self._set(n, val))
                self._setters[f.name] = lambda val, w=w: w.setText(str(val or ""))
                capture = QPushButton("Press keys…")
                capture.setToolTip("Click, then press the key or shortcut on your keyboard")
                capture.clicked.connect(lambda _=False, n=f.name, kind=k: self._capture_keys(n, kind))
                h = QHBoxLayout()
                h.addWidget(w, 1)
                h.addWidget(capture)
                v.addLayout(h)
            elif k == "image":
                w = QLineEdit(str(current or ""))
                w.setReadOnly(True)
                w.setPlaceholderText("No image yet - capture one from the screen")
                self._setters[f.name] = lambda val, w=w: (w.setText(str(val or "")), self._load_preview())
                v.addWidget(w)
                v.addLayout(self._image_buttons(f))
                self._preview = QLabel()
                self._preview.setMinimumHeight(10)
                v.addWidget(self._preview)
            else:                                   # text
                w = QLineEdit(str(current or ""))
                w.textChanged.connect(lambda val, n=f.name: self._set(n, val))
                self._setters[f.name] = lambda val, w=w: w.setText(str(val or ""))
                v.addWidget(w)
            self._widgets[f.name] = w
        if f.picker in ("point", "point2"):
            btn = QPushButton("Pick on screen…")
            btn.clicked.connect(lambda _=False, p=f.picker: self._pick_point(p))
            v.addWidget(btn, 0, Qt.AlignLeft)
        elif f.picker == "region":
            h = QHBoxLayout()
            pick = QPushButton("Pick area…")
            pick.setToolTip("Drag a rectangle on the screen for the search area")
            clear = QPushButton("Whole screen")
            clear.setToolTip("Search the whole desktop (clears the area)")
            pick.clicked.connect(self._pick_area)
            clear.clicked.connect(self._clear_area)
            h.addWidget(pick)
            h.addWidget(clear)
            h.addStretch(1)
            v.addLayout(h)
        if f.help:
            hint = QLabel(f.help)
            hint.setWordWrap(True)
            hint.setProperty("muted", True)
            v.addWidget(hint)
        return box

    def _image_buttons(self, f: FieldSpec) -> QHBoxLayout:
        h = QHBoxLayout()
        cap = QPushButton("Capture…")
        cap.setToolTip("Drag a rectangle around the button / element on the screen")
        cap.setProperty("kind", "primary")
        cap.clicked.connect(self._capture_image)
        file = QPushButton("File…")
        file.clicked.connect(self._choose_image_file)
        test = QPushButton("Test find")
        test.setToolTip("Look for the image on the screen right now")
        test.clicked.connect(self._test_image)
        for b in (cap, file, test):
            h.addWidget(b)
        h.addStretch(1)
        return h

    # ------------------------------------------------------------------ pickers
    def _pick_point(self, which: str) -> None:
        try:
            pos = pick_point(self, self.services.monitors.refresh(), "Click the position you want")
        except CaptureError as exc:
            QMessageBox.warning(self, "Cannot pick a position", str(exc))
            return
        if pos is None:
            return
        xn, yn = ("x2", "y2") if which == "point2" else ("x", "y")
        for name, val in ((xn, pos[0]), (yn, pos[1])):
            self._push(name, val)
        if which == "point":
            for name, val in (("at_current", False), ("monitor", 0), ("unit", "px")):
                if name in self._values:
                    self._push(name, val)
        self._refresh()
        self.changed.emit()

    def _pick_area(self) -> None:
        try:
            res = pick_region(self, self.services.monitors.refresh(), "Drag over the area to search")
        except CaptureError as exc:
            QMessageBox.warning(self, "Cannot pick an area", str(exc))
            return
        if res is None:
            return
        _, (x, y, w, h) = res
        for name, val in (("rx", x), ("ry", y), ("rw", w), ("rh", h)):
            self._push(name, val)
        self._refresh()
        self.changed.emit()

    def _clear_area(self) -> None:
        for name in ("rx", "ry", "rw", "rh"):
            self._push(name, 0)
        self._refresh()
        self.changed.emit()

    def _capture_keys(self, name: str, kind: str) -> None:
        text = capture_key(self, "key" if kind == "key" else "combo")
        if text:
            self._push(name, text)
            self._refresh()
            self.changed.emit()

    # ------------------------------------------------------------------ images
    def _asset(self, name: str) -> Path | None:
        mid = self._macro_id()
        return self.services.macros.asset_path(mid, name) if mid and name else None

    def _load_preview(self) -> None:
        if self._preview is None:
            return
        path = self._asset(str(self._values.get("image") or ""))
        if path and path.is_file():
            pix = QPixmap(str(path))
            if not pix.isNull():
                self._preview.setPixmap(pix.scaled(360, 140, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                self._preview.setToolTip(f"{pix.width()} x {pix.height()} px")
                return
        self._preview.clear()

    def _store_image(self, image) -> None:
        mid = self._macro_id()
        if not mid:
            QMessageBox.information(self, "Save first", "Save the macro first, then capture the image.")
            return
        name = self.services.macros.add_asset(mid, image)
        self._push("image", name)
        self._refresh()
        self.changed.emit()

    def _capture_image(self) -> None:
        try:
            res = pick_region(self, self.services.monitors.refresh(),
                              "Drag around the button / element the macro should look for")
        except CaptureError as exc:
            QMessageBox.warning(self, "Cannot capture", str(exc))
            return
        if res is None:
            return
        self._store_image(res[0])

    def _choose_image_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose an image", "", "Images (*.png *.jpg *.jpeg *.bmp)")
        if not path:
            return
        try:
            from PIL import Image
            self._store_image(Image.open(path))
        except Exception as exc:
            QMessageBox.warning(self, "Cannot use this file", str(exc))

    def _test_image(self) -> None:
        path = self._asset(str(self._values.get("image") or ""))
        if not path or not path.is_file():
            QMessageBox.information(self, "No image", "Capture or choose an image first.")
            return
        win = self.window()
        win.hide()
        from PySide6.QtCore import QEventLoop, QTimer
        loop = QEventLoop()
        QTimer.singleShot(400, loop.quit)
        loop.exec()
        try:
            det = ScreenDetector(_ScreenshotBackend(self.services.monitors.get), self.services.monitors.get)
            match = det.find(path, confidence=float(self._values.get("confidence", 0.9) or 0.9),
                             region=(int(self._values.get("rx", 0) or 0), int(self._values.get("ry", 0) or 0),
                                     int(self._values.get("rw", 0) or 0), int(self._values.get("rh", 0) or 0)),
                             grayscale=bool(self._values.get("grayscale", True)),
                             multi_scale=bool(self._values.get("multi_scale", False)))
            score = det.last_score
            error = ""
        except Exception as exc:
            match, score, error = None, 0.0, str(exc)
        finally:
            win.show()
            win.raise_()
        if error:
            QMessageBox.warning(self, "Test failed", error)
        elif match:
            QMessageBox.information(self, "Found it",
                                    f"Found at ({match.x}, {match.y}), size {match.w} x {match.h}.\n"
                                    f"Match score {match.score:.2f} (needs {self._values.get('confidence', 0.9)}).")
        else:
            QMessageBox.information(self, "Not found",
                                    f"The image was not found on screen (best score {score:.2f}, needs "
                                    f"{self._values.get('confidence', 0.9)}).\nLower the confidence, "
                                    "re-capture the image, or enable 'Also try other sizes'.")

    # ------------------------------------------------------------------ state
    def values(self) -> dict:
        return dict(self._values)

    def _refresh(self) -> None:
        """Show/hide conditional rows, adapt decimals, show problems."""
        for f in self.spec.fields:
            if f.show_if:
                other, allowed = f.show_if
                self._rows[f.name].setVisible(self._values.get(other) in allowed)
        unit = self._values.get("unit")
        for name in ("x", "y", "x2", "y2"):
            w = self._widgets.get(name)
            if isinstance(w, QDoubleSpinBox):
                w.setDecimals(2 if unit == "percent" else 0)
        if "image" in self._values:
            self._load_preview()
        issues = action_param_problems(self.spec.type, self._values)
        self.problems.setText("\n".join("⚠ " + p for p in issues))
