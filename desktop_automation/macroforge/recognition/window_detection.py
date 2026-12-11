"""Find out which windows exist / which one is in front.

Platform support
----------------
* Windows  - Win32 API through ``ctypes`` (no extra packages).  Reference platform.
* Linux    - X11 through ``python-xlib`` (installed with PyAutoGUI).  Wayland
             sessions do not let applications list other windows.
* macOS    - AppleScript through ``osascript``; needs the Accessibility
             permission for the terminal/app running MacroForge.  Best effort.
"""
from __future__ import annotations

import re
import subprocess
import sys


def title_matches(pattern: str, title: str, regex: bool = False) -> bool:
    if not pattern:
        return False
    if regex:
        try:
            return re.search(pattern, title, re.I) is not None
        except re.error:
            return False
    return pattern.lower() in title.lower()


class WindowProbe:
    """Query the desktop's windows.  Subclass/replace for tests."""

    def active_title(self) -> str:
        try:
            return self._active() or ""
        except Exception:
            return ""

    def titles(self) -> list[str]:
        try:
            return [t for t in self._titles() if t]
        except Exception:
            return []

    def check(self, pattern: str, regex: bool, state: str) -> bool:
        """Evaluate ``state`` ('exists' | 'active' | 'absent') for a title pattern."""
        if state == "active":
            return title_matches(pattern, self.active_title(), regex)
        found = any(title_matches(pattern, t, regex) for t in self.titles())
        return found if state == "exists" else not found

    # ------------------------------------------------------------ platform code
    def _active(self) -> str:
        if sys.platform.startswith("win"):
            return _win_active()
        if sys.platform == "darwin":
            return _mac_active()
        return _x11_active()

    def _titles(self) -> list[str]:
        if sys.platform.startswith("win"):
            return _win_titles()
        if sys.platform == "darwin":
            return _mac_titles()
        return _x11_titles()


class FakeWindowProbe(WindowProbe):
    """Scriptable probe for tests and dry runs."""

    def __init__(self, titles: list[str] | None = None, active: str = ""):
        self.fake_titles = list(titles or [])
        self.fake_active = active

    def _active(self):
        return self.fake_active

    def _titles(self):
        return list(self.fake_titles)


# ----------------------------------------------------------------- Windows
def _win_text(user32, hwnd) -> str:
    import ctypes

    n = user32.GetWindowTextLengthW(hwnd)
    if not n:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _win_active() -> str:
    import ctypes

    user32 = ctypes.windll.user32
    return _win_text(user32, user32.GetForegroundWindow())


def _win_titles() -> list[str]:
    import ctypes

    user32 = ctypes.windll.user32
    out: list[str] = []
    proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(hwnd, _lparam):
        if user32.IsWindowVisible(hwnd):
            text = _win_text(user32, hwnd)
            if text:
                out.append(text)
        return True

    user32.EnumWindows(proc(cb), 0)
    return out


# ----------------------------------------------------------------- X11
def _x11_name(d, win) -> str:
    from Xlib import X

    for atom_name in ("_NET_WM_NAME", "WM_NAME"):
        try:
            prop = win.get_full_property(d.intern_atom(atom_name), X.AnyPropertyType)
        except Exception:
            prop = None
        if prop is not None and prop.value:
            value = prop.value
            return value.decode("utf-8", "replace") if isinstance(value, bytes) else str(value)
    return ""


def _x11_toplevels(d):
    """Top-level windows: the window manager's list when it exists, else root's children."""
    from Xlib import X

    root = d.screen().root
    try:
        prop = root.get_full_property(d.intern_atom("_NET_CLIENT_LIST"), X.AnyPropertyType)
        if prop is not None and len(prop.value):
            return [d.create_resource_object("window", wid) for wid in prop.value]
    except Exception:
        pass
    wins = []
    for child in root.query_tree().children:
        try:
            attrs = child.get_attributes()
            if attrs.map_state == X.IsViewable:
                wins.append(child)
        except Exception:
            continue
    return wins


def _x11_titles() -> list[str]:
    from Xlib import display

    d = display.Display()
    try:
        return [_x11_name(d, w) for w in _x11_toplevels(d)]
    finally:
        d.close()


def _x11_active() -> str:
    from Xlib import X, display

    d = display.Display()
    try:
        root = d.screen().root
        try:
            prop = root.get_full_property(d.intern_atom("_NET_ACTIVE_WINDOW"), X.AnyPropertyType)
            if prop is not None and len(prop.value) and prop.value[0]:
                name = _x11_name(d, d.create_resource_object("window", prop.value[0]))
                if name:
                    return name
        except Exception:
            pass
        # no window manager: walk up from the input focus to a top-level window
        win = d.get_input_focus().focus
        for _ in range(12):
            if isinstance(win, int) or win is None:
                break
            name = _x11_name(d, win)
            parent = win.query_tree().parent
            if name and (parent is None or parent.id == root.id):
                return name
            if parent is None:
                break
            win = parent
        return ""
    finally:
        d.close()


# ----------------------------------------------------------------- macOS
def _osascript(script: str) -> str:
    out = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=5)
    return out.stdout.strip()


def _mac_active() -> str:
    return _osascript(
        'tell application "System Events" to set p to first process whose frontmost is true\n'
        'try\ntell application "System Events" to return (name of p) & " - " & (name of front window of p)\n'
        'on error\ntell application "System Events" to return name of p\nend try')


def _mac_titles() -> list[str]:
    raw = _osascript(
        'tell application "System Events" to get name of every window of (every process whose visible is true)')
    return [t.strip() for t in raw.split(",") if t.strip()]
