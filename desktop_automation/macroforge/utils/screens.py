"""Monitor discovery and coordinate resolution.

Everything in MacroForge talks in *virtual desktop pixels*: the coordinate
space PyAutoGUI uses, where (0, 0) is the top-left of the primary monitor and
monitors to the left/above it have negative coordinates.

A macro position may be expressed
  * absolute        monitor=0, unit="px"       -> virtual desktop pixels
  * monitor-relative monitor=N, unit="px"      -> pixels from monitor N's top-left
  * percentage      unit="percent"             -> 0-100 % of monitor N (or of the
                                                  whole desktop when monitor=0)

Percentages make macros portable between screens with different resolutions.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass


class CoordinateError(ValueError):
    """A position cannot be mapped onto the connected screens."""


@dataclass(frozen=True)
class Monitor:
    index: int          # 1-based; 1 is the primary monitor
    x: int
    y: int
    width: int
    height: int
    primary: bool = False

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height

    def label(self) -> str:
        star = " (primary)" if self.primary else ""
        return f"Monitor {self.index}{star}: {self.width}x{self.height} at ({self.x}, {self.y})"


def _windows_monitors() -> list[Monitor]:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    found: list[tuple[int, int, int, int, bool]] = []

    class MONITORINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
        ]

    proc_type = ctypes.WINFUNCTYPE(
        ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM
    )

    def callback(hmon, _hdc, _rect, _lparam):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        user32.GetMonitorInfoW(hmon, ctypes.byref(info))
        r = info.rcMonitor
        found.append((r.left, r.top, r.right - r.left, r.bottom - r.top, bool(info.dwFlags & 1)))
        return 1

    user32.EnumDisplayMonitors(None, None, proc_type(callback), 0)
    return _number(found)


def _xlib_monitors() -> list[Monitor]:
    from Xlib import display
    from Xlib.ext import randr  # noqa: F401  (registers the extension)

    d = display.Display()
    try:
        root = d.screen().root
        found = []
        try:
            for m in root.xrandr_get_monitors().monitors:
                found.append((m.x, m.y, m.width_in_pixels, m.height_in_pixels, bool(m.primary)))
        except Exception:
            found = []
        if not found:
            geo = root.get_geometry()
            found = [(0, 0, geo.width, geo.height, True)]
        return _number(found)
    finally:
        d.close()


def _number(found: list[tuple[int, int, int, int, bool]]) -> list[Monitor]:
    """Order monitors: primary first, then left-to-right, top-to-bottom."""
    found = sorted(found, key=lambda m: (not m[4], m[0], m[1]))
    if found and not any(m[4] for m in found):
        found[0] = (*found[0][:4], True)
    return [Monitor(i + 1, x, y, w, h, p) for i, (x, y, w, h, p) in enumerate(found)]


def get_monitors(qt_screens: list[tuple[int, int, int, int, bool]] | None = None) -> list[Monitor]:
    """Return the connected monitors, never an empty list.

    ``qt_screens`` lets the GUI pass in what Qt sees (x, y, w, h, primary) as a
    fallback on macOS/Linux; Windows always uses the native API, which reports
    true physical pixels even on scaled (125 %/150 %) displays.
    """
    try:
        if sys.platform.startswith("win"):
            monitors = _windows_monitors()
            if monitors:
                return monitors
        elif sys.platform != "darwin":
            monitors = _xlib_monitors()
            if monitors:
                return monitors
    except Exception:
        pass
    if qt_screens:
        return _number(list(qt_screens))
    try:
        import pyautogui

        w, h = pyautogui.size()
        return [Monitor(1, 0, 0, int(w), int(h), True)]
    except (Exception, SystemExit):          # SystemExit: PyAutoGUI exits when tkinter is missing (Linux)
        return [Monitor(1, 0, 0, 1920, 1080, True)]


def virtual_bounds(monitors: list[Monitor]) -> tuple[int, int, int, int]:
    """Bounding box (x, y, width, height) of the whole virtual desktop."""
    left = min(m.x for m in monitors)
    top = min(m.y for m in monitors)
    right = max(m.right for m in monitors)
    bottom = max(m.bottom for m in monitors)
    return left, top, right - left, bottom - top


def resolve_point(x: float, y: float, monitor: int, unit: str, monitors: list[Monitor]) -> tuple[int, int]:
    """Convert a macro position into absolute virtual-desktop pixels."""
    if monitor and (monitor < 1 or monitor > len(monitors)):
        raise CoordinateError(f"Monitor {monitor} is not connected (found {len(monitors)}).")
    if monitor:
        m = monitors[monitor - 1]
        bx, by, bw, bh = m.x, m.y, m.width, m.height
    else:
        bx, by, bw, bh = virtual_bounds(monitors)
    if unit == "percent":
        px = bx + round(float(x) / 100.0 * (bw - 1))
        py = by + round(float(y) / 100.0 * (bh - 1))
    else:
        px = round(float(x)) + (bx if monitor else 0)
        py = round(float(y)) + (by if monitor else 0)
    vx, vy, vw, vh = virtual_bounds(monitors)
    if not (vx <= px < vx + vw and vy <= py < vy + vh):
        raise CoordinateError(
            f"Position ({px}, {py}) is outside the screen area "
            f"({vx}, {vy}) to ({vx + vw - 1}, {vy + vh - 1})."
        )
    return px, py
