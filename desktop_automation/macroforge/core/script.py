"""MacroForge code: write, paste and share a macro as plain text.

One step per line, in everyday words.  For example::

    @name Open Google and search
    open website google.com
    wait for screen to settle
    type weather today
    press enter

* ``parse_script(text)``  turns text into a macro (with line-numbered, plain-English problems);
* ``macro_to_script(macro)`` turns any macro back into text, so it can be copied, shared and pasted again.

Pasting code never runs anything.  It only creates a macro; running still needs START, the countdown and
the usual safety review (which lists every step that opens a website, an app or a program).

Everything the editor can do is reachable: lines that have no friendly form use the general ``action`` line,
``action click x=10 y=20 button="right"``, so code can always describe any macro exactly.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from typing import Callable

from .actions import ACTION_SPECS, Action, coerce_value, new_action
from .keys import normalize_key, parse_combo
from .launcher import looks_like_path
from .macro import MAX_ACTIONS, SPEED_MODES, Macro
from .validation import validate_macro

MAX_SCRIPT_CHARS = 500_000
MAX_LINE_CHARS = 10_000          # same as the longest text a single step may hold
_INVISIBLE = "\ufeff\u200b\u200c\u200d\u2060"
_LONG_SPACE_RUN = re.compile(r"\s{200,}")   # pasted text is untrusted: keeps every pattern below fast
DEFAULT_NAME = "Pasted macro"


class ScriptError(ValueError):
    """One line could not be understood; the message is written for the user."""


@dataclass
class ScriptProblem:
    line: int                  # 1-based; 0 = the code as a whole
    message: str
    level: str = "error"       # "error" | "warning"

    def __str__(self) -> str:
        return f"Line {self.line}: {self.message}" if self.line else self.message


@dataclass
class ParsedScript:
    macro: Macro
    lines: list[int] = field(default_factory=list)       # source line of each action (parallel to macro.actions)
    problems: list[ScriptProblem] = field(default_factory=list)
    has_name: bool = False
    has_description: bool = False
    has_speed: bool = False
    has_repeat: bool = False

    @property
    def errors(self) -> list[ScriptProblem]:
        return [p for p in self.problems if p.level == "error"]

    @property
    def warnings(self) -> list[ScriptProblem]:
        return [p for p in self.problems if p.level == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

_QUOTES = {'"': '"', "'": "'", "\u201c": "\u201d", "\u2018": "\u2019"}
_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", '"': '"'}


def _mk(action_type: str, **params) -> Action:
    return new_action(action_type, **params)


def _wrapped(s: str) -> bool:
    return len(s) >= 2 and s[0] in _QUOTES and s[-1] == _QUOTES[s[0]]


def _unquote(s: str) -> str:
    """Strip one pair of surrounding quotes (straight or curly); no escape processing."""
    s = s.strip()
    return s[1:-1] if _wrapped(s) else s


def _decode_escapes(s: str) -> str:
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s) and s[i + 1] in _ESCAPES:
            out.append(_ESCAPES[s[i + 1]])
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _encode_escapes(s: str) -> str:
    return (s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")
             .replace("\t", "\\t"))


def _num(text: str) -> int | float:
    v = float(text)
    return int(v) if v == int(v) else round(v, 3)


_DURATION = re.compile(r"^(?P<n>\d{1,9}(?:\.\d{1,6})?)\s*(?P<u>ms|milliseconds?|s|secs?|seconds?|m|mins?|minutes?|h|hrs?|hours?)?$",
                       re.I)
_UNIT_MS = {"ms": 1, "milliseconds": 1, "millisecond": 1, "s": 1000, "sec": 1000, "secs": 1000, "second": 1000,
            "seconds": 1000, "m": 60_000, "min": 60_000, "mins": 60_000, "minute": 60_000, "minutes": 60_000,
            "h": 3_600_000, "hr": 3_600_000, "hrs": 3_600_000, "hour": 3_600_000, "hours": 3_600_000}


def parse_duration_ms(text: str) -> int:
    m = _DURATION.match(text.strip())
    if not m:
        raise ScriptError(f'I could not read "{text.strip()}" as a time. Try "2 seconds", "500 ms" or "5 minutes".')
    ms = round(float(m.group("n")) * _UNIT_MS[(m.group("u") or "s").lower()])
    if ms > 3_600_000:
        raise ScriptError("A single wait can be at most 1 hour. Use 'repeat' for longer waits.")
    return ms


_POINT_NUM = re.compile(r"^(-?\d{1,9}(?:\.\d{1,6})?)(%?)$")


def parse_point(text: str) -> dict:
    """``500 300``, ``500,300``, ``(500, 300)``, ``at 50% 50%``, ``100 200 on monitor 2``."""
    t = re.sub(r"^(?:at|to|on|@)\s+", "", text.strip(), flags=re.I)
    monitor = 0
    m = re.search(r"\s+(?:on\s+)?monitor\s+(\d{1,3})\s*$", t, re.I)
    if m:
        monitor = int(m.group(1))
        t = t[:m.start()]
    t = t.strip().strip("()[]").strip()
    parts = [p for p in re.split(r"[,\s]+", t) if p]
    nums = [_POINT_NUM.match(p) for p in parts]
    if len(parts) != 2 or not all(nums):
        raise ScriptError(f'I expected two numbers for the position (like "500 300"), but found "{text.strip()}".')
    (x, px), (y, py) = (n.groups() for n in nums)
    if bool(px) != bool(py):
        raise ScriptError("Use % for both numbers or for neither, for example 50% 50%.")
    return {"x": _num(x), "y": _num(y), "unit": "percent" if px else "px", "monitor": monitor, "at_current": False}


# --------------------------------------------------------------------------
# Line parsers
# --------------------------------------------------------------------------

_TLDS = frozenset(
    "com org net edu gov io co uk de fr es it nl br ru cn jp in au ca us info biz me tv ai app dev xyz online site "
    "store tech news ly gg fm so to cc eu ch se no pl mx ar cl pe kr tw hk sg nz za ie at be dk fi pt gr cz tr il "
    "ae sa id ph vn th my".split())
_DOMAIN = re.compile(r"^[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+(?::\d{1,5})?(?:[/?#]\S*)?$")


def _looks_like_website(t: str) -> bool:
    low = t.lower()
    if low.startswith(("http://", "https://", "www.", "localhost")):
        return True
    if looks_like_path(t) or " " in t or not _DOMAIN.match(t):
        return False
    host = re.split(r"[:/?#]", t, maxsplit=1)[0]
    return host.rsplit(".", 1)[-1].lower() in _TLDS


class _Ctx:
    def __init__(self):
        self.stack: list[str] = []          # families of the open blocks: "if" / "repeat"


_THEN_WAIT = re.compile(r"\s+(?:and\s+)?(?:then\s+)?wait\s+(?:for\s+)?(?P<d>\S.*)$", re.I)


def _split_wait(t: str) -> tuple[str, dict]:
    """``example.com then wait 3 seconds`` -> (``example.com``, {"wait_ms": 3000}); no suffix -> (t, {})."""
    mm = None if _wrapped(t) else _THEN_WAIT.search(t)           # a whole quoted name is never split
    if mm:
        try:
            return t[:mm.start()], {"wait_ms": parse_duration_ms(mm.group("d"))}
        except ScriptError as exc:
            if mm.group("d")[0].isdigit():                           # "wait 5 hours": say why, don't guess
                raise ScriptError(f'{exc} (If "wait" is part of the name, put the whole name in quotes.)') from None
    return t, {}


def _p_open_site(m, ctx):
    t, extra = _split_wait(m.group("t").strip())
    return [_mk("open_url", url=_unquote(t), **extra)]


def _p_open_app(m, ctx):
    t, extra = _split_wait(m.group("t").strip())
    return [_mk("open_app", app=_unquote(t), **extra)]


def _p_open_guess(m, ctx):
    t, extra = _split_wait(m.group("t").strip())
    t = _unquote(t)
    return [_mk("open_url", url=t, **extra)] if _looks_like_website(t) else [_mk("open_app", app=t, **extra)]


def _p_run(m, ctx):
    return [_mk("launch_app", command=m.group("t").strip())]


_STATE_WORDS = {"open": "exists", "opened": "exists", "exists": "exists", "exist": "exists", "active": "active",
                "in front": "active", "in the foreground": "active", "gone": "absent", "closed": "absent",
                "missing": "absent", "not open": "absent", "not found": "absent"}


_UP_TO = re.compile(r"\s+up\s+to\s+(\d{1,6}(?:\.\d{1,3})?)\s*(?:s|secs?|seconds?)$", re.I)


def _split_timeout(t: str) -> tuple[str, float | None]:
    """'Notepad up to 20 seconds' -> ('Notepad', 20.0)"""
    mm = _UP_TO.search(t)
    return (t[:mm.start()], float(mm.group(1))) if mm else (t, None)


def _p_wait_window(m, ctx):
    t, timeout = _split_timeout(m.group("t").strip())
    state = "exists"
    if (mm := re.search(r"\s+to\s+(?:be\s+)?(?:close[ds]?|disappear|go\s+away|gone|vanish)$", t, re.I)):
        state, t = "absent", t[:mm.start()]
    elif (mm := re.search(r"\s+to\s+(?:be\s+)?(?:active|in\s+front|in\s+the\s+foreground)$", t, re.I)):
        state, t = "active", t[:mm.start()]
    elif (mm := re.search(r"\s+to\s+(?:appear|open|exist|show\s+up)$", t, re.I)):
        t = t[:mm.start()]
    params = {"title": _unquote(t), "state": state}
    if timeout is not None:
        params["timeout_s"] = _num(str(timeout))
    return [_mk("wait_window", **params)]


def _image_name(t: str) -> str:
    return _unquote(t).strip()


def _p_wait_image(m, ctx):
    t, timeout = _split_timeout(m.group("t").strip())
    state = "present"
    if (mm := re.search(r"\s+to\s+(?:disappear|go\s+away|vanish)$", t, re.I)):
        state, t = "absent", t[:mm.start()]
    params = {"image": _image_name(t), "state": state}
    if timeout is not None:
        params["timeout_s"] = _num(str(timeout))
    return [_mk("wait_image", **params)]


def _p_wait_screen(m, ctx):
    return [_mk("wait_stable")]


def _p_wait(m, ctx):
    return [_mk("wait", duration_ms=parse_duration_ms(m.group("t")))]


def _p_click_image(m, ctx):
    return [_mk("click_image", image=_image_name(m.group("t")))]


def _p_click(m, ctx):
    params: dict = {"button": (m.group("b") or "left").lower(),
                    "clicks": {"double": 2, "triple": 3}.get((m.group("n") or "").lower(), 1)}
    rest = (m.group("t") or "").strip()
    if rest:
        params.update(parse_point(rest))
    else:
        params["at_current"] = True
    return [_mk("click", **params)]


def _p_move(m, ctx):
    return [_mk("move", **{k: v for k, v in parse_point(m.group("t")).items() if k != "at_current"})]


def _p_drag(m, ctx):
    a, b = parse_point(m.group("a")), parse_point(m.group("b"))
    if a["unit"] != b["unit"]:
        raise ScriptError("Both ends of a drag must use the same units (pixels or %).")
    return [_mk("drag", x=a["x"], y=a["y"], x2=b["x"], y2=b["y"], unit=a["unit"], monitor=a["monitor"])]


def _p_scroll_dir(m, ctx):
    n = int(m.group("n") or 3)
    d = m.group("d").lower()
    horizontal = d in ("left", "right")
    return [_mk("scroll", amount=n if d in ("up", "right") else -n, horizontal=horizontal)]


def _p_scroll_num(m, ctx):
    return [_mk("scroll", amount=int(m.group("n")))]


def _p_type(m, ctx):
    raw = m.group("t")
    text = _decode_escapes(raw.strip()[1:-1]) if _wrapped(raw.strip()) else raw
    if not text:
        raise ScriptError('"type" needs the text to type, for example: type Hello world')
    return [_mk("type_text", text=text)]


def _p_prompt(m, ctx):
    t = _unquote(m.group("t") or "")
    press = False
    if (mm := re.search(r"\s+and\s+press\s+enter$", t, re.I)) or (mm := re.match(r"^and\s+press\s+enter$", t, re.I)):
        press, t = True, t[:mm.start()].strip()
    params = {"press_enter": press}
    if t:
        params["prompt"] = t
    return [_mk("prompt_type", **params)]


def _p_confirm(m, ctx):
    t = _unquote(m.group("t") or "")
    return [_mk("confirm", **({"message": t} if t else {}))]


def _p_press(m, ctx):
    t = m.group("t").strip()
    times = 1
    if (mm := re.search(r"\s+(\d+)\s*(?:times?|x)$", t, re.I)):
        times, t = int(mm.group(1)), t[:mm.start()]
    keys = re.sub(r"\s*\+\s*", "+", t)
    if " " in keys and "+" not in keys:
        keys = keys.replace(" ", "")                       # "page down" -> "pagedown"
    if len(parse_combo(keys)) > 1:
        if times != 1:
            raise ScriptError("A shortcut can only be pressed once per line. Use 'repeat' to press it several times.")
        return [_mk("hotkey", keys="+".join(parse_combo(keys)))]
    return [_mk("key_press", key=normalize_key(keys), presses=times)]


def _p_shortcut(m, ctx):
    keys = re.sub(r"\s*\+\s*", "+", m.group("t").strip())
    return [_mk("hotkey", keys="+".join(parse_combo(keys)))]


def _p_hold(m, ctx):
    return [_mk("key_hold", key=normalize_key(m.group("k")), hold_ms=parse_duration_ms(m.group("d")))]


def _p_repeat(m, ctx):
    ctx.stack.append("repeat")
    return [_mk("repeat", count=int(m.group("n")))]


def _p_end(m, ctx):
    word = (m.group("w") or "").lower()
    if not ctx.stack:
        raise ScriptError("There is nothing to end here: no 'repeat' or 'if' is open.")
    family = ctx.stack.pop()
    if word in ("repeat", "loop") and family != "repeat":
        raise ScriptError("'end repeat' does not match: the open block is an 'if'. Use 'end if'.")
    if word == "if" and family != "if":
        raise ScriptError("'end if' does not match: the open block is a 'repeat'. Use 'end repeat'.")
    return [_mk("end_repeat" if family == "repeat" else "end_if")]


def _p_else(m, ctx):
    if not ctx.stack or ctx.stack[-1] != "if":
        raise ScriptError("'else' must be inside an 'if' block.")
    return [_mk("else")]


def _p_if(m, ctx):
    t = m.group("t").strip()
    if (mm := re.match(r"^(?:no|not\s+a|there\s+is\s+no|there\s+is\s+not\s+a)\s+window\s+(.+)$", t, re.I)):
        action = _mk("if_window", title=_unquote(mm.group(1)), state="absent")
    elif (mm := re.match(r"^(?:a\s+)?window\s+(.+)$", t, re.I)):
        rest, state = mm.group(1).strip(), "exists"
        if (s := re.match(r"^(.+?)\s+(?:is\s+)?(open|opened|exists?|active|in\s+front|in\s+the\s+foreground|gone|"
                          r"closed|missing|not\s+open|not\s+found)$", rest, re.I)):
            rest, state = s.group(1), _STATE_WORDS[re.sub(r"\s+", " ", s.group(2).lower())]
        action = _mk("if_window", title=_unquote(rest), state=state)
    elif (mm := re.match(r"^(?:no|not)\s+image\s+(.+)$", t, re.I)):
        action = _mk("if_image", image=_image_name(mm.group(1)), state="absent")
    elif (mm := re.match(r"^image\s+(\S+)(?:\s+is\s+(visible|not\s+visible|gone))?$", t, re.I)):
        absent = bool(mm.group(2)) and mm.group(2).lower() != "visible"
        action = _mk("if_image", image=_image_name(mm.group(1)), state="absent" if absent else "present")
    else:
        raise ScriptError('After "if" write: window <title>, no window <title>, image <name.png> or '
                          'no image <name.png>.')
    ctx.stack.append("if")
    return [action]


def _p_stop(m, ctx):
    t = _unquote(m.group("t") or "")
    return [_mk("stop", **({"reason": t} if t else {}))]


def _p_say(m, ctx):
    t = _unquote(m.group("t") or "")
    if not t:
        raise ScriptError('"say" needs a message, for example: say All done!')
    return [_mk("notify", message=t)]


# ---- the general "action <type> key=value ..." form ---------------------------------------------------

def _tokens(text: str) -> list[str]:
    """Split on spaces; a ``"quoted part"`` (straight or curly quotes) keeps its spaces; ``\\"`` etc. are escapes."""
    out: list[str] = []
    cur: list[str] = []
    started = False
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            if started:
                out.append("".join(cur))
                cur, started = [], False
            i += 1
        elif c in ('"', "\u201c"):
            close = '"' if c == '"' else "\u201d"
            started = True
            i += 1
            while i < n and text[i] != close:
                if text[i] == "\\" and i + 1 < n and text[i + 1] in _ESCAPES:
                    cur.append(_ESCAPES[text[i + 1]])
                    i += 2
                else:
                    cur.append(text[i])
                    i += 1
            if i >= n:
                raise ScriptError("A quote was opened but never closed.")
            i += 1
        else:
            cur.append(c)
            started = True
            i += 1
    if started:
        out.append("".join(cur))
    return out


