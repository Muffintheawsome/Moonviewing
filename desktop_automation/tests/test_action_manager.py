import pytest

from macroforge.core.actions import compute_blocks, new_action as A
from macroforge.core.macro import Macro
from macroforge.editor import action_manager as am


def mk(*types):
    m = Macro(name="t")
    for t in types:
        m.actions.append(A(t, **({"title": "w"} if t in ("if_window",) else {})))
    return m


def kinds(m):
    return [a.type for a in m.actions]


def balanced(m):
    return not compute_blocks(kinds(m)).errors


def test_adding_an_opener_adds_its_closer():
    m = mk("wait")
    new = am.add_action(m, "if_window", 0)
    assert [a.type for a in new] == ["if_window", "end_if"]
    am.add_action(m, "repeat")
    assert kinds(m) == ["wait", "if_window", "end_if", "repeat", "end_repeat"] and balanced(m)


def test_insert_goes_after_the_selected_action():
    m = mk("wait", "wait")
    am.add_action(m, "click", 0)
    assert kinds(m) == ["wait", "click", "wait"]


def test_else_can_be_added_inside_an_if_only_once():
    m = mk("if_window", "wait", "end_if")
    am.add_action(m, "else", 1)
    assert kinds(m) == ["if_window", "wait", "else", "end_if"] and balanced(m)
    with pytest.raises(ValueError):
        am.add_action(m, "else", 1)
    with pytest.raises(ValueError):
        am.add_action(mk("wait"), "else", 0)
    with pytest.raises(ValueError):
        am.add_action(m, "end_if")
    with pytest.raises(ValueError):
        am.add_action(m, "no_such_action")


def test_deleting_a_block_marker_keeps_the_contents():
    m = mk("if_window", "click", "else", "wait", "end_if", "key_press")
    am.delete_action(m, 0)
    assert kinds(m) == ["click", "wait", "key_press"]
    m = mk("repeat", "click", "end_repeat")
    am.delete_action(m, 2)
    assert kinds(m) == ["click"]
    m = mk("if_window", "click", "else", "wait", "end_if")
    am.delete_action(m, 2)                       # only the else goes
    assert kinds(m) == ["if_window", "click", "wait", "end_if"] and balanced(m)


def test_moving_simple_actions_across_block_edges_stays_valid():
    m = mk("repeat", "click", "end_repeat", "wait")
    assert am.move_action(m, 3, -1) == 2         # wait moves inside, before end_repeat
    assert kinds(m) == ["repeat", "click", "wait", "end_repeat"] and balanced(m)
    assert am.move_action(m, 1, 1) == 2
    assert am.move_action(m, 0, -1) is None      # top of the list
    assert am.move_action(m, 3, 1) is None       # markers cannot be moved alone


def test_moving_a_block_moves_it_as_a_unit():
    m = mk("repeat", "click", "end_repeat", "wait", "key_press")
    assert am.move_action(m, 0, 1) == 1
    assert kinds(m) == ["wait", "repeat", "click", "end_repeat", "key_press"]
    assert am.move_action(m, 1, 1) == 2
    assert kinds(m) == ["wait", "key_press", "repeat", "click", "end_repeat"]
    assert am.move_action(m, 2, -1) == 1 and balanced(m)
    # a simple action hops over a whole block in one step
    m = mk("repeat", "click", "end_repeat", "wait")
    assert am.move_action(m, 3, -1) == 2         # lands inside first (before end), never splits the pair
    assert balanced(m)


def test_duplicate_block_and_action():
    m = mk("repeat", "click", "end_repeat")
    am.duplicate_action(m, 0)
    assert kinds(m) == ["repeat", "click", "end_repeat"] * 2 and balanced(m)
    assert len({a.id for a in m.actions}) == 6
    with pytest.raises(ValueError):
        am.duplicate_action(m, 2)
    m = mk("click")
    am.duplicate_action(m, 0)
    assert kinds(m) == ["click", "click"]


def test_move_to_for_drag_and_drop():
    m = mk("wait", "click", "key_press", "hotkey")
    assert am.move_to(m, 0, 3) == 3
    assert kinds(m) == ["click", "key_press", "hotkey", "wait"]
    assert am.move_to(m, 3, 0) == 0
    assert kinds(m) == ["wait", "click", "key_press", "hotkey"]


def test_update_action_reports_problems_and_applies_common_fields():
    m = mk("key_press")
    problems = am.update_action(m, 0, params={"key": "nonsense"}, note="n", delay_after_ms=250, confirm=True)
    assert problems and m.actions[0].note == "n" and m.actions[0].delay_after_ms == 250 and m.actions[0].confirm
    assert am.update_action(m, 0, params={"key": "enter"}, delay_after_ms=None, enabled=False) == []
    assert m.actions[0].delay_after_ms is None and m.actions[0].enabled is False


def test_describe_rows_have_indentation_and_problems():
    m = mk("repeat", "key_press", "end_repeat")
    m.actions[1].params["key"] = "zzz"
    rows = am.describe(m)
    assert [r["depth"] for r in rows] == [0, 1, 0]
    assert rows[1]["problems"] and not rows[0]["problems"]
    assert rows[0]["marker"] == "open" and rows[2]["marker"] == "close"
