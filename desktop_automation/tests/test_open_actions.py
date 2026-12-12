"""The "Open website" / "Open app or file" actions: engine, validation and safety review."""
from __future__ import annotations

import time

from conftest import wait_for
from macroforge.core.actions import new_action as A
from macroforge.core.launcher import FakeLauncher
from macroforge.core.macro import Macro
from macroforge.core.safety import scan_risks
from macroforge.core.validation import action_param_problems, validate_macro


def macro_of(*actions) -> Macro:
    m = Macro(name="open test")
    m.actions = list(actions)
    return m


def rig_with_launcher(rig) -> FakeLauncher:
    rig.launcher = FakeLauncher()
    rig.manager.launcher = rig.launcher
    return rig.launcher


# ---------------------------------------------------------------- running
def test_open_website_hands_a_safe_address_to_the_launcher(rig):
    launcher = rig_with_launcher(rig)
    status = rig.run(macro_of(A("open_url", url="google.com", wait_ms=0)))
    assert status["state"] == "finished"
    assert launcher.calls == [("url", "https://google.com")]
    assert any("https://google.com" in m for m in rig.log_messages())


def test_open_app_hands_the_name_to_the_launcher(rig):
    launcher = rig_with_launcher(rig)
    status = rig.run(macro_of(A("open_app", app="  Notepad ", wait_ms=0)))
    assert status["state"] == "finished"
    assert launcher.calls == [("app", "Notepad")]
    assert any("Opened Notepad" in m for m in rig.log_messages())


def test_the_wait_after_opening_is_honoured(rig):
    rig_with_launcher(rig)
    t0 = time.monotonic()
    rig.run(macro_of(A("open_url", url="example.com", wait_ms=350)))
    assert time.monotonic() - t0 >= 0.3


def test_stop_interrupts_the_wait_after_opening(rig):
    launcher = rig_with_launcher(rig)
    assert rig.start(macro_of(A("open_url", url="example.com", wait_ms=60_000))).ok
    assert wait_for(lambda: launcher.calls)
    t0 = time.monotonic()
    rig.manager.stop()
    assert rig.manager.wait(5)
    assert time.monotonic() - t0 < 2
    assert rig.manager.status()["state"] == "stopped"


def test_dry_run_opens_nothing(rig):
    launcher = rig_with_launcher(rig)
    status = rig.run(macro_of(A("open_url", url="google.com"), A("open_app", app="notepad")), dry_run=True)
    assert status["state"] == "finished"
    assert launcher.calls == []
    assert sum("[dry run] would open" in m for m in rig.log_messages()) == 2


def test_a_failure_stops_the_macro_with_the_reason(rig):
    launcher = rig_with_launcher(rig)
    launcher.fail_with = "No web browser could be started."
    m = macro_of(A("open_url", url="google.com", wait_ms=0), A("wait", duration_ms=10))
    status = rig.run(m)
    assert status["state"] == "failed"
    assert "No web browser" in (status["message"] or "")


def test_an_unknown_app_reports_the_name(rig):
    launcher = rig_with_launcher(rig)
    launcher.fail_with = "Could not find an app or file called 'zzz'."
    status = rig.run(macro_of(A("open_app", app="zzz", wait_ms=0)))
    assert status["state"] == "failed" and "zzz" in status["message"]


# ---------------------------------------------------------------- validation
def test_bad_addresses_and_names_are_caught_before_running(rig):
    for url in ("javascript:alert(1)", "file:///etc/passwd", "", "two words"):
        assert action_param_problems("open_url", {"url": url, "wait_ms": 0}), url
    assert action_param_problems("open_url", {"url": "google.com", "wait_ms": 0}) == []
    for app in ("", "a|b", "https://example.com"):
        assert action_param_problems("open_app", {"app": app, "wait_ms": 0}), app
    assert action_param_problems("open_app", {"app": "chrome", "wait_ms": 0}) == []
    bad = macro_of(A("open_url", url="javascript:alert(1)"))
    assert not validate_macro(bad).ok
    result = rig.start(bad)
    assert not result.ok and "http" in result.message.lower()


def test_wait_limits_are_enforced():
    assert action_param_problems("open_url", {"url": "google.com", "wait_ms": 700_000})
    assert action_param_problems("open_app", {"app": "notepad", "wait_ms": -1})


# ---------------------------------------------------------------- safety review
def test_the_safety_review_lists_every_step_that_opens_something():
    m = macro_of(A("open_url", url="https://example.com/login"), A("open_app", app="C:\\Tools\\x.exe"),
                 A("launch_app", command="calc.exe"), A("click"))
    texts = [f.message for f in scan_risks(m)]
    assert any("Opens a website: https://example.com/login" in t for t in texts)
    assert any("Opens an app or file: C:\\Tools\\x.exe" in t for t in texts)
    assert any("Starts a program: calc.exe" in t for t in texts)


def test_disabled_open_steps_are_not_flagged():
    a = A("open_url", url="https://example.com")
    a.enabled = False
    assert not [f for f in scan_risks(macro_of(a)) if "website" in f.message]


def test_a_risky_open_macro_still_needs_approval(rig):
    launcher = rig_with_launcher(rig)
    rig.prompts.auto_confirm = False                   # nobody can answer the safety review
    result = rig.start(macro_of(A("open_url", url="example.com", wait_ms=0)), skip_preflight=False)
    assert result.ok and rig.manager.wait(5)
    status = rig.manager.status()
    assert status["state"] == "stopped" and "Cancelled" in status["message"]
    assert launcher.calls == []                        # declined, so nothing was opened
