import threading
import time

import pytest

from macroforge.core.actions import new_action as A
from macroforge.core.macro import Macro
from macroforge.core.mouse_controller import plan_path
from macroforge.utils.screens import CoordinateError, Monitor, resolve_point
from conftest import wait_for


def macro_of(*actions, name="t"):
    m = Macro(name=name)
    m.actions = list(actions)
    return m


# ---------------------------------------------------------------- basic input
def test_mouse_and_keyboard_sequence(rig):
    st = rig.run(macro_of(
        A("move", x=100, y=120), A("click", x=300, y=400, button="right", clicks=2),
        A("type_text", text="Héllo\nworld"), A("hotkey", keys="ctrl+shift+s"),
        A("key_press", key="tab", presses=2), A("scroll", amount=5, at_current=True)))
    assert st["state"] == "finished"
    ev = rig.backend.events
    assert ev[0] == ("move", 100, 120)
    assert ("move", 300, 400) in ev
    assert ev.count(("down", "right")) == 2 and ev.count(("up", "right")) == 2
    assert rig.backend.typed_text() == "Hélloworld"           # newline became an Enter key press
    assert ("key_down", "enter") in ev
    i = ev.index(("key_down", "ctrl"))
    assert ev[i:i + 6] == [("key_down", "ctrl"), ("key_down", "shift"), ("key_down", "s"),
                           ("key_up", "s"), ("key_up", "shift"), ("key_up", "ctrl")]
    assert ev.count(("key_down", "tab")) == 2
    assert ("scroll", 5) in ev


def test_drag_hold_and_button_state(rig):
    rig.run(macro_of(A("drag", x=10, y=10, x2=200, y2=250), A("hold", at_current=True, hold_ms=10, button="middle"),
                     A("mouse_down", at_current=True), A("mouse_up", at_current=True)))
    names = rig.backend.names()
    assert names.index("down") < names.index("up")
    assert rig.backend.events[-2:] == [("down", "left"), ("up", "left")]
    assert ("move", 200, 250) in rig.backend.events


def test_scroll_is_chunked(rig):
    rig.run(macro_of(A("scroll", amount=25, at_current=True)))
    assert [e for e in rig.backend.events if e[0] == "scroll"] == [("scroll", 10), ("scroll", 10), ("scroll", 5)]


def test_percent_and_monitor_coordinates(make_rig):
    r = make_rig()
    r.monitors = [Monitor(1, 0, 0, 1920, 1080, True), Monitor(2, -1280, 0, 1280, 1024)]
    r.run(macro_of(A("move", x=50, y=50, unit="percent"), A("move", x=10, y=20, monitor=2),
                   A("move", x=0, y=0, unit="percent", monitor=2)))
    moves = [e for e in r.backend.events if e[0] == "move"]
    assert moves[0] == ("move", round((1920 + 1280 - 1) * 0.5) - 1280, 512 + 0) or moves[0][1:] == (960 - 640, 540)
    assert moves[1] == ("move", -1270, 20)
    assert moves[2] == ("move", -1280, 0)


def test_resolve_point_errors():
    mons = [Monitor(1, 0, 0, 100, 100, True)]
    with pytest.raises(CoordinateError):
        resolve_point(500, 5, 0, "px", mons)
    with pytest.raises(CoordinateError):
        resolve_point(5, 5, 3, "px", mons)
    assert resolve_point(100, 100, 0, "percent", mons) == (99, 99)


def test_out_of_screen_target_fails_cleanly(rig):
    st = rig.run(macro_of(A("click", x=30000, y=5)))
    assert st["state"] == "failed" and "outside the screen" in st["message"]
    assert "down" not in rig.backend.names()


def test_path_planning_ends_exactly_and_is_monotonic():
    for kind in ("direct", "ease", "curve"):
        pts = plan_path((0, 0), (400, 300), 50, kind)
        assert pts[-1] == (400, 300) and len(pts) == 50
    xs = [p[0] for p in plan_path((0, 0), (400, 300), 50, "ease")]
    assert xs == sorted(xs)
    assert plan_path((5, 5), (5, 5), 30, "curve") == [(5, 5)]
    assert plan_path((0, 0), (9, 9), 0, "direct") == [(9, 9)]


