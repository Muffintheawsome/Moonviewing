"""Turn a raw stream of recorded input events into a clean list of actions.

This module is pure Python (no OS access), so it is unit-tested directly.

Raw event dictionaries (all have ``t`` = seconds since recording started):

    {"type": "mouse_down" | "mouse_up", "x", "y", "button"}
    {"type": "scroll", "x", "y", "dx", "dy"}
    {"type": "key_down", "name", "char", "ctl"}   ctl = part of a MacroForge shortcut
    {"type": "key_up",   "name"}
    {"type": "privacy", "on": bool}

What the converter does:

* press+release at (nearly) one spot  -> ``click``; quick repeats -> double/triple click
* press, move, release                  -> ``drag``
* a long press without movement         -> ``hold``
* consecutive printable keys            -> one ``type_text`` (Backspace edits the text)
* Ctrl/Alt/Win + key                    -> ``hotkey``; other keys -> ``key_press``
* pauses between actions                -> ``wait`` (exact, compressed or none)
* "privacy" sections (typing hidden)    -> one ``prompt_type`` instead of the keystrokes
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from ..core.actions import Action, new_action
from ..core.keys import format_combo

MODIFIERS = {"ctrl", "alt", "shift", "win", "command"}
COMBO_MODIFIERS = {"ctrl", "alt", "win", "command"}


@dataclass
class ConvertOptions:
    timing: str = "exact"            # "exact" | "compressed" | "none"
    min_wait_ms: int = 250           # shorter gaps are not worth a wait action
    max_wait_ms: int = 15_000        # clamp very long idle periods
    click_tolerance_px: int = 6
    double_click_ms: int = 500
    text_gap_s: float = 1.5          # a pause this long ends a typed phrase
    long_press_s: float = 1.0
    stopped_at: float | None = None  # when the recording ended ...
    trim_tail_s: float = 0.0         # ... drop mouse clicks in this last window (the click on "Stop")


def _near(ax, ay, bx, by, tol) -> bool:
    return abs(ax - bx) <= tol and abs(ay - by) <= tol


def events_to_actions(events: list[dict], opts: ConvertOptions | None = None) -> list[Action]:
    opts = opts or ConvertOptions()
    timeline: list[tuple[float, float, Action]] = []   # (start, end, action)
    mods: set[str] = set()
    buf: list[str] = []
    buf_t0 = buf_t1 = 0.0
    pending: dict[str, dict] = {}
    privacy_on = False
    privacy_t = 0.0
    privacy_keys = 0

    def add(start, end, action):
        timeline.append((start, end, action))

    def flush_text():
        nonlocal buf
        if buf:
            add(buf_t0, buf_t1, new_action("type_text", text="".join(buf), interval_ms=-1))
            buf = []

    for ev in events:
        t = float(ev.get("t", 0.0))
        kind = ev.get("type")
        if opts.stopped_at is not None and opts.trim_tail_s and kind in ("mouse_down", "mouse_up") \
                and t >= opts.stopped_at - opts.trim_tail_s:
            continue

        # ------------------------------------------------------------ privacy
        if kind == "privacy":
            flush_text()
            if ev.get("on") and not privacy_on:
                privacy_on, privacy_t, privacy_keys = True, t, 0
            elif not ev.get("on") and privacy_on:
                if privacy_keys:
                    add(privacy_t, t, new_action("prompt_type", prompt="Enter the hidden text (it was not recorded)",
                                                 secret=True, press_enter=False))
                privacy_on = False
            continue

        # ------------------------------------------------------------ mouse
        if kind == "mouse_down":
            flush_text()
            pending[ev["button"]] = ev
        elif kind == "mouse_up":
            down = pending.pop(ev["button"], None)
            if down is None:
                continue
            held = t - float(down["t"])
            if _near(down["x"], down["y"], ev["x"], ev["y"], opts.click_tolerance_px):
                if held >= opts.long_press_s:
                    add(down["t"], t, new_action("hold", at_current=False, x=down["x"], y=down["y"],
                                                 button=ev["button"], hold_ms=int(held * 1000)))
                    continue
                prev = timeline[-1] if timeline else None
                if (prev and prev[2].type == "click" and prev[2].params["button"] == ev["button"]
                        and prev[2].params["clicks"] < 3
                        and _near(prev[2].params["x"], prev[2].params["y"], down["x"], down["y"], opts.click_tolerance_px)
                        and float(down["t"]) - prev[1] <= opts.double_click_ms / 1000.0):
                    prev[2].params["clicks"] += 1
                    timeline[-1] = (prev[0], t, prev[2])
                else:
                    add(down["t"], t, new_action("click", x=down["x"], y=down["y"], button=ev["button"], clicks=1))
            else:
                add(down["t"], t, new_action(
                    "drag", x=down["x"], y=down["y"], x2=ev["x"], y2=ev["y"], button=ev["button"],
                    duration_ms=int(min(3000, max(150, held * 1000)))))
        elif kind == "scroll":
            flush_text()
            dx, dy = int(ev.get("dx", 0)), int(ev.get("dy", 0))
            horizontal = dx != 0 and dy == 0
            amount = dx if horizontal else dy
            if amount == 0:
                continue
            prev = timeline[-1] if timeline else None
            if (prev and prev[2].type == "scroll" and prev[2].params["horizontal"] == horizontal
                    and t - prev[1] < 0.4 and _near(prev[2].params["x"], prev[2].params["y"], ev["x"], ev["y"], 20)):
                prev[2].params["amount"] += amount
                timeline[-1] = (prev[0], t, prev[2])
            else:
                add(t, t, new_action("scroll", at_current=False, x=ev["x"], y=ev["y"], amount=amount,
                                     horizontal=horizontal))

        # ------------------------------------------------------------ keyboard
        elif kind == "key_up":
            mods.discard(ev.get("name", ""))
        elif kind == "key_down":
            name = ev.get("name", "")
            char = ev.get("char")
            if ev.get("ctl"):
                continue
            if privacy_on:
                privacy_keys += 1
                if name in MODIFIERS:
                    mods.add(name)
                continue
            if name in MODIFIERS:
                mods.add(name)
                continue
            combo_mods = mods & COMBO_MODIFIERS
            if combo_mods:
                flush_text()
                keys = [m for m in mods] + [name]
                add(t, t, new_action("hotkey", keys=format_combo(keys)))
            elif name == "space" or (isinstance(char, str) and len(char) == 1 and char.isprintable()):
                ch = " " if name == "space" else char
                if buf and t - buf_t1 > opts.text_gap_s:
                    flush_text()
                if not buf:
                    buf_t0 = t
                buf.append(ch)
                buf_t1 = t
            elif name == "backspace" and buf:
                buf.pop()
                buf_t1 = t
            else:
                flush_text()
                if "shift" in mods:
                    add(t, t, new_action("hotkey", keys=format_combo(["shift", name])))
                    continue
                prev = timeline[-1] if timeline else None
                if (prev and prev[2].type == "key_press" and prev[2].params["key"] == name
                        and t - prev[1] < 0.35 and prev[2].params["presses"] < 100):
                    prev[2].params["presses"] += 1
                    timeline[-1] = (prev[0], t, prev[2])
                else:
                    add(t, t, new_action("key_press", key=name, presses=1, interval_ms=50))

    flush_text()
    if privacy_on and privacy_keys:
        end = events[-1]["t"] if events else privacy_t
        add(privacy_t, end, new_action("prompt_type", prompt="Enter the hidden text (it was not recorded)",
                                       secret=True, press_enter=False))
    timeline.sort(key=lambda item: item[0])

    # ------------------------------------------------------------ waits
    actions: list[Action] = []
    prev_end: float | None = None
    for start, end, action in timeline:
        if prev_end is not None and opts.timing != "none":
            gap_ms = (start - prev_end) * 1000.0
            if gap_ms >= opts.min_wait_ms:
                if opts.timing == "compressed":
                    gap_ms = min(gap_ms * 0.5, 1500.0)
                wait_ms = int(min(gap_ms, opts.max_wait_ms))
                actions.append(new_action("wait", duration_ms=wait_ms))
        actions.append(action)
        prev_end = max(end, start)
    return actions


def total_distance(actions: list[Action]) -> float:
    """Utility for tests/UI: rough on-screen travel of a recording."""
    pts = [(a.params["x"], a.params["y"]) for a in actions if a.type in ("click", "drag", "hold")]
    return sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))
