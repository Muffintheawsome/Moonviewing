"""MacroForge code: the plain-text macro format people can paste in and copy out."""
from __future__ import annotations

import random
import re
import time
from pathlib import Path

import pytest

from macroforge.core.actions import ACTION_SPECS, new_action
from macroforge.core.macro import Macro
from macroforge.core.script import (
    COMMANDS, EXAMPLES, MAX_LINE_CHARS, ParsedScript, ScriptError, help_text, macro_to_script,
    parse_duration_ms, parse_point, parse_script)
from macroforge.core.validation import validate_macro
from macroforge.demo.demo_macros import easy_macros, sample_macros


def one(line: str):
    """Parse a single line and return its only action."""
    r = parse_script(line)
    assert r.ok, [str(p) for p in r.problems]
    assert len(r.macro.actions) == 1, [a.type for a in r.macro.actions]
    return r.macro.actions[0]


def signature(macro: Macro):
    return [(a.type, a.params, a.enabled, a.note, a.delay_after_ms, a.confirm) for a in macro.actions]


# ---------------------------------------------------------------- the built-in help can never go stale
@pytest.mark.parametrize("example", EXAMPLES, ids=[e.title for e in EXAMPLES])
def test_every_example_is_valid_code(example):
    r = parse_script(example.code)
    assert r.ok, [str(p) for p in r.problems]
    assert r.macro.actions
    assert validate_macro(r.macro).ok


def test_every_cheat_sheet_snippet_is_understood():
    count = 0
    for heading, items in COMMANDS:
        for code, what in items:
            r = parse_script(code)
            assert r.ok, (heading, code, [str(p) for p in r.problems])
            assert what.strip()
            count += 1
    assert count >= 25


def test_help_text_lists_the_commands():
    text = help_text()
    assert "open website google.com" in text and "ask me to type" in text and "@name" in text
    assert text.endswith("\n")


def test_examples_have_unique_titles_and_names():
    assert len({e.title for e in EXAMPLES}) == len(EXAMPLES)
    assert len(EXAMPLES) >= 8
    names = [parse_script(e.code).macro.name for e in EXAMPLES]
    assert len(set(names)) == len(names)


def test_the_easy_starter_macros_are_ready_to_use():
    macros = easy_macros()
    assert len(macros) >= 5
    for m in macros:
        assert m.name.startswith("Easy: ") and m.actions and m.description
        assert validate_macro(m).ok
    assert len({m.name for m in sample_macros()}) == len(sample_macros())


