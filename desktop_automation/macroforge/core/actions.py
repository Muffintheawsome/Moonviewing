"""The action registry: every kind of step a macro can contain.

This module is the single source of truth.  The engine, the validator, the
desktop editor and the phone editor are all driven by the specs below, so a
new action type only has to be described once (plus one ``_do_<type>`` method
in ``automation_engine.py``).

An :class:`Action` is plain data (``type`` + ``params`` + a few common
fields) and round-trips through JSON.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from .launcher import app_suggestions

# --------------------------------------------------------------------------
# Field / action specifications
# --------------------------------------------------------------------------

POSITION_UNITS = (("px", "Pixels"), ("percent", "% of screen"))
BUTTONS = (("left", "Left"), ("right", "Right"), ("middle", "Middle"))
PATHS = (
    ("default", "Use speed mode"),
    ("direct", "Straight line"),
    ("ease", "Smooth (ease in/out)"),
    ("curve", "Curved"),
)
ON_TIMEOUT = (("stop", "Stop the macro"), ("continue", "Continue anyway"))
WINDOW_STATES = (("exists", "Exists"), ("active", "Is in the foreground"), ("absent", "Does not exist"))
IMAGE_STATES = (("present", "Is visible"), ("absent", "Is not visible"))

BLOCK_OPENERS = frozenset({"if_window", "if_image", "repeat"})
MAX_NESTING = 8


@dataclass(frozen=True)
class FieldSpec:
    name: str
    label: str
    kind: str            # int float coord text multiline bool choice suggest key combo image
                         # (suggest = free text with a drop-down of ready-made suggestions in `choices`)
    default: Any = None
    choices: tuple[tuple[str, str], ...] = ()
    min: float | None = None
    max: float | None = None
    step: float = 1
    suffix: str = ""
    help: str = ""
    # "point" / "point2" / "region" / "image": editors may offer a "pick from screen"
    # button on this field; it fills the whole group (x,y / x2,y2 / rx,ry,rw,rh).
    picker: str | None = None
    # Only show this field when another field has one of the given values.
    show_if: tuple[str, tuple] | None = None

    def to_public(self) -> dict:
        d = {
            "name": self.name, "label": self.label, "kind": self.kind, "default": self.default,
            "choices": [list(c) for c in self.choices], "min": self.min, "max": self.max,
            "step": self.step, "suffix": self.suffix, "help": self.help, "picker": self.picker,
        }
        if self.show_if:
            d["show_if"] = [self.show_if[0], list(self.show_if[1])]
        return d


@dataclass(frozen=True)
class ActionSpec:
    type: str
    label: str
    category: str
    icon: str
    description: str
    fields: tuple[FieldSpec, ...]
    summarize: Callable[[dict], str]
    risk: str = "normal"      # "caution" actions are listed in the pre-flight review
    block: str = ""           # "open" | "middle" | "close" for structure markers
    family: str = ""          # "if" or "repeat" (which block the marker belongs to)

    def field(self, name: str) -> FieldSpec | None:
        for f in self.fields:
            if f.name == name:
                return f
        return None

    def defaults(self) -> dict:
        return {f.name: f.default for f in self.fields}

    def to_public(self) -> dict:
        return {
            "type": self.type, "label": self.label, "category": self.category, "icon": self.icon,
            "description": self.description, "risk": self.risk, "block": self.block,
            "fields": [f.to_public() for f in self.fields],
        }


def _f(name, label, kind, default=None, **kw) -> FieldSpec:
    return FieldSpec(name, label, kind, default, **kw)


def _pos(prefix_optional: bool = True, *, picker: bool = True, at_current_default: bool = False,
         at_current_label: str = "Use the current cursor position") -> list[FieldSpec]:
    """x/y/monitor/unit fields shared by every mouse action."""
    show = ("at_current", (False,))
    fields: list[FieldSpec] = []
    if prefix_optional:
        fields.append(_f("at_current", at_current_label, "bool", at_current_default))
    fields += [
        _f("x", "X", "coord", 0, min=-32768, max=32768, picker="point" if picker else None,
           show_if=show if prefix_optional else None),
        _f("y", "Y", "coord", 0, min=-32768, max=32768, show_if=show if prefix_optional else None),
        _f("monitor", "Monitor", "int", 0, min=0, max=16,
           help="0 = coordinates on the whole desktop; 1, 2... = relative to that monitor.",
           show_if=show if prefix_optional else None),
        _f("unit", "Units", "choice", "px", choices=POSITION_UNITS,
           help="Percent positions keep working when the screen resolution changes.",
           show_if=show if prefix_optional else None),
    ]
    return fields


_MOVE_FIELDS = [
    _f("duration_ms", "Move time", "int", -1, min=-1, max=60000, suffix=" ms",
       help="-1 uses the speed mode's default. 0 jumps instantly."),
    _f("path", "Movement path", "choice", "default", choices=PATHS),
]

_REGION_FIELDS = [
    _f("rx", "Search area X", "int", 0, min=-32768, max=32768, picker="region",
       help="Leave width/height 0 to search the whole desktop."),
    _f("ry", "Search area Y", "int", 0, min=-32768, max=32768),
    _f("rw", "Search area width", "int", 0, min=0, max=65536),
    _f("rh", "Search area height", "int", 0, min=0, max=65536),
]

_IMAGE_FIELDS = [
    _f("image", "Image", "image", "", picker="image",
       help="A screenshot of the button/element to look for."),
    _f("confidence", "Match confidence", "float", 0.9, min=0.5, max=1.0, step=0.01,
       help="Higher = stricter. 0.9 is a good start."),
    _f("grayscale", "Ignore colours (faster)", "bool", True),
    _f("multi_scale", "Also try other sizes", "bool", False,
       help="Helps when the app is shown at a different zoom/scale than when captured."),
] + _REGION_FIELDS

# --- summaries ---------------------------------------------------------------


def _g(v) -> str:
    return f"{v:g}" if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)


def _pt(p: dict, xk: str = "x", yk: str = "y") -> str:
    x, y = p.get(xk, 0), p.get(yk, 0)
    s = f"({_g(x)}%, {_g(y)}%)" if p.get("unit") == "percent" else f"({_g(x)}, {_g(y)})"
    if p.get("monitor"):
        s += f" on monitor {p['monitor']}"
    return s


def _at(p: dict) -> str:
    return "at the current position" if p.get("at_current") else f"at {_pt(p)}"


def _short(text: Any, n: int = 40) -> str:
    text = str(text).replace("\n", "↵")
    return text if len(text) <= n else text[: n - 1] + "…"


def _sum_click(p):
    n = {1: "Click", 2: "Double-click", 3: "Triple-click"}.get(p.get("clicks", 1), "Click")
    return f"{p.get('button', 'left').capitalize()} {n.lower()} {_at(p)}"


def _sum_scroll(p):
    amount = p.get("amount", 0)
    axis = "right" if p.get("horizontal") and amount > 0 else "left" if p.get("horizontal") else \
        "up" if amount > 0 else "down"
    return f"Scroll {axis} {abs(amount)} {_at(p)}"


def _sum_region(p):
    if not p.get("rw") or not p.get("rh"):
        return "anywhere on screen"
    return f"in area {p.get('rw')}x{p.get('rh')} at ({p.get('rx')}, {p.get('ry')})"


def _sum_wait_window(p):
    return f"Wait until window '{_short(p.get('title'))}' {_state_word(p.get('state'))} (max {_g(p.get('timeout_s'))}s)"


def _state_word(s):
    return {"exists": "exists", "active": "is in the foreground", "absent": "is gone"}.get(s, str(s))


def _sum_wait_image(p):
    w = "appears" if p.get("state", "present") == "present" else "disappears"
    return f"Wait until image '{_short(p.get('image'), 24)}' {w} {_sum_region(p)} (max {_g(p.get('timeout_s'))}s)"


# --- the registry ------------------------------------------------------------

_SPECS: list[ActionSpec] = [
    # ---- Mouse
    ActionSpec(
        "move", "Move mouse", "Mouse", "\U0001F5B1️", "Move the cursor to a position.",
        tuple(_pos(False) + _MOVE_FIELDS), lambda p: f"Move mouse to {_pt(p)}"),
    ActionSpec(
        "click", "Click", "Mouse", "\U0001F446",
        "Click (or double/triple-click) with a mouse button, optionally at a position.",
        tuple(_pos(True) + [
            _f("button", "Button", "choice", "left", choices=BUTTONS),
            _f("clicks", "Number of clicks", "int", 1, min=1, max=3, help="2 = double-click"),
        ] + _MOVE_FIELDS), _sum_click),
    ActionSpec(
        "mouse_down", "Press mouse button", "Mouse", "⏬",
        "Press and keep holding a mouse button (pair with 'Release mouse button').",
        tuple(_pos(True, at_current_default=True) + [_f("button", "Button", "choice", "left", choices=BUTTONS)]
              + _MOVE_FIELDS),
        lambda p: f"Press and hold {p.get('button', 'left')} button {_at(p)}"),
    ActionSpec(
        "mouse_up", "Release mouse button", "Mouse", "⏫",
        "Release a mouse button that is being held.",
        tuple(_pos(True, at_current_default=True) + [_f("button", "Button", "choice", "left", choices=BUTTONS)]
              + _MOVE_FIELDS),
        lambda p: f"Release {p.get('button', 'left')} button {_at(p)}"),
    ActionSpec(
        "hold", "Click and hold", "Mouse", "⏳",
        "Press a mouse button, keep it down for a time, then release it.",
        tuple(_pos(True, at_current_default=True) + [
            _f("button", "Button", "choice", "left", choices=BUTTONS),
            _f("hold_ms", "Hold for", "int", 500, min=10, max=60000, suffix=" ms"),
        ] + _MOVE_FIELDS),
        lambda p: f"Hold {p.get('button', 'left')} button for {p.get('hold_ms')} ms {_at(p)}"),
    ActionSpec(
        "drag", "Drag and drop", "Mouse", "↔️",
        "Press at a start position, drag to an end position and release.",
        tuple([
            _f("x", "From X", "coord", 0, min=-32768, max=32768, picker="point"),
            _f("y", "From Y", "coord", 0, min=-32768, max=32768),
            _f("x2", "To X", "coord", 0, min=-32768, max=32768, picker="point2"),
            _f("y2", "To Y", "coord", 0, min=-32768, max=32768),
            _f("monitor", "Monitor", "int", 0, min=0, max=16),
            _f("unit", "Units", "choice", "px", choices=POSITION_UNITS),
            _f("button", "Button", "choice", "left", choices=BUTTONS),
            _f("duration_ms", "Drag time", "int", -1, min=-1, max=60000, suffix=" ms",
               help="-1 uses the speed mode (at least 150 ms so apps notice the drag)."),
            _f("path", "Movement path", "choice", "default", choices=PATHS),
        ]),
        lambda p: f"Drag {_pt(p)} → {_pt(p, 'x2', 'y2')}"),
    ActionSpec(
        "scroll", "Scroll wheel", "Mouse", "\U0001F4DC",
        "Scroll the mouse wheel. Positive = up/right, negative = down/left.",
        tuple(_pos(True, at_current_default=True) + [
            _f("amount", "Amount (notches)", "int", -3, min=-1000, max=1000),
            _f("horizontal", "Horizontal scroll", "bool", False),
        ]), _sum_scroll),
    # ---- Keyboard
    ActionSpec(
        "type_text", "Type text", "Keyboard", "⌨️",
        "Type text into whatever has keyboard focus. Supports any language and emoji.",
        (_f("text", "Text", "multiline", "", help="New lines press Enter. Never put passwords here - use 'Ask me to type'."),
         _f("interval_ms", "Delay per character", "int", -1, min=-1, max=5000, suffix=" ms",
            help="-1 uses the speed mode.")),
        lambda p: f"Type “{_short(p.get('text'))}”"),
    ActionSpec(
        "key_press", "Press key", "Keyboard", "⬇️", "Press and release a single key.",
        (_f("key", "Key", "key", "enter", help="e.g. enter, tab, esc, f5, a"),
         _f("presses", "Times", "int", 1, min=1, max=1000),
         _f("interval_ms", "Gap between presses", "int", 50, min=0, max=60000, suffix=" ms")),
        lambda p: f"Press {p.get('key')}" + (f" ×{p.get('presses')}" if p.get("presses", 1) > 1 else "")),
    ActionSpec(
        "hotkey", "Keyboard shortcut", "Keyboard", "⌘", "Press several keys together, e.g. ctrl+s.",
        (_f("keys", "Shortcut", "combo", "ctrl+c", help="Keys joined with +, e.g. ctrl+shift+s"),),
        lambda p: f"Shortcut {p.get('keys')}"),
    ActionSpec(
        "key_down", "Hold key down", "Keyboard", "⬇", "Press a key and keep it held (pair with 'Release key').",
        (_f("key", "Key", "key", "shift"),), lambda p: f"Hold down {p.get('key')}"),
    ActionSpec(
        "key_up", "Release key", "Keyboard", "⬆", "Release a key that is being held.",
        (_f("key", "Key", "key", "shift"),), lambda p: f"Release {p.get('key')}"),
    ActionSpec(
        "key_hold", "Hold key for a time", "Keyboard", "⏱️", "Hold a key down for a set time, then release it.",
        (_f("key", "Key", "key", "space"), _f("hold_ms", "Hold for", "int", 500, min=10, max=60000, suffix=" ms")),
        lambda p: f"Hold {p.get('key')} for {p.get('hold_ms')} ms"),
    # ---- Timing & intelligent waiting
    ActionSpec(
        "wait", "Wait", "Timing", "⏱️", "Pause for a fixed time.",
        (_f("duration_ms", "Duration", "int", 1000, min=0, max=3_600_000, suffix=" ms"),),
        lambda p: f"Wait {_g(p.get('duration_ms', 0) / 1000)} s"),
    ActionSpec(
        "wait_window", "Wait for window", "Timing", "\U0001FA9F",
        "Wait until a window with a matching title exists / is in front / is gone. Returns as soon as it is true.",
        (_f("title", "Window title contains", "text", ""),
         _f("regex", "Title is a regular expression", "bool", False),
         _f("state", "Wait until it", "choice", "exists", choices=WINDOW_STATES),
         _f("timeout_s", "Give up after", "float", 10, min=0, max=3600, step=0.5, suffix=" s"),
         _f("on_timeout", "If it never happens", "choice", "stop", choices=ON_TIMEOUT)),
        _sum_wait_window),
    ActionSpec(
        "wait_image", "Wait for image", "Timing", "\U0001F441️",
        "Wait until an image appears (or disappears) on screen.",
        tuple(_IMAGE_FIELDS + [
            _f("state", "Wait until it", "choice", "present", choices=IMAGE_STATES),
            _f("timeout_s", "Give up after", "float", 10, min=0, max=3600, step=0.5, suffix=" s"),
            _f("on_timeout", "If it never happens", "choice", "stop", choices=ON_TIMEOUT),
        ]), _sum_wait_image),
    ActionSpec(
        "wait_stable", "Wait for screen to settle", "Timing", "\U0001F4A4",
        "Wait until the screen (or an area) stops changing - e.g. after a page or app finishes loading.",
        tuple(_REGION_FIELDS + [
            _f("stable_ms", "Unchanged for", "int", 500, min=50, max=60000, suffix=" ms"),
            _f("tolerance", "Tolerance", "float", 1.5, min=0, max=50, step=0.1,
               help="Average pixel difference (0-255) still counted as 'unchanged'."),
            _f("timeout_s", "Give up after", "float", 15, min=0, max=3600, step=0.5, suffix=" s"),
            _f("on_timeout", "If it never settles", "choice", "continue", choices=ON_TIMEOUT),
        ]), lambda p: f"Wait until the screen is unchanged for {p.get('stable_ms')} ms {_sum_region(p)}"),
    # ---- Screen recognition
    ActionSpec(
        "click_image", "Click on image", "Screen", "\U0001F3AF",
        "Find an image on screen and click its centre (waits for it to appear).",
        tuple(_IMAGE_FIELDS + [
            _f("button", "Button", "choice", "left", choices=BUTTONS),
            _f("clicks", "Number of clicks", "int", 1, min=1, max=3),
            _f("offset_x", "Offset X", "int", 0, min=-5000, max=5000, suffix=" px"),
            _f("offset_y", "Offset Y", "int", 0, min=-5000, max=5000, suffix=" px"),
            _f("timeout_s", "Give up after", "float", 10, min=0, max=3600, step=0.5, suffix=" s"),
            _f("on_timeout", "If it is not found", "choice", "stop", choices=ON_TIMEOUT),
        ] + _MOVE_FIELDS),
        lambda p: f"Click on image '{_short(p.get('image'), 24)}' {_sum_region(p)}"),
    # ---- Flow control
    ActionSpec(
        "if_window", "If window...", "Flow", "\U0001F500",
        "Run the following steps only if a window condition is true. Needs an 'End if'.",
        (_f("title", "Window title contains", "text", ""),
         _f("regex", "Title is a regular expression", "bool", False),
         _f("state", "Condition", "choice", "exists", choices=WINDOW_STATES)),
        lambda p: f"If window '{_short(p.get('title'))}' {_state_word(p.get('state'))}",
        block="open", family="if"),
    ActionSpec(
        "if_image", "If image...", "Flow", "\U0001F500",
        "Run the following steps only if an image is (or is not) visible. Needs an 'End if'.",
        tuple(_IMAGE_FIELDS + [_f("state", "Condition", "choice", "present", choices=IMAGE_STATES)]),
        lambda p: f"If image '{_short(p.get('image'), 24)}' {'is visible' if p.get('state', 'present') == 'present' else 'is not visible'}",
        block="open", family="if"),
    ActionSpec("else", "Else", "Flow", "↪️", "Steps to run when the 'If' condition was false.",
               (), lambda p: "Else", block="middle", family="if"),
    ActionSpec("end_if", "End if", "Flow", "\U0001F51A", "Closes an 'If' block.", (),
               lambda p: "End if", block="close", family="if"),
    ActionSpec(
        "repeat", "Repeat block", "Flow", "\U0001F501", "Repeat the following steps a number of times. Needs an 'End repeat'.",
        (_f("count", "Times", "int", 2, min=0, max=100000),),
        lambda p: f"Repeat {p.get('count')} times", block="open", family="repeat"),
    ActionSpec("end_repeat", "End repeat", "Flow", "\U0001F51A", "Closes a 'Repeat' block.", (),
               lambda p: "End repeat", block="close", family="repeat"),
    ActionSpec(
        "stop", "Stop macro", "Flow", "\U0001F6D1", "End the macro here (shown as a normal stop).",
        (_f("reason", "Reason", "text", "Stopped by the macro"),), lambda p: f"Stop: {_short(p.get('reason'))}"),
    ActionSpec(
        "notify", "Show notification", "Flow", "\U0001F514", "Show a message on the desktop (and on the phone app).",
        (_f("message", "Message", "text", "Done"),
         _f("level", "Level", "choice", "info", choices=(("info", "Information"), ("warning", "Warning"), ("error", "Error")))),
        lambda p: f"Notify: {_short(p.get('message'))}"),
    ActionSpec(
        "confirm", "Ask for confirmation", "Flow", "✅",
        "Pause and ask the user to approve before continuing. Declining (or timing out) stops the macro.",
        (_f("message", "Question", "text", "Continue with the next steps?"),
         _f("timeout_s", "Auto-decline after", "float", 120, min=5, max=3600, suffix=" s")),
        lambda p: f"Ask: {_short(p.get('message'))}"),
    ActionSpec(
        "prompt_type", "Ask me to type (not stored)", "Keyboard", "\U0001F512",
        "Ask for text at run time and type it. Use this for passwords: the text is never saved or logged.",
        (_f("prompt", "Prompt", "text", "Enter the text to type"),
         _f("secret", "Hide what I type", "bool", True),
         _f("press_enter", "Press Enter afterwards", "bool", False)),
        lambda p: f"Ask me for text: {_short(p.get('prompt'))}"),
    ActionSpec(
        "comment", "Comment", "Flow", "\U0001F4DD", "A note that does nothing - for organising a macro.",
        (_f("text", "Note", "text", ""),), lambda p: f"# {_short(p.get('text'), 60)}"),
    # ---- Open (websites, apps, programs)
    ActionSpec(
        "open_url", "Open website", "Open", "\U0001F310",
        "Open a web page in your normal browser. Just type the address, like google.com.",
        (_f("url", "Website address", "text", "https://www.google.com",
            help="e.g. google.com  or  https://www.youtube.com"),
         _f("wait_ms", "Wait after opening", "int", 2500, min=0, max=600000, suffix=" ms",
            help="Gives the page time to load before the next step. For slow pages follow this with "
                 "'Wait for screen to settle'.")),
        lambda p: f"Open website {_short(p.get('url'), 50)}", risk="caution"),
    ActionSpec(
        "open_app", "Open app or file", "Open", "\U0001F680",
        "Open an app by name (notepad, calculator, chrome...) or any program or document by its full path.",
        (_f("app", "App name or file path", "suggest", "notepad", choices=app_suggestions(),
            help="Pick one from the list, or type another app name or a full path such as "
                 "C:\\Users\\you\\Documents\\report.docx"),
         _f("wait_ms", "Wait after opening", "int", 1500, min=0, max=600000, suffix=" ms",
            help="Gives the app time to appear. For a precise wait, follow with 'Wait for window'.")),
        lambda p: f"Open {_short(p.get('app'), 50)}", risk="caution"),
    ActionSpec(
        "launch_app", "Run program (advanced)", "Open", "\U0001F6E0️",
        "Start a program with command-line options. For normal apps use 'Open app or file'. "
        "Use {testpad} for MacroForge's harmless test application.",
        (_f("command", "Command", "text", "", help="e.g. notepad.exe  or  {testpad}"),
         _f("wait_ms", "Wait after launching", "int", 500, min=0, max=600000, suffix=" ms")),
        lambda p: f"Launch: {_short(p.get('command'), 50)}", risk="caution"),
]

ACTION_SPECS: dict[str, ActionSpec] = {s.type: s for s in _SPECS}
CATEGORIES = ("Open", "Mouse", "Keyboard", "Timing", "Screen", "Flow")

# Quick-add presets shown in the "Add action" menus: (label, type, params)
PRESETS: list[tuple[str, str, dict]] = [
    ("Open Google", "open_url", {"url": "https://www.google.com"}),
    ("Open YouTube", "open_url", {"url": "https://www.youtube.com"}),
    ("Open Gmail", "open_url", {"url": "https://mail.google.com"}),
    ("Open Notepad", "open_app", {"app": "notepad"}),
    ("Open Calculator", "open_app", {"app": "calculator"}),
    ("Left click", "click", {"button": "left", "clicks": 1}),
    ("Double click", "click", {"button": "left", "clicks": 2}),
    ("Right click", "click", {"button": "right", "clicks": 1}),
    ("Middle click", "click", {"button": "middle", "clicks": 1}),
    ("Press Enter", "key_press", {"key": "enter"}),
    ("Press Tab", "key_press", {"key": "tab"}),
    ("Copy (Ctrl+C)", "hotkey", {"keys": "ctrl+c"}),
    ("Paste (Ctrl+V)", "hotkey", {"keys": "ctrl+v"}),
    ("Wait 1 second", "wait", {"duration_ms": 1000}),
]


def get_spec(action_type: str) -> ActionSpec | None:
    return ACTION_SPECS.get(action_type)


# --------------------------------------------------------------------------
# Value coercion
# --------------------------------------------------------------------------

def coerce_value(spec: FieldSpec, value: Any) -> Any:
    """Convert ``value`` to the field's type or raise ``ValueError``."""
    k = spec.kind
    if k == "bool":
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)) and value in (0, 1):
            return bool(value)
        if isinstance(value, str) and value.strip().lower() in ("true", "false", "1", "0", "yes", "no"):
            return value.strip().lower() in ("true", "1", "yes")
        raise ValueError(f"{spec.label}: expected on/off")
    if k in ("int", "float", "coord"):
        if isinstance(value, bool):
            raise ValueError(f"{spec.label}: expected a number")
        try:
            num = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{spec.label}: expected a number") from None
        if num != num or num in (float("inf"), float("-inf")):
            raise ValueError(f"{spec.label}: expected a finite number")
        if k == "int":
            if num != int(num):
                raise ValueError(f"{spec.label}: expected a whole number")
            return int(num)
        if k == "coord":
            return int(num) if num == int(num) else round(num, 3)
        return num
    if k == "choice":
        allowed = [c[0] for c in spec.choices]
        if value not in allowed:
            raise ValueError(f"{spec.label}: must be one of {', '.join(map(str, allowed))}")
        return value
    # text-like kinds
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{spec.label}: expected text")
    return value


