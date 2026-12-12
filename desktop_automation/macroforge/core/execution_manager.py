"""ExecutionManager: owns the worker thread, the run lifecycle and the status.

Lifecycle of one run::

    start() -> validate -> [preflight review] -> [countdown] -> RUNNING -> finished|stopped|failed

* Only **one** run can exist at a time (a non-blocking lock) - this prevents
  duplicate execution and two macros fighting over the same mouse.
* All interfaces (desktop window, phone app, CLI) use the same manager and
  read the same :meth:`status` / :meth:`events_since`, so they always agree.
"""
from __future__ import annotations

import copy
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable

from ..recognition.window_detection import WindowProbe
from ..storage.macro_manager import MacroManager
from ..utils.configuration import AppConfig
from ..utils.logging_setup import get_logger
from ..utils.screens import Monitor, get_monitors, virtual_bounds
from .automation_engine import AutomationEngine, EngineEnv, RunResult
from .control import RunControl
from .errors import BackendUnavailable, StopRequested
from .input_backend import FakeBackend, InputBackend
from .launcher import Launcher
from .macro import Macro, RepeatSettings, SPEED_MODES
from .prompts import PromptBroker
from .safety import scan_risks
from .validation import validate_macro

log = get_logger("manager")

ACTIVE_STATES = frozenset({"preflight", "countdown", "running", "stopping"})
MAX_EVENTS = 2000
REMOTE_MIN_COUNTDOWN_S = 3


@dataclass
class RunOptions:
    speed_mode: str | None = None          # override the macro's speed mode
    repeat: RepeatSettings | None = None   # override the macro's repeat settings
    dry_run: bool = False                  # simulate: log what would happen, touch nothing
    countdown_s: int | None = None         # override the "get ready" countdown
    source: str = "desktop"                # "desktop" | "remote" | "cli" | "test"
    remote_addr: str = ""
    skip_preflight: bool = False


@dataclass
class StartResult:
    ok: bool
    message: str
    issues: list[str] = field(default_factory=list)
    run_id: int = 0


