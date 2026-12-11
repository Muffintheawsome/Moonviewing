"""Editing operations on a macro's action list (no GUI code).

Both the desktop editor and the phone app call these functions, so the rules
for ``if``/``else``/``repeat`` blocks exist in exactly one place:

* adding an *opener* (If / Repeat) also adds its closing marker,
* deleting any marker of a block removes the block's markers but keeps the
  actions inside,
* moving an opener moves its whole block, markers in the middle/end cannot be
  moved on their own,
* every structural change is checked and rolled back if it would unbalance the
  blocks.
"""
from __future__ import annotations

from ..core.actions import ACTION_SPECS, Action, compute_blocks, new_action
from ..core.macro import Macro
from ..core.validation import action_param_problems

CLOSERS = {"if": "end_if", "repeat": "end_repeat"}


def _structure_ok(actions: list[Action]) -> bool:
    return not compute_blocks([a.type for a in actions]).errors


def add_action(macro: Macro, action_type: str, index: int | None = None, params: dict | None = None) -> list[Action]:
    """Insert a new action *after* ``index`` (or at the end).  Returns what was inserted."""
    if action_type not in ACTION_SPECS:
        raise ValueError(f"Unknown action type '{action_type}'.")
    spec = ACTION_SPECS[action_type]
    if spec.block in ("middle", "close"):
        return _add_marker(macro, action_type, index)
    new = [new_action(action_type, **(params or {}))]
    if spec.block == "open":
        new.append(new_action(CLOSERS[spec.family]))
    pos = len(macro.actions) if index is None or index < 0 else min(index + 1, len(macro.actions))
    macro.actions[pos:pos] = new
    return new


def _add_marker(macro: Macro, action_type: str, index: int | None) -> list[Action]:
    """'Else' can be added inside an If block that has none; closers are added with their openers."""
    if action_type != "else":
        raise ValueError("'End' markers are added automatically together with their 'If' / 'Repeat'.")
    types = [a.type for a in macro.actions]
    bm = compute_blocks(types)
    # find the innermost If that contains the insertion point and has no Else yet
    pos = len(macro.actions) if index is None or index < 0 else min(index + 1, len(macro.actions))
    best = None
    for opener, end in bm.end_of.items():
        if types[opener] in ("if_window", "if_image") and opener not in bm.else_of and opener < pos <= end:
            if best is None or opener > best:
                best = opener
    if best is None:
        raise ValueError("Place the cursor inside an 'If' block that has no 'Else' yet.")
    new = new_action("else")
    macro.actions.insert(pos, new)
    return [new]


def delete_action(macro: Macro, index: int) -> int:
    """Delete an action; returns how many actions were removed."""
    acts = macro.actions
    spec = acts[index].spec
    if spec is None or not spec.block:
        del acts[index]
        return 1
    bm = compute_blocks([a.type for a in acts])
    if spec.block == "middle":
        del acts[index]
        return 1
    opener = index if spec.block == "open" else bm.opener_of.get(index, index)
    marks = {opener, bm.end_of.get(opener, opener), bm.else_of.get(opener, opener)}
    for i in sorted(marks, reverse=True):
        if 0 <= i < len(acts) and ACTION_SPECS.get(acts[i].type) and ACTION_SPECS[acts[i].type].block:
            del acts[i]
    return len(marks)


def duplicate_action(macro: Macro, index: int) -> list[Action]:
    acts = macro.actions
    spec = acts[index].spec
    if spec is not None and spec.block in ("middle", "close"):
        raise ValueError("Duplicate the whole 'If' / 'Repeat' block instead.")
    end = compute_blocks([a.type for a in acts]).end_of.get(index, index) if spec and spec.block == "open" else index
    copies = [a.clone() for a in acts[index:end + 1]]
    acts[end + 1:end + 1] = copies
    return copies


def move_action(macro: Macro, index: int, delta: int) -> int | None:
    """Move an action (or a whole block) one step up (-1) or down (+1).

    Returns the new index, or ``None`` if the move is not possible.
    """
    acts = macro.actions
    types = [a.type for a in acts]
    bm = compute_blocks(types)
    spec = acts[index].spec
    if spec is not None and spec.block in ("middle", "close"):
        return None
    is_block = spec is not None and spec.block == "open"
    start = index
    end = bm.end_of.get(index, index) if is_block else index
    # A simple action swaps with the single row next to it (so it can step into/out of a block one row
    # at a time).  A whole block swaps with the neighbouring *unit*: it hops over a sibling block.
    if delta < 0:
        if start == 0:
            return None
        prev = start - 1
        pspec = ACTION_SPECS.get(types[prev])
        new_start = bm.opener_of.get(prev, prev) if is_block and pspec is not None and pspec.block == "close" else prev
    else:
        if end >= len(acts) - 1:
            return None
        nxt = end + 1
        nspec = ACTION_SPECS.get(types[nxt])
        next_end = bm.end_of.get(nxt, nxt) if is_block and nspec is not None and nspec.block == "open" else nxt
        new_start = start + (next_end - nxt + 1)
    unit = acts[start:end + 1]
    backup = list(acts)
    del acts[start:end + 1]
    acts[new_start:new_start] = unit
    if not _structure_ok(acts):
        acts[:] = backup
        return None
    return new_start


def move_to(macro: Macro, from_index: int, to_index: int) -> int | None:
    """Drag-and-drop: move one action/block so it ends up at ``to_index``."""
    pos = from_index
    guard = 0
    while pos is not None and pos != to_index and guard < len(macro.actions) * 2:
        step = -1 if to_index < pos else 1
        new = move_action(macro, pos, step)
        if new is None:
            return pos if pos != from_index else None
        pos = new
        guard += 1
    return pos


def update_action(macro: Macro, index: int, *, params: dict | None = None, note: str | None = None,
                  delay_after_ms: int | None | str = "keep", confirm: bool | None = None,
                  enabled: bool | None = None) -> list[str]:
    """Change an action.  Returns problems with its parameters (empty = fine)."""
    a = macro.actions[index]
    if params:
        a.params.update(params)
    if note is not None:
        a.note = note[:500]
    if delay_after_ms != "keep":
        a.delay_after_ms = delay_after_ms
    if confirm is not None:
        a.confirm = bool(confirm)
    if enabled is not None:
        a.enabled = bool(enabled)
    return action_param_problems(a.type, a.params)


def describe(macro: Macro) -> list[dict]:
    """Rows for list displays: indentation, icon, summary and parameter problems."""
    bm = compute_blocks([a.type for a in macro.actions])
    rows = []
    for i, a in enumerate(macro.actions):
        spec = a.spec
        problems = action_param_problems(a.type, a.params) if spec else [f"Unknown action '{a.type}'."]
        rows.append({
            "index": i, "id": a.id, "type": a.type, "icon": spec.icon if spec else "❓",
            "label": spec.label if spec else a.type, "summary": a.summary(), "depth": bm.depth[i],
            "enabled": a.enabled, "note": a.note, "confirm": a.confirm,
            "marker": spec.block if spec else "", "risk": spec.risk if spec else "normal",
            "problems": problems,
        })
    return rows
