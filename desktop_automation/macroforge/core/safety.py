"""Safety review ("pre-flight") of a macro.

MacroForge cannot *know* what a click will do, so these checks are heuristics
that flag patterns which commonly cause damage.  They are deliberately
conservative: a flagged macro is not blocked, the user is simply shown the
list and must confirm before it runs.  The real protections are the ones that
do not depend on guessing - the confirmation action, the countdown, the
always-visible indicator, the emergency stop and the time limits.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .keys import parse_combo
from .macro import Macro

DANGEROUS_HOTKEYS = {
    frozenset({"alt", "f4"}): "closes the active window (unsaved work may be lost)",
    frozenset({"ctrl", "alt", "delete"}): "opens the system security screen",
    frozenset({"ctrl", "shift", "delete"}): "can clear browsing data or delete items permanently",
    frozenset({"shift", "delete"}): "deletes items permanently, bypassing the recycle bin",
    frozenset({"win", "l"}): "locks the computer",
    frozenset({"win", "r"}): "opens the Run dialog (runs arbitrary commands)",
    frozenset({"win", "x"}): "opens the power-user menu (shutdown / admin tools)",
    frozenset({"ctrl", "shift", "esc"}): "opens the task manager",
}

DANGEROUS_TEXT = [
    (re.compile(r"\brm\s+-[a-z]*[rf]", re.I), "contains an 'rm -rf' style delete command"),
    (re.compile(r"\bdel\s+/[a-z]", re.I), "contains a Windows 'del /' delete command"),
    (re.compile(r"\b(rmdir|rd)\s+/s", re.I), "contains a recursive folder delete"),
    (re.compile(r"\bformat\s+[a-z]:", re.I), "contains a disk format command"),
    (re.compile(r"\b(shutdown|reboot|poweroff|halt)\b", re.I), "contains a shutdown/restart command"),
    (re.compile(r"\bdrop\s+(table|database|schema)\b", re.I), "contains an SQL DROP statement"),
    (re.compile(r"\b(truncate\s+table|delete\s+from)\b", re.I), "contains an SQL delete statement"),
    (re.compile(r"\bmkfs\b|\bdd\s+if=", re.I), "contains a disk-writing command"),
    (re.compile(r"\bsudo\b|\brunas\b", re.I), "contains a command that elevates privileges"),
    (re.compile(r"(curl|wget|iwr|irm)\b[^\n|]*\|\s*(sh|bash|iex|powershell)", re.I),
     "pipes a download straight into a shell"),
]

# Words in an action's text/note that hint at money, messages or irreversible operations.
SENSITIVE_WORDS = re.compile(
    r"\b(purchase|buy now|checkout|place order|pay now|payment|transfer|wire|send money|"
    r"delete account|permanently delete|empty (?:the )?(?:recycle )?(?:bin|trash)|send|submit|post)\b",
    re.I,
)


@dataclass
class RiskFinding:
    message: str
    index: int | None = None   # action index (None = whole macro)

    def __str__(self) -> str:
        return f"Action {self.index + 1}: {self.message}" if self.index is not None else self.message

    def to_dict(self) -> dict:
        return {"message": self.message, "index": self.index, "text": str(self)}


def scan_risks(macro: Macro) -> list[RiskFinding]:
    findings: list[RiskFinding] = []
    has_confirm = any(a.type == "confirm" and a.enabled for a in macro.actions)

    for i, a in enumerate(macro.actions):
        if not a.enabled:
            continue
        p = a.params
        if a.type == "launch_app":
            findings.append(RiskFinding(f"Starts a program: {str(p.get('command', ''))[:120]}", i))
        elif a.type == "open_url":
            findings.append(RiskFinding(f"Opens a website: {str(p.get('url', ''))[:120]}", i))
        elif a.type == "open_app":
            findings.append(RiskFinding(f"Opens an app or file: {str(p.get('app', ''))[:120]}", i))
        elif a.type == "hotkey":
            combo = frozenset(parse_combo(str(p.get("keys", ""))))
            for danger, why in DANGEROUS_HOTKEYS.items():
                if danger <= combo and len(combo) <= len(danger) + 1:
                    findings.append(RiskFinding(f"Shortcut {p.get('keys')} {why}.", i))
                    break
        elif a.type == "key_press" and str(p.get("key", "")).lower() in ("delete", "del") \
                and int(p.get("presses", 1) or 1) >= 10:
            findings.append(RiskFinding(f"Presses Delete {p.get('presses')} times in a row.", i))
        elif a.type == "type_text":
            text = str(p.get("text", ""))
            for pattern, why in DANGEROUS_TEXT:
                if pattern.search(text):
                    findings.append(RiskFinding(f"Typed text {why}.", i))
                    break

        if a.type in ("type_text", "notify", "comment") or a.note:
            haystack = " ".join(str(x) for x in (p.get("text", ""), p.get("message", ""), a.note))
            m = SENSITIVE_WORDS.search(haystack)
            if m and not has_confirm:
                findings.append(RiskFinding(
                    f"Mentions “{m.group(0)}” - add a 'Ask for confirmation' step before anything "
                    "that sends, buys or deletes.", i))

    r = macro.settings.repeat
    if r.mode == "infinite" and r.max_duration_s <= 0:
        findings.append(RiskFinding("Repeats until you stop it (no time limit)."))
    elif r.mode == "count" and r.count > 1000:
        findings.append(RiskFinding(f"Repeats {r.count:,} times."))
    clicks = sum(1 for a in macro.actions if a.enabled and a.type in ("click", "click_image"))
    if clicks and (r.mode != "count" or r.count > 100) and not has_confirm:
        findings.append(RiskFinding(
            "Clicks many times in a loop with no confirmation step - check the targets carefully."))
    return findings
