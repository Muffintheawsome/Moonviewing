"""Opening websites, apps and files the easy way - no command lines needed.

* ``open_url``  opens a web page in the user's normal browser.  Only ``http`` and ``https`` addresses are accepted
  (never ``javascript:``, ``file:`` and so on), and ``google.com`` is understood as ``https://google.com``.
* ``open_app``  opens a program by a friendly name (``notepad``, ``calculator``, ``chrome`` ...), or any
  program / document by its full path.  The friendly names are translated for the operating system in use.

Nothing here ever builds a shell command line: Windows uses ``os.startfile`` (ShellExecute), macOS uses
``open`` and Linux runs the program directly, always with a list of arguments (``shell=False``).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import webbrowser
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlsplit

MAX_URL_LEN = 2000
MAX_APP_LEN = 260


class LaunchError(Exception):
    """A website or app could not be opened; the message is written for the user."""


class Launcher(Protocol):
    def open_url(self, url: str) -> None: ...

    def open_app(self, name: str) -> str: ...


# --------------------------------------------------------------------------
# Friendly app names
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class AppEntry:
    key: str                       # canonical lower-case name
    label: str                     # how it is shown in lists
    aliases: tuple[str, ...]
    win: str | None                # name ShellExecute understands (App Paths / system folder)
    mac: str | None                # application name for ``open -a``
    linux: tuple[str, ...]         # candidate executables, first one found wins


APPS: tuple[AppEntry, ...] = (
    AppEntry("notepad", "Notepad", ("text editor", "textedit", "notes editor"), "notepad", "TextEdit",
             ("gnome-text-editor", "gedit", "kate", "mousepad", "pluma", "xed")),
    AppEntry("calculator", "Calculator", ("calc",), "calc", "Calculator",
             ("gnome-calculator", "kcalc", "galculator", "mate-calc", "xcalc")),
    AppEntry("paint", "Paint", ("ms paint", "mspaint"), "mspaint", None, ("kolourpaint", "pinta", "mypaint")),
    AppEntry("file explorer", "File Explorer", ("explorer", "files", "folder", "finder", "file manager"),
             "explorer", "Finder", ("nautilus", "dolphin", "thunar", "nemo", "pcmanfm")),
    AppEntry("command prompt", "Command Prompt", ("cmd", "terminal", "console"), "cmd", "Terminal",
             ("gnome-terminal", "konsole", "xfce4-terminal", "xterm")),
    AppEntry("settings", "Settings", ("system settings", "control panel"), "ms-settings:", "System Settings",
             ("gnome-control-center", "systemsettings")),
    AppEntry("snipping tool", "Snipping Tool", ("snip", "screenshot tool"), "snippingtool", None, ()),
    AppEntry("chrome", "Google Chrome", ("google chrome",), "chrome", "Google Chrome",
             ("google-chrome", "chromium", "chromium-browser")),
    AppEntry("edge", "Microsoft Edge", ("microsoft edge", "msedge"), "msedge", "Microsoft Edge",
             ("microsoft-edge",)),
    AppEntry("firefox", "Firefox", ("mozilla firefox",), "firefox", "Firefox", ("firefox",)),
    AppEntry("word", "Microsoft Word", ("ms word", "winword"), "winword", "Microsoft Word", ()),
    AppEntry("excel", "Microsoft Excel", ("ms excel",), "excel", "Microsoft Excel", ()),
    AppEntry("powerpoint", "Microsoft PowerPoint", ("ms powerpoint", "powerpnt"), "powerpnt",
             "Microsoft PowerPoint", ()),
)

_BY_NAME: dict[str, AppEntry] = {}
for _e in APPS:
    for _n in (_e.key, _e.label.lower(), *_e.aliases):
        _BY_NAME.setdefault(_n, _e)


def app_suggestions() -> tuple[tuple[str, str], ...]:
    """(value, label) pairs for the editable drop-down in the editor."""
    return tuple((e.key, e.label) for e in APPS)


def _norm(name: str) -> str:
    n = re.sub(r"\s+", " ", name.strip().lower())
    return n[:-4] if n.endswith(".exe") else n


def find_app(name: str) -> AppEntry | None:
    return _BY_NAME.get(_norm(name))


def looks_like_path(name: str) -> bool:
    n = name.strip()
    return ("\\" in n or "/" in n or bool(re.match(r"^[A-Za-z]:", n)) or n.startswith("~")
            or n.startswith("%") or n.startswith("."))


def known_names() -> list[str]:
    return [e.key for e in APPS]


# --------------------------------------------------------------------------
# Checking what the user typed
# --------------------------------------------------------------------------

_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_HOST_PORT = re.compile(r"^[A-Za-z0-9.-]+:\d{1,5}(/|$|\?|#)")


def normalize_url(text: str) -> str:
    """Return a safe ``http(s)`` URL, or raise ``ValueError`` with a message for the user."""
    t = (text or "").strip()
    if not t:
        raise ValueError("Type a website address, for example google.com")
    if len(t) > MAX_URL_LEN:
        raise ValueError("That website address is too long.")
    if any(ord(c) < 32 or c.isspace() for c in t):
        raise ValueError("A website address cannot contain spaces. (Use %20 for a space inside it.)")
    if "://" not in t:
        if _SCHEME.match(t) and not _HOST_PORT.match(t):
            raise ValueError("Only http:// and https:// websites can be opened here.")
        t = "https://" + t
    parts = urlsplit(t)
    if parts.scheme.lower() not in ("http", "https"):
        raise ValueError("Only http:// and https:// websites can be opened here.")
    if not parts.hostname:
        raise ValueError("That does not look like a website address.")
    try:
        parts.port  # noqa: B018  (raises ValueError for an impossible port)
    except ValueError:
        raise ValueError("That website address has an invalid port number.") from None
    return t


def app_problems(name: str) -> list[str]:
    n = (name or "").strip()
    if not n:
        return ["Type the name of an app (for example notepad) or the full path of a file."]
    if len(n) > MAX_APP_LEN:
        return ["That app name or path is too long."]
    if any(ord(c) < 32 for c in n) or any(c in n for c in '<>|"*?'):
        return ["The app name or path contains characters that are not allowed."]
    if "://" in n:
        return ["That looks like a website. Use 'Open website' for web addresses."]
    return []


# --------------------------------------------------------------------------
# Launchers
# --------------------------------------------------------------------------

def _platform() -> str:
    if sys.platform.startswith("win"):
        return "win"
    if sys.platform == "darwin":
        return "mac"
    return "linux"


class SystemLauncher:
    """Opens things on this computer."""

    def __init__(self, platform: str | None = None):
        self.platform = platform or _platform()

    # ---------------------------------------------------------------- website
    def open_url(self, url: str) -> None:
        try:
            ok = webbrowser.open(url, new=2)
        except webbrowser.Error as exc:
            raise LaunchError(f"No web browser could be started: {exc}") from exc
        if not ok:
            raise LaunchError("No web browser could be started. Is a default browser installed?")

    # ---------------------------------------------------------------- app / file
    def open_app(self, name: str) -> str:
        """Open an app or file. Returns a short description of what was started."""
        n = name.strip()
        entry = None if looks_like_path(n) else find_app(n)
        if self.platform == "win":
            return self._open_windows(n, entry)
        if self.platform == "mac":
            return self._open_mac(n, entry)
        return self._open_linux(n, entry)

    def _open_windows(self, name: str, entry: AppEntry | None) -> str:
        target = entry.win if entry and entry.win else os.path.expandvars(os.path.expanduser(name))
        if entry and not entry.win:
            raise LaunchError(f"{entry.label} is not available on Windows.")
        start = getattr(os, "startfile", None)
        if start is None:                               # pragma: no cover - only on non-Windows by mistake
            raise LaunchError("Opening apps by name is not available on this computer.")
        try:
            start(target)
        except FileNotFoundError:
            raise LaunchError(self._not_found(name)) from None
        except OSError as exc:
            raise LaunchError(f"Windows could not open '{name}': {exc.strerror or exc}") from exc
        return entry.label if entry else name

    def _open_mac(self, name: str, entry: AppEntry | None) -> str:
        if entry and not entry.mac:
            raise LaunchError(f"{entry.label} is not available on this Mac.")
        if entry or not looks_like_path(name):
            cmd = ["open", "-a", entry.mac if entry else name]
        else:
            cmd = ["open", os.path.expanduser(name)]
        try:
            done = subprocess.run(cmd, capture_output=True, text=True, timeout=15, shell=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise LaunchError(f"Could not open '{name}': {exc}") from exc
        if done.returncode != 0:
            raise LaunchError(self._not_found(name))
        return entry.label if entry else name

    def _open_linux(self, name: str, entry: AppEntry | None) -> str:
        if entry:
            exe = next((p for c in entry.linux if (p := shutil.which(c))), None)
            if not exe:
                raise LaunchError(f"{entry.label} was not found on this computer.")
            cmd = [exe]
        elif looks_like_path(name):
            path = os.path.expanduser(name)
            if not os.path.exists(path):
                raise LaunchError(self._not_found(name))
            if os.path.isfile(path) and os.access(path, os.X_OK):
                cmd = [path]
            else:
                opener = shutil.which("xdg-open")
                if not opener:
                    raise LaunchError("xdg-open is not installed, so this file cannot be opened.")
                cmd = [opener, path]
        else:
            exe = shutil.which(name)
            if not exe:
                raise LaunchError(self._not_found(name))
            cmd = [exe]
        try:
            subprocess.Popen(cmd, shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as exc:
            raise LaunchError(f"Could not open '{name}': {exc.strerror or exc}") from exc
        return entry.label if entry else name

    @staticmethod
    def _not_found(name: str) -> str:
        return (f"Could not find an app or file called '{name}'. Try one of: {', '.join(known_names()[:8])} ... "
                "or type the full path, for example C:\\Windows\\notepad.exe")


class FakeLauncher:
    """Records what would have been opened (used by the tests and by dry runs of the demo)."""

    def __init__(self):
        self.calls: list[tuple[str, str]] = []
        self.fail_with: str | None = None

    def open_url(self, url: str) -> None:
        if self.fail_with:
            raise LaunchError(self.fail_with)
        self.calls.append(("url", url))

    def open_app(self, name: str) -> str:
        if self.fail_with:
            raise LaunchError(self.fail_with)
        self.calls.append(("app", name))
        entry = find_app(name)
        return entry.label if entry else name