# ---------------------------------------------------------------- one line, one step
LINES = [
    ("open website google.com", "open_url", {"url": "google.com"}),
    ("Open Website https://example.com/a?b=1", "open_url", {"url": "https://example.com/a?b=1"}),
    ("open google.com", "open_url", {"url": "google.com"}),
    ("go to youtube.com", "open_url", {"url": "youtube.com"}),
    ("visit example.org", "open_url", {"url": "example.org"}),
    ("open website example.com then wait 1 second", "open_url", {"url": "example.com", "wait_ms": 1000}),
    ("open website example.com wait 500 ms", "open_url", {"url": "example.com", "wait_ms": 500}),
    ("open google.com and then wait for 0 seconds", "open_url", {"url": "google.com", "wait_ms": 0}),
    ("open website google.com", "open_url", {"wait_ms": 2500}),
    ("open app notepad", "open_app", {"app": "notepad", "wait_ms": 1500}),
    ("open app notepad then wait 3 seconds", "open_app", {"app": "notepad", "wait_ms": 3000}),
    ('open app "C:\\Program Files\\x.exe" then wait 4 s', "open_app", {"app": "C:\\Program Files\\x.exe", "wait_ms": 4000}),
    ("open notepad", "open_app", {"app": "notepad"}),
    ("open app C:\\Users\\me\\notes.txt", "open_app", {"app": "C:\\Users\\me\\notes.txt"}),
    ("run C:\\Tools\\p.exe --x", "launch_app", {"command": "C:\\Tools\\p.exe --x"}),
    ("wait 2 seconds", "wait", {"duration_ms": 2000}),
    ("wait 500 ms", "wait", {"duration_ms": 500}),
    ("wait 1.5 s", "wait", {"duration_ms": 1500}),
    ("wait 5 minutes", "wait", {"duration_ms": 300_000}),
    ("wait 1 hour", "wait", {"duration_ms": 3_600_000}),
    ("sleep 3", "wait", {"duration_ms": 3000}),
    ("wait for window Notepad up to 20 seconds", "wait_window",
     {"title": "Notepad", "state": "exists", "timeout_s": 20}),
    ("wait for window Notepad to close", "wait_window", {"title": "Notepad", "state": "absent"}),
    ("wait for image logo.png up to 5 s", "wait_image", {"image": "logo.png", "state": "present", "timeout_s": 5}),
    ("wait for image logo.png to disappear", "wait_image", {"image": "logo.png", "state": "absent"}),
    ("wait for screen to settle", "wait_stable", {}),
    ("wait for page", "wait_stable", {}),
    ("click", "click", {"at_current": True, "button": "left", "clicks": 1}),
    ("click 500 300", "click", {"x": 500, "y": 300, "unit": "px", "at_current": False}),
    ("Right Click 10 20", "click", {"button": "right", "x": 10, "y": 20}),
    ("double click", "click", {"clicks": 2, "at_current": True}),
    ("triple click 5 5", "click", {"clicks": 3, "x": 5, "y": 5}),
    ("middle click", "click", {"button": "middle"}),
    ("click 50% 25%", "click", {"x": 50, "y": 25, "unit": "percent"}),
    ("click at (10, 20)", "click", {"x": 10, "y": 20}),
    ("click 500 300 on monitor 2", "click", {"x": 500, "y": 300, "monitor": 2}),
    ("click image ok.png", "click_image", {"image": "ok.png"}),
    ("move 500 300", "move", {"x": 500, "y": 300}),
    ("drag 100 200 to 400 200", "drag", {"x": 100, "y": 200, "x2": 400, "y2": 200}),
    ("drag 1 2 -> 3 4", "drag", {"x": 1, "y": 2, "x2": 3, "y2": 4}),
    ("scroll down 5", "scroll", {"amount": -5, "horizontal": False}),
    ("scroll up 2", "scroll", {"amount": 2, "horizontal": False}),
    ("scroll left 2", "scroll", {"amount": -2, "horizontal": True}),
    ("type Hello world", "type_text", {"text": "Hello world"}),
    ('type "a\\nb"', "type_text", {"text": "a\nb"}),
    ("write hi", "type_text", {"text": "hi"}),
    ("ask me to type Your name", "prompt_type", {"prompt": "Your name", "secret": True, "press_enter": False}),
    ("ask me to type Your name and press enter", "prompt_type", {"prompt": "Your name", "press_enter": True}),
    ("ask Continue?", "confirm", {"message": "Continue?"}),
    ("press enter", "key_press", {"key": "enter", "presses": 1}),
    ("press tab 3 times", "key_press", {"key": "tab", "presses": 3}),
    ("press ctrl+s", "hotkey", {"keys": "ctrl+s"}),
    ("shortcut ctrl+c", "hotkey", {"keys": "ctrl+c"}),
    ("hold shift for 2 seconds", "key_hold", {"key": "shift", "hold_ms": 2000}),
    ("stop all done", "stop", {"reason": "all done"}),
    ("say hi there", "notify", {"message": "hi there"}),
    ("remind me to drink water", "notify", {"message": "drink water"}),
    ("remind me take a break", "notify", {"message": "take a break"}),
    ("# just a note", "comment", {"text": "just a note"}),
    ("// also a note", "comment", {"text": "also a note"}),
]


@pytest.mark.parametrize("line,action_type,expected", LINES, ids=[l[0] for l in LINES])
def test_a_line_becomes_the_right_step(line, action_type, expected):
    a = one(line)
    assert a.type == action_type
    for key, value in expected.items():
        assert a.params[key] == value, (key, a.params)