_RESERVED = {"_off", "_note", "_delay", "_confirm"}


def _p_action(m, ctx):
    toks = _tokens(m.group("t"))
    if not toks:
        raise ScriptError('Write the action type after "action", for example: action click x=10 y=20')
    atype = toks[0].lower()
    spec = ACTION_SPECS.get(atype)
    if spec is None:
        near = difflib.get_close_matches(atype, ACTION_SPECS, n=1, cutoff=0.6)
        raise ScriptError(f'Unknown action type "{toks[0]}".' + (f' Did you mean "{near[0]}"?' if near else ""))
    action = new_action(atype)
    names = {f.name for f in spec.fields}
    for tok in toks[1:]:
        key, eq, value = tok.partition("=")
        if not eq:
            raise ScriptError(f'Expected name=value but found "{tok}".')
        if key in _RESERVED:
            if key == "_off":
                action.enabled = value.strip().lower() not in ("true", "1", "yes")
            elif key == "_note":
                action.note = value[:500]
            elif key == "_confirm":
                action.confirm = value.strip().lower() in ("true", "1", "yes")
            else:
                try:
                    action.delay_after_ms = int(float(value))
                except ValueError:
                    raise ScriptError(f'"_delay" must be a number of milliseconds, not "{value}".') from None
            continue
        if key not in names:
            raise ScriptError(f'"{atype}" has no setting called "{key}". Its settings: '
                              f'{", ".join(sorted(names)) or "(none)"}.')
        try:
            action.params[key] = coerce_value(spec.field(key), value)
        except ValueError as exc:
            raise ScriptError(str(exc) + ".") from None
    if spec.block == "open":
        ctx.stack.append(spec.family)
    elif spec.block == "close" and ctx.stack:
        ctx.stack.pop()
    return [action]


