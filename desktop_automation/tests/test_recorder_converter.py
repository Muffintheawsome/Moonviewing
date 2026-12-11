from macroforge.recorder.converter import ConvertOptions, events_to_actions
from macroforge.recorder.input_recorder import InputRecorder


def down(t, x, y, b="left"):
    return {"t": t, "type": "mouse_down", "x": x, "y": y, "button": b}


def up(t, x, y, b="left"):
    return {"t": t, "type": "mouse_up", "x": x, "y": y, "button": b}


def key(t, name, char=None, ctl=False):
    return {"t": t, "type": "key_down", "name": name, "char": char, "ctl": ctl}


def keyup(t, name):
    return {"t": t, "type": "key_up", "name": name}


def types(actions):
    return [a.type for a in actions]


def test_click_drag_and_long_press():
    acts = events_to_actions([
        down(0.0, 100, 100), up(0.05, 101, 100),                       # click
        down(2.0, 10, 10), up(2.6, 300, 200),                          # drag
        down(5.0, 50, 50, "right"), up(6.5, 50, 50, "right"),          # long press
    ])
    assert types(acts) == ["click", "wait", "drag", "wait", "hold"]
    assert acts[0].params["x"] == 100 and acts[0].params["button"] == "left"
    assert (acts[2].params["x2"], acts[2].params["y2"]) == (300, 200)
    assert acts[4].params["button"] == "right" and acts[4].params["hold_ms"] == 1500


def test_double_and_triple_click_are_merged():
    ev = []
    for i in range(3):
        ev += [down(i * 0.2, 5, 5), up(i * 0.2 + 0.05, 5, 5)]
    acts = events_to_actions(ev)
    assert types(acts) == ["click"] and acts[0].params["clicks"] == 3
    slow = events_to_actions([down(0, 5, 5), up(0.05, 5, 5), down(2, 5, 5), up(2.05, 5, 5)])
    assert types(slow) == ["click", "wait", "click"]


def test_typing_becomes_one_text_action_and_backspace_edits_it():
    ev = [key(0.0, "h", "h"), key(0.1, "e", "e"), key(0.2, "x", "x"), key(0.3, "backspace"),
          key(0.4, "y", "y"), key(0.5, "space"), key(0.6, "!", "!"), key(0.7, "enter")]
    acts = events_to_actions(ev)
    assert types(acts) == ["type_text", "key_press"]
    assert acts[0].params["text"] == "hey !" and acts[1].params["key"] == "enter"


def test_shortcuts_and_modified_keys():
    ev = [key(0, "ctrl"), key(0.05, "c", "c"), keyup(0.1, "c"), keyup(0.12, "ctrl"),
          key(1, "shift"), key(1.05, "tab"), keyup(1.1, "tab"), keyup(1.12, "shift"),
          key(2, "alt"), key(2.02, "ctrl"), key(2.05, "s", "s")]
    acts = events_to_actions(ev, ConvertOptions(timing="none"))
    assert [a.params.get("keys") for a in acts] == ["ctrl+c", "shift+tab", "ctrl+alt+s"]


def test_repeated_special_keys_are_merged():
    acts = events_to_actions([key(0, "tab"), key(0.1, "tab"), key(0.2, "tab")])
    assert types(acts) == ["key_press"] and acts[0].params["presses"] == 3


def test_control_shortcuts_are_never_recorded():
    ev = [key(0, "a", "a"), key(0.5, "ctrl"), key(0.55, "alt"), key(0.6, "s", "s", ctl=True),
          keyup(0.65, "s"), keyup(0.7, "alt"), keyup(0.72, "ctrl"), key(0.9, "b", "b")]
    acts = events_to_actions(ev, ConvertOptions(timing="none"))
    assert [a.params.get("text") for a in acts] == ["ab"]      # the shortcut leaves no trace at all


def test_privacy_mode_replaces_keystrokes_with_a_runtime_prompt():
    ev = [key(0, "u", "u"), {"t": 1, "type": "privacy", "on": True},
          key(1.1, "p", "p"), key(1.2, "a", "a"), key(1.3, "s", "s"), key(1.4, "s", "s"),
          {"t": 2, "type": "privacy", "on": False}, key(2.5, "enter")]
    acts = events_to_actions(ev, ConvertOptions(timing="none"))
    assert types(acts) == ["type_text", "prompt_type", "key_press"]
    assert "pass" not in str([a.params for a in acts]).lower()      # not a single typed character is kept
    assert acts[1].params["secret"] is True


def test_privacy_left_on_at_the_end_still_prompts():
    acts = events_to_actions([{"t": 0, "type": "privacy", "on": True}, key(1, "hidden")])
    assert types(acts) == ["prompt_type"]


def test_timing_modes():
    ev = [down(0, 1, 1), up(0.05, 1, 1), down(4.05, 9, 9), up(4.1, 9, 9)]
    exact = events_to_actions(ev, ConvertOptions(timing="exact"))
    assert exact[1].type == "wait" and exact[1].params["duration_ms"] == 4000
    assert events_to_actions(ev, ConvertOptions(timing="compressed"))[1].params["duration_ms"] == 1500
    assert types(events_to_actions(ev, ConvertOptions(timing="none"))) == ["click", "click"]
    assert events_to_actions(ev, ConvertOptions(max_wait_ms=1000))[1].params["duration_ms"] == 1000
    short = events_to_actions([down(0, 1, 1), up(0.05, 1, 1), down(0.2, 9, 9), up(0.25, 9, 9)])
    assert types(short) == ["click", "click"]          # a 150 ms gap is not worth a wait


def test_scroll_events_are_combined():
    ev = [{"t": 0, "type": "scroll", "x": 5, "y": 5, "dx": 0, "dy": -1},
          {"t": 0.1, "type": "scroll", "x": 5, "y": 5, "dx": 0, "dy": -1},
          {"t": 0.2, "type": "scroll", "x": 5, "y": 5, "dx": 0, "dy": -1}]
    acts = events_to_actions(ev)
    assert types(acts) == ["scroll"] and acts[0].params["amount"] == -3 and acts[0].params["at_current"] is False


def test_trailing_clicks_on_the_stop_button_are_trimmed():
    ev = [down(0, 1, 1), up(0.05, 1, 1), down(9.8, 500, 500), up(9.85, 500, 500)]
    acts = events_to_actions(ev, ConvertOptions(timing="none", stopped_at=10.0, trim_tail_s=0.5))
    assert types(acts) == ["click"]


def test_a_click_without_release_is_ignored_and_output_validates():
    from macroforge.core.macro import Macro
    from macroforge.core.validation import validate_macro
    ev = [down(0, 1, 1), up(0.05, 1, 1), down(1, 300, 300), key(2, "h", "h"), key(2.1, "i", "i"),
          key(3, "ctrl"), key(3.1, "a", "a")]
    m = Macro(name="rec")
    m.actions = events_to_actions(ev)
    assert validate_macro(m).ok


def test_recorder_state_machine_without_hardware():
    r = InputRecorder()
    assert r.state == "idle" and r.toggle_privacy() is False
    r.state = r.RECORDING                       # simulate start() without installing OS hooks
    r._t0 = 0
    r._append({"type": "mouse_down", "x": 1, "y": 1, "button": "left"})
    r.pause()
    r._append({"type": "mouse_up", "x": 1, "y": 1, "button": "left"})     # ignored while paused
    assert r.count == 1 and r.state == r.PAUSED
    r.resume()
    assert r.state == r.RECORDING
