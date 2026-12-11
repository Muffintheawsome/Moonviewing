"""A small dialog that listens for one key or key combination and returns its name.

Used by the editor's "Key" / "Shortcut" fields and by the Settings page to
choose the emergency-stop hotkeys, so nobody has to remember key names.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent, QKeySequence
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout, QWidget

from ..core.emergency_controller import hotkey_problems, to_pynput
from ..core.keys import combo_problems, format_combo, is_valid_key, normalize_key

_MOD_KEYS = {Qt.Key_Control: "ctrl", Qt.Key_Alt: "alt", Qt.Key_Shift: "shift", Qt.Key_Meta: "win"}
_NAMED = {
    Qt.Key_Return: "enter", Qt.Key_Enter: "enter", Qt.Key_Escape: "esc", Qt.Key_Tab: "tab", Qt.Key_Backtab: "tab",
    Qt.Key_Backspace: "backspace", Qt.Key_Delete: "delete", Qt.Key_Space: "space", Qt.Key_Left: "left",
    Qt.Key_Right: "right", Qt.Key_Up: "up", Qt.Key_Down: "down", Qt.Key_PageUp: "pageup",
    Qt.Key_PageDown: "pagedown", Qt.Key_Home: "home", Qt.Key_End: "end", Qt.Key_Insert: "insert",
    Qt.Key_CapsLock: "capslock", Qt.Key_Pause: "pause", Qt.Key_Print: "printscreen",
    Qt.Key_NumLock: "numlock", Qt.Key_ScrollLock: "scrolllock",
}
_PYNPUT_NAMES = {"pageup": "page_up", "pagedown": "page_down", "capslock": "caps_lock",
                 "printscreen": "print_screen", "scrolllock": "scroll_lock", "esc": "esc"}


def qt_key_name(key: int) -> str | None:
    """Name of a Qt key in MacroForge's vocabulary (None = not usable)."""
    if key in _MOD_KEYS:
        return _MOD_KEYS[key]
    if key in _NAMED:
        return _NAMED[key]
    if Qt.Key_F1 <= key <= Qt.Key_F24:
        return f"f{key - Qt.Key_F1 + 1}"
    if Qt.Key_A <= key <= Qt.Key_Z:
        return chr(key).lower()
    if Qt.Key_0 <= key <= Qt.Key_9:
        return chr(key)
    text = QKeySequence(key).toString()
    if len(text) == 1:
        return text.lower() if text.isalpha() else text
    return None


class KeyCaptureDialog(QDialog):
    """mode: ``key`` (one key), ``combo`` (key + modifiers) or ``hotkey`` (needs a non-modifier key)."""

    def __init__(self, parent: QWidget | None, mode: str = "combo", title: str = "Press a key"):
        super().__init__(parent)
        self.mode = mode
        self.result_text: str | None = None
        self._mods: list[str] = []
        self._used_other = False
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(380)
        lay = QVBoxLayout(self)
        prompt = {"key": "Press the key you want…", "combo": "Press the key or shortcut you want…",
                  "hotkey": "Press the shortcut you want (e.g. Ctrl+Alt+S)…"}[mode]
        self.info = QLabel(prompt)
        self.info.setStyleSheet("font-size: 15px;")
        self.live = QLabel(" ")
        self.live.setStyleSheet("font-size: 22px; font-weight: 700;")
        self.live.setAlignment(Qt.AlignCenter)
        self.error = QLabel("")
        self.error.setProperty("bad", True)
        self.error.setWordWrap(True)
        cancel = QPushButton("Cancel")
        cancel.setFocusPolicy(Qt.NoFocus)
        cancel.clicked.connect(self.reject)
        for w in (self.info, self.live, self.error, cancel):
            lay.addWidget(w)
        self.setFocusPolicy(Qt.StrongFocus)

    # ------------------------------------------------------------------ events
    def keyPressEvent(self, e: QKeyEvent) -> None:
        if e.isAutoRepeat():
            return
        name = qt_key_name(e.key())
        if name is None:
            self.error.setText("That key can't be used.")
            return
        if e.key() in _MOD_KEYS:
            if name not in self._mods:
                self._mods.append(name)
            self.live.setText(" + ".join(m.title() for m in self._mods))
            return
        self._used_other = True
        mods = [m for m in ("ctrl", "alt", "shift", "win") if m in self._mods]
        if self.mode == "key":
            mods = []
        self._finish(mods + [name])

    def keyReleaseEvent(self, e: QKeyEvent) -> None:
        if e.isAutoRepeat() or e.key() not in _MOD_KEYS:
            return
        # a modifier pressed and released alone is a valid *key* (e.g. "shift") but never a hotkey
        if not self._used_other and self.mode != "hotkey" and len(self._mods) >= 1 and \
                _MOD_KEYS[e.key()] == self._mods[-1]:
            self._finish([self._mods[-1]] if self.mode == "key" else list(self._mods))

    def _finish(self, keys: list[str]) -> None:
        if self.mode == "hotkey":
            text = to_pynput("+".join(_PYNPUT_NAMES.get(k, k) for k in keys))
            problems = hotkey_problems(text)
        elif self.mode == "key":
            text = normalize_key(keys[-1])
            problems = [] if is_valid_key(text) else [f"'{text}' is not a key MacroForge can press."]
        else:
            text = format_combo(keys)
            problems = combo_problems(text)
        if problems:
            self.error.setText(problems[0])
            self.live.setText(text)
            self._mods, self._used_other = [], False
            return
        self.result_text = text
        self.accept()


def capture_key(parent: QWidget | None, mode: str = "combo", title: str = "Press a key") -> str | None:
    dlg = KeyCaptureDialog(parent, mode, title)
    return dlg.result_text if dlg.exec() == QDialog.Accepted else None
