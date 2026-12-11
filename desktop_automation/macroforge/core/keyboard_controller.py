"""High-level keyboard operations (typing, key presses, shortcuts, holds)."""
from __future__ import annotations

from .control import RunControl
from .input_backend import GatedBackend, INPUT_LOCK
from .keys import parse_combo
from .speed import SpeedProfile


class KeyboardController:
    def __init__(self, backend: GatedBackend, control: RunControl, profile: SpeedProfile, *, instant: bool = False):
        self.backend = backend
        self.control = control
        self.profile = profile
        self.instant = instant
        self._held: list[str] = []

    def _pause(self, ms: float) -> None:
        if ms > 0 and not self.instant:
            self.control.sleep(ms / 1000.0)
        else:
            self.control.checkpoint()

    # ------------------------------------------------------------ keys
    def _down(self, key: str) -> None:
        self.backend.key_down(key)
        self._held.append(key)

    def _up(self, key: str) -> None:
        with INPUT_LOCK:
            self.backend.raw.key_up(key)
        if key in self._held:
            self._held.remove(key)

    def key_down(self, key: str) -> None:
        self._down(key)

    def key_up(self, key: str) -> None:
        self._up(key)

    def press(self, key: str, presses: int = 1, interval_ms: int = 50) -> None:
        for n in range(presses):
            self._down(key)
            try:
                self._pause(self.profile.key_gap_ms / 2)
            finally:
                self._up(key)
            if n < presses - 1:
                self._pause(interval_ms)

    def hold(self, key: str, hold_ms: int) -> None:
        self._down(key)
        try:
            self._pause(hold_ms)
        finally:
            self._up(key)

    def hotkey(self, combo: str) -> None:
        keys = parse_combo(combo)
        pressed: list[str] = []
        try:
            for k in keys:
                self._down(k)
                pressed.append(k)
                self._pause(self.profile.key_gap_ms)
        finally:
            for k in reversed(pressed):
                self._up(k)
                if not self.instant:
                    try:
                        self.control.checkpoint()
                    except Exception:
                        pass  # still release every remaining key before the stop propagates

    # ------------------------------------------------------------ text
    def type_text(self, text: str, interval_ms: float | None = None) -> None:
        if interval_ms is None or interval_ms < 0:
            interval_ms = self.profile.type_interval_ms
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        for ch in text:
            self.control.checkpoint()
            if ch == "\n":
                self.press("enter", 1)
            elif ch == "\t":
                self.press("tab", 1)
            else:
                self.backend.type_char(ch)
            if interval_ms > 0 and not self.instant:
                self.control.sleep(interval_ms / 1000.0)

    # ------------------------------------------------------------ safety
    def release_all(self) -> None:
        for key in list(self._held):
            try:
                self._up(key)
            except Exception:
                if key in self._held:
                    self._held.remove(key)
