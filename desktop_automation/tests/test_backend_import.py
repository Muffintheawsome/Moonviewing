"""PyAutoGUI's MouseInfo helper calls sys.exit() on Linux when tkinter is missing.

That must become a normal, explained error - never end the program.
"""
import builtins

import pytest

from macroforge.core.errors import BackendUnavailable
from macroforge.core.input_backend import PyAutoGUIBackend
from macroforge.utils import screens


def _break_pyautogui(monkeypatch):
    real_import = builtins.__import__

    def fake(name, *a, **k):
        if name == "pyautogui":
            raise SystemExit("NOTE: You must install tkinter on Linux to use MouseInfo.")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake)


def test_missing_tkinter_is_an_explained_error_not_an_exit(monkeypatch):
    _break_pyautogui(monkeypatch)
    with pytest.raises(BackendUnavailable) as err:
        PyAutoGUIBackend()
    assert "python3-tk" in str(err.value)


def test_monitor_fallback_survives_the_same_failure(monkeypatch):
    _break_pyautogui(monkeypatch)
    monkeypatch.setattr(screens, "_xlib_monitors", lambda: [])
    monkeypatch.setattr(screens, "_windows_monitors", lambda: [])
    found = screens.get_monitors(None)
    assert found and found[0].primary