def test_words_are_not_case_sensitive_and_spaces_are_forgiven():
    assert one("   OPEN   APP   Calculator   ").params["app"] == "Calculator"
    assert one("PRESS ENTER").type == "key_press"


def test_the_general_action_line_reaches_every_step_type():
    a = one('action click x=10 y=20 button="right" _off=true _note="hi there" _delay=300 _confirm=true')
    assert (a.type, a.params["x"], a.params["button"]) == ("click", 10, "right")
    assert (a.enabled, a.note, a.delay_after_ms, a.confirm) == (False, "hi there", 300, True)


def test_the_general_action_line_rejects_unknown_things():
    for bad, word in (("action nonsense x=1", "nonsense"), ("action click zzz=1", "zzz"),
                      ("action click x=notanumber", "x")):
        r = parse_script(bad)
        assert not r.ok and word in str(r.errors[0]), (bad, [str(p) for p in r.problems])


# ---------------------------------------------------------------- durations and positions
@pytest.mark.parametrize("text,ms", [("2", 2000), ("2 seconds", 2000), ("1 second", 1000), ("250ms", 250),
                                     ("1.5 s", 1500), ("2 min", 120_000), ("1 hour", 3_600_000),
                                     ("for 3 secs", 3000)])
def test_durations(text, ms):
    assert parse_duration_ms(text.removeprefix("for ")) == ms


@pytest.mark.parametrize("bad", ["", "soon", "-3 seconds", "2 fortnights", "1e9 s"])
def test_bad_durations_are_explained(bad):
    with pytest.raises(ScriptError) as err:
        parse_duration_ms(bad)
    assert str(err.value)


def test_positions():
    assert parse_point("500 300") == {"x": 500, "y": 300, "unit": "px", "monitor": 0, "at_current": False}
    assert parse_point("(10,20)")["y"] == 20
    assert parse_point("50% 50%")["unit"] == "percent"
    assert parse_point("1 2 on monitor 3")["monitor"] == 3
    with pytest.raises(ScriptError):
        parse_point("somewhere")
    with pytest.raises(ScriptError):
        parse_point("50% 100")      # mixing percent and pixels is ambiguous


# ---------------------------------------------------------------- blocks
def test_repeat_and_if_blocks():
    code = ("repeat 3 times\n  click\n  wait 1 second\nend repeat\n"
            "if window Notepad\n  say open\nelse\n  say closed\nend if\n")
    r = parse_script(code)
    assert r.ok, [str(p) for p in r.problems]
    assert [a.type for a in r.macro.actions] == [
        "repeat", "click", "wait", "end_repeat", "if_window", "notify", "else", "notify", "end_if"]
    assert r.macro.actions[0].params["count"] == 3
    assert r.macro.actions[4].params["title"] == "Notepad"


def test_unbalanced_blocks_are_reported_with_the_line():
    r = parse_script("click\nrepeat 2 times\nclick\n")
    assert not r.ok
    assert any("never closed" in p.message and p.line == 2 for p in r.errors)
    r = parse_script("click\nend repeat\n")
    assert not r.ok and any(p.line == 2 for p in r.errors)
    r = parse_script("else\n")
    assert not r.ok


def test_if_about_images_and_absent_windows():
    r = parse_script("if no window Notepad\n  stop\nend if\nif image ok.png\n  click image ok.png\nend if\n")
    assert r.ok, [str(p) for p in r.problems]
    assert r.macro.actions[0].type == "if_window" and r.macro.actions[0].params["state"] == "absent"
    assert r.macro.actions[3].type == "if_image"


# ---------------------------------------------------------------- directives
def test_directives_set_the_macro_settings():
    r = parse_script("@name  My macro\n@description Does things\n@speed fast\n@repeat 5 times\nclick\n")
    assert r.ok
    assert (r.has_name, r.has_description, r.has_speed, r.has_repeat) == (True, True, True, True)
    m = r.macro
    assert (m.name, m.description, m.settings.speed_mode) == ("My macro", "Does things", "fast")
    assert (m.settings.repeat.mode, m.settings.repeat.count) == ("count", 5)


