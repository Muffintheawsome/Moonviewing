"""Run control: the one object that every long operation consults.

``RunControl`` owns the stop flag, the pause flag and the time limits of a run.
All waiting in the engine goes through :meth:`RunControl.sleep` (never
``time.sleep``) and every loop calls :meth:`RunControl.checkpoint`, which is
how STOP takes effect within ~50 ms even in the middle of a long wait, a
slow mouse movement or a 10,000-character typing job.
"""
from __future__ import annotations

import threading
import time

from .errors import StopRequested

__all__ = ["RunControl", "StopRequested"]

_SLICE = 0.05  # seconds: the longest the worker ever sleeps without re-checking flags


class RunControl:
    def __init__(self, max_duration_s: float | None = None, hard_cap_s: float | None = None,
                 time_scale: float = 1.0):
        self._stop = threading.Event()
        self._paused = threading.Event()
        self._lock = threading.Lock()
        self.stop_reason = "Stopped"
        self.stop_kind = "user"
        self.time_scale = time_scale              # 0 = skip all waiting (dry run)
        self._max_duration_s = max_duration_s or None
        self._hard_cap_s = hard_cap_s or None
        self._t0 = time.monotonic()
        self.pause_reason = ""

    # ------------------------------------------------------------ queries
    @property
    def stop_event(self) -> threading.Event:
        return self._stop

    @property
    def stopped(self) -> bool:
        return self._stop.is_set()

    @property
    def paused(self) -> bool:
        return self._paused.is_set()

    def elapsed(self) -> float:
        return time.monotonic() - self._t0

    def start_clock(self) -> None:
        self._t0 = time.monotonic()

    # ------------------------------------------------------------ commands
    def request_stop(self, reason: str = "Stopped by user", kind: str = "user") -> None:
        with self._lock:
            if not self._stop.is_set():
                self.stop_reason = reason
                self.stop_kind = kind
                self._stop.set()

    def pause(self, reason: str = "") -> None:
        self.pause_reason = reason
        self._paused.set()

    def resume(self) -> None:
        self.pause_reason = ""
        self._paused.clear()

    # ------------------------------------------------------------ worker side
    def raise_if_stopped(self) -> None:
        if self._stop.is_set():
            raise StopRequested(self.stop_reason, self.stop_kind)

    def checkpoint(self) -> float:
        """Raise if stopped, block while paused.  Returns the seconds spent paused."""
        self.raise_if_stopped()
        elapsed = self.elapsed()
        if self._max_duration_s and elapsed >= self._max_duration_s:
            self.request_stop("Reached the macro's maximum duration", "duration_limit")
        elif self._hard_cap_s and elapsed >= self._hard_cap_s:
            self.request_stop("Reached the safety time limit set in Settings", "hard_cap")
        self.raise_if_stopped()
        paused_for = 0.0
        if self._paused.is_set():
            began = time.monotonic()
            while self._paused.is_set():
                if self._stop.wait(_SLICE):
                    break
            paused_for = time.monotonic() - began
            self.raise_if_stopped()
        return paused_for

    def sleep(self, seconds: float) -> None:
        """Interruptible, pause-aware sleep."""
        seconds = max(0.0, seconds) * self.time_scale
        end = time.monotonic() + seconds
        while True:
            end += self.checkpoint()          # time spent paused does not count
            remaining = end - time.monotonic()
            if remaining <= 0:
                return
            self._stop.wait(min(remaining, _SLICE))
