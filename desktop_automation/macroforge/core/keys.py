"""Keyboard key names.

PyAutoGUI cannot even be *imported* without a display on Linux, so the list
of valid key names is mirrored here.  This lets macros be validated (and the
editor/phone UI offer completions) on any machine, headless or not.
"""
from __future__ import annotations

import re

_SPECIAL = """
accept add alt altleft altright apps backspace browserback browserfavorites browserforward
browserhome browserrefresh browsersearch browserstop capslock clear convert ctrl ctrlleft
ctrlright decimal del delete divide down end enter esc escape execute final fn hanguel hangul
hanja help home insert junja kana kanji launchapp1 launchapp2 launchmail launchmediaselect left
modechange multiply nexttrack nonconvert numlock pagedown pageup pause pgdn pgup playpause
prevtrack print printscreen prntscrn prtsc prtscr return right scrolllock select separator
shift shiftleft shiftright sleep space stop subtract tab up volumedown volumemute volumeup win
winleft winright yen command option optionleft optionright
""".split()

KEY_NAMES: tuple[str, ...] = tuple(
    sorted(
        set(_SPECIAL)
        | {f"f{i}" for i in range(1, 25)}
        | {f"num{i}" for i in range(10)}
    )
)

_ALIASES = {
    "control": "ctrl", "ctl": "ctrl", "return": "enter", "escape": "esc", "del": "delete",
    "windows": "win", "super": "win", "meta": "win", "cmd": "command",
    "pgup": "pageup", "pgdn": "pagedown", "spacebar": "space", "plus": "+", "minus": "-",
}

MODIFIERS = ("ctrl", "alt", "shift", "win", "command")
_MOD_ORDER = {"ctrl": 0, "alt": 1, "shift": 2, "win": 3, "command": 3}


def normalize_key(name: str) -> str:
    """Lower-case a key name and map common aliases to PyAutoGUI's names."""
    if not isinstance(name, str):
        return ""
    stripped = name.strip()
    if len(stripped) == 1:
        # single characters keep their case-insensitive form except symbols
        return stripped.lower() if stripped.isalpha() else stripped
    low = stripped.lower()
    return _ALIASES.get(low, low)


def is_valid_key(name: str) -> bool:
    n = normalize_key(name)
    return bool(n) and (len(n) == 1 or n in KEY_NAMES)


_COMBO_SPLIT = re.compile(r"\s*\+\s*")


def parse_combo(text: str) -> list[str]:
    """Split ``"ctrl+shift+s"`` into ``["ctrl", "shift", "s"]``.

    A trailing ``+`` means the plus key itself (``"ctrl++"``).
    """
    if not isinstance(text, str) or not text.strip():
        return []
    raw = text.strip()
    parts = _COMBO_SPLIT.split(raw)
    if raw.endswith("+"):
        parts = [p for p in _COMBO_SPLIT.split(raw[:-1].rstrip("+")) if p] + ["+"]
    return [normalize_key(p) for p in parts if p != ""]


def combo_problems(text: str) -> list[str]:
    """Human-readable problems with a combo string (empty list = valid)."""
    keys = parse_combo(text)
    if not keys:
        return ["No keys given."]
    bad = [k for k in keys if not is_valid_key(k)]
    if bad:
        return [f"Unknown key name(s): {', '.join(bad)}."]
    if len(keys) > 6:
        return ["A shortcut can have at most 6 keys."]
    return []


def format_combo(keys: list[str]) -> str:
    mods = sorted((k for k in keys if k in _MOD_ORDER), key=lambda k: _MOD_ORDER[k])
    rest = [k for k in keys if k not in _MOD_ORDER]
    return "+".join(mods + rest)