def test_normal_mode_moves_smoothly(rig):
    rig.run(macro_of(A("move", x=1000, y=500)), speed_mode="normal")
    moves = [e for e in rig.backend.events if e[0] == "move"]
    assert len(moves) > 10 and moves[-1] == ("move", 1000, 500)


def test_precision_mode_detects_a_cursor_that_will_not_move(rig):
    rig.backend.move_to = lambda x, y: rig.backend.events.append(("move", x, y))   # position never changes
    st = rig.run(macro_of(A("move", x=700, y=700, duration_ms=0)), speed_mode="precision")
    assert st["state"] == "failed" and "could not be placed" in st["message"]


# ---------------------------------------------------------------- flow control
def test_if_else_branches(rig):
    m = macro_of(A("if_window", title="Notepad", state="exists"), A("type_text", text="A"),
                 A("else"), A("type_text", text="B"), A("end_if"), A("type_text", text="C"))
    rig.windows.fake_titles = ["Untitled - Notepad"]
    rig.run(m)
    assert rig.backend.typed_text() == "AC"
    rig.backend.events.clear()
    rig.windows.fake_titles = []
    rig.run(m)
    assert rig.backend.typed_text() == "BC"


def test_if_without_else_and_nested_repeat(rig):
    m = macro_of(A("repeat", count=2), A("repeat", count=3), A("type_text", text="x"), A("end_repeat"),
                 A("type_text", text="-"), A("end_repeat"),
                 A("if_window", title="Nope", state="exists"), A("type_text", text="NO"), A("end_if"),
                 A("type_text", text="."))
    rig.run(m)
    assert rig.backend.typed_text() == "xxx-xxx-."


def test_disabled_actions_and_blocks_are_skipped(rig):
    skip = A("type_text", text="SKIP")
    skip.enabled = False
    rep = A("repeat", count=2)
    rep.enabled = False
    rig.run(macro_of(skip, rep, A("type_text", text="IN"), A("end_repeat"), A("type_text", text="ok")))
    assert rig.backend.typed_text() == "ok"


def test_repeat_zero_skips_block(rig):
    rig.run(macro_of(A("repeat", count=0), A("type_text", text="no"), A("end_repeat"), A("type_text", text="y")))
    assert rig.backend.typed_text() == "y"


def test_stop_action_is_a_clean_stop(rig):
    st = rig.run(macro_of(A("type_text", text="a"), A("stop", reason="enough"), A("type_text", text="b")))
    assert st["state"] == "stopped" and "enough" in st["message"]
    assert rig.backend.typed_text() == "a"


def test_wait_window_success_and_timeout_policies(rig):
    rig.windows.fake_titles = ["My App"]
    assert rig.run(macro_of(A("wait_window", title="my app", timeout_s=1)))["state"] == "finished"
    st = rig.run(macro_of(A("wait_window", title="missing", timeout_s=0.2), A("type_text", text="x")))
    assert st["state"] == "failed" and "Timed out" in st["message"] and rig.backend.typed_text() == ""
    st = rig.run(macro_of(A("wait_window", title="missing", timeout_s=0.2, on_timeout="continue"),
                          A("type_text", text="x")))
    assert st["state"] == "finished" and rig.backend.typed_text() == "x"


def test_wait_window_returns_as_soon_as_the_window_appears(rig):
    threading.Timer(0.3, lambda: rig.windows.fake_titles.append("Loaded App")).start()
    t0 = time.monotonic()
    st = rig.run(macro_of(A("wait_window", title="Loaded", timeout_s=5)))
    assert st["state"] == "finished" and 0.25 < time.monotonic() - t0 < 2.0


