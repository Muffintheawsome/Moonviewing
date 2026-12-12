"""The command line: listing, printing macros as code, and making macros from code."""
from __future__ import annotations

import io

import pytest

from macroforge import cli
from macroforge.core.script import parse_script


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A private data folder, so the tests never touch the real library."""
    monkeypatch.setenv("MACROFORGE_HOME", str(tmp_path / "home"))
    return tmp_path / "home"


def run_cli(*argv):
    return cli.main(list(argv))


def test_the_first_start_creates_demos_and_easy_starters(home, capsys):
    assert run_cli("list") == 0
    out = capsys.readouterr().out
    assert "Demo: Test Pad walkthrough" in out and "Easy: Open Google" in out


def test_code_prints_a_macro_as_text_that_reads_back(home, capsys):
    assert run_cli("code", "Easy: Google search") == 0
    code = capsys.readouterr().out
    assert "open website google.com" in code and "type weather today" in code
    again = parse_script(code)
    assert again.ok and [a.type for a in again.macro.actions][:2] == ["open_url", "wait_stable"]


def test_code_for_an_unknown_macro_fails_politely(home, capsys):
    with pytest.raises(SystemExit) as stop:
        run_cli("code", "No such macro")
    assert "No macro matches 'No such macro'" in str(stop.value.code)


def test_from_code_reads_a_file_and_creates_a_macro(home, tmp_path, capsys):
    path = tmp_path / "morning_sites.txt"
    path.write_text("open website mail.google.com\nwait 2 seconds\nopen website news.google.com\n", encoding="utf-8")
    assert run_cli("from-code", str(path)) == 0
    assert "Created 'morning sites' (3 steps)" in capsys.readouterr().out            # the file name becomes the name
    assert run_cli("validate", "morning sites") == 0
    capsys.readouterr()
    assert run_cli("from-code", str(path), "--name", "morning sites") == 0           # same name again: never overwrites
    out = capsys.readouterr().out
    assert "Created 'morning sites" in out and "Created 'morning sites'" not in out


def test_from_code_reads_standard_input(home, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO("@name From a pipe\nclick 5 5\nsay hi\n"))
    assert run_cli("from-code", "-") == 0
    assert "Created 'From a pipe' (2 steps)" in capsys.readouterr().out


def test_from_code_with_mistakes_creates_nothing_and_says_where(home, tmp_path, capsys):
    path = tmp_path / "bad.txt"
    path.write_text("open website google.com\nclik 5 5\n", encoding="utf-8")
    run_cli("list")
    before = capsys.readouterr().out
    assert run_cli("from-code", str(path)) == 1
    out = capsys.readouterr().out
    assert "ERROR: Line 2" in out and 'Did you mean "click"?' in out and "Nothing was created" in out
    run_cli("list")
    assert capsys.readouterr().out == before


def test_from_code_with_a_missing_file_is_explained(home, tmp_path, capsys):
    assert run_cli("from-code", str(tmp_path / "nope.txt")) == 1
    assert "Cannot read the code" in capsys.readouterr().out


def test_a_macro_made_from_code_can_be_dry_run(home, tmp_path, capsys):
    path = tmp_path / "go.txt"
    path.write_text("open website example.com then wait 1 second\n", encoding="utf-8")
    assert run_cli("from-code", str(path), "--name", "Go") == 0
    capsys.readouterr()
    assert run_cli("run", "Go", "--dry-run", "--yes", "--countdown", "0", "--verbose") == 0
    out = capsys.readouterr().out
    assert "[dry run] would open website: https://example.com" in out
