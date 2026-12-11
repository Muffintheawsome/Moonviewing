"""Global emergency shortcuts (work even when another app has focus).

A global hotkey needs an OS-level keyboard hook.  On Windows this just works.
macOS requires the Accessibility/Input-Monitoring permission, and Wayland on
Linux does not allow global hooks at all; in those cases ``available`` is
False and ``error`` says why (the STOP buttons and the mouse-corner fail-safe
still work).
"""
from __future__ import annotations

import re
import threading
from typing import Callable

from ..utils.logging_setup import get_logger
from .execution_manager import ExecutionManager
from .keys import normalize_key

log = get_logger("emergency")

_MODS = {"ctrl", "alt", "shift", "cmd", "win"}
_NAMED = {"esc", "enter", "tab", "space", "backspace", "delete", "home", "end", "page_up", "page_down",
          "up", "down", "left", "right", "pause", "scroll_lock", "print_screen", "insert", "caps_lock"}
_FKEY = re.compile(r"^f([1-9]|1\d|2[0-4])$")


def parse_hotkey(text: str) -> list[str]:
    """Split a pynput-style hotkey (``<ctrl>+<alt>+s``) into tokens like ``ctrl``, ``alt``, ``s``."""
    parts = [p.strip() for p in (text or "").split("+") if p.strip()]
    tokens = []
    for p in parts:
        if p.startswith("<") and p.endswith(">"):
            p = p[1:-1]
        tokens.append(p.lower() if len(p) > 1 else p)
    return tokens


def hotkey_problems(text: str) -> list[str]:
    """Why a hotkey is unusable (empty list = fine)."""
    tokens = parse_hotkey(text)
    if not tokens:
        return ["Enter a shortcut such as <ctrl>+<alt>+s."]
    mods = [t for t in tokens if t in _MODS]
    keys = [t for t in tokens if t not in _MODS]
    if len(keys) != 1:
        return ["A shortcut needs exactly one non-modifier key (e.g. S, F9)."]
    key = keys[0]
    if not (len(key) == 1 or key in _NAMED or _FKEY.match(key)):
        return [f"Unknown key '{key}'."]
    if not any(m in ("ctrl", "alt", "cmd", "win") for m in mods) and not _FKEY.match(key):
        return ["Use Ctrl, Alt or Win/Cmd in the shortcut (or a function key) so normal typing can't trigger it."]
    return []


def to_pynput(text: str) -> str:
    out = []
    for t in parse_hotkey(text):
        t = "cmd" if t == "win" else t
        out.append(f"<{t}>" if len(t) > 1 else t)
    return "+".join(out)


def hotkey_keyset(text: str) -> frozenset[str]:
    """Normalised set of key names, comparable with recorded key events."""
    names = []
    for t in parse_hotkey(text):
        t = {"cmd": "win", "page_up": "pageup", "page_down": "pagedown", "caps_lock": "capslock",
             "print_screen": "printscreen", "scroll_lock": "scrolllock"}.get(t, t)
        names.append(normalize_key(t))
    return frozenset(names)


class EmergencyController:
    def __init__(self, manager: ExecutionManager, config):
        self.manager = manager
        self.config = config
        self.available = False
        self.error = ""
        self._listener = None
        self._lock = threading.Lock()
        self._stop_handlers: list[Callable[[], bool | None]] = []
        self._pause_handlers: list[Callable[[], bool | None]] = []

    # Other components (the recorder) can take over the same shortcuts while they are active.
    def add_stop_handler(self, fn: Callable[[], bool | None]) -> None:
        self._stop_handlers.append(fn)

    def add_pause_handler(self, fn: Callable[[], bool | None]) -> None:
        self._pause_handlers.append(fn)

    # ------------------------------------------------------------ actions
    def panic(self) -> None:
        """Stop everything *now* (automation and recording)."""
        handled = False
        for fn in list(self._stop_handlers):
            try:
                handled = bool(fn()) or handled
            except Exception:
                log.exception("stop handler failed")
        stopped = self.manager.stop("Emergency stop")
        if stopped or handled:
            log.warning("Emergency stop triggered")

    def toggle_pause(self) -> None:
        for fn in list(self._pause_handlers):
            try:
                if fn():
                    return
            except Exception:
                log.exception("pause handler failed")
        self.manager.toggle_pause()

    # ------------------------------------------------------------ listener
    def start(self) -> bool:
        with self._lock:
            self._stop_listener()
            for name in ("hotkey_stop", "hotkey_pause"):
                problems = hotkey_problems(getattr(self.config, name))
                if problems:
                    self.available, self.error = False, f"{name}: {problems[0]}"
                    return False
            try:
                from pynput import keyboard

                self._listener = keyboard.GlobalHotKeys({
                    to_pynput(self.config.hotkey_stop): self.panic,
                    to_pynput(self.config.hotkey_pause): self.toggle_pause,
                })
                self._listener.daemon = True
                self._listener.start()
                self.available, self.error = True, ""
            except Exception as exc:
                self._listener = None
                self.available = False
                self.error = (f"Global shortcuts are unavailable ({exc}). The STOP buttons and the "
                              "mouse-corner fail-safe still work.")
                log.warning(self.error)
            return self.available

    def _stop_listener(self) -> None:
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None

    def shutdown(self) -> None:
        with self._lock:
            self._stop_listener()