# --------------------------------------------------------------------------
# Action instances
# --------------------------------------------------------------------------

def _new_id() -> str:
    return uuid.uuid4().hex[:10]


@dataclass
class Action:
    type: str
    params: dict = field(default_factory=dict)
    id: str = field(default_factory=_new_id)
    enabled: bool = True
    note: str = ""
    delay_after_ms: int | None = None   # None = use the speed mode's default pause
    confirm: bool = False               # ask for approval before this action runs

    @property
    def spec(self) -> ActionSpec | None:
        return ACTION_SPECS.get(self.type)

    def summary(self) -> str:
        spec = self.spec
        if spec is None:
            return f"Unknown action '{self.type}'"
        try:
            return spec.summarize(self.params)
        except Exception:  # a malformed param must never break the editor
            return spec.label

    def to_dict(self) -> dict:
        d = {"id": self.id, "type": self.type, "enabled": self.enabled, "params": dict(self.params)}
        if self.note:
            d["note"] = self.note
        if self.delay_after_ms is not None:
            d["delay_after_ms"] = self.delay_after_ms
        if self.confirm:
            d["confirm"] = True
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "Action":
        if not isinstance(data, dict):
            raise ValueError("an action must be an object")
        atype = data.get("type")
        if not isinstance(atype, str):
            raise ValueError("an action needs a 'type'")
        spec = ACTION_SPECS.get(atype)
        raw = data.get("params", {})
        if not isinstance(raw, dict):
            raw = {}
        params: dict = {}
        if spec is not None:
            for f in spec.fields:
                if f.name in raw:
                    try:
                        params[f.name] = coerce_value(f, raw[f.name])
                    except ValueError:
                        params[f.name] = raw[f.name]   # keep as-is; validation reports it
                else:
                    params[f.name] = f.default
        else:
            params = dict(raw)
        delay = data.get("delay_after_ms")
        if isinstance(delay, bool) or not isinstance(delay, (int, float)):
            delay = None
        action = cls(
            type=atype, params=params,
            id=str(data.get("id") or _new_id())[:32],
            enabled=bool(data.get("enabled", True)),
            note=str(data.get("note", ""))[:500],
            delay_after_ms=int(delay) if delay is not None else None,
            confirm=bool(data.get("confirm", False)),
        )
        return action

    def clone(self) -> "Action":
        c = Action.from_dict(self.to_dict())
        c.id = _new_id()
        return c


