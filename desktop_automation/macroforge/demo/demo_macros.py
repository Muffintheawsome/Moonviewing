"""Built-in demonstration macros (created on first start)."""
from __future__ import annotations

from ..core.actions import new_action as A
from ..core.macro import Macro
from ..core.script import EXAMPLES, parse_script

PAD_X, PAD_Y = 100, 100          # where the Test Pad window is placed (screen pixels)


def _p(dx: int, dy: int) -> dict:
    return {"x": PAD_X + dx, "y": PAD_Y + dy}


def testpad_demo(report: str | None = None) -> Macro:
    """Opens the harmless Test Pad, clicks, types, drags, scrolls, then closes it.

    ``report`` (optional) is a path the pad writes its counters to - the
    automated end-to-end test uses it to prove the input really arrived.
    """
    cmd = f"{{testpad}} --pos {PAD_X},{PAD_Y}" + (f' --report "{report}"' if report else "")
    m = Macro(name="Demo: Test Pad walkthrough",
              description="Opens MacroForge's harmless Test Pad window and uses every kind of mouse and keyboard "
                          "action on it. Nothing outside the pad is touched. Safe to run any time.")
    m.settings.speed_mode = "normal"
    m.actions = [
        A("comment", text="Starts the Test Pad (a harmless practice window) and waits for it to appear"),
        A("launch_app", command=cmd, wait_ms=300),
        A("wait_window", title="MacroForge Test Pad", state="exists", timeout_s=20),
        A("wait_stable", rx=PAD_X, ry=PAD_Y, rw=520, rh=360, stable_ms=300, timeout_s=5, on_timeout="continue"),
        A("comment", text="Click the text box and type"),
        A("click", **_p(170, 76)),
        A("type_text", text="Hello from MacroForge!"),
        A("comment", text="Repeat block: click the blue button three times"),
        A("repeat", count=3),
        A("click", **_p(420, 76)),
        A("end_repeat"),
        A("comment", text="Double-click and right-click"),
        A("click", clicks=2, **_p(420, 126)),
        A("click", button="right", **_p(420, 176)),
        A("comment", text="Drag the green handle to the right"),
        A("drag", x=PAD_X + 40, y=PAD_Y + 150, x2=PAD_X + 250, y2=PAD_Y + 150),
        A("comment", text="Scroll the wheel over the scroll area"),
        A("scroll", at_current=False, amount=-3, **_p(170, 334)),
        A("comment", text="Select everything in the text box and replace it"),
        A("click", **_p(170, 76)),
        A("hotkey", keys="ctrl+a"),
        A("type_text", text="Done!"),
        A("notify", message="Demo finished - closing the Test Pad", level="info"),
        A("click", **_p(440, 334)),
    ]
    return m


def conditional_demo() -> Macro:
    """Shows If / Else with a window check (no clicks, so it is safe anywhere)."""
    m = Macro(name="Demo: conditions and loops",
              description="Checks whether the Test Pad window exists and shows a notification either way. "
                          "Moves no mouse and types nothing.")
    m.actions = [
        A("if_window", title="MacroForge Test Pad", state="exists"),
        A("notify", message="The Test Pad is open", level="info"),
        A("else"),
        A("notify", message="The Test Pad is not open", level="warning"),
        A("end_if"),
        A("repeat", count=2),
        A("wait", duration_ms=300),
        A("notify", message="Loop pass", level="info"),
        A("end_repeat"),
    ]
    return m


EASY_EXAMPLES = ("Open Google", "Open my morning websites", "Google search", "Notepad: type a note",
                 "Calculator: 12 x 12")


def easy_macros() -> list[Macro]:
    """Starter macros written in MacroForge code (see core/script.py): open sites and apps, type, press keys."""
    out = []
    for ex in EXAMPLES:
        if ex.title in EASY_EXAMPLES:
            macro = parse_script(ex.code).macro
            macro.name = f"Easy: {ex.title}"
            macro.description = ex.about
            out.append(macro)
    return out


def sample_macros() -> list[Macro]:
    return [testpad_demo(), conditional_demo()] + easy_macros()