# (regex, parser, "what to write" shown when the line is incomplete)
_RULES: list[tuple[re.Pattern, Callable]] = []


def _rule(pattern: str, fn: Callable) -> None:
    _RULES.append((re.compile(pattern, re.I | re.S), fn))


_rule(r"^open\s+(?:the\s+)?(?:website|web\s*site|web\s*page|site|url|page|link)\s+(?P<t>.+)$", _p_open_site)
_rule(r"^open\s+(?:the\s+)?(?:app|application|program|file|folder)\s+(?P<t>.+)$", _p_open_app)
_rule(r"^(?:go\s*to|browse(?:\s+to)?|visit|website)\s+(?P<t>.+)$", _p_open_site)
_rule(r"^open\s+(?P<t>.+)$", _p_open_guess)
_rule(r"^run\s+(?P<t>.+)$", _p_run)
_rule(r"^wait\s+(?:for|until)\s+(?:the\s+)?window\s+(?P<t>.+)$", _p_wait_window)
_rule(r"^wait\s+(?:for|until)\s+(?:the\s+)?image\s+(?P<t>.+)$", _p_wait_image)
_rule(r"^wait\s+(?:for|until)\s+(?:the\s+)?(?:screen|page|app|website|site)\b.*$", _p_wait_screen)
_rule(r"^(?:wait|sleep|pause|delay)\s+(?:for\s+)?(?P<t>.+)$", _p_wait)
_rule(r"^click\s+(?:on\s+)?(?:the\s+)?image\s+(?P<t>.+)$", _p_click_image)
_rule(r"^(?:(?P<b>left|right|middle)[\s-]*)?(?:(?P<n>double|triple)[\s-]*)?click\b(?:\s+(?:on|at))?\s*(?P<t>.*)$",
      _p_click)
