"""About: what MacroForge is, what each dependency is for, and the safety rules it follows."""
from __future__ import annotations

import importlib.util
import platform
import sys

from PySide6.QtWidgets import QLabel, QWidget

from .. import APP_NAME, __version__
from .widgets import Card, Page, muted

DEPENDENCIES = [
    ("PySide6", "PySide6", "The window you are looking at (Qt for Python)."),
    ("pyautogui", "pyautogui", "Moves the mouse, clicks, scrolls and presses keys; takes screenshots."),
    ("pynput", "pynput", "Global shortcuts (emergency stop), recording what you do, typing non-English characters."),
    ("opencv-python-headless", "cv2", "Finds a picture on the screen (template matching) for image conditions."),
    ("numpy", "numpy", "Fast image arithmetic for OpenCV."),
    ("Pillow", "PIL", "Screen capture and image files."),
    ("segno", "segno", "Draws the QR code for pairing the phone app (optional)."),
]


class AboutPage(Page):
    def __init__(self, parent: QWidget | None = None):
        super().__init__("About", f"{APP_NAME} {__version__} · Python {platform.python_version()} · "
                         f"{platform.system()} {platform.release()}", parent=parent)
        what = Card("What this is")
        what.add(self._text(
            f"{APP_NAME} automates the mouse and keyboard on <b>your own computer</b>. Build macros from simple "
            "actions (move, click, drag, type, shortcuts, waits, conditions, loops), record what you do, replay it "
            "at the speed you choose, and stop it instantly at any time. The phone app is a remote control for this "
            "program - it never runs automation on the phone itself."))
        self.body.addWidget(what)

        safety = Card("Safety rules built in")
        safety.add(self._text(
            "• Only the computer you are sitting at is controlled, and only by this program.<br>"
            "• Nothing starts by itself: you press START (or approve a request from your phone) and a countdown "
            "runs first.<br>"
            "• A visible badge, the STOP button, a global shortcut and the mouse-corner fail-safe all end a run "
            "immediately; held keys and buttons are released.<br>"
            "• Macros with risky actions (starting programs, delete-style shortcuts…) show a review you must "
            "approve; imported macros are always reviewed.<br>"
            "• Passwords are never recorded (use “Hide typing”) - use the “Ask for text when it runs” action "
            "instead; the text is typed once and never saved or logged.<br>"
            "• No limit-free infinite loops by default, and a hard time limit for any single run.<br>"
            "• MacroForge does not and will not try to bypass logins, CAPTCHAs, security prompts or "
            "application protections. Use it only with applications you are allowed to control."))
        self.body.addWidget(safety)

        limits = Card("Honest limits")
        limits.add(self._text(
            "• Speed is capped by the application: it can only react as fast as it draws. “Fast” shortens "
            "MacroForge's own delays, it cannot make a slow program quicker.<br>"
            "• Image recognition compares pixels: it can miss when the theme, zoom or scaling changed, and "
            "can match look-alikes. Test with “Test: find it now”, capture tight images, keep a search area.<br>"
            "• Some programs run as administrator or are protected; a normal program cannot click into them. "
            "On Windows run MacroForge as administrator in that case.<br>"
            "• Linux needs an X11 session (not Wayland); macOS needs Accessibility and Screen Recording "
            "permission for the terminal/app that runs MacroForge."))
        self.body.addWidget(limits)

        deps = Card("What each component is for")
        rows = []
        for name, module, purpose in DEPENDENCIES:
            ok = importlib.util.find_spec(module) is not None
            rows.append(f"<b>{name}</b> {'✔' if ok else '✖ <i>not installed</i>'} - {purpose}")
        deps.add(self._text("<br>".join(rows)))
        deps.add(muted(f"Python executable: {sys.executable}"))
        self.body.addWidget(deps)
        self.body.addStretch(1)

    @staticmethod
    def _text(html: str) -> QLabel:
        label = QLabel(html)
        label.setWordWrap(True)
        label.setOpenExternalLinks(True)
        label.setTextFormat(label.textFormat().RichText)
        return label
