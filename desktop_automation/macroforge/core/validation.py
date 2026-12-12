"""Macro validation: find every problem *before* anything is automated."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from .actions import ACTION_SPECS, compute_blocks
from .keys import combo_problems, is_valid_key
from .launcher import app_problems, normalize_url
from .macro import MAX_ACTIONS, Macro

IMAGE_NAME_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}\.png$")
MAX_TEXT_LEN = 10_000


@dataclass
class Issue:
    level: str                 # "error" | "warning"
    message: str
    index: int | None = None   # action index, None = whole macro
    action_id: str | None = None

    def __str__(self) -> str:
        where = f"Action {self.index + 1}: " if self.index is not None else ""
        return f"{where}{self.message}"

    def to_dict(self) -> dict:
        return {"level": self.level, "message": self.message, "index": self.index,
                "action_id": self.action_id, "text": str(self)}


@dataclass
class ValidationReport:
    issues: list[Issue] = field(default_factory=list)

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def summary(self) -> str:
        if self.ok and not self.warnings:
            return "No problems found."
        return f"{len(self.errors)} error(s), {len(self.warnings)} warning(s)."


def validate_macro(macro: Macro, *, asset_exists: Callable[[str], bool] | None = None) -> ValidationReport:
    """Check structure, parameters, loops and image references."""
    rep = ValidationReport()

    def err(msg, i=None):
        rep.issues.append(Issue("error", msg, i, macro.actions[i].id if i is not None else None))

    def warn(msg, i=None):
        rep.issues.append(Issue("warning", msg, i, macro.actions[i].id if i is not None else None))

    if not macro.name.strip():
        err("The macro needs a name.")
    if not macro.actions:
        warn("The macro has no actions.")
    if len(macro.actions) > MAX_ACTIONS:
        err(f"A macro can have at most {MAX_ACTIONS} actions.")
        return rep

    # ---- per-action parameters
    for i, a in enumerate(macro.actions):
        spec = ACTION_SPECS.get(a.type)
        if spec is None:
            err(f"Unknown action type '{a.type}'.", i)
            continue
        for problem in action_param_problems(a.type, a.params):
            err(problem, i)
        if a.delay_after_ms is not None and not (0 <= a.delay_after_ms <= 3_600_000):
            err("'Delay after' must be between 0 and 3,600,000 ms.", i)
        if a.type in ("click_image", "wait_image", "if_image"):
            name = a.params.get("image", "")
            if isinstance(name, str) and name and IMAGE_NAME_RE.match(name) and asset_exists is not None \
                    and not asset_exists(name):
                err(f"Image '{name}' is missing from this macro. Capture or choose it again.", i)

    # ---- block structure
    bm = compute_blocks([a.type for a in macro.actions])
    for idx, msg in bm.errors:
        err(msg, idx)

    # ---- repeat settings
    r = macro.settings.repeat
    if r.mode == "count" and not (1 <= r.count <= 1_000_000):
        err("Repeat count must be between 1 and 1,000,000.")
    if r.mode == "infinite" and r.max_duration_s <= 0 and not r.allow_unbounded:
        err("'Repeat until stopped' needs a maximum duration, or tick "
            "'I understand this runs until I stop it'.")
    if r.mode == "duration" and r.max_duration_s <= 0:
        err("'Repeat for a set time' needs a maximum duration greater than zero.")
    if r.delay_between_s > 3600:
        err("Delay between repetitions can be at most 3600 seconds.")
    if r.mode != "count" and macro.actions and all(
            a.type in ("comment",) or not a.enabled for a in macro.actions):
        warn("This macro repeats but contains no executable actions.")
    return rep


def action_param_problems(action_type: str, params: dict) -> list[str]:
    """Problems with one action's parameters (used by the editors and remote API too)."""
    spec = ACTION_SPECS.get(action_type)
    if spec is None:
        return [f"Unknown action type '{action_type}'."]
    from .actions import coerce_value  # local import keeps module load order simple

    problems: list[str] = []
    values: dict = {}
    for f in spec.fields:
        raw = params.get(f.name, f.default)
        try:
            v = coerce_value(f, raw)
        except ValueError as e:
            problems.append(str(e) + ".")
            continue
        values[f.name] = v
        if f.kind in ("int", "float", "coord"):
            lo, hi = f.min, f.max
            if f.kind == "coord" and params.get("unit") == "percent":
                lo, hi = 0, 100
            if lo is not None and v < lo or hi is not None and v > hi:
                unit = f.suffix if f.kind != "coord" else ("%" if params.get("unit") == "percent" else " px")
                problems.append(f"{f.label} must be between {lo:g} and {hi:g}{unit}.")
        if f.kind in ("text", "multiline", "suggest") and len(v) > MAX_TEXT_LEN:
            problems.append(f"{f.label} is too long (max {MAX_TEXT_LEN} characters).")
    if problems:
        return problems

    if action_type in ("key_press", "key_down", "key_up", "key_hold"):
        if not is_valid_key(values["key"]):
            problems.append(f"Unknown key name '{values['key']}'.")
    elif action_type == "hotkey":
        problems += combo_problems(values["keys"])
    elif action_type in ("wait_window", "if_window"):
        if not values["title"].strip():
            problems.append("Window title cannot be empty.")
        if values["regex"]:
            try:
                re.compile(values["title"])
            except re.error as e:
                problems.append(f"Window title is not a valid regular expression ({e}).")
    elif action_type == "launch_app":
        if not values["command"].strip():
            problems.append("Command cannot be empty.")
    elif action_type == "open_url":
        try:
            normalize_url(values["url"])
        except ValueError as exc:
            problems.append(str(exc))
    elif action_type == "open_app":
        problems += app_problems(values["app"])
    elif action_type == "type_text":
        if values["text"] == "":
            problems.append("There is no text to type.")
    elif action_type == "prompt_type":
        if not values["prompt"].strip():
            problems.append("The prompt cannot be empty.")
    elif action_type in ("wait_image", "if_image", "click_image"):
        if not IMAGE_NAME_RE.match(values["image"] or ""):
            problems.append("Choose or capture an image first." if not values["image"]
                            else "Image name is not valid (use letters, numbers, _ - . and end in .png).")
    elif action_type == "drag":
        if (values["x"], values["y"]) == (values["x2"], values["y2"]):
            problems.append("Drag start and end are the same position.")
    if "rw" in values and "rh" in values and (values["rw"] > 0) != (values["rh"] > 0):
        problems.append("Search area needs both a width and a height (or leave both at 0).")
    return problems