_rule(r"^move(?:\s+(?:the\s+)?(?:mouse|cursor|pointer))?(?:\s+to)?\s+(?P<t>.+)$", _p_move)
_rule(r"^drag(?:\s+(?:and\s+drop\s+)?from)?\s+(?P<a>.+?)\s{0,2}(?:->|\u2192|=>|\bto\b)\s{0,2}(?P<b>.+)$", _p_drag)
_rule(r"^scroll\s+(?P<d>up|down|left|right)(?:\s+(?:by\s+)?(?P<n>\d+))?(?:\s+(?:notches|clicks|times))?$",
      _p_scroll_dir)
_rule(r"^scroll\s+(?P<n>-?\d+)$", _p_scroll_num)
_rule(r"^(?:type|write|enter\s+text)\s+(?P<t>.+)$", _p_type)
_rule(r"^(?:ask\s+me\s+to\s+type|ask\s+me\s+for\s+(?:the\s+)?(?:text|password)|ask\s+for\s+(?:the\s+)?(?:text|password)|"
      r"prompt(?:\s+me)?)\b\s*(?P<t>.*)$", _p_prompt)
_rule(r"^(?:ask\s+me|ask|confirm)\b\s*(?P<t>.*)$", _p_confirm)
_rule(r"^press\s+(?P<t>.+)$", _p_press)
_rule(r"^(?:shortcut|hotkey|keys)\s+(?P<t>.+)$", _p_shortcut)
_rule(r"^hold\s+(?P<k>\S+)\s+(?:for\s+)?(?P<d>.+)$", _p_hold)
_rule(r"^repeat\s+(?P<n>\d+)(?:\s+times?)?$", _p_repeat)
_rule(r"^end\s*(?P<w>repeat|loop|if)?$", _p_end)
_rule(r"^else$", _p_else)
_rule(r"^if\b\s*(?P<t>.*)$", _p_if)
_rule(r"^stop\b\s*(?P<t>.*)$", _p_stop)
_rule(r"^remind\s+me\b\s*(?:to\b\s*)?(?P<t>.*)$", _p_say)
_rule(r"^(?:say|show|notify|message|tell\s+me)\b\s*(?P<t>.*)$", _p_say)
_rule(r"^action\s+(?P<t>.+)$", _p_action)

