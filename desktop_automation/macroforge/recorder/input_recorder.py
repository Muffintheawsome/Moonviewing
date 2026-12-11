"""Live capture of the user's mouse and keyboard (via pynput).

The recorder only *collects raw events*; :mod:`converter` turns them into
actions.  Keeping the two apart means the tricky logic is testable without
any hardware.

Privacy: while "hide typing" is on, key presses are still counted (so the
macro knows something was typed) but their identity is **never stored**.  The
control shortcuts (stop / pause / privacy) are tagged so they are not recorded
as part of the macro.
"""
from __future__ import annotations

import threading
import time
from typing import Callable

from ..core.errors import BackendUnavailable
from ..utils.logging_setup import get_logger
from .converter import ConvertOptions, events_to_actions

log = get_logger("recorder")

_PYNPUT_NAMES = {
    "ctrl_l": "ctrl", "ctrl_r": "ctrl", "ctrl": "ctrl", "alt_l": "alt", "alt_r": "alt", "alt_gr": "alt",
    "alt": "alt", "shift_l": "shift", "shift_r": "shift", "shift": "shift", "cmd": "win", "cmd_l": "win",
    "cmd_r": "win", "page_up": "pageup", "page_down": "pagedown", "caps_lock": "capslock",
    "num_lock": "numlock", "scroll_lock": "scrolllock", "print_screen": "printscreen", "menu": "apps",
    "media_play_pause": "playpause", "media_next": "nexttrack", "media_previous": "prevtrack",
    "media_volume_up": "volumeup", "media_volume_down": "volumedown", "media_volume_mute": "volumemute",
}
_MODS = {"ctrl", "alt", "shift", "win"}


def describe_key(key) -> tuple[str, str | None]:
    """Return ``(normalised name, printable character or None)`` for a pynput key."""
    from pynput import keyboard

    if isinstance(key, keyboard.Key):
        raw = key.name
        name = _PYNPUT_NAMES.get(raw, raw)
        return name, (" " if raw == "space" else None)
    ch = getattr(key, "char", None)
    vk = getattr(key, "vk", None)
    if isinstance(ch, str) and len(ch) == 1 and ch.isprintable():
        return (ch.lower() if ch.isalpha() else ch), ch
    # Ctrl+letter arrives as a control character (or nothing) on Windows: recover it from the key code
    if isinstance(vk, int):
        if 0x41 <= vk <= 0x5A:
            return chr(vk).lower(), None
        if 0x30 <= vk <= 0x39:
            return chr(vk), None
        if 0x60 <= vk <= 0x69:
            return f"num{vk - 0x60}", None
    return (f"vk{vk}" if vk is not None else "unknown"), None


class InputRecorder:
    IDLE, RECORDING, PAUSED = "idle", "recording", "paused"

    def __init__(self, control_hotkeys: list[frozenset[str]] | None = None,
                 on_change: Callable[[], None] | None = None):
        self.control_hotkeys = control_hotkeys or []
        self.on_change = on_change
        self.state = self.IDLE
        self.privacy = False
        self._events: list[dict] = []
        self._lock = threading.Lock()
        self._t0 = 0.0
        self._shift = 0.0
        self._pause_began = 0.0
        self._mods: set[str] = set()
        self._mouse = None
        self._keyboard = None
        self._stopped_at = 0.0

    # ------------------------------------------------------------ properties
    @property
    def count(self) -> int:
        return len(self._events)

    def _now(self) -> float:
        return time.monotonic() - self._t0 - self._shift

    def _changed(self) -> None:
        if self.on_change:
            try:
                self.on_change()
            except Exception:
                pass

    # ------------------------------------------------------------ control
    def start(self) -> None:
        if self.state != self.IDLE:
            return
        try:
            from pynput import keyboard, mouse
            self._mouse = mouse.Listener(on_click=self._on_click, on_scroll=self._on_scroll)
            self._keyboard = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
        except Exception as exc:
            raise BackendUnavailable(f"Input recording is unavailable: {exc}") from exc
        self._events = []
        self._mods = set()
        self.privacy = False
        self._t0, self._shift = time.monotonic(), 0.0
        self.state = self.RECORDING
        self._mouse.start()
        self._keyboard.start()
        self._changed()

    def pause(self) -> None:
        if self.state == self.RECORDING:
            self._pause_began = time.monotonic()
            self.state = self.PAUSED
            self._changed()

    def resume(self) -> None:
        if self.state == self.PAUSED:
            self._shift += time.monotonic() - self._pause_began     # the pause itself is not recorded
            self._mods = set()
            self.state = self.RECORDING
            self._changed()

    def toggle_pause(self) -> None:
        self.resume() if self.state == self.PAUSED else self.pause()

    def toggle_privacy(self) -> bool:
        if self.state == self.IDLE:
            return self.privacy
        self.privacy = not self.privacy
        self._append({"type": "privacy", "on": self.privacy})
        self._changed()
        return self.privacy

    def stop(self) -> list[dict]:
        """Stop recording and return the raw events."""
        if self.state == self.IDLE:
            return list(self._events)
        if self.state == self.PAUSED:
            self.resume()
        self._stopped_at = self._now()
        self.state = self.IDLE
        for listener in (self._mouse, self._keyboard):
            try:
                listener.stop()
            except Exception:
                pass
        self._mouse = self._keyboard = None
        self._changed()
        return list(self._events)

    @property
    def stopped_at(self) -> float:
        return self._stopped_at

    def convert(self, events: list[dict] | None = None, opts: ConvertOptions | None = None):
        opts = opts or ConvertOptions()
        if opts.stopped_at is None:
            opts.stopped_at = self._stopped_at
        return events_to_actions(self._events if events is None else events, opts)

    # ------------------------------------------------------------ listeners
    def _append(self, ev: dict) -> None:
        if self.state != self.RECORDING:
            return
        ev["t"] = self._now()
        with self._lock:
            self._events.append(ev)
        self._changed()

    def _on_click(self, x, y, button, pressed):
        name = getattr(button, "name", "")
        if name not in ("left", "right", "middle"):
            return
        self._append({"type": "mouse_down" if pressed else "mouse_up", "x": int(x), "y": int(y), "button": name})

    def _on_scroll(self, x, y, dx, dy):
        self._append({"type": "scroll", "x": int(x), "y": int(y), "dx": int(dx), "dy": int(dy)})

    def _on_press(self, key):
        if self.state != self.RECORDING:
            return
        try:
            name, char = describe_key(key)
        except Exception:
            return
        control = False
        if name in _MODS:
            self._mods.add(name)
        else:
            combo = frozenset(self._mods | {name})
            control = combo in self.control_hotkeys
        if self.privacy:
            # keep only "something was typed" - never which key
            self._append({"type": "key_down", "name": name if name in _MODS else "hidden", "char": None, "ctl": control})
            return
        self._append({"type": "key_down", "name": name, "char": char, "ctl": control})

    def _on_release(self, key):
        try:
            name, _ = describe_key(key)
        except Exception:
            return
        self._mods.discard(name)
        if self.state == self.RECORDING and not self.privacy:
            self._append({"type": "key_up", "name": name})
