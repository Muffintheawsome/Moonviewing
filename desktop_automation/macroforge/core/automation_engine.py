"""The automation engine: executes one macro, start to finish, on the calling thread.

Design notes
------------
* **Flat action list + program counter.**  ``if``/``else``/``end_if`` and
  ``repeat``/``end_repeat`` are ordinary actions; :func:`compute_blocks`
  pre-computes where each block ends, so execution is a simple loop with no
  recursion and a bounded stack.
* **Every wait goes through RunControl.**  STOP, PAUSE and the time limits are
  therefore honoured within ~50 ms wherever the macro happens to be.
* **Held inputs are always released** (``finally`` + explicit
  :meth:`release_all`), so a stop can never leave a mouse button or modifier
  key stuck down.
* The engine never talks to the OS directly - only through a
  :class:`GatedBackend`, which refuses input once STOP was requested.
"""
from __future__ import annotations

import os
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable

from ..recognition.screen_detection import Match, ScreenDetector
from ..recognition.window_detection import WindowProbe
from ..utils.configuration import AppConfig
from ..utils.logging_setup import get_logger
from ..utils.screens import CoordinateError, Monitor
from .actions import Action, compute_blocks
from .control import RunControl
from .errors import ActionError, FailSafeTriggered, StopRequested, UserInterference
from .input_backend import GatedBackend, InputBackend
from .keyboard_controller import KeyboardController
from .launcher import Launcher, LaunchError, SystemLauncher, app_problems, normalize_url
from .macro import Macro, RepeatSettings
from .mouse_controller import MouseController
from .prompts import PromptBroker
from .speed import SPEED_PROFILES, effective_profile

log = get_logger("engine")

DRY_RUN_MAX_LOOPS = 3
MOUSE_ACTIONS = {"move", "click", "mouse_down", "mouse_up", "hold", "drag", "scroll", "click_image"}
NO_DELAY_ACTIONS = {"comment", "else", "end_if", "end_repeat", "if_window", "if_image", "repeat"}


@dataclass
class RunResult:
    state: str                  # "finished" | "stopped" | "failed"
    message: str
    completed: int = 0
    iterations: int = 0
    duration_s: float = 0.0
    error: str | None = None


@dataclass
class EngineEnv:
    """Everything one run needs, handed in by the ExecutionManager."""

    backend: InputBackend
    control: RunControl
    emit: Callable[..., None]
    config: AppConfig
    windows: WindowProbe
    prompts: PromptBroker
    monitors: Callable[[], list[Monitor]]
    assets_dir: Path | None
    speed_mode: str
    repeat: RepeatSettings
    dry_run: bool = False
    detector: ScreenDetector | None = None
    launcher: Launcher | None = None          # opens websites / apps (tests pass a FakeLauncher)