_USAGE = {
    "open": 'open website google.com   or   open app notepad',
    "go": "go to google.com", "visit": "visit google.com", "run": "run C:\\Tools\\program.exe --option",
    "wait": "wait 2 seconds   or   wait for window Notepad", "sleep": "sleep 2 seconds",
    "click": "click 500 300   (or just: click)", "move": "move 500 300", "drag": "drag 100 200 to 400 200",
    "scroll": "scroll down 5", "type": "type Hello world", "press": "press enter   or   press ctrl+s",
    "shortcut": "shortcut ctrl+c", "hold": "hold shift for 2 seconds", "repeat": "repeat 3 times",
    "if": "if window Notepad", "say": "say All done!", "action": "action click x=10 y=20",
}
_VERBS = sorted(set(_USAGE) | {"double", "right", "left", "middle", "triple", "end", "else", "stop", "ask",
                               "confirm", "prompt", "website", "browse", "notify", "message", "pause", "delay",
                               "hotkey", "keys", "write", "enter"})


def _parse_line(line: str, ctx: _Ctx) -> list[Action]:
    for rx, fn in _RULES:
        m = rx.match(line)
        if m:
            return fn(m, ctx)
    first = re.split(r"\s+", line, maxsplit=1)[0].lower()
    if first in _USAGE:
        raise ScriptError(f'"{line}" is not complete. Example: {_USAGE[first]}')
    near = difflib.get_close_matches(first, _VERBS, n=1, cutoff=0.6)
    hint = f' Did you mean "{near[0]}"?' if near else ""
    raise ScriptError(f'I don\'t understand "{line[:60]}".{hint} Press the "?" button to see everything you can write.')


_PASSWORD_HINT = re.compile(r"\b(password|passwd|passcode|pin|secret|token|api[\s_-]?key)\b\s*(?:is|=|:)", re.I)


# --------------------------------------------------------------------------
# Public: text -> macro
# --------------------------------------------------------------------------