class ExecutionManager:
    def __init__(self, *, config: AppConfig, prompts: PromptBroker, backend_factory: Callable[[], InputBackend],
                 windows: WindowProbe | None = None, macros: MacroManager | None = None,
                 monitors_provider: Callable[[], list[Monitor]] | None = None,
                 launcher: Launcher | None = None):
        self.config = config
        self.launcher = launcher
        self.prompts = prompts
        self.macros = macros
        self.windows = windows or WindowProbe()
        self._backend_factory = backend_factory
        self._backend: InputBackend | None = None
        self._monitors_provider = monitors_provider or get_monitors
        self._run_lock = threading.Lock()
        self._state_lock = threading.RLock()
        self._control: RunControl | None = None
        self._engine: AutomationEngine | None = None
        self._thread: threading.Thread | None = None
        self._events: deque[dict] = deque(maxlen=MAX_EVENTS)
        self._seq = 0
        self._run_id = 0
        self._subs: list[Callable[[dict], None]] = []
        self._status: dict = self._blank_status()

    # ================================================================ status
    @staticmethod
    def _blank_status() -> dict:
        return {
            "state": "idle", "macro_id": "", "macro_name": "", "dry_run": False, "source": "",
            "completed": 0, "step": 0, "steps_total": 0, "iteration": 0, "iterations_total": None,
            "speed_mode": "", "started_at": None, "message": "Ready", "current_action": "",
            "progress": None, "run_id": 0, "error": None, "countdown": None, "pause_reason": "",
        }

    @property
    def is_active(self) -> bool:
        return self._status["state"] in ACTIVE_STATES

    def status(self) -> dict:
        with self._state_lock:
            s = dict(self._status)
        c = self._control
        if s["state"] == "running" and c is not None and c.paused:
            s["state"] = "paused"
            s["pause_reason"] = c.pause_reason
        started = s["started_at"]
        s["elapsed_s"] = round(time.time() - started, 1) if started and s["state"] in ACTIVE_STATES | {"paused"} \
            else s.get("elapsed_s", 0.0)
        s["pending_prompts"] = [r.to_public() for r in self.prompts.pending()]
        return s

    def _set(self, **fields) -> None:
        with self._state_lock:
            self._status.update(fields)

    # ================================================================ events
    def subscribe(self, callback: Callable[[dict], None]) -> Callable[[], None]:
        self._subs.append(callback)
        return lambda: self._subs.remove(callback) if callback in self._subs else None

    def events_since(self, seq: int = 0, limit: int = 500) -> list[dict]:
        with self._state_lock:
            out = [e for e in self._events if e["seq"] > seq]
        return out[-limit:]

    def _emit(self, kind: str, message: str = "", level: str = "info", **fields) -> None:
        with self._state_lock:
            self._seq += 1
            event = {"seq": self._seq, "ts": time.time(), "kind": kind, "level": level,
                     "message": message, **fields}
            self._events.append(event)
            if kind == "action":
                s = self._status
                s["step"] = fields.get("index", 0) + 1
                s["steps_total"] = fields.get("total", 0)
                s["iteration"] = fields.get("iteration", s["iteration"])
                s["completed"] = fields.get("completed", s["completed"])
                s["current_action"] = message
                total_it = s["iterations_total"]
                if total_it and s["steps_total"]:
                    s["progress"] = min(1.0, ((s["iteration"] - 1) + s["step"] / s["steps_total"]) / total_it)
            elif kind == "iteration":
                self._status["iteration"] = fields.get("iteration", 0)
                self._status["iterations_total"] = fields.get("iterations_total")
        (log.warning if level in ("warn", "error") else log.info)("%s", message) if message else None
        for cb in list(self._subs):
            try:
                cb(event)
            except Exception:
                log.exception("event subscriber failed")

    def clear_history(self) -> None:
        with self._state_lock:
            self._events.clear()

    # ================================================================ commands
    def _backend_for(self, dry_run: bool, monitors: list[Monitor]) -> InputBackend:
        if dry_run:
            _, _, w, h = virtual_bounds(monitors)
            return FakeBackend(size=(w, h))
        if self._backend is None:
            self._backend = self._backend_factory()
        if hasattr(self._backend, "set_failsafe"):
            self._backend.set_failsafe(self.config.failsafe_corner)
        return self._backend

    def start(self, macro: Macro, options: RunOptions | None = None) -> StartResult:
        opts = options or RunOptions()
        if not self._run_lock.acquire(blocking=False):
            return StartResult(False, f"'{self._status['macro_name']}' is already running. Stop it first.")
        try:
            snapshot = Macro.from_dict(copy.deepcopy(macro.to_dict()))   # later edits can't affect this run
            snapshot.id = macro.id
            asset_ok = (lambda n: self.macros.asset_exists(snapshot.id, n)) if self.macros else None
            report = validate_macro(snapshot, asset_exists=asset_ok)
            if not report.ok:
                self._run_lock.release()
                return StartResult(False, "The macro has problems: " + str(report.errors[0]),
                                   [str(i) for i in report.errors])
            if not snapshot.actions:
                self._run_lock.release()
                return StartResult(False, "The macro has no actions.")
            monitors = self._monitors_provider()
            backend = self._backend_for(opts.dry_run, monitors)
        except BackendUnavailable as exc:
            self._run_lock.release()
            return StartResult(False, str(exc))
        except Exception as exc:
            self._run_lock.release()
            log.exception("start failed")
            return StartResult(False, f"Could not start: {exc}")

        speed = opts.speed_mode if opts.speed_mode in SPEED_MODES else snapshot.settings.speed_mode
        repeat = opts.repeat or snapshot.settings.repeat
        control = RunControl(
            max_duration_s=repeat.max_duration_s or None,
            hard_cap_s=self.config.max_run_hours * 3600,
            time_scale=0.0 if opts.dry_run else 1.0)
        with self._state_lock:
            self._run_id += 1
            run_id = self._run_id
            self._control = control
            self._status = self._blank_status()
            self._status.update(
                state="preflight", macro_id=snapshot.id, macro_name=snapshot.name, dry_run=opts.dry_run,
                source=opts.source, speed_mode=speed, started_at=time.time(), run_id=run_id,
                steps_total=len(snapshot.actions),
                iterations_total=(1 if opts.dry_run else repeat.count if repeat.mode == "count" else None),
                message="Starting...")
        env = EngineEnv(
            backend=backend, control=control, emit=self._emit, config=self.config, windows=self.windows,
            prompts=self.prompts, monitors=self._monitors_provider,
            assets_dir=(self.macros.assets_dir(snapshot.id) if self.macros and self.macros.exists(snapshot.id)
                        else None),
            speed_mode=speed, repeat=repeat, dry_run=opts.dry_run, launcher=self.launcher)
        self._thread = threading.Thread(
            target=self._worker, args=(snapshot, opts, control, env), name=f"macro-run-{run_id}", daemon=True)
        self._thread.start()
        return StartResult(True, "Started.", run_id=run_id)

    def stop(self, reason: str = "Stopped by user") -> bool:
        """Stop immediately.  Safe to call from any thread, at any time."""
        c, e = self._control, self._engine
        if c is None or not self.is_active and not c.paused:
            return False
        c.request_stop(reason, "user")
        c.resume()                       # un-pause so the worker can observe the stop
        if self._status["state"] in ACTIVE_STATES:
            self._set(state="stopping", message="Stopping...")
        if e is not None:
            e.release_all()
        return True

    def pause(self) -> bool:
        c, e = self._control, self._engine
        if c is None or self._status["state"] != "running" or c.paused:
            return False
        c.pause("Paused by user")
        if e is not None:
            e.release_all()              # never leave keys/buttons held while paused
        self._emit("paused", "Paused. Held keys and buttons were released.", "warn")
        return True

    def resume(self) -> bool:
        c = self._control
        if c is None or not c.paused:
            return False
        c.resume()
        self._emit("resumed", "Resumed.")
        return True

    def toggle_pause(self) -> bool:
        return self.resume() if (self._control and self._control.paused) else self.pause()

    def wait(self, timeout: float | None = None) -> bool:
        """Block until the current run is over (tests, CLI)."""
        t = self._thread
        if t is not None:
            t.join(timeout)
            return not t.is_alive()
        return True

    # ================================================================ worker
    def _worker(self, macro: Macro, opts: RunOptions, control: RunControl, env: EngineEnv) -> None:
        result: RunResult
        try:
            if not self._preflight(macro, opts, control):
                result = RunResult("stopped", "Cancelled before starting.")
            elif not self._countdown(macro, opts, control):
                result = RunResult("stopped", control.stop_reason if control.stopped else "Cancelled.")
            else:
                self._set(state="running", message="Running")
                self._emit("state", f"Running '{macro.name}'" + (" (dry run)" if opts.dry_run else "") +
                           (f" - started from {opts.remote_addr or opts.source}" if opts.source == "remote" else ""),
                           macro=macro.name)
                engine = AutomationEngine(env)
                self._engine = engine
                result = engine.run(macro)
        except StopRequested as stop:
            result = RunResult("stopped", stop.reason)
        except BackendUnavailable as exc:
            result = RunResult("failed", str(exc), error=str(exc))
        except Exception as exc:
            log.exception("worker crashed")
            result = RunResult("failed", f"Unexpected error: {exc}", error=str(exc))
        finally:
            self._engine = None
            control.resume()
        try:
            self._finish(macro, result)
        except Exception:
            log.exception("could not publish the run result")
        finally:
            self._run_lock.release()          # always allow the next run

    def _finish(self, macro: Macro, r: RunResult) -> None:
        level = {"finished": "info", "stopped": "warn", "failed": "error"}[r.state]
        with self._state_lock:
            started = self._status["started_at"]
            self._status.update(
                state=r.state, message=r.message, error=r.error, completed=r.completed,
                elapsed_s=round(r.duration_s or (time.time() - (started or time.time())), 1),
                progress=1.0 if r.state == "finished" else self._status["progress"])
        self._emit("finished", f"{r.state.capitalize()}: {r.message}", level, state=r.state,
                   completed=r.completed, iterations=r.iterations, duration_s=round(r.duration_s, 1))
        self.prompts.notify(macro.name, f"{r.state.capitalize()}: {r.message}",
                            {"finished": "info", "stopped": "warning", "failed": "error"}[r.state])

    def _preflight(self, macro: Macro, opts: RunOptions, control: RunControl) -> bool:
        """Show the safety review if it is needed.  Returns False if the user said no."""
        if opts.dry_run or opts.skip_preflight:
            return True
        findings = scan_risks(macro)
        trusted = self.macros.is_trusted(macro) if self.macros else False
        reasons = []
        if macro.settings.require_confirmation:
            reasons.append("This macro is set to ask before every run.")
        if findings and self.config.preflight_review and not trusted:
            reasons.append("Please review what this macro will do:")
        if opts.source == "remote" and findings and not reasons:
            reasons.append("Started from your phone. Please review:")
        if not reasons:
            return True
        self._set(state="preflight", message="Waiting for your approval...")
        self._emit("log", "Waiting for pre-flight approval on the desktop", "warn")
        details = [str(f) for f in findings]
        who = f" (requested from {opts.remote_addr})" if opts.source == "remote" and opts.remote_addr else ""
        answer = self.prompts.ask_confirm(
            "Review before running", f"Run '{macro.name}'{who}?\n" + "\n".join(reasons), details,
            offer_trust=bool(findings) and self.macros is not None, timeout_s=300, cancel=control.stop_event)
        if answer.ok and answer.trust and self.macros is not None:
            self.macros.trust(macro)
        if not answer.ok:
            self._emit("log", "Run was not approved", "warn")
        return answer.ok

    def _countdown(self, macro: Macro, opts: RunOptions, control: RunControl) -> bool:
        if opts.dry_run:
            return True
        secs = self.config.start_countdown_s if opts.countdown_s is None else opts.countdown_s
        if opts.source == "remote":
            secs = max(secs, REMOTE_MIN_COUNTDOWN_S)     # a person at the computer can always cancel
        if secs <= 0:
            return True
        self._set(state="countdown")
        try:
            for remaining in range(secs, 0, -1):
                self._set(countdown=remaining, message=f"Starting in {remaining}...")
                self._emit("countdown", f"Starting in {remaining}... (press the stop shortcut to cancel)",
                           remaining=remaining)
                control.sleep(1.0)
        except StopRequested:
            return False
        finally:
            self._set(countdown=None)
        return True