def test_without_directives_nothing_is_overridden():
    r = parse_script("click\n", name="Given")
    assert r.macro.name == "Given"
    assert not (r.has_name or r.has_description or r.has_speed or r.has_repeat)


def test_bad_directives_are_explained():
    for bad in ("@speed warp\nclick", "@repeat lots\nclick", "@repeat 0\nclick", "@colour red\nclick"):
        r = parse_script(bad)
        assert not r.ok and r.errors[0].line == 1, bad


# ---------------------------------------------------------------- mistakes are explained, line by line
def test_errors_name_the_line_and_suggest_a_fix():
    r = parse_script("open website google.com\nclik 5 5\npress\nwait\n")
    assert [p.line for p in r.errors] == [2, 3, 4]
    assert 'Did you mean "click"?' in r.errors[0].message
    assert "Example" in r.errors[1].message
    assert str(r.errors[0]).startswith("Line 2:")
    assert not r.ok and r.macro.actions        # the good line is still understood


def test_empty_code_is_a_gentle_warning_not_an_error():
    r = parse_script("# only a note\n\n")
    assert [a.type for a in r.macro.actions] == ["comment"]
    r = parse_script("")
    assert r.ok and not r.macro.actions
    assert any(p.level == "warning" for p in r.problems)


def test_dangerous_web_addresses_and_app_names_are_refused():
    for line in ("open website javascript:alert(1)", "open website file:///C:/Windows/system.ini",
                 "open website mailto:me@example.com", "open website ftp://example.com",
                 "open app https://example.com", "open app notepad | calc", "open website has spaces in it"):
        r = parse_script(line)
        assert not r.ok, line


def test_a_password_in_a_type_line_gets_a_warning():
    r = parse_script("type my password is hunter2\n")
    assert r.ok and r.warnings and "password" in r.warnings[0].message.lower()
    assert not parse_script("type hello there\n").warnings


def test_missing_image_files_are_reported_when_the_caller_knows_the_library():
    r = parse_script("click image ghost.png\n", asset_exists=lambda name: False)
    assert any("ghost.png" in p.message for p in r.problems)
    r = parse_script("click image ghost.png\n", asset_exists=lambda name: True)
    assert not [p for p in r.problems if "ghost.png" in p.message]


# ---------------------------------------------------------------- pasted text from anywhere
def test_pasting_from_a_chat_or_web_page_just_works():
    pasted = ("```\n\ufeff@name Pasted\r\nopen\u00a0website google.com\r\ntype \u201cHello\\nWorld\u201d\r\n```\r\n")
    r = parse_script(pasted)
    assert r.ok, [str(p) for p in r.problems]
    assert [a.type for a in r.macro.actions] == ["open_url", "type_text"]
    assert r.macro.actions[1].params["text"] == "Hello\nWorld"
    assert r.macro.name == "Pasted"
    assert parse_script("\u200bopen website google.com\u200b\n").ok


def test_quotes_escapes_and_unicode_in_text():
    assert one('type "say \\"hi\\" \\\\ C:\\\\new"').params["text"] == 'say "hi" \\ C:\\new'
    assert one("type caf\u00e9 \U0001f600").params["text"] == "caf\u00e9 \U0001f600"
    assert one("type 'single quoted'").params["text"] == "single quoted"


def test_a_very_long_paste_is_refused_politely():
    r = parse_script("click\n" * 200_000)
    assert not r.ok and r.errors[0].line == 0 and "too long" in r.errors[0].message


def test_too_many_steps_are_refused_politely():
    r = parse_script("click\n" * 6000)
    assert not r.ok and any("at most" in p.message for p in r.errors)


