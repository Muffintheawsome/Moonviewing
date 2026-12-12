"""Opening websites and apps: address checking, friendly names per operating system, error messages."""
from __future__ import annotations

import os
import subprocess
import sys
import webbrowser

import pytest

from macroforge.core.launcher import (APPS, FakeLauncher, LaunchError, SystemLauncher, app_problems, app_suggestions,
                                      find_app, looks_like_path, normalize_url)


# ------------------------------------------------------------------ website addresses
@pytest.mark.parametrize("typed, expected", [
    ("google.com", "https://google.com"),
    ("  google.com  ", "https://google.com"),
    ("www.youtube.com/watch?v=abc&t=5", "https://www.youtube.com/watch?v=abc&t=5"),
    ("http://example.org/a b".replace(" ", "%20"), "http://example.org/a%20b"),
    ("https://example.com:8080/x", "https://example.com:8080/x"),
    ("localhost:3000", "https://localhost:3000"),
    ("192.168.1.1", "https://192.168.1.1"),
])
def test_addresses_are_made_safe_and_complete(typed, expected):
    assert normalize_url(typed) == expected


@pytest.mark.parametrize("typed", [
    "", "   ", "javascript:alert(1)", "JAVASCRIPT:alert(1)", "file:///etc/passwd", "ftp://example.com",
    "mailto:someone@example.com", "data:text/html;base64,AAAA", "vbscript:x", "ms-settings:", "cmd:/c calc",
    "http://", "https://", "two words.com", "a\nb.com", "x" * 2100,
])
def test_dangerous_or_broken_addresses_are_refused_with_a_reason(typed):
    with pytest.raises(ValueError) as e:
        normalize_url(typed)
    assert str(e.value)                      # always a human sentence, never a bare exception


def test_impossible_port_is_refused():
    with pytest.raises(ValueError, match="port"):
        normalize_url("example.com:99999")


# ------------------------------------------------------------------ app names
def test_friendly_names_and_aliases_find_the_same_app():
    assert find_app("Notepad").key == "notepad"
    assert find_app("  NOTEPAD.exe ").key == "notepad"
    assert find_app("calc").key == "calculator"
    assert find_app("Google Chrome").key == "chrome"
    assert find_app("file   explorer").key == "file explorer"
    assert find_app("nonexistent-app") is None


def test_suggestions_cover_every_known_app_once():
    values = [v for v, _ in app_suggestions()]
    assert len(values) == len(set(values)) == len(APPS)
    assert {"notepad", "calculator", "chrome"} <= set(values)


def test_paths_are_told_apart_from_names():
    for p in ("C:\\Windows\\notepad.exe", "/usr/bin/gedit", "~/doc.txt", ".\\run.bat", "%APPDATA%\\x", "D:file"):
        assert looks_like_path(p), p
    for n in ("notepad", "google chrome", "calculator"):
        assert not looks_like_path(n), n


@pytest.mark.parametrize("name", ["", "   ", "a|b", "a<b", 'a"b', "wild*card", "q?", "bell\x07", "x" * 300,
                                  "https://example.com"])
def test_bad_app_names_are_refused(name):
    assert app_problems(name)


def test_good_app_names_pass():
    for n in ("notepad", "C:\\Program Files\\App\\app.exe", "/usr/bin/gedit", "My App"):
        assert app_problems(n) == []


# ------------------------------------------------------------------ the real launcher
def test_website_goes_to_the_default_browser(monkeypatch):
    seen = []
    monkeypatch.setattr(webbrowser, "open", lambda url, new=0: seen.append((url, new)) or True)
    SystemLauncher().open_url("https://example.com")
    assert seen == [("https://example.com", 2)]


def test_no_browser_gives_a_clear_error(monkeypatch):
    monkeypatch.setattr(webbrowser, "open", lambda url, new=0: False)
    with pytest.raises(LaunchError, match="browser"):
        SystemLauncher().open_url("https://example.com")


def test_windows_uses_shellexecute_with_the_right_name(monkeypatch):
    started = []
    monkeypatch.setattr(os, "startfile", lambda target: started.append(target), raising=False)
    launcher = SystemLauncher(platform="win")
    assert launcher.open_app("Notepad") == "Notepad"
    assert launcher.open_app("calc") == "Calculator"
    assert launcher.open_app("Settings") == "Settings"
    assert launcher.open_app("C:\\Docs\\report.docx") == "C:\\Docs\\report.docx"
    assert started == ["notepad", "calc", "ms-settings:", "C:\\Docs\\report.docx"]


def test_windows_missing_app_is_explained(monkeypatch):
    def boom(target):
        raise FileNotFoundError()
    monkeypatch.setattr(os, "startfile", boom, raising=False)
    with pytest.raises(LaunchError) as e:
        SystemLauncher(platform="win").open_app("definitely-not-an-app")
    assert "definitely-not-an-app" in str(e.value) and "notepad" in str(e.value)


def test_mac_uses_open_a_with_a_list_not_a_shell(monkeypatch):
    calls = []

    def fake_run(cmd, **kw):
        calls.append((cmd, kw.get("shell")))
        return subprocess.CompletedProcess(cmd, 0, "", "")
    monkeypatch.setattr(subprocess, "run", fake_run)
    launcher = SystemLauncher(platform="mac")
    launcher.open_app("notepad")
    launcher.open_app("My Fancy App")
    launcher.open_app("/Applications/Thing.app")
    assert calls == [(["open", "-a", "TextEdit"], False), (["open", "-a", "My Fancy App"], False),
                     (["open", "/Applications/Thing.app"], False)]


def test_mac_failure_is_reported(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "nope"))
    with pytest.raises(LaunchError):
        SystemLauncher(platform="mac").open_app("nothing")


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="starts a real process on Linux")
def test_linux_really_starts_a_program_by_name_and_by_path(tmp_path):
    marker = tmp_path / "ran.txt"
    script = tmp_path / "touch_marker.sh"
    script.write_text(f"#!/bin/sh\necho started > '{marker}'\n")
    script.chmod(0o755)
    launcher = SystemLauncher(platform="linux")
    launcher.open_app(str(script))
    import time
    for _ in range(100):
        if marker.exists():
            break
        time.sleep(0.05)
    assert marker.read_text().strip() == "started"
    launcher.open_app("true")                                     # a program found on PATH


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux lookup rules")
def test_linux_errors_are_friendly(tmp_path):
    launcher = SystemLauncher(platform="linux")
    with pytest.raises(LaunchError, match="not-a-real-program-xyz"):
        launcher.open_app("not-a-real-program-xyz")
    with pytest.raises(LaunchError):
        launcher.open_app(str(tmp_path / "missing.txt"))


def test_fake_launcher_records_and_can_fail():
    fake = FakeLauncher()
    fake.open_url("https://a.example")
    assert fake.open_app("chrome") == "Google Chrome"
    assert fake.calls == [("url", "https://a.example"), ("app", "chrome")]
    fake.fail_with = "nope"
    with pytest.raises(LaunchError, match="nope"):
        fake.open_url("https://b.example")
