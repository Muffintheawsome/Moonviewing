"""Replaying a recording: wrap the recorded actions in a macro and run it."""
from __future__ import annotations

from ..core.actions import Action
from ..core.execution_manager import ExecutionManager, RunOptions, StartResult
from ..core.macro import Macro


def build_macro(actions: list[Action], name: str = "Recording", speed_mode: str = "normal") -> Macro:
    """Create an (unsaved) macro from recorded actions."""
    macro = Macro(name=name, description="Recorded with the MacroForge recorder.")
    macro.settings.speed_mode = speed_mode
    macro.actions = [a.clone() for a in actions]
    return macro


def replay(manager: ExecutionManager, actions: list[Action], *, speed_mode: str = "normal",
           dry_run: bool = False, countdown_s: int | None = None, source: str = "desktop") -> StartResult:
    """Play recorded actions once.  Uses the normal run pipeline (validation, countdown, stop...)."""
    macro = build_macro(actions, "Recording (replay)", speed_mode)
    return manager.start(macro, RunOptions(speed_mode=speed_mode, dry_run=dry_run, countdown_s=countdown_s,
                                           source=source))
