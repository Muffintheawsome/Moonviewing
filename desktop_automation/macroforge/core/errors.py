"""Exceptions shared by the automation core."""
from __future__ import annotations


class MacroForgeError(Exception):
    """Base class for errors that carry a user-presentable message."""


class ActionError(MacroForgeError):
    """An action could not be carried out (target missing, timeout...).

    Whether this ends the macro depends on the macro's "on error" setting.
    """


class StopRequested(Exception):
    """Raised inside the worker when a stop was requested.

    ``kind`` says why: ``user`` (STOP button / hotkey / remote), ``failsafe``
    (mouse in a corner), ``duration_limit`` (macro's own maximum duration),
    ``hard_cap`` (global safety cap), ``declined`` (user said no),
    ``macro`` (a 'Stop macro' action).
    """

    def __init__(self, reason: str = "Stopped", kind: str = "user"):
        super().__init__(reason)
        self.reason = reason
        self.kind = kind


class UserInterference(MacroForgeError):
    """The user moved the mouse while an automation was running."""


class FailSafeTriggered(MacroForgeError):
    """The mouse was thrown into a screen corner (PyAutoGUI's fail-safe)."""


class BackendUnavailable(MacroForgeError):
    """The OS input library could not be loaded (e.g. no display)."""
