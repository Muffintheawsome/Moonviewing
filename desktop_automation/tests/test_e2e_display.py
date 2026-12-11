"""End-to-end tests with a *real* mouse, keyboard and screen (a virtual X display is enough).

They are skipped automatically when no display is available.  Run them with::

    xvfb-run -a -s "-screen 0 1280x800x24" python -m pytest tests/test_e2e_display.py -v

They drive MacroForge's harmless Test Pad window, never anything else.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from macroforge.core.actions import new_action as A
from macroforge.core.execution_manager import RunOptions
from macroforge.core.macro import Macro
from macroforge.demo import demo_macros
from macroforge.demo.demo_macros import PAD_X, PAD_Y
from macroforge.recognition.screen_detection import ScreenDetector
from macroforge.recognition.window_detection import WindowProbe
from macroforge.services import build_services
from macroforge.storage.macro_manager import MacroManager
from macroforge.utils.configuration import ConfigStore

pytestmark = pytest.mark.display

PAD_SCRIPT = Path(__file__).resolve().parent.parent / "macroforge" / "demo" / "test_pad.py"


@pytest.fixture(scope="module", autouse=True)
def real_qt_platform():
    """Test Pads started by these tests must be visible.

    tests/test_gui.py selects Qt's invisible "offscreen" platform for its own process; a child process inherits
    that and would render the Test Pad nowhere.  Use the real platform plugin for everything this module starts.
    """
    saved = os.environ.get("QT_QPA_PLATFORM")
    if sys.platform.startswith("linux"):
        os.environ["QT_QPA_PLATFORM"] = "xcb"
    else:
        os.environ.pop("QT_QPA_PLATFORM", None)
    yield
    if saved is None:
        os.environ.pop("QT_QPA_PLATFORM", None)
    else:
        os.environ["QT_QPA_PLATFORM"] = saved


@pytest.fixture(scope="module", autouse=True)
def need_display(real_qt_platform):
    if not os.environ.get("DISPLAY") and not sys.platform.startswith(("win", "darwin")):
        pytest.skip("no display (run under xvfb-run)")
    try:
        import pyautogui
        pyautogui.size()
        from PySide6 import QtWidgets  # noqa: F401  (the Test Pad needs Qt)
    except (Exception, SystemExit) as exc:
        pytest.skip(f"real input/Qt unavailable: {exc}")


@pytest.fixture
def real(tmp_path):
    svc = build_services(macros=MacroManager(tmp_path / "lib"), store=ConfigStore(tmp_path / "cfg.json"))
    svc.config.failsafe_corner = False        # the virtual desktop corner is not a concern in a test
    yield svc
    svc.manager.stop()
    svc.manager.wait(5)


def _wait(cond, timeout=15.0, step=0.1):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(step)
    return False


def _launch_pad(report: Path | None = None) -> subprocess.Popen:
    cmd = [sys.executable, str(PAD_SCRIPT), "--pos", f"{PAD_X},{PAD_Y}"]
    if report:
        cmd += ["--report", str(report)]
    return subprocess.Popen(cmd, env=dict(os.environ), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def test_demo_macro_really_drives_the_test_pad(real, tmp_path):
    report = tmp_path / "pad.json"
    macro = demo_macros.testpad_demo(report=str(report))
    real.macros.save(macro)
    result = real.manager.start(macro, RunOptions(countdown_s=0, skip_preflight=True, source="test"))
    assert result.ok, result.message
    assert real.manager.wait(120), "the run did not finish"
    status = real.manager.status()
    assert status["state"] == "finished", status["message"]
    data = json.loads(report.read_text())
    assert data["clicks"] >= 3, data                 # the repeat block clicked the blue button three times
    assert data["doubles"] >= 1, data                # double click
    assert data["rights"] >= 1, data                 # right click
    assert data["handle_x"] > 22 + 100, data         # the drag moved the green handle
    assert data["scroll"] != 0, data                 # the mouse wheel
    assert data["text"] == "Done!", data             # type, select all, type again
    assert data["closed"] is True, data              # the final click closed the pad


def test_stop_is_immediate_with_real_backend(real):
    macro = Macro(name="Long wait then type")
    macro.actions = [A("wait", duration_ms=60_000), A("type_text", text="should never be typed")]
    real.macros.save(macro)
    assert real.manager.start(macro, RunOptions(countdown_s=0, source="test")).ok
    assert _wait(lambda: real.manager.status()["state"] == "running", 5)
    t0 = time.time()
    assert real.manager.stop()
    assert real.manager.wait(3)
    assert time.time() - t0 < 1.5
    assert real.manager.status()["state"] == "stopped"


def test_window_detection_sees_the_pad(real):
    pad = _launch_pad()
    try:
        probe = WindowProbe()
        assert _wait(lambda: probe.check("MacroForge Test Pad", False, "exists"), 20), "pad window not detected"
        assert not probe.check("definitely not a window title", False, "exists")
        assert probe.check("definitely not a window title", False, "absent")
    finally:
        pad.terminate()
        pad.wait(5)
    assert _wait(lambda: not WindowProbe().check("MacroForge Test Pad", False, "exists"), 10)


def test_image_recognition_finds_pixels_on_the_real_screen(real, tmp_path):
    from macroforge.core.input_backend import PyAutoGUIBackend
    pad = _launch_pad()
    try:
        probe = WindowProbe()
        assert _wait(lambda: probe.check("MacroForge Test Pad", False, "exists"), 20)
        time.sleep(1.0)                                   # let it finish painting
        backend = PyAutoGUIBackend(failsafe=False)
        det = ScreenDetector(backend, real.monitors.get)
        region = (PAD_X + 10, PAD_Y + 8, 260, 34)         # the title text at the top of the pad
        template = tmp_path / "title.png"
        backend.screenshot(region).save(template)
        match = det.find(template, confidence=0.9)
        assert match is not None, f"best score {det.last_score:.2f}"
        assert abs(match.x - region[0]) <= 2 and abs(match.y - region[1]) <= 2
        # and something that is not on screen must NOT match
        from PIL import Image, ImageDraw
        odd = Image.new("RGB", (60, 40), "#ff00ff")
        ImageDraw.Draw(odd).line((0, 0, 60, 40), fill="#00ff00", width=5)
        odd_path = tmp_path / "odd.png"
        odd.save(odd_path)
        assert det.find(odd_path, confidence=0.9) is None
    finally:
        pad.terminate()
        pad.wait(5)


def test_recorder_captures_real_input_and_keeps_secrets_out(real):
    """Drive real input with PyAutoGUI while the pynput-based recorder listens."""
    import pyautogui
    from macroforge.recorder.converter import ConvertOptions
    from macroforge.recorder.input_recorder import InputRecorder

    pyautogui.FAILSAFE = False
    pyautogui.PAUSE = 0.05
    rec = InputRecorder()
    rec.start()
    try:
        time.sleep(0.5)
        pyautogui.moveTo(400, 300)
        pyautogui.click(400, 300)
        time.sleep(0.3)
        pyautogui.write("hello", interval=0.05)
        time.sleep(0.3)
        rec.toggle_privacy()
        pyautogui.write("s3cretpw", interval=0.05)       # typed while "hide typing" is on
        time.sleep(0.3)
        rec.toggle_privacy()
        time.sleep(0.5)
    finally:
        events = rec.stop()
    actions = rec.convert(events, ConvertOptions(timing="none"))
    kinds = [a.type for a in actions]
    assert "click" in kinds, kinds
    typed = "".join(a.params.get("text", "") for a in actions if a.type == "type_text")
    assert "hello" in typed
    assert "s3cretpw" not in typed and "s3cr" not in str(events), "a hidden password reached the recording"
    assert "prompt_type" in kinds, kinds                 # replaced by 'ask for text when it runs'
    click = next(a for a in actions if a.type == "click")
    assert abs(click.params["x"] - 400) <= 3 and abs(click.params["y"] - 300) <= 3


def test_global_stop_shortcut_stops_a_running_macro(real):
    """The emergency shortcut works while another program has the focus (here: nobody)."""
    import pyautogui

    pyautogui.FAILSAFE = False
    assert real.emergency.start(), real.emergency.error
    try:
        macro = Macro(name="Wait forever-ish")
        macro.actions = [A("wait", duration_ms=60_000)]
        real.macros.save(macro)
        assert real.manager.start(macro, RunOptions(countdown_s=0, source="test")).ok
        assert _wait(lambda: real.manager.status()["state"] == "running", 5)
        time.sleep(0.5)
        t0 = time.time()
        pyautogui.hotkey("ctrl", "alt", "s")
        assert real.manager.wait(5), "the stop shortcut did nothing"
        assert time.time() - t0 < 3
        assert real.manager.status()["state"] == "stopped"
        assert "Emergency" in real.manager.status()["message"] or "stop" in real.manager.status()["message"].lower()
    finally:
        real.emergency.shutdown()