def test_hostile_input_is_rejected_quickly():
    """Pasted text is untrusted: no line may be able to make the parser crawl."""
    nasty = [
        "drag " + "1 " * 4000 + "to", "drag " + " " * 5000 + "to 1 2", "click " + "(" * 5000,
        "wait for window " + "a " * 5000, "open website " + "a." * 5000, "type " + "\\" * 9000,
        "action click " + "x=1 " * 2000, "press " + "+" * 9000, "ask me to type " + "and press enter " * 600,
        "if " + "no " * 3000 + "window x", "scroll " + "up " * 3000, "x" * (MAX_LINE_CHARS + 1),
        "hold " + "a" * 9000 + " for " + "9" * 500, "click " + "5%" * 3000,
        "open app " + "a wait " * 1400, "open website x then wait " + "9" * 500, "open app " + ("a " + " " * 150) * 60,
    ]
    worst = 0.0
    for line in nasty:
        t0 = time.perf_counter()
        r = parse_script(line)
        worst = max(worst, time.perf_counter() - t0)
        assert isinstance(r, ParsedScript)
    assert worst < 1.0, f"slowest hostile line took {worst:.2f}s"


def test_overlong_lines_are_rejected_not_parsed():
    r = parse_script("type " + "a" * (MAX_LINE_CHARS + 10))
    assert not r.ok and "too long" in r.errors[0].message and not r.macro.actions


# ---------------------------------------------------------------- code -> macro -> code
def test_every_example_and_demo_macro_survives_a_round_trip():
    macros = [parse_script(e.code).macro for e in EXAMPLES] + sample_macros()
    for m in macros:
        again = parse_script(macro_to_script(m))
        assert again.ok or not validate_macro(m).ok, (m.name, [str(p) for p in again.problems])
        assert signature(again.macro) == signature(m), m.name
        assert again.macro.name == m.name


def test_exported_code_reads_like_plain_english():
    m = parse_script("@name T\nopen website google.com\nrepeat 2 times\nclick 5 5\nend repeat\nstop done\n").macro
    code = macro_to_script(m)
    assert code.splitlines()[0] == "@name T"
    assert "open website google.com" in code
    assert "\n  click 5 5\n" in code                 # block contents are indented
    assert "action " not in code                     # nothing needed the general form


def test_settings_survive_a_round_trip():
    m = Macro(name="Settings")
    m.description = "A longer description"
    m.settings.speed_mode = "precision"
    m.settings.repeat.mode, m.settings.repeat.count = "count", 4
    m.actions = [new_action("click")]
    again = parse_script(macro_to_script(m))
    assert (again.macro.description, again.macro.settings.speed_mode) == ("A longer description", "precision")
    assert (again.macro.settings.repeat.mode, again.macro.settings.repeat.count) == ("count", 4)


def test_default_settings_are_not_written():
    m = Macro(name="Plain")
    m.actions = [new_action("click")]
    code = macro_to_script(m)
    assert "@speed" not in code and "@repeat" not in code


SKIP_ALONE = {"else", "end_if", "end_repeat", "if_window", "if_image", "repeat"}


@pytest.mark.parametrize("action_type", [t for t in ACTION_SPECS if t not in SKIP_ALONE])
def test_every_step_type_round_trips_with_default_values(action_type):
    m = Macro(name="t")
    m.actions = [new_action(action_type)]
    again = parse_script(macro_to_script(m))
    assert signature(again.macro) == signature(m)


@pytest.mark.parametrize("opener,closer,extra", [("if_window", "end_if", False), ("if_window", "end_if", True),
                                                 ("if_image", "end_if", True), ("repeat", "end_repeat", False)])
def test_blocks_round_trip(opener, closer, extra):
    params = {"if_window": {"title": "x"}, "if_image": {"image": "a.png"}, "repeat": {}}[opener]
    m = Macro(name="blk")
    m.actions = [new_action("click"), new_action(opener, **params), new_action("wait")]
    if extra:
        m.actions += [new_action("else"), new_action("notify")]
    m.actions += [new_action(closer), new_action("stop")]
    again = parse_script(macro_to_script(m))
    assert signature(again.macro) == signature(m)


NASTY_TEXT = ["", " lead", "trail ", 'say "hi"', "it's", "C:\\new\\temp", "a\nb", "tab\there", '"quoted"',
              "# hash", "//x", "\u00fcn\u00ef\u00a9ode \U0001f600", "x=1 y=2", "@name boom", "if window x", "end",
              "\\", "end repeat", "```", "click 1 2"]