def new_action(action_type: str, **overrides) -> Action:
    """Create an action with default parameters (plus any overrides)."""
    spec = ACTION_SPECS[action_type]
    params = spec.defaults()
    params.update(overrides)
    return Action(action_type, params)


# --------------------------------------------------------------------------
# Block structure (if / else / end_if, repeat / end_repeat)
# --------------------------------------------------------------------------

@dataclass
class BlockMap:
    end_of: dict[int, int] = field(default_factory=dict)      # opener/else index -> matching end index
    else_of: dict[int, int] = field(default_factory=dict)     # if index -> else index
    opener_of: dict[int, int] = field(default_factory=dict)   # else/end index -> opener index
    depth: list[int] = field(default_factory=list)            # nesting depth of each action
    errors: list[tuple[int, str]] = field(default_factory=list)


def compute_blocks(types: list[str]) -> BlockMap:
    """Match openers with their ``else``/``end`` markers (errors are collected)."""
    bm = BlockMap(depth=[0] * len(types))
    stack: list[int] = []
    for i, t in enumerate(types):
        spec = ACTION_SPECS.get(t)
        kind = spec.block if spec else ""
        if kind == "close":
            bm.depth[i] = max(0, len(stack) - 1)
            if not stack or ACTION_SPECS[types[stack[-1]]].family != spec.family:
                bm.errors.append((i, f"'{spec.label}' has no matching opening block."))
                continue
            opener = stack.pop()
            bm.end_of[opener] = i
            bm.opener_of[i] = opener
            if opener in bm.else_of:
                bm.end_of[bm.else_of[opener]] = i
        elif kind == "middle":
            bm.depth[i] = max(0, len(stack) - 1)
            if not stack or ACTION_SPECS[types[stack[-1]]].family != "if":
                bm.errors.append((i, "'Else' must be inside an 'If' block."))
            elif stack[-1] in bm.else_of:
                bm.errors.append((i, "An 'If' block can only have one 'Else'."))
            else:
                bm.else_of[stack[-1]] = i
                bm.opener_of[i] = stack[-1]
        else:
            bm.depth[i] = len(stack)
            if kind == "open":
                stack.append(i)
                if len(stack) > MAX_NESTING:
                    bm.errors.append((i, f"Blocks are nested more than {MAX_NESTING} levels deep."))
    for opener in stack:
        spec = ACTION_SPECS[types[opener]]
        close = "End repeat" if spec.family == "repeat" else "End if"
        bm.errors.append((opener, f"'{spec.label}' is never closed - add '{close}'."))
    return bm