def parse_script(text: str, *, name: str | None = None,
                 asset_exists: Callable[[str], bool] | None = None) -> ParsedScript:
    macro = Macro(name=name or DEFAULT_NAME)
    result = ParsedScript(macro=macro)
    if len(text) > MAX_SCRIPT_CHARS:
        result.problems.append(ScriptProblem(0, "That code is too long (more than 500,000 characters)."))
        text = text[:MAX_SCRIPT_CHARS]
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    ctx = _Ctx()

    for no, raw in enumerate(text.split("\n"), 1):
        line = raw.strip().strip(_INVISIBLE).strip()           # chats and web pages hide zero-width characters
        if not line or line.startswith("```"):                       # blank line or a Markdown code fence
            continue
        if line.startswith(("#", "//")):
            note = line.lstrip("#/").strip()
            if note:
                result.macro.actions.append(_mk("comment", text=note))
                result.lines.append(no)
            continue
        if line.startswith("@"):
            _directive(line, no, result)
            continue
        if len(line) > MAX_LINE_CHARS or _LONG_SPACE_RUN.search(line):
            result.problems.append(ScriptProblem(
                no, f"This line is too long ({MAX_LINE_CHARS:,} characters at most, without huge runs of spaces)."))
            continue
        try:
            actions = _parse_line(line, ctx)
        except ScriptError as exc:
            result.problems.append(ScriptProblem(no, str(exc)))
            continue
        except (ValueError, TypeError, OverflowError) as exc:        # never let one odd line break the whole paste
            result.problems.append(ScriptProblem(no, f"This line could not be understood ({exc})."))
            continue
        for a in actions:
            if a.type == "type_text" and _PASSWORD_HINT.search(a.params.get("text", "")):
                result.problems.append(ScriptProblem(
                    no, "This looks like a password. Do not store passwords in a macro - use "
                        "'ask me to type' so you enter it when the macro runs.", "warning"))
            result.macro.actions.append(a)
            result.lines.append(no)

    if len(result.macro.actions) > MAX_ACTIONS:
        result.problems.append(ScriptProblem(0, f"A macro can have at most {MAX_ACTIONS} steps."))
        return result
    report = validate_macro(result.macro, asset_exists=asset_exists)
    for issue in report.issues:
        if issue.index is None and issue.message == "The macro has no actions.":
            result.problems.append(ScriptProblem(0, "There are no steps in this code yet.", "warning"))
            continue
        line_no = result.lines[issue.index] if issue.index is not None and issue.index < len(result.lines) else 0
        result.problems.append(ScriptProblem(line_no, issue.message, issue.level))
    result.problems.sort(key=lambda p: (p.line, p.level != "error"))
    return result


def _directive(line: str, no: int, result: ParsedScript) -> None:
    m = re.match(r"^@(\w+)\s*:?\s*(.*)$", line)
    key, value = (m.group(1).lower(), m.group(2).strip()) if m else ("", "")
    macro = result.macro
    if key == "name" and value:
        macro.name, result.has_name = _unquote(value)[:120], True
    elif key == "description":
        macro.description, result.has_description = _unquote(value)[:1000], True
    elif key == "speed":
        v = value.lower()
        if v not in SPEED_MODES:
            result.problems.append(ScriptProblem(no, f'@speed must be one of: {", ".join(SPEED_MODES)}.'))
        else:
            macro.settings.speed_mode, result.has_speed = v, True
    elif key == "repeat":
        n = re.match(r"^(\d+)(?:\s+times?)?$", value, re.I)
        if not n or not (1 <= int(n.group(1)) <= 1_000_000):
            result.problems.append(ScriptProblem(no, "@repeat needs a number, for example: @repeat 5"))
        else:
            macro.settings.repeat.mode, macro.settings.repeat.count = "count", int(n.group(1))
            result.has_repeat = True
    else:
        result.problems.append(ScriptProblem(
            no, f'Unknown setting "{line.split()[0]}". You can use @name, @description, @speed and @repeat.'))


# --------------------------------------------------------------------------
# Public: macro -> text
# --------------------------------------------------------------------------

def _g(v) -> str:
    return f"{v:g}" if isinstance(v, float) else str(v)


def _point_text(p: dict) -> str:
    pct = "%" if p.get("unit") == "percent" else ""
    s = f"{_g(p.get('x', 0))}{pct} {_g(p.get('y', 0))}{pct}"
    return s + (f" on monitor {p['monitor']}" if p.get("monitor") else "")