def testpad_command() -> str:
    """Command line that starts MacroForge's harmless Test Pad window."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --test-pad'
    return f'"{sys.executable}" "{Path(__file__).resolve().parent.parent / "demo" / "test_pad.py"}"'


class AutomationEngine:
    def __init__(self, env: EngineEnv):
        self.env = env
        self.control = env.control
        self.gated = GatedBackend(env.backend, env.control)
        cfg = env.config
        profile = effective_profile(env.speed_mode, cfg.mouse_speed_pct, cfg.typing_speed_pct, cfg.execution_delay_ms)
        if env.dry_run:
            profile = replace(profile, move_ms=0, type_interval_ms=0, action_delay_ms=0, settle_ms=0,
                              click_hold_ms=0, click_gap_ms=0, key_gap_ms=0, verify_position=False)
        self.profile = profile
        self.mouse = MouseController(
            self.gated, env.control, profile, env.monitors(), instant=env.dry_run,
            interference_px=12 if (cfg.abort_on_user_mouse and not env.dry_run) else 0)
        self.keyboard = KeyboardController(self.gated, env.control, profile, instant=env.dry_run)
        self.detector = env.detector or ScreenDetector(self.gated, env.monitors)
        self.launcher = env.launcher or SystemLauncher()
        self.macro: Macro | None = None
        self.completed = 0
        self.iteration = 0
        self.iterations_done = 0

    # ================================================================ public
    def emit(self, kind: str, message: str = "", level: str = "info", **fields) -> None:
        self.env.emit(kind, message, level, **fields)

    def release_all(self) -> None:
        """Release held buttons/keys.  Safe to call from any thread, any time."""
        self.mouse.release_all()
        self.keyboard.release_all()

    def run(self, macro: Macro) -> RunResult:
        env, control = self.env, self.control
        self.macro = macro
        repeat = env.repeat
        control.start_clock()
        started = time.monotonic()
        try:
            self._preload_templates(macro)
            while True:
                control.checkpoint()
                self.iteration += 1
                limit = repeat.count if repeat.mode == "count" else None
                if env.dry_run:
                    limit = 1
                self.emit("iteration", f"Iteration {self.iteration}" + (f" of {limit}" if limit else ""),
                          iteration=self.iteration, iterations_total=limit)
                self._run_actions(macro)
                self.iterations_done += 1
                if env.dry_run or (repeat.mode == "count" and self.iteration >= repeat.count):
                    break
                control.sleep(max(repeat.delay_between_s, 0.001))   # never spin the CPU
            return self._result("finished", "Completed all repetitions.", started)
        except StopRequested as stop:
            finished = stop.kind == "duration_limit" and repeat.mode in ("infinite", "duration")
            state = "finished" if finished else "stopped"
            return self._result(state, stop.reason, started)
        except FailSafeTriggered:
            return self._result("stopped", "Stopped: the mouse was moved into a screen corner (fail-safe).", started)
        except ActionError as exc:
            self.emit("error", str(exc), "error")
            return self._result("failed", str(exc), started, error=str(exc))
        except CoordinateError as exc:
            self.emit("error", str(exc), "error")
            return self._result("failed", str(exc), started, error=str(exc))
        except Exception as exc:                      # a bug or an OS error: report, never crash the app
            log.exception("Unexpected error while running '%s'", macro.name)
            msg = f"Unexpected error: {exc}"
            self.emit("error", msg, "error")
            return self._result("failed", msg, started, error=msg)
        finally:
            self.release_all()

    def _result(self, state, message, started, error=None) -> RunResult:
        return RunResult(state, message, self.completed, self.iterations_done,
                         time.monotonic() - started, error)

    # ================================================================ main loop
    def _run_actions(self, macro: Macro) -> None:
        actions = macro.actions
        blocks = compute_blocks([a.type for a in actions])
        n = len(actions)
        loops: list[list[int]] = []        # stack of [index of 'repeat', remaining runs]
        pc = 0
        while pc < n:
            self.control.checkpoint()
            a = actions[pc]
            t = a.type
            # --- structure markers that are always "on"
            if t == "else":                 # fell through from the 'then' branch
                pc = blocks.end_of[pc]
                continue
            if t == "end_if":
                pc += 1
                continue
            if t == "end_repeat":
                top = loops[-1]
                top[1] -= 1
                if top[1] > 0:
                    pc = top[0] + 1
                else:
                    loops.pop()
                    pc += 1
                continue
            # --- a disabled opener disables its whole block
            if not a.enabled:
                pc = blocks.end_of[pc] + 1 if t in ("if_window", "if_image", "repeat") else pc + 1
                continue
            self._announce(a, pc, len(actions))
            if t == "repeat":
                count = min(int(a.params["count"]), DRY_RUN_MAX_LOOPS if self.env.dry_run else 10**9)
                self.completed += 1
                if count <= 0:
                    pc = blocks.end_of[pc] + 1
                else:
                    loops.append([pc, count])
                    pc += 1
                continue
            if t in ("if_window", "if_image"):
                self.completed += 1
                truth = self._evaluate(a)
                if truth:
                    pc += 1
                elif pc in blocks.else_of:
                    pc = blocks.else_of[pc] + 1
                else:
                    pc = blocks.end_of[pc]      # lands on end_if, a no-op
                self.emit("log", f"Condition is {'true' if truth else 'false'}", "info")
                continue
            self._execute(a)
            pc += 1

    def _announce(self, a: Action, index: int, total: int) -> None:
        self.emit("action", a.summary(), index=index, total=total, iteration=self.iteration,
                  completed=self.completed, action_id=a.id, action_type=a.type)

    def _execute(self, a: Action) -> None:
        env, control = self.env, self.control
        if a.confirm and not env.dry_run:
            answer = env.prompts.ask_confirm(
                "Confirm step", f"Run this step?\n\n{a.summary()}", remote_ok=True,
                timeout_s=120, cancel=control.stop_event)
            control.raise_if_stopped()
            if not answer.ok:
                raise StopRequested("A step was declined, so the macro stopped.", "declined")
        if a.type in MOUSE_ACTIONS:
            self._guard_mouse()
        try:
            getattr(self, f"_do_{a.type}")(a)
        except (ActionError, CoordinateError) as exc:
            if self.macro is not None and self.macro.settings.on_error == "continue":
                self.emit("log", f"Skipped after error: {exc}", "warn")
            else:
                raise
        self.completed += 1
        if a.type in NO_DELAY_ACTIONS:
            return
        delay_ms = a.delay_after_ms if a.delay_after_ms is not None else self.profile.action_delay_ms
        if delay_ms:
            control.sleep(delay_ms / 1000.0)

    def _guard_mouse(self) -> None:
        """If the user grabbed the mouse, pause instead of fighting them for it."""
        try:
            self.mouse.check_interference()
        except UserInterference as exc:
            self.release_all()
            self.control.pause(str(exc))
            self.emit("paused", f"Paused: {exc} Press Resume when ready.", "warn")
            self.control.checkpoint()          # blocks until resumed (or raises on stop)
            self.mouse.forget_position()

    # ================================================================ helpers
    def _asset(self, name: str) -> Path:
        if self.env.assets_dir is None:
            raise ActionError("This macro has no image folder.")
        return self.env.assets_dir / name

    def _preload_templates(self, macro: Macro) -> None:
        if self.env.assets_dir is not None and not self.env.dry_run:
            names = macro.image_names()
            if names:
                self.detector.preload([self._asset(n) for n in sorted(names)])

    def _region(self, p: dict) -> tuple[int, int, int, int]:
        return p["rx"], p["ry"], p["rw"], p["rh"]

    def _find(self, p: dict) -> Match | None:
        return self.detector.find(
            self._asset(p["image"]), confidence=p["confidence"], region=self._region(p),
            grayscale=p["grayscale"], multi_scale=p["multi_scale"])

    def _poll(self, timeout_s: float, test: Callable[[], Any], what: str, on_timeout: str) -> Any:
        """Call ``test`` until it returns something truthy, or time runs out."""
        deadline = time.monotonic() + timeout_s
        while True:
            result = test()
            if result:
                return result
            if time.monotonic() >= deadline:
                break
            self.control.sleep(self.profile.poll_ms / 1000.0)
        message = f"Timed out after {timeout_s:g} s waiting for {what}."
        if on_timeout == "continue":
            self.emit("log", message + " Continuing.", "warn")
            return None
        raise ActionError(message)

    def _evaluate(self, a: Action) -> bool:
        p = a.params
        if self.env.dry_run:
            self.emit("log", f"[dry run] condition assumed true: {a.summary()}")
            return True
        if a.type == "if_window":
            return self.env.windows.check(p["title"], p["regex"], p["state"])
        found = self._find(p) is not None
        return found if p["state"] == "present" else not found

    def _point(self, p: dict) -> tuple[int, int] | None:
        """Resolved target of an action, or None when it acts at the current cursor."""
        if p.get("at_current"):
            return None
        return self.mouse.resolve(p)

    # ================================================================ mouse
    def _do_move(self, a: Action) -> None:
        p = a.params
        self.mouse.move(*self.mouse.resolve(p), p["duration_ms"], p["path"])

    def _do_click(self, a: Action) -> None:
        p = a.params
        target = self._point(p)
        if target:
            self.mouse.move(*target, p["duration_ms"], p["path"])
        self.mouse.click(p["button"], p["clicks"])

    def _do_mouse_down(self, a: Action) -> None:
        p = a.params
        target = self._point(p)
        if target:
            self.mouse.move(*target, p["duration_ms"], p["path"])
        self.mouse.mouse_down(p["button"])

    def _do_mouse_up(self, a: Action) -> None:
        p = a.params
        target = self._point(p)
        if target:
            self.mouse.move(*target, p["duration_ms"], p["path"])
        self.mouse.mouse_up(p["button"])

    def _do_hold(self, a: Action) -> None:
        p = a.params
        target = self._point(p)
        if target:
            self.mouse.move(*target, p["duration_ms"], p["path"])
        self.mouse.hold(p["button"], p["hold_ms"])

    def _do_drag(self, a: Action) -> None:
        p = a.params
        start = self.mouse.resolve(p, "x", "y")
        end = self.mouse.resolve(p, "x2", "y2")
        self.mouse.drag(start, end, p["button"], p["duration_ms"], p["path"])

    def _do_scroll(self, a: Action) -> None:
        p = a.params
        target = self._point(p)
        if target:
            self.mouse.move(*target)
        self.mouse.scroll(p["amount"], p["horizontal"])

    # ================================================================ keyboard
    def _do_type_text(self, a: Action) -> None:
        self.keyboard.type_text(a.params["text"], a.params["interval_ms"])

    def _do_key_press(self, a: Action) -> None:
        p = a.params
        self.keyboard.press(p["key"], p["presses"], p["interval_ms"])

    def _do_hotkey(self, a: Action) -> None:
        self.keyboard.hotkey(a.params["keys"])

    def _do_key_down(self, a: Action) -> None:
        self.keyboard.key_down(a.params["key"])

    def _do_key_up(self, a: Action) -> None:
        self.keyboard.key_up(a.params["key"])

    def _do_key_hold(self, a: Action) -> None:
        self.keyboard.hold(a.params["key"], a.params["hold_ms"])

    def _do_prompt_type(self, a: Action) -> None:
        p = a.params
        if self.env.dry_run:
            self.emit("log", "[dry run] would ask for text to type")
            return
        text = self.env.prompts.ask_text("Text needed", p["prompt"], secret=p["secret"],
                                         cancel=self.control.stop_event)
        self.control.raise_if_stopped()
        if text is None:
            raise StopRequested("No text was entered, so the macro stopped.", "declined")
        self.keyboard.type_text(text)
        if p["press_enter"]:
            self.keyboard.press("enter")
        # never log the text itself - it may be a password
        self.emit("log", f"Typed {len(text)} character(s) supplied at run time")
        del text

    # ================================================================ timing & recognition
    def _do_wait(self, a: Action) -> None:
        self.control.sleep(a.params["duration_ms"] / 1000.0)

    def _do_wait_window(self, a: Action) -> None:
        p = a.params
        if self.env.dry_run:
            self.emit("log", f"[dry run] would wait: {a.summary()}")
            return
        self._poll(p["timeout_s"], lambda: self.env.windows.check(p["title"], p["regex"], p["state"]),
                   f"window '{p['title']}' ({p['state']})", p["on_timeout"])

    def _do_wait_image(self, a: Action) -> None:
        p = a.params
        if self.env.dry_run:
            self.emit("log", f"[dry run] would wait: {a.summary()}")
            return
        if p["state"] == "present":
            test = lambda: self._find(p)       # noqa: E731
        else:
            test = lambda: self._find(p) is None  # noqa: E731
        self._poll(p["timeout_s"], test, f"image '{p['image']}' to be {p['state']}", p["on_timeout"])

    def _do_wait_stable(self, a: Action) -> None:
        p = a.params
        if self.env.dry_run:
            self.emit("log", f"[dry run] would wait: {a.summary()}")
            return
        region = self._region(p)
        state = {"prev": self.detector.signature(region), "since": time.monotonic()}

        def settled():
            cur = self.detector.signature(region)
            if self.detector.difference(state["prev"], cur) > p["tolerance"]:
                state["since"] = time.monotonic()
            state["prev"] = cur
            return (time.monotonic() - state["since"]) * 1000.0 >= p["stable_ms"]

        self._poll(p["timeout_s"], settled, "the screen to settle", p["on_timeout"])

    def _do_click_image(self, a: Action) -> None:
        p = a.params
        if self.env.dry_run:
            self.emit("log", f"[dry run] would find and click: {a.summary()}")
            return
        match = self._poll(p["timeout_s"], lambda: self._find(p), f"image '{p['image']}'", p["on_timeout"])
        if match is None:
            return                              # on_timeout == "continue"
        cx, cy = match.center
        self.mouse.move(cx + p["offset_x"], cy + p["offset_y"], p["duration_ms"], p["path"])
        self.mouse.click(p["button"], p["clicks"])

    # ================================================================ flow & system
    def _do_stop(self, a: Action) -> None:
        raise StopRequested(a.params["reason"] or "Stopped by the macro", "macro")

    def _do_notify(self, a: Action) -> None:
        p = a.params
        level = {"warning": "warn", "error": "error"}.get(p["level"], "info")
        self.emit("notify", p["message"], level)
        self.env.prompts.notify(self.macro.name if self.macro else "MacroForge", p["message"], p["level"])

    def _do_confirm(self, a: Action) -> None:
        p = a.params
        if self.env.dry_run:
            self.emit("log", "[dry run] confirmation assumed approved")
            return
        self.emit("log", f"Waiting for confirmation: {p['message']}", "warn")
        answer = self.env.prompts.ask_confirm("Confirmation needed", p["message"], remote_ok=True,
                                              timeout_s=p["timeout_s"], cancel=self.control.stop_event)
        self.control.raise_if_stopped()
        if not answer.ok:
            raise StopRequested("Not confirmed, so the macro stopped.", "declined")

    def _do_comment(self, a: Action) -> None:
        return None

    def _do_open_url(self, a: Action) -> None:
        p = a.params
        try:
            url = normalize_url(p["url"])
        except ValueError as exc:
            raise ActionError(str(exc)) from exc
        if self.env.dry_run:
            self.emit("log", f"[dry run] would open website: {url}")
            return
        self.emit("log", f"Opening website {url}")
        try:
            self.launcher.open_url(url)
        except LaunchError as exc:
            raise ActionError(str(exc)) from exc
        self.control.sleep(p["wait_ms"] / 1000.0)

    def _do_open_app(self, a: Action) -> None:
        p = a.params
        problems = app_problems(p["app"])
        if problems:
            raise ActionError(problems[0])
        name = p["app"].strip()
        if self.env.dry_run:
            self.emit("log", f"[dry run] would open: {name}")
            return
        try:
            shown = self.launcher.open_app(name)
        except LaunchError as exc:
            raise ActionError(str(exc)) from exc
        self.emit("log", f"Opened {shown}")
        self.control.sleep(p["wait_ms"] / 1000.0)

    def _do_launch_app(self, a: Action) -> None:
        p = a.params
        command = p["command"].replace("{testpad}", testpad_command())
        if self.env.dry_run:
            self.emit("log", f"[dry run] would launch: {command}")
            return
        try:
            if os.name == "nt":
                flags = 0x00000008 | 0x00000200       # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
                subprocess.Popen(command, shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, creationflags=flags)
            else:
                subprocess.Popen(shlex.split(command), shell=False, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except (OSError, ValueError) as exc:
            raise ActionError(f"Could not start '{command[:80]}': {exc}") from exc
        self.control.sleep(p["wait_ms"] / 1000.0)