def test_on_error_continue_skips_the_failing_action(rig):
    m = macro_of(A("wait_window", title="never", timeout_s=0.1), A("type_text", text="after"))
    m.settings.on_error = "continue"
    st = rig.run(m)
    assert st["state"] == "finished" and rig.backend.typed_text() == "after"
    assert any("Skipped after error" in x for x in rig.log_messages())


def test_notify_and_comment(rig):
    seen = []
    rig.prompts.subscribe(lambda ev, p: seen.append((ev, p)) if ev == "notify" else None)
    rig.run(macro_of(A("comment", text="hi"), A("notify", message="hello", level="warning")))
    assert any(p["message"] == "hello" and p["level"] == "warning" for ev, p in seen)


# ---------------------------------------------------------------- repeats
def test_repeat_count(rig):
    m = macro_of(A("type_text", text="x"))
    m.settings.repeat.count = 4
    st = rig.run(m)
    assert rig.backend.typed_text() == "xxxx" and st["completed"] == 4


def test_override_repeat_and_delay_between(rig):
    from macroforge.core.macro import RepeatSettings
    m = macro_of(A("type_text", text="x"))
    t0 = time.monotonic()
    rig.run(m, repeat=RepeatSettings(mode="count", count=3, delay_between_s=0.1))
    assert rig.backend.typed_text() == "xxx" and time.monotonic() - t0 >= 0.19


def test_duration_limit_ends_an_infinite_macro_as_finished(rig):
    m = macro_of(A("type_text", text="x"), A("wait", duration_ms=20))
    m.settings.repeat.mode = "infinite"
    m.settings.repeat.max_duration_s = 1
    t0 = time.monotonic()
    st = rig.run(m, timeout=5)
    assert st["state"] == "finished" and "maximum duration" in st["message"]
    assert 0.9 < time.monotonic() - t0 < 2.5


def test_infinite_without_limit_is_refused(rig):
    m = macro_of(A("wait"))
    m.settings.repeat.mode = "infinite"
    r = rig.start(m)
    assert not r.ok and "maximum duration" in r.message


def test_hard_cap_stops_runaway_runs(rig):
    rig.config.max_run_hours = 0.01          # 36 seconds is too long for a test, so shrink further
    m = macro_of(A("wait", duration_ms=5000))
    r = rig.start(m)
    rig.manager._control._hard_cap_s = 0.3     # tighten the cap on the live run
    assert rig.manager.wait(5)
    st = rig.manager.status()
    assert st["state"] == "stopped" and "safety time limit" in st["message"]


# ---------------------------------------------------------------- stop / pause
def _wait_until_waiting(rig):
    assert wait_for(lambda: rig.manager.status()["current_action"].startswith("Wait") and
                    rig.manager.status()["state"] == "running")


def test_stop_releases_held_keys_and_buttons_immediately(rig):
    rig.start(macro_of(A("mouse_down", at_current=True), A("key_down", key="shift"), A("wait", duration_ms=30000)))
    _wait_until_waiting(rig)
    t0 = time.monotonic()
    assert rig.manager.stop()
    assert rig.manager.wait(3)
    assert time.monotonic() - t0 < 1.0                 # stop is not delayed by the 30 s wait
    st = rig.manager.status()
    assert st["state"] == "stopped"
    assert ("up", "left") in rig.backend.events and ("key_up", "shift") in rig.backend.events


def test_no_input_is_sent_after_stop(make_rig):
    rig = make_rig(call_delay=0.003)
    rig.start(macro_of(A("type_text", text="z" * 2000, interval_ms=0)))
    assert wait_for(lambda: len(rig.backend.events) > 20)
    rig.manager.stop()
    assert rig.manager.wait(3)
    n = len(rig.backend.events)
    time.sleep(0.3)
    assert len(rig.backend.events) == n and n < 2000
    assert rig.manager.status()["state"] == "stopped"


