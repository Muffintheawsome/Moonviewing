"""High-level mouse operations (paths, clicks, drags, holds, scrolling)."""
from __future__ import annotations

import math
import time

from ..utils.screens import Monitor, resolve_point
from .control import RunControl
from .errors import ActionError, UserInterference
from .input_backend import GatedBackend, INPUT_LOCK
from .speed import SpeedProfile

STEP_MS = 8          # cursor update interval while travelling (~125 Hz)
POSITION_TOLERANCE = 2


def plan_path(start: tuple[int, int], end: tuple[int, int], steps: int, kind: str) -> list[tuple[int, int]]:
    """Return the cursor positions to visit, ending exactly on ``end``.

    kind: ``direct`` (constant speed), ``ease`` (slow-fast-slow) or ``curve``
    (ease along a gentle arc, like a hand movement).
    """
    sx, sy = start
    ex, ey = end
    if steps <= 1 or (sx, sy) == (ex, ey):
        return [(ex, ey)]
    dx, dy = ex - sx, ey - sy
    dist = math.hypot(dx, dy)
    cx = cy = 0.0
    if kind == "curve":
        # control point: midpoint pushed sideways by 12 % of the distance (deterministic)
        nx, ny = -dy / dist, dx / dist
        side = 1 if (sx + sy + ex + ey) % 2 == 0 else -1
        off = min(dist * 0.12, 120) * side
        cx, cy = (sx + ex) / 2 + nx * off, (sy + ey) / 2 + ny * off
    pts: list[tuple[int, int]] = []
    for i in range(1, steps + 1):
        t = i / steps
        if kind in ("ease", "curve"):
            t = t * t * (3 - 2 * t)             # smoothstep
        if kind == "curve":
            u = 1 - t
            x = u * u * sx + 2 * u * t * cx + t * t * ex
            y = u * u * sy + 2 * u * t * cy + t * t * ey
        else:
            x, y = sx + dx * t, sy + dy * t
        pts.append((round(x), round(y)))
    pts[-1] = (ex, ey)
    return pts


class MouseController:
    def __init__(self, backend: GatedBackend, control: RunControl, profile: SpeedProfile,
                 monitors: list[Monitor], *, instant: bool = False, interference_px: int = 0):
        self.backend = backend
        self.control = control
        self.profile = profile
        self.monitors = monitors
        self.instant = instant                 # dry run: never spend time on movement
        self.interference_px = interference_px  # 0 = don't watch for the user's own mouse use
        self._held: set[str] = set()
        self._expected: tuple[int, int] | None = None

    # ------------------------------------------------------------ helpers
    def resolve(self, params: dict, xk="x", yk="y") -> tuple[int, int]:
        return resolve_point(params.get(xk, 0), params.get(yk, 0), int(params.get("monitor", 0) or 0),
                             params.get("unit", "px"), self.monitors)

    def forget_position(self) -> None:
        self._expected = None

    def check_interference(self) -> None:
        """Raise :class:`UserInterference` if the cursor is not where we left it."""
        if not self.interference_px or self._expected is None:
            return
        x, y = self.backend.position()
        ex, ey = self._expected
        if max(abs(x - ex), abs(y - ey)) > self.interference_px:
            raise UserInterference(f"The mouse was moved by someone else (now at {x}, {y}; expected {ex}, {ey}).")

    # ------------------------------------------------------------ movement
    def move(self, x: int, y: int, duration_ms: int | None = None, path: str | None = None) -> None:
        p = self.profile
        if duration_ms is None or duration_ms < 0:
            duration_ms = p.move_ms
        if self.instant:
            duration_ms = 0
        kind = p.path if path in (None, "default") else path
        start = self.backend.position()
        steps = int(duration_ms // STEP_MS)
        pts = plan_path(start, (x, y), steps, kind)
        t0 = time.monotonic()
        total = len(pts)
        for i, (px, py) in enumerate(pts, 1):
            self.backend.move_to(px, py)
            if total > 1:
                delay = t0 + duration_ms / 1000.0 * i / total - time.monotonic()
                if delay > 0:
                    self.control.sleep(delay)
                else:
                    self.control.checkpoint()
        if p.settle_ms and not self.instant:
            self.control.sleep(p.settle_ms / 1000.0)
        if p.verify_position and not self.instant:
            self._verify(x, y)
        self._expected = (x, y)

    def _verify(self, x: int, y: int) -> None:
        for attempt in range(3):
            cx, cy = self.backend.position()
            if abs(cx - x) <= POSITION_TOLERANCE and abs(cy - y) <= POSITION_TOLERANCE:
                return
            self.backend.move_to(x, y)
            self.control.sleep(0.02)
        cx, cy = self.backend.position()
        if abs(cx - x) > POSITION_TOLERANCE or abs(cy - y) > POSITION_TOLERANCE:
            raise ActionError(
                f"The cursor could not be placed at ({x}, {y}); it is at ({cx}, {cy}). "
                "Another program may be controlling the mouse, or display scaling differs.")

    # ------------------------------------------------------------ buttons
    def _down(self, button: str) -> None:
        self.backend.mouse_down(button)
        self._held.add(button)

    def _up(self, button: str) -> None:
        """Release without the stop gate - releasing must always work."""
        with INPUT_LOCK:
            self.backend.raw.mouse_up(button)
        self._held.discard(button)

    def mouse_down(self, button: str) -> None:
        self._down(button)

    def mouse_up(self, button: str) -> None:
        self._up(button)

    def click(self, button: str = "left", clicks: int = 1) -> None:
        p = self.profile
        for n in range(clicks):
            self._down(button)
            try:
                self._pause(p.click_hold_ms)
            finally:
                self._up(button)
            if n < clicks - 1:
                self._pause(p.click_gap_ms)

    def hold(self, button: str, hold_ms: int) -> None:
        self._down(button)
        try:
            self._pause(hold_ms)
        finally:
            self._up(button)

    def drag(self, start: tuple[int, int], end: tuple[int, int], button: str,
             duration_ms: int | None, path: str | None) -> None:
        self.move(*start)
        self._down(button)
        try:
            self._pause(max(self.profile.settle_ms, 30))
            if duration_ms is None or duration_ms < 0:
                duration_ms = max(self.profile.move_ms, 150)
            self.move(end[0], end[1], duration_ms, path)
            self._pause(max(self.profile.settle_ms, 30))
        finally:
            self._up(button)

    def scroll(self, amount: int, horizontal: bool = False) -> None:
        remaining = amount
        while remaining:
            chunk = max(-10, min(10, remaining))
            self.backend.scroll(chunk, horizontal)
            remaining -= chunk
            self.control.checkpoint()
            if remaining:
                self._pause(15)

    def _pause(self, ms: float) -> None:
        if ms > 0 and not self.instant:
            self.control.sleep(ms / 1000.0)
        else:
            self.control.checkpoint()

    # ------------------------------------------------------------ safety
    def release_all(self) -> None:
        """Release every button this controller pressed (used on stop/pause/error)."""
        for button in list(self._held):
            try:
                self._up(button)
            except Exception:
                self._held.discard(button)
