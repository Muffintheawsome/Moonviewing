"""Shared fixtures: a manager wired to a fake mouse/keyboard (nothing real is touched)."""
from __future__ import annotations

import time

import pytest

from macroforge.core.execution_manager import ExecutionManager, RunOptions
from macroforge.core.input_backend import FakeBackend
from macroforge.core.macro import Macro
from macroforge.core.prompts import PromptBroker
from macroforge.recognition.window_detection import FakeWindowProbe
from macroforge.storage.macro_manager import MacroManager
from macroforge.utils.configuration import AppConfig
from macroforge.utils.screens import Monitor

ONE_MONITOR = [Monitor(1, 0, 0, 1920, 1080, True)]


def wait_for(cond, timeout=5.0, step=0.01):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(step)
    return False


class Rig:
    """A manager + fake backend + fake windows, with helpers."""

    def __init__(self, tmp_path, monitors=None, call_delay=0.0):
        self.backend = FakeBackend(call_delay=call_delay)
        self.windows = FakeWindowProbe()
        self.prompts = PromptBroker()
        self.prompts.auto_confirm = True
        self.config = AppConfig()
        self.config.start_countdown_s = 0
        self.macros = MacroManager(tmp_path / "data")
        self.monitors = monitors or ONE_MONITOR
        self.manager = ExecutionManager(
            config=self.config, prompts=self.prompts, backend_factory=lambda: self.backend,
            windows=self.windows, macros=self.macros, monitors_provider=lambda: self.monitors)

    def run(self, macro: Macro, timeout=10.0, **opts):
        opts.setdefault("speed_mode", "fast")
        opts.setdefault("source", "test")
        opts.setdefault("skip_preflight", True)
        result = self.manager.start(macro, RunOptions(**opts))
        assert result.ok, result.message
        assert self.manager.wait(timeout), "run did not finish in time"
        return self.manager.status()

    def start(self, macro: Macro, **opts):
        opts.setdefault("speed_mode", "fast")
        opts.setdefault("source", "test")
        opts.setdefault("skip_preflight", True)
        return self.manager.start(macro, RunOptions(**opts))

    def log_messages(self, kind=None):
        return [e["message"] for e in self.manager.events_since(0) if kind is None or e["kind"] == kind]


@pytest.fixture
def rig(tmp_path, monkeypatch):
    monkeypatch.setenv("MACROFORGE_HOME", str(tmp_path / "home"))
    return Rig(tmp_path)


@pytest.fixture
def make_rig(tmp_path, monkeypatch):
    monkeypatch.setenv("MACROFORGE_HOME", str(tmp_path / "home"))
    return lambda **kw: Rig(tmp_path, **kw)