def test_pause_halts_input_and_resume_continues(make_rig):
    rig = make_rig(call_delay=0.002)
    rig.start(macro_of(A("type_text", text="a" * 300, interval_ms=0)))
    assert wait_for(lambda: len(rig.backend.events) > 10)
    assert rig.manager.pause()
    assert rig.manager.status()["state"] == "paused"
    time.sleep(0.15)
    frozen = len(rig.backend.events)
    time.sleep(0.3)
    assert len(rig.backend.events) == frozen
    assert rig.manager.resume()
    assert rig.manager.wait(10)
    assert rig.backend.typed_text() == "a" * 300 and rig.manager.status()["state"] == "finished"


def test_stop_while_paused(rig):
    rig.start(macro_of(A("wait", duration_ms=30000)))
    _wait_until_waiting(rig)
    rig.manager.pause()
    time.sleep(0.1)
    rig.manager.stop()
    assert rig.manager.wait(3) and rig.manager.status()["state"] == "stopped"


def test_only_one_macro_runs_at_a_time(rig):
    first = rig.start(macro_of(A("wait", duration_ms=30000), name="first"))
    assert first.ok
    second = rig.start(macro_of(A("type_text", text="x")))
    assert not second.ok and "already running" in second.message
    rig.manager.stop()
    rig.manager.wait(3)
    assert rig.start(macro_of(A("type_text", text="x"))).ok
    rig.manager.wait(3)


def test_stop_with_nothing_running_is_harmless(rig):
    assert rig.manager.stop() is False and rig.manager.pause() is False and rig.manager.resume() is False


def test_edits_after_start_do_not_change_a_running_macro(rig):
    m = macro_of(A("wait", duration_ms=300), A("type_text", text="orig"))
    rig.start(m)
    m.actions[1].params["text"] = "changed"
    rig.manager.wait(5)
    assert rig.backend.typed_text() == "orig"


def test_user_interference_pauses_the_run(make_rig):
    rig = make_rig()
    rig.config.abort_on_user_mouse = True
    rig.start(macro_of(A("move", x=100, y=100), A("wait", duration_ms=100), A("click", x=300, y=300)))
    assert wait_for(lambda: ("move", 100, 100) in rig.backend.events)
    rig.backend.pos = (900, 900)                       # "someone" grabs the mouse
    assert wait_for(lambda: rig.manager.status()["state"] == "paused")
    assert "down" not in rig.backend.names()
    rig.manager.resume()
    assert rig.manager.wait(5) and ("down", "left") in rig.backend.events


# ---------------------------------------------------------------- safety
def test_confirm_action_declined_stops_the_macro(rig):
    rig.prompts.auto_confirm = False
    st = rig.run(macro_of(A("type_text", text="a"), A("confirm", message="Send it?"), A("type_text", text="b")))
    assert st["state"] == "stopped" and rig.backend.typed_text() == "a"


def test_confirm_flag_on_an_action(rig):
    rig.prompts.auto_confirm = False
    risky = A("type_text", text="danger")
    risky.confirm = True
    st = rig.run(macro_of(risky))
    assert st["state"] == "stopped" and rig.backend.typed_text() == ""


def test_confirmation_without_any_interface_is_declined_not_assumed_yes(rig):
    rig.prompts.auto_confirm = None            # no UI attached
    st = rig.run(macro_of(A("confirm", message="ok?"), A("type_text", text="x")))
    assert st["state"] == "stopped" and rig.backend.typed_text() == ""


def test_stop_cancels_a_pending_question(rig):
    rig.prompts.auto_confirm = None
    rig.prompts.subscribe(lambda ev, p: None)  # a UI that never answers
    rig.start(macro_of(A("confirm", message="ok?", timeout_s=60)))
    assert wait_for(lambda: rig.prompts.pending())
    rig.manager.stop()
    assert rig.manager.wait(3) and rig.manager.status()["state"] == "stopped"