def test_awkward_values_survive_a_round_trip():
    """Seeded fuzz: odd text, flags and numbers in every kind of step must come back identical."""
    rng = random.Random(1234)
    singles = [t for t, s in ACTION_SPECS.items() if s.block == ""]
    for i in range(300):
        t = rng.choice(singles)
        a = new_action(t)
        for f in ACTION_SPECS[t].fields:
            roll = rng.random()
            if f.kind in ("text", "multiline", "suggest", "key", "combo", "image") and roll < 0.8:
                a.params[f.name] = rng.choice(NASTY_TEXT)
            elif f.kind in ("int", "coord") and roll < 0.5:
                lo = int(f.min if f.min is not None else 0)
                hi = int(f.max if f.max is not None else lo + 100)
                a.params[f.name] = rng.randint(max(lo, -50), min(hi, 4000))
            elif f.kind == "float" and roll < 0.5:
                a.params[f.name] = round(rng.uniform(0, 30), 1)
            elif f.kind == "bool" and roll < 0.5:
                a.params[f.name] = not f.default
            elif f.kind == "choice" and roll < 0.6:
                a.params[f.name] = rng.choice(f.choices)[0]
        if rng.random() < 0.2:
            a.enabled = False
        if rng.random() < 0.2:
            a.note = rng.choice(NASTY_TEXT)[:50]
        if rng.random() < 0.2:
            a.delay_after_ms = rng.randint(0, 5000)
        if rng.random() < 0.2:
            a.confirm = True
        m = Macro(name="r")
        m.actions = [a]
        again = parse_script(macro_to_script(m))
        assert signature(again.macro) == signature(m), (i, t, a.params, macro_to_script(m))


def test_the_wait_after_opening_survives_a_round_trip_and_is_written_plainly():
    m = Macro(name="w")
    a, b, c = new_action("open_url", url="example.com", wait_ms=1000), new_action("open_app", app="notepad", wait_ms=0), \
        new_action("open_url", url="example.org")                    # this one keeps the usual wait
    m.actions = [a, b, c]
    code = macro_to_script(m)
    assert "open website example.com then wait 1 second" in code
    assert "open app notepad then wait 0 seconds" in code
    assert code.rstrip().endswith("open website example.org")
    assert "action " not in code
    assert signature(parse_script(code).macro) == signature(m)


def test_a_wait_that_is_too_long_is_an_error_not_a_crash():
    r = parse_script("open website example.com then wait 5 hours")      # more than a single wait may last
    assert not r.ok and "at most 1 hour" in r.errors[0].message
    assert one('open app "my wait 5 fix.txt"').params["app"] == "my wait 5 fix.txt"      # quotes keep a name whole
    assert one("open app notepad then wait soon").params["app"] == "notepad then wait soon"   # not a time: part of the name


# ---------------------------------------------------------------- the documentation cannot go stale
ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DOC = ROOT / "docs" / "SCRIPTS.md"


def blocks_in(path: Path) -> list[str]:
    return re.findall(r"```macroforge\n(.*?)```", path.read_text(encoding="utf-8"), re.S)


def doc_blocks() -> list[str]:
    return blocks_in(SCRIPTS_DOC)


def test_every_code_block_in_the_docs_is_valid_code():
    blocks = doc_blocks()
    assert len(blocks) >= len(EXAMPLES) + 4             # the examples plus the explanatory snippets
    for code in blocks:
        r = parse_script(code)
        assert r.ok and r.macro.actions, (code, [str(p) for p in r.problems])


def test_the_code_blocks_in_the_readme_are_valid_too():
    blocks = blocks_in(ROOT / "README.md")
    assert len(blocks) >= 2
    for code in blocks:
        r = parse_script(code)
        assert r.ok and r.macro.actions, (code, [str(p) for p in r.problems])


def test_every_built_in_example_is_shown_in_the_docs():
    shown = {block.strip() for block in doc_blocks()}
    for example in EXAMPLES:
        assert example.code.strip() in shown, example.title