def _duration_text(ms: int) -> str:
    def unit(n: int, word: str) -> str:
        return f"{n} {word}" + ("" if n == 1 else "s")
    if ms % 3_600_000 == 0 and ms:
        return unit(ms // 3_600_000, "hour")
    if ms % 60_000 == 0 and ms:
        return unit(ms // 60_000, "minute")
    if ms % 1000 == 0:
        return unit(ms // 1000, "second")
    return f"{ms} ms"


def _type_text_line(text: str) -> str:
    plain = (text == text.strip() and "\n" not in text and "\r" not in text and "\t" not in text
             and text[:1] not in _QUOTES)
    return "type " + (text if plain else '"' + _encode_escapes(text) + '"')


def _friendly(a: Action) -> str | None:
    p, t = a.params, a.type
    if t in ("open_url", "open_app"):
        head = f"open website {p.get('url', '')}" if t == "open_url" else f"open app {p.get('app', '')}"
        default = new_action(t).params["wait_ms"]
        ms = p.get("wait_ms", default)
        return head if ms == default or not isinstance(ms, int) else f"{head} then wait {_duration_text(ms)}"
    if t == "launch_app":
        return f"run {p.get('command', '')}"
    if t == "wait":
        return f"wait {_duration_text(int(p.get('duration_ms', 0)))}"
    if t == "wait_window":
        tail = {"exists": "", "absent": " to close", "active": " to be active"}.get(p.get("state"), "")
        return f"wait for window {p.get('title', '')}{tail} up to {_g(p.get('timeout_s', 10))} seconds"
    if t == "wait_stable":
        return "wait for screen to settle"
    if t == "wait_image":
        gone = " to disappear" if p.get("state") == "absent" else ""
        return f"wait for image {p.get('image', '')}{gone} up to {_g(p.get('timeout_s', 10))} seconds"
    if t == "click_image":
        return f"click image {p.get('image', '')}"
    if t == "click":
        words = {2: "double ", 3: "triple "}.get(p.get("clicks", 1), "")
        button = p.get("button", "left")
        head = (f"{button} " if button != "left" else "") + words + "click"
        return head if p.get("at_current") else f"{head} {_point_text(p)}"
    if t == "move":
        return f"move {_point_text(p)}"
    if t == "drag":
        end = {"x": p.get("x2", 0), "y": p.get("y2", 0), "unit": p.get("unit", "px")}
        return f"drag {_point_text(p)} to {_point_text(end)}"
    if t == "scroll":
        n = int(p.get("amount", 0))
        if p.get("horizontal"):
            return f"scroll {'right' if n > 0 else 'left'} {abs(n)}"
        return f"scroll {'up' if n > 0 else 'down'} {abs(n)}"
    if t == "type_text":
        return _type_text_line(p.get("text", ""))
    if t == "key_press":
        n = int(p.get("presses", 1))
        return f"press {p.get('key', '')}" + (f" {n} times" if n != 1 else "")
    if t == "hotkey":
        return f"press {p.get('keys', '')}"
    if t == "key_hold":
        return f"hold {p.get('key', '')} for {_duration_text(int(p.get('hold_ms', 0)))}"
    if t == "prompt_type":
        prompt = p.get("prompt", "")
        return f"ask me to type {prompt}" + (" and press enter" if p.get("press_enter") else "")
    if t == "confirm":
        return f"ask {p.get('message', '')}"
    if t == "notify":
        return f"say {p.get('message', '')}"
    if t == "stop":
        return f"stop {p.get('reason', '')}".rstrip()
    if t == "repeat":
        return f"repeat {p.get('count', 2)} times"
    if t == "end_repeat":
        return "end repeat"
    if t == "end_if":
        return "end if"
    if t == "else":
        return "else"
    if t == "if_window":
        title = p.get("title", "")
        return {"exists": f"if window {title}", "absent": f"if no window {title}",
                "active": f"if window {title} is active"}.get(p.get("state"))
    if t == "if_image":
        return f"if {'no ' if p.get('state') == 'absent' else ''}image {p.get('image', '')}"
    return None


def _same(a: Action, b: Action) -> bool:
    return (a.type == b.type and a.params == b.params and a.enabled == b.enabled and a.note == b.note
            and a.delay_after_ms == b.delay_after_ms and a.confirm == b.confirm)


def _value_text(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return _g(v)
    return '"' + _encode_escapes(str(v)) + '"'


def _generic(a: Action) -> str:
    spec = a.spec
    parts = [f"action {a.type}"]
    defaults = spec.defaults() if spec else {}
    for k, v in a.params.items():
        if k in defaults and defaults[k] == v:
            continue
        parts.append(f"{k}={_value_text(v)}")
    if not a.enabled:
        parts.append("_off=true")
    if a.note:
        parts.append(f"_note={_value_text(a.note)}")
    if a.delay_after_ms is not None:
        parts.append(f"_delay={a.delay_after_ms}")
    if a.confirm:
        parts.append("_confirm=true")
    return " ".join(parts)


def _action_line(a: Action) -> str:
    """The friendliest line that reads back as exactly the same action, else the general ``action`` line."""
    plain = a.enabled and not a.note and a.delay_after_ms is None and not a.confirm
    if a.spec is None:
        return "# (a step of unknown type was skipped: " + str(a.type)[:40] + ")"
    if a.type == "comment" and plain:
        text = a.params.get("text", "")
        if text and text == text.strip() and "\n" not in text and "\r" not in text:
            return "# " + text
    friendly = _friendly(a)
    # a friendly line must be one clean line that reads back as exactly this action
    if friendly and plain and friendly == friendly.strip() and "\n" not in friendly and "\r" not in friendly:
        ctx = _Ctx()
        if a.spec.block in ("middle", "close"):
            ctx.stack = [a.spec.family]                 # the line is only valid inside its block
        try:
            back = _parse_line(friendly, ctx)
        except (ScriptError, ValueError, TypeError):
            back = []
        if len(back) == 1 and _same(a, back[0]):
            return friendly
    return _generic(a)


def macro_to_script(macro: Macro) -> str:
    out: list[str] = [f"@name {macro.name}"]
    if macro.description.strip():
        out.append("@description " + " ".join(macro.description.split()))
    if macro.settings.speed_mode != "normal":
        out.append(f"@speed {macro.settings.speed_mode}")
    r = macro.settings.repeat
    if r.mode == "count" and r.count != 1:
        out.append(f"@repeat {r.count}")
    elif r.mode != "count":
        out.append(f"# (this macro repeats in '{r.mode}' mode - that is set in Macro settings, not in code)")
    out.append("")
    depth = 0
    for a in macro.actions:
        spec = a.spec
        block = spec.block if spec else ""
        if block in ("close", "middle"):
            depth = max(0, depth - 1)
        for line in (_action_line(a).split("\n")):
            out.append("  " * depth + line)
        if block in ("open", "middle"):
            depth += 1
    return "\n".join(out).rstrip() + "\n"


# --------------------------------------------------------------------------
# Help text and ready-to-paste examples
# --------------------------------------------------------------------------

# (heading, [(code, what it does)])  - every snippet is checked by the tests, so this help can never go stale
COMMANDS: list[tuple[str, list[tuple[str, str]]]] = [
    ("Open things", [
        ("open website google.com", "Open a web page in your normal browser"),
        ("open website google.com then wait 5 seconds", "Give a slow page longer to load (the usual wait is about 2 seconds)"),
        ("open app notepad", "Open an app by name: notepad, calculator, paint, chrome, edge, firefox, word, excel..."),
        ("open app C:\\Users\\you\\Documents\\notes.txt", "Open a file (or program) by its full path"),
        ("run C:\\Tools\\program.exe --option", "Start a program with options (advanced)"),
    ]),
    ("Wait", [
        ("wait 2 seconds", "Pause. Also: wait 500 ms, wait 5 minutes"),
        ("wait for window Notepad up to 20 seconds", "Continue as soon as a window with that title exists"),
        ("wait for window Notepad to close", "Continue when that window is gone"),
        ("wait for screen to settle", "Continue when the screen stops changing (page finished loading)"),
    ]),
    ("Mouse", [
        ("click 500 300", "Click at a position. Also: right click, middle click, double click, triple click"),
        ("click", "Click wherever the mouse is now"),
        ("click 50% 50%", "Click at the middle of the screen (percent keeps working at any resolution)"),
        ("click 500 300 on monitor 2", "Click on a second screen"),
        ("move 500 300", "Move the mouse"),
        ("drag 100 200 to 400 200", "Click, drag and drop"),
        ("scroll down 5", "Scroll the wheel: up, down, left or right"),
    ]),
    ("Keyboard", [
        ("type Hello world", "Type text into whatever has the keyboard focus"),
        ('type "Line one\\nLine two"', "Quotes let you use \\n for a new line"),
        ("press enter", "Press a key: enter, tab, esc, f5, space, delete, a ..."),
        ("press tab 3 times", "Press a key several times"),
        ("press ctrl+s", "Press a shortcut"),
        ("ask me to type Enter your password and press enter", "Asks you at run time - never stored. Use for passwords"),
    ]),
    ("Messages and questions", [
        ("say All done!", "Show a message on the desktop"),
        ("ask Is it OK to continue?", "Pause and ask; saying No stops the macro"),
        ("stop Nothing more to do", "End the macro here"),
    ]),
    ("Repeat and decide", [
        ("repeat 3 times\n  click\n  wait 1 second\nend repeat", "Repeat the steps between repeat and end repeat"),
        ("if window Notepad\n  say Notepad is open\nelse\n  say Notepad is not open\nend if",
         "Do different things depending on a window"),
    ]),
    ("Settings for the whole macro (optional, at the top)", [
        ("@name My macro", "The macro's name"),
        ("@speed fast", "fast, normal or precision"),
        ("@repeat 5", "Run the whole macro 5 times"),
    ]),
    ("Notes and everything else", [
        ("# this line is only a note", "Lines starting with # or // do nothing"),
        ('action click x=10 y=20 button="right"', "General form for any step the editor offers: action <type> name=value ..."),
    ]),
]


@dataclass(frozen=True)
class Example:
    title: str
    about: str
    code: str


EXAMPLES: tuple[Example, ...] = (
    Example("Open Google", "Opens Google in your browser.",
            "@name Open Google\nopen website google.com\n"),
    Example("Open my morning websites", "Opens three sites, one after the other.",
            "@name Morning websites\n"
            "open website mail.google.com\nwait 2 seconds\n"
            "open website calendar.google.com\nwait 2 seconds\n"
            "open website news.google.com\n"),
    Example("Google search", "Opens Google, waits for it to load, types a search and presses Enter.",
            "@name Google search\n"
            "open website google.com\n"
            "wait for screen to settle\n"
            "type weather today\n"
            "press enter\n"),
    Example("Notepad: type a note", "Opens Notepad and types a short note.",
            "@name Notepad note\n"
            "open app notepad\n"
            "wait for window Notepad up to 15 seconds\n"
            "type Hello! This note was typed by MacroForge.\n"
            "press enter\n"
            "type Have a great day.\n"),
    Example("Calculator: 12 x 12", "Opens the calculator and works out 12 x 12.",
            "@name Calculator 12 x 12\n"
            "open app calculator\n"
            "wait for window Calculator up to 15 seconds\n"
            "type 12*12\n"
            "press enter\n"),
    Example("Click 5 times where the mouse is", "Asks first. Put the mouse on the button during the countdown.",
            "@name Click 5 times\n"
            "ask Click 5 times where the mouse is now?\n"
            "repeat 5 times\n"
            "  click\n"
            "  wait 1 second\n"
            "end repeat\n"
            "say Finished clicking\n"),
    Example("Scroll a page", "Scrolls down in steps, pausing between each.",
            "@name Scroll a page\n"
            "repeat 4 times\n"
            "  scroll down 5\n"
            "  wait 1 second\n"
            "end repeat\n"),
    Example("Break reminder", "Waits 20 minutes, then shows a message.",
            "@name Break reminder\n"
            "wait 20 minutes\n"
            "say Time for a break! Stand up and stretch.\n"),
)


def help_text() -> str:
    lines = ["One step per line. Words are not case-sensitive. Lines starting with # are notes.", ""]
    for heading, items in COMMANDS:
        lines.append(heading.upper())
        for code, what in items:
            first, *rest = code.split("\n")
            lines.append(f"  {first}")
            lines += [f"  {r}" for r in rest]
            lines.append(f"      {what}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
