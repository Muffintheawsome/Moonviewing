import json

import pytest

from macroforge.core.actions import ACTION_SPECS, Action, coerce_value, compute_blocks, new_action as A
from macroforge.core.keys import combo_problems, format_combo, normalize_key, parse_combo
from macroforge.core.macro import Macro
from macroforge.core.validation import action_param_problems, validate_macro


def macro_of(*actions, **settings):
    m = Macro(name="t")
    m.actions = list(actions)
    return m


def test_every_spec_round_trips_through_json():
    for t, spec in ACTION_SPECS.items():
        a = A(t)
        again = Action.from_dict(json.loads(json.dumps(a.to_dict())))
        assert again.type == t and again.params == a.params
        assert isinstance(a.summary(), str) and a.summary()


def test_macro_json_round_trip_preserves_everything():
    m = macro_of(A("click", x=5, y=6, clicks=2), A("type_text", text="héllo 🎉"), A("wait", duration_ms=10))
    m.settings.repeat.mode = "infinite"
    m.settings.repeat.max_duration_s = 30
    clone = Macro.from_dict(json.loads(m.to_json()))
    assert clone.to_dict() == m.to_dict()
    assert clone.content_hash() == m.content_hash()


def test_content_hash_ignores_name_but_not_behaviour():
    a, b = macro_of(A("click", x=1, y=1)), macro_of(A("click", x=1, y=1))
    b.name = "other"
    assert a.content_hash() == b.content_hash()
    b.actions[0].params["x"] = 2
    assert a.content_hash() != b.content_hash()


def test_valid_macro_has_no_errors():
    m = macro_of(A("move", x=10, y=10), A("click"), A("type_text", text="hi"), A("hotkey", keys="ctrl+s"))
    assert validate_macro(m).ok


@pytest.mark.parametrize("action,fragment", [
    (A("key_press", key="nonsense"), "Unknown key"),
    (A("hotkey", keys="ctrl+banana"), "Unknown key"),
    (A("type_text", text=""), "no text"),
    (A("wait", duration_ms=-5), "between"),
    (A("click", clicks=9), "between"),
    (A("move", x=150, y=10, unit="percent"), "between 0 and 100"),
    (A("wait_window", title="  "), "cannot be empty"),
    (A("wait_window", title="(", regex=True), "regular expression"),
    (A("click_image", image=""), "image"),
    (A("click_image", image="../evil.png"), "not valid"),
    (A("launch_app", command=""), "cannot be empty"),
    (A("drag", x=1, y=1, x2=1, y2=1), "same position"),
    (A("wait_image", image="a.png", rw=100, rh=0), "width and a height"),
])
def test_bad_parameters_are_rejected(action, fragment):
    problems = action_param_problems(action.type, action.params)
    assert any(fragment.lower() in p.lower() for p in problems), problems
    assert not validate_macro(macro_of(action)).ok


def test_unknown_action_type_is_an_error():
    m = macro_of(Action("explode", {}))
    assert not validate_macro(m).ok


def test_coerce_rejects_garbage():
    f = ACTION_SPECS["wait"].field("duration_ms")
    assert coerce_value(f, "250") == 250
    for bad in ("abc", None, True, float("nan"), 1.5):
        with pytest.raises(ValueError):
            coerce_value(f, bad)


def test_hand_edited_garbage_loads_but_fails_validation():
    m = Macro.from_dict({"name": "x", "actions": [{"type": "click", "params": {"x": "oops", "clicks": "two"}}]})
    assert not validate_macro(m).ok


def test_loader_limits():
    with pytest.raises(ValueError):
        Macro.from_dict({"actions": "nope"})
    with pytest.raises(ValueError):
        Macro.from_dict({"actions": [{"type": "wait"}] * 6000})
    with pytest.raises(ValueError):
        Macro.from_dict({"schema_version": 99, "actions": []})


def test_duplicate_action_ids_are_made_unique():
    m = Macro.from_dict({"actions": [{"id": "same", "type": "wait"}, {"id": "same", "type": "wait"}]})
    assert len({a.id for a in m.actions}) == 2


# ---------------------------------------------------------------- blocks
def test_blocks_balanced_and_nested():
    types = ["if_window", "repeat", "wait", "end_repeat", "else", "wait", "end_if"]
    bm = compute_blocks(types)
    assert not bm.errors
    assert bm.end_of[0] == 6 and bm.else_of[0] == 4 and bm.end_of[1] == 3
    assert bm.depth == [0, 1, 2, 1, 0, 1, 0]


@pytest.mark.parametrize("types", [
    ["if_window"], ["end_if"], ["repeat", "end_if"], ["else"], ["if_window", "else", "else", "end_if"],
    ["repeat", "if_image", "end_repeat", "end_if"], ["if_window", "else", "end_if", "else"],
])
def test_unbalanced_blocks_are_reported(types):
    assert compute_blocks(types).errors
    m = macro_of(*[A(t) if t not in ("if_window", "if_image") else A(t, title="x", image="a.png") for t in types])
    assert not validate_macro(m, asset_exists=lambda n: True).ok


def test_nesting_depth_limit():
    types = ["repeat"] * 9 + ["end_repeat"] * 9
    assert any("nested" in msg for _, msg in compute_blocks(types).errors)


# ---------------------------------------------------------------- repeat rules
def test_infinite_repeat_needs_a_limit_or_explicit_opt_in():
    m = macro_of(A("wait"))
    m.settings.repeat.mode = "infinite"
    assert not validate_macro(m).ok
    m.settings.repeat.max_duration_s = 60
    assert validate_macro(m).ok
    m.settings.repeat.max_duration_s = 0
    m.settings.repeat.allow_unbounded = True
    assert validate_macro(m).ok


def test_duration_mode_needs_a_duration():
    m = macro_of(A("wait"))
    m.settings.repeat.mode = "duration"
    assert not validate_macro(m).ok


def test_missing_image_asset_detected():
    m = macro_of(A("wait_image", image="gone.png"))
    assert not validate_macro(m, asset_exists=lambda n: False).ok
    assert validate_macro(m, asset_exists=lambda n: True).ok


# ---------------------------------------------------------------- keys
def test_key_helpers():
    assert normalize_key("Control") == "ctrl" and normalize_key("RETURN") == "enter" and normalize_key("A") == "a"
    assert parse_combo("Ctrl + Shift + S") == ["ctrl", "shift", "s"]
    assert parse_combo("ctrl++") == ["ctrl", "+"]
    assert format_combo(["s", "shift", "ctrl"]) == "ctrl+shift+s"
    assert combo_problems("ctrl+c") == []
    assert combo_problems("") and combo_problems("ctrl+zzz")