def test_prompt_type_types_secret_text_but_never_logs_it(rig):
    def answer(ev, req):
        if ev == "prompt":
            rig.prompts.answer(req.id, "s3cret-Passw0rd")
    rig.prompts.subscribe(answer)
    rig.run(macro_of(A("prompt_type", prompt="password?", press_enter=True)))
    assert rig.backend.typed_text() == "s3cret-Passw0rd"
    assert ("key_down", "enter") in rig.backend.events
    assert not any("s3cret" in str(e) for e in rig.manager.events_since(0))


def test_risky_macro_needs_preflight_approval(rig):
    risky = macro_of(A("hotkey", keys="alt+f4"))
    rig.prompts.auto_confirm = False
    r = rig.start(risky, skip_preflight=False)
    assert r.ok
    rig.manager.wait(5)
    assert rig.manager.status()["state"] == "stopped" and "key_down" not in rig.backend.names()
    rig.prompts.auto_confirm = True
    rig.start(risky, skip_preflight=False)
    rig.manager.wait(5)
    assert ("key_down", "alt") in rig.backend.events


def test_trusting_a_macro_skips_the_review_next_time(rig):
    risky = macro_of(A("hotkey", keys="alt+f4"))
    rig.macros.trust(risky)
    rig.prompts.auto_confirm = False        # would block if it were asked
    rig.start(risky, skip_preflight=False)
    rig.manager.wait(5)
    assert ("key_down", "alt") in rig.backend.events


def test_remote_runs_get_at_least_a_3_second_countdown(rig):
    r = rig.start(macro_of(A("type_text", text="x")), source="remote", remote_addr="192.168.1.9")
    assert wait_for(lambda: rig.manager.status()["state"] == "countdown", 2)
    assert rig.manager.status()["countdown"] == 3
    rig.manager.stop()
    rig.manager.wait(5)
    assert rig.backend.typed_text() == ""


def test_countdown_can_be_cancelled(rig):
    rig.config.start_countdown_s = 5
    rig.start(macro_of(A("type_text", text="x")))
    assert wait_for(lambda: rig.manager.status()["state"] == "countdown", 2)
    rig.manager.stop()
    assert rig.manager.wait(3)
    assert rig.backend.events == [] and rig.manager.status()["state"] == "stopped"


# ---------------------------------------------------------------- dry run
def test_dry_run_touches_nothing_real(rig):
    m = macro_of(A("launch_app", command="{testpad}"), A("wait_window", title="x", timeout_s=30),
                 A("click_image", image="a.png"), A("prompt_type"), A("confirm"),
                 A("if_window", title="y"), A("click", x=5, y=5), A("end_if"), A("type_text", text="zzz"))
    rig.prompts.auto_confirm = None
    from PIL import Image
    rig.macros.save(m)
    rig.macros.add_asset(m.id, Image.new("RGB", (8, 8), "red"), "a.png")
    st = rig.run(m, dry_run=True)
    assert st["state"] == "finished" and st["dry_run"]
    assert rig.backend.events == []        # the real backend was never used
    assert any("dry run" in x for x in rig.log_messages())


def test_dry_run_is_fast_even_for_long_waits(rig):
    t0 = time.monotonic()
    rig.run(macro_of(A("wait", duration_ms=60000), A("type_text", text="x" * 200, interval_ms=100)), dry_run=True)
    assert time.monotonic() - t0 < 2


def test_events_and_status_report_progress(rig):
    rig.run(macro_of(A("wait", duration_ms=5), A("wait", duration_ms=5), A("wait", duration_ms=5)))
    s = rig.manager.status()
    assert s["completed"] == 3 and s["progress"] == 1.0
    assert [e["kind"] for e in rig.manager.events_since(0)].count("action") == 3
    last = rig.manager.events_since(0)[-1]["seq"]
    assert rig.manager.events_since(last) == []


def test_validation_blocks_start_with_a_clear_message(rig):
    r = rig.start(macro_of(A("key_press", key="bogus")))
    assert not r.ok and "Unknown key" in r.message and r.issues
    assert not rig.start(Macro(name="empty")).ok
