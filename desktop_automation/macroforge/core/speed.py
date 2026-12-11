"""Execution speed profiles.

Speed is a trade-off, and the profiles make it explicit:

=========  ==========================================================
fast       Cursor teleports, text is typed as fast as the OS accepts
           it, no pause between actions.  Only safe when every target
           is already on screen and the application reacts instantly
           (use the *wait* actions before anything that needs loading).
normal     Short smooth mouse moves and small pauses; works with most
           desktop applications.
precision  Slow, verified movement: after each move the real cursor
           position is read back and corrected, and the app gets time
           to settle.  Use for fragile or laggy applications.
=========  ==========================================================

What can safely be sped up: cursor travel time, typing interval, pauses that
only exist for human eyes, polling intervals.

What can **not** be sped up without losing reliability: waiting for an
application to *respond* (a window opening, a page loading).  That is what the
``wait_window`` / ``wait_image`` / ``wait_stable`` actions are for - they poll
as fast as the profile allows and return the moment the condition is true, so
they are both faster *and* safer than a fixed delay.
"""
from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class SpeedProfile:
    name: str
    label: str
    description: str
    move_ms: int            # default duration of a mouse move
    path: str               # default path shape: direct | ease | curve
    type_interval_ms: float  # pause between typed characters
    click_hold_ms: int      # how long a click's button stays down
    click_gap_ms: int       # gap between the clicks of a double/triple click
    key_gap_ms: int         # gap between the key presses of a shortcut
    action_delay_ms: int    # pause after every action
    poll_ms: int            # polling interval for the intelligent waits
    verify_position: bool   # read the cursor back after a move and correct it
    settle_ms: int          # pause after a move before the click


SPEED_PROFILES: dict[str, SpeedProfile] = {
    "fast": SpeedProfile(
        "fast", "Fast", "Instant cursor jumps, no pauses. For responsive apps.",
        move_ms=0, path="direct", type_interval_ms=0, click_hold_ms=10, click_gap_ms=30,
        key_gap_ms=5, action_delay_ms=0, poll_ms=25, verify_position=False, settle_ms=0,
    ),
    "normal": SpeedProfile(
        "normal", "Normal", "Smooth moves and short pauses. Works with most apps.",
        move_ms=220, path="ease", type_interval_ms=15, click_hold_ms=30, click_gap_ms=60,
        key_gap_ms=20, action_delay_ms=60, poll_ms=80, verify_position=False, settle_ms=20,
    ),
    "precision": SpeedProfile(
        "precision", "Precision", "Slow, verified movement. For fragile or laggy apps.",
        move_ms=600, path="curve", type_interval_ms=55, click_hold_ms=80, click_gap_ms=90,
        key_gap_ms=50, action_delay_ms=200, poll_ms=150, verify_position=True, settle_ms=80,
    ),
}


def effective_profile(mode: str, mouse_speed_pct: int = 100, typing_speed_pct: int = 100,
                      extra_delay_ms: int = 0) -> SpeedProfile:
    """Apply the user's global sliders on top of a speed mode."""
    base = SPEED_PROFILES.get(mode, SPEED_PROFILES["normal"])
    mouse = max(10, int(mouse_speed_pct)) / 100.0
    typing = max(10, int(typing_speed_pct)) / 100.0
    return replace(
        base,
        move_ms=int(round(base.move_ms / mouse)),
        type_interval_ms=base.type_interval_ms / typing,
        action_delay_ms=base.action_delay_ms + max(0, int(extra_delay_ms)),
    )
