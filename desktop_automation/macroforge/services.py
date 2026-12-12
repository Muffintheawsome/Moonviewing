"""Wiring: builds the long-lived objects the interfaces share.

The desktop window, the phone server and the command line all receive the same
:class:`Services`, so there is exactly one execution manager, one macro
library and one emergency controller per process.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Callable

from .core.emergency_controller import EmergencyController
from .core.execution_manager import ExecutionManager
from .core.input_backend import InputBackend, PyAutoGUIBackend
from .core.launcher import Launcher
from .core.prompts import PromptBroker
from .demo.demo_macros import easy_macros, sample_macros
from .recognition.window_detection import WindowProbe
from .storage.macro_manager import MacroManager
from .utils.configuration import AppConfig, ConfigStore
from .utils.screens import Monitor, get_monitors


class MonitorCache:
    """Monitor layout, refreshed on demand (enumerating is slow-ish; the worker reads a cached copy)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._monitors: list[Monitor] = []

    def refresh(self, qt_screens=None) -> list[Monitor]:
        monitors = get_monitors(qt_screens)
        with self._lock:
            self._monitors = monitors
        return monitors

    def get(self) -> list[Monitor]:
        with self._lock:
            if self._monitors:
                return list(self._monitors)
        return self.refresh()


@dataclass
class Services:
    store: ConfigStore
    macros: MacroManager
    prompts: PromptBroker
    manager: ExecutionManager
    emergency: EmergencyController
    monitors: MonitorCache
    windows: WindowProbe

    @property
    def config(self) -> AppConfig:
        return self.store.config

    def ensure_samples(self) -> None:
        """Create the demo macros the first time the library is empty, and the "Easy: ..." starters once."""
        if not self.macros.list_macros():
            for m in sample_macros():
                self.macros.save(m)
        elif not self.config.easy_examples_added:
            for m in easy_macros():                      # an existing library gets the starters exactly once
                self.macros.save(m)
        if not self.config.easy_examples_added:
            self.config.easy_examples_added = True
            self.store.save()


def build_services(*, backend_factory: Callable[[], InputBackend] | None = None,
                   macros: MacroManager | None = None, store: ConfigStore | None = None,
                   windows: WindowProbe | None = None, launcher: Launcher | None = None) -> Services:
    store = store or ConfigStore()
    macros = macros or MacroManager()
    prompts = PromptBroker()
    monitors = MonitorCache()
    windows = windows or WindowProbe()
    cfg = store.config
    manager = ExecutionManager(
        config=cfg, prompts=prompts, macros=macros, windows=windows, monitors_provider=monitors.get,
        backend_factory=backend_factory or (lambda: PyAutoGUIBackend(failsafe=cfg.failsafe_corner)),
        launcher=launcher)
    emergency = EmergencyController(manager, cfg)
    return Services(store, macros, prompts, manager, emergency, monitors, windows)
