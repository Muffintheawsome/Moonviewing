"""GUI tests on Qt's offscreen platform (no display needed).

They drive the real window with a fake mouse/keyboard, so they prove that the
buttons are wired to working code - not that the pixels look right.
"""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QDialog, QMessageBox  # noqa: E402

from macroforge.core.actions import ACTION_SPECS, new_action as A  # noqa: E402
from macroforge.core.input_backend import FakeBackend  # noqa: E402
from macroforge.core.macro import Macro  # noqa: E402
from macroforge.core.script import macro_to_script, parse_script  # noqa: E402
from macroforge.interface import key_capture  # noqa: E402
from macroforge.interface.field_form import ActionForm  # noqa: E402
from macroforge.interface.main_window import MainWindow  # noqa: E402
from macroforge.interface.prompts_ui import ConfirmDialog  # noqa: E402
from macroforge.interface.script_dialog import ScriptDialog  # noqa: E402
from macroforge.interface.theme import stylesheet  # noqa: E402
from macroforge.recognition.window_detection import FakeWindowProbe  # noqa: E402
from macroforge.remote.server import RemoteServer  # noqa: E402
from macroforge.services import build_services  # noqa: E402
from macroforge.storage.macro_manager import MacroManager  # noqa: E402
from macroforge.utils.configuration import ConfigStore  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(stylesheet("dark"))
    return app


@pytest.fixture
def popups(monkeypatch):
    """Record message boxes instead of blocking on them."""
    seen = []
    for name in ("warning", "information", "critical"):
        monkeypatch.setattr(QMessageBox, name, staticmethod(lambda *a, _n=name, **k: seen.append((_n, a[2] if len(a) > 2 else "")) or QMessageBox.Ok))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: seen.append(("question", a[2])) or QMessageBox.Yes))
    return seen


@pytest.fixture
def win(qapp, tmp_path, popups):
    backend = FakeBackend()
    svc = build_services(backend_factory=lambda: backend, macros=MacroManager(tmp_path / "lib"),
                         store=ConfigStore(tmp_path / "cfg.json"), windows=FakeWindowProbe(["MacroForge Test Pad"]))
    svc.config.start_countdown_s = 0
    svc.config.remote.port = 18793
    svc.ensure_samples()
    remote = RemoteServer(svc)
    w = MainWindow(svc, remote)
    w.backend = backend
    w.show()
    qapp.processEvents()
    yield w
    svc.manager.stop()
    svc.manager.wait(3)
    w.dashboard.shutdown()
    w.recorder.shutdown()
    remote.stop()
    w.prompt_bridge.close()
    w.editor.dirty = False                              # teardown must not wait on an 'unsaved changes' dialog
    w.close()


def pump(app, ms=100):
    QTest.qWait(ms)
    app.processEvents()


def test_every_page_opens(win, qapp):
    for i in range(6):
        assert win.go(i)
        pump(qapp, 30)
        assert win.stack.currentIndex() == i


def test_dashboard_dry_run_start_and_finish(win, qapp):
    svc = win.services
    macro = svc.macros.create("Dry demo")
    macro.actions = [A("click", x=10, y=10), A("type_text", text="hi")]
    svc.macros.save(macro)
    win.dashboard.refresh_macros(select=macro.id)
    win.dashboard.dry_run.setChecked(True)
    QTest.mouseClick(win.dashboard.start_btn, Qt.LeftButton)
    svc.manager.wait(5)
    pump(qapp, 300)
    assert svc.manager.status()["state"] == "finished"
    assert win.dashboard.pill.text().endswith("Finished")
    assert win.backend.events == []                       # dry run: nothing real happened
    assert win.dashboard.start_btn.isEnabled()


def test_dashboard_real_run_with_fake_input_then_stop_button(win, qapp):
    svc = win.services
    macro = svc.macros.create("Long")
    macro.actions = [A("click", x=5, y=5), A("wait", duration_ms=30000)]
    svc.macros.save(macro)
    win.dashboard.refresh_macros(select=macro.id)
    QTest.mouseClick(win.dashboard.start_btn, Qt.LeftButton)
    for _ in range(50):
        pump(qapp, 50)
        if svc.manager.status()["state"] == "running":
            break
    assert svc.manager.status()["state"] == "running"
    assert win.dashboard.stop_btn.isEnabled() and not win.dashboard.start_btn.isEnabled()
    for _ in range(80):                                    # let the (animated) click land, then it waits 30 s
        pump(qapp, 50)
        if ("up", "left") in win.backend.events:
            break
    QTest.mouseClick(win.dashboard.stop_btn, Qt.LeftButton)
    assert svc.manager.wait(3)
    pump(qapp, 200)
    assert svc.manager.status()["state"] == "stopped"
    assert ("down", "left") in win.backend.events          # the first click really was performed


def test_dashboard_refuses_an_invalid_macro_with_a_message(win, popups):
    svc = win.services
    macro = svc.macros.create("Broken")
    macro.actions = [A("click_image", image="missing.png")]
    svc.macros.save(macro)
    win.dashboard.refresh_macros(select=macro.id)
    assert win.dashboard.start_macro(svc.macros.load(macro.id)) is False
    assert popups and popups[-1][0] == "warning"


def test_editor_add_move_delete_undo_save(win, qapp):
    ed = win.editor
    win.go(1)
    new = win.services.macros.create("Edit me")
    ed.open_macro(new.id)
    ed._add("click")
    ed._add("type_text")
    ed._add("if_window")
    assert [a.type for a in ed.macro.actions] == ["click", "type_text", "if_window", "end_if"]
    assert ed.dirty
    ed.list.setCurrentRow(1)
    ed._move(-1)
    assert [a.type for a in ed.macro.actions][:2] == ["type_text", "click"]
    ed._delete()                                          # deletes the row now at the selection
    n = len(ed.macro.actions)
    ed.undo()
    assert len(ed.macro.actions) == n + 1
    assert ed.save() is True
    assert not ed.dirty
    assert len(win.services.macros.load(new.id).actions) == n + 1


def test_editing_a_field_updates_the_macro(win, qapp):
    ed = win.editor
    win.go(1)
    m = win.services.macros.create("Fields")
    m.actions = [A("click", x=1, y=2)]
    win.services.macros.save(m)
    ed.open_macro(m.id)
    ed.list.setCurrentRow(0)
    assert ed._form is not None
    ed._form._widgets["x"].setValue(321)
    assert ed.macro.actions[0].params["x"] == 321
    assert ed.dirty


def test_leaving_a_dirty_editor_asks_first(win, qapp, monkeypatch):
    ed = win.editor
    win.go(1)
    m = win.services.macros.create("Dirty")
    ed.open_macro(m.id)
    ed._add("click")
    asked = []
    monkeypatch.setattr(QMessageBox, "exec", lambda self: asked.append(self.windowTitle()) or QMessageBox.Cancel)
    assert win.go(0) is False                              # Cancel keeps us here
    assert asked == ["Unsaved changes"]
    assert win.stack.currentIndex() == 1


def test_every_action_type_has_a_working_form(win, qapp):
    for spec in ACTION_SPECS.values():
        form = ActionForm(spec, spec.defaults(), win.services, lambda: "abc123")
        values = form.values()
        assert set(values) == {f.name for f in spec.fields}, spec.type
        form.deleteLater()


def test_library_duplicate_rename_delete(win, qapp, monkeypatch):
    lib = win.library
    win.go(3)
    first = lib.current_id()
    assert first
    before = len(win.services.macros.list_macros())
    lib._duplicate()
    assert len(win.services.macros.list_macros()) == before + 1
    from PySide6.QtWidgets import QInputDialog
    monkeypatch.setattr(QInputDialog, "getText", staticmethod(lambda *a, **k: ("Renamed copy", True)))
    lib._rename()
    assert "Renamed copy" in [i.name for i in win.services.macros.list_macros()]
    lib._delete()
    assert len(win.services.macros.list_macros()) == before


def test_confirmation_dialog_defaults_to_decline_and_answers_the_engine(win, qapp):
    svc = win.services
    macro = svc.macros.create("Asks")
    macro.actions = [A("confirm", message="Really go on?"), A("click", x=1, y=1)]
    svc.macros.save(macro)
    assert svc.manager.start(svc.macros.load(macro.id), __import__("macroforge.core.execution_manager", fromlist=["x"]).RunOptions(
        countdown_s=0, skip_preflight=True)).ok
    dlg = None
    for _ in range(60):
        pump(qapp, 50)
        dlgs = list(win.presenter._open.values())
        if dlgs:
            dlg = dlgs[0]
            break
    assert isinstance(dlg, ConfirmDialog)
    assert dlg.decline.isDefault() and not dlg.approve.isDefault()
    QTest.mouseClick(dlg.decline, Qt.LeftButton)           # the user says no
    assert svc.manager.wait(5)
    assert svc.manager.status()["state"] == "stopped"
    assert not any(e[0] == "down" for e in win.backend.events)   # declined: the click after the question never ran


def test_closing_the_window_while_running_asks_and_stops(win, qapp, monkeypatch):
    svc = win.services
    macro = svc.macros.create("Busy")
    macro.actions = [A("wait", duration_ms=30000)]
    svc.macros.save(macro)
    win.dashboard.refresh_macros(select=macro.id)
    QTest.mouseClick(win.dashboard.start_btn, Qt.LeftButton)
    for _ in range(40):
        pump(qapp, 50)
        if svc.manager.is_active:
            break
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.No)
    assert win.close() is False                            # "No" keeps the window (and the run) alive
    assert svc.manager.is_active
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.Yes)
    assert win.close() is True
    assert not svc.manager.is_active


def test_settings_save_and_theme_switch(win, qapp):
    st = win.settings
    win.go(4)
    st.mouse.slider.setValue(150)
    st.countdown.setValue(7)
    st.theme.setCurrentIndex(st.theme.findData("light"))
    pump(qapp, 600)
    assert win.services.config.mouse_speed_pct == 150
    assert win.services.config.start_countdown_s == 7
    assert win.services.config.theme == "light"
    reloaded = ConfigStore(win.services.store.path).config
    assert reloaded.mouse_speed_pct == 150 and reloaded.theme == "light"


def test_hotkey_validation_rejects_bad_choices(win, qapp, popups, monkeypatch):
    st = win.settings
    win.go(4)
    monkeypatch.setattr("macroforge.interface.settings_page.capture_key", lambda *a, **k: "<ctrl>+<alt>+p")
    before = win.services.config.hotkey_stop
    st._change_hotkey("hotkey_stop", "Emergency STOP")      # already used by "pause"
    assert win.services.config.hotkey_stop == before
    assert popups and popups[-1][0] == "warning"
    monkeypatch.setattr("macroforge.interface.settings_page.capture_key", lambda *a, **k: "s")
    st._change_hotkey("hotkey_stop", "Emergency STOP")      # no modifier: too easy to trigger by typing
    assert win.services.config.hotkey_stop == before


def test_phone_server_toggle_and_qr(win, qapp):
    st = win.settings
    win.go(4)
    st.remote_on.setChecked(True)
    assert win.remote.running
    assert st.qr.pixmap() is not None and not st.qr.pixmap().isNull()
    st.remote_on.setChecked(False)
    assert not win.remote.running


def test_qt_key_names_match_macroforge_names():
    assert key_capture.qt_key_name(Qt.Key_Return) == "enter"
    assert key_capture.qt_key_name(Qt.Key_F5) == "f5"
    assert key_capture.qt_key_name(Qt.Key_A) == "a"
    assert key_capture.qt_key_name(Qt.Key_Control) == "ctrl"
    assert key_capture.qt_key_name(Qt.Key_PageDown) == "pagedown"


# ---------------------------------------------------------------- "Paste code" and the open actions
GOOD_CODE = "@name Pasted hello\nopen website google.com\nwait 2 seconds\nopen app notepad\ntype Hello\n"


def fill_and_press(button_name: str, code: str, *, name: str = ""):
    """A stand-in for ScriptDialog.exec(): type the code, press a button, report how the dialog ended."""
    def fake_exec(self):
        if name:
            self.name_edit.setText(name)
        self.code.setPlainText(code)
        self._reparse()                                   # the real dialog does this 0.2 s after typing stops
        target = getattr(self, button_name)
        target.click() if hasattr(target, "click") else target()       # a button, or reject() for Cancel
        return QDialog.Accepted if self.result() == QDialog.Accepted else QDialog.Rejected
    return fake_exec


def test_the_code_dialog_checks_as_you_type(win, qapp):
    dlg = ScriptDialog(win.services, win, mode="create")
    assert not dlg.create_btn.isEnabled() and dlg.status.text() == ""            # nothing to create yet
    dlg.code.setPlainText("open website google.com\nclik 5 5\n")
    dlg._reparse()
    assert not dlg.create_btn.isEnabled() and not dlg.create_edit_btn.isEnabled()
    assert "1 problem" in dlg.status.text()
    shown = dlg.problems.toPlainText()
    assert "Line 2" in shown and 'Did you mean "click"?' in shown
    assert dlg.preview.count() == 1                                              # the good line is still previewed
    dlg.code.setPlainText(GOOD_CODE)
    dlg._reparse()
    assert dlg.create_btn.isEnabled() and dlg.create_edit_btn.isEnabled()
    assert dlg.status.text().startswith("4 steps") and dlg.preview.count() == 4
    assert "No problems" in dlg.problems.toPlainText()
    dlg.deleteLater()


def test_typing_in_the_dialog_checks_after_a_short_pause(win, qapp):
    dlg = ScriptDialog(win.services, win, mode="create")
    dlg.show()
    dlg.code.setPlainText("click\n")
    assert dlg.preview.count() == 0                                              # not yet
    pump(qapp, 450)
    assert dlg.preview.count() == 1 and dlg.create_btn.isEnabled()
    dlg.close()
    dlg.deleteLater()


def test_the_examples_list_fills_in_working_code(win, qapp):
    dlg = ScriptDialog(win.services, win, mode="create")
    assert dlg.examples.count() >= 9
    for i in range(1, dlg.examples.count()):
        dlg._load_example(i)
        dlg._reparse()
        assert dlg.create_btn.isEnabled(), dlg.examples.itemText(i)
        assert dlg.examples.currentIndex() == 0                                  # drop-down springs back
    dlg.deleteLater()


def test_the_code_dialog_cannot_be_finished_while_it_has_problems(win, qapp):
    dlg = ScriptDialog(win.services, win, mode="create")
    dlg.code.setPlainText("open website javascript:alert(1)\n")
    dlg._reparse()
    dlg._finish(False)                                                           # as if Enter were pressed
    assert dlg.result() != QDialog.Accepted
    dlg.deleteLater()


def test_pasting_code_in_the_library_creates_a_macro(win, qapp, monkeypatch):
    lib = win.library
    win.go(3)
    monkeypatch.setattr(ScriptDialog, "exec", fill_and_press("create_btn", GOOD_CODE))
    opened = []
    lib.edit_requested.connect(opened.append)
    before = len(win.services.macros.list_macros())
    lib._paste_code()
    assert len(win.services.macros.list_macros()) == before + 1
    made = win.services.macros.load(lib.current_id())                            # and it is the selected one
    assert made.name == "Pasted hello"
    assert [a.type for a in made.actions] == ["open_url", "wait", "open_app", "type_text"]
    assert made.settings.speed_mode == win.services.config.speed_mode            # the user's usual speed
    assert opened == []                                                          # plain "Create macro" stays put


def test_create_and_open_in_editor_opens_it(win, qapp, monkeypatch):
    lib = win.library
    win.go(3)
    monkeypatch.setattr(ScriptDialog, "exec", fill_and_press("create_edit_btn", "@speed precision\nclick\n", name="Hand made"))
    opened = []
    lib.edit_requested.connect(opened.append)
    lib._paste_code()
    made = win.services.macros.load(lib.current_id())
    assert opened == [made.id] and made.name == "Hand made"
    assert made.settings.speed_mode == "precision"                               # the code's own speed wins


def test_pasting_the_same_name_twice_never_overwrites(win, qapp, monkeypatch):
    lib = win.library
    win.go(3)
    monkeypatch.setattr(ScriptDialog, "exec", fill_and_press("create_btn", GOOD_CODE))
    lib._paste_code()
    lib._paste_code()
    names = [i.name for i in win.services.macros.list_macros()]
    assert names.count("Pasted hello") == 1 and any(n.startswith("Pasted hello") and n != "Pasted hello" for n in names)


def test_cancelling_the_paste_dialog_creates_nothing(win, qapp, monkeypatch):
    lib = win.library
    win.go(3)
    monkeypatch.setattr(ScriptDialog, "exec", fill_and_press("reject", GOOD_CODE))
    before = len(win.services.macros.list_macros())
    lib._paste_code()
    assert len(win.services.macros.list_macros()) == before


def test_copy_code_puts_a_pasteable_macro_on_the_clipboard(win, qapp):
    lib = win.library
    win.go(3)
    m = win.services.macros.create("To share")
    m.actions = [A("open_url", url="https://example.com", wait_ms=1000), A("type_text", text="hi\nthere"), A("click", x=5, y=6)]
    win.services.macros.save(m)
    lib.refresh(select=m.id)
    assert lib.copy_code_btn.isEnabled()
    lib._copy_code()
    code = QApplication.clipboard().text()
    assert code == macro_to_script(m) and "open website https://example.com" in code
    again = parse_script(code).macro                                             # what a friend would paste
    assert [(a.type, a.params) for a in again.actions] == [(a.type, a.params) for a in m.actions]
    assert "clipboard" in lib.detail.text()


def test_the_editor_code_button_replaces_the_steps_and_can_be_undone(win, qapp, monkeypatch):
    ed = win.editor
    win.go(1)
    m = win.services.macros.create("Code edit")
    m.actions = [A("click", x=1, y=2)]
    win.services.macros.save(m)
    ed.open_macro(m.id)
    assert ed.code_btn.isEnabled() and not ed.dirty
    seen = []

    def fake_exec(self):
        seen.append(self.text())
        self.code.setPlainText("@name Renamed in code\nopen website example.com\npress enter\n")
        self._reparse()
        self.apply_btn.click()
        return QDialog.Accepted

    monkeypatch.setattr(ScriptDialog, "exec", fake_exec)
    ed._edit_code()
    assert "click 1 2" in seen[0]                                                # it showed the current steps
    assert [a.type for a in ed.macro.actions] == ["open_url", "key_press"]
    assert ed.macro.name == "Renamed in code" and ed.dirty
    ed.undo()
    assert [a.type for a in ed.macro.actions] == ["click"] and ed.macro.name == "Code edit"
    ed.dirty = False


def test_closing_the_editor_code_dialog_without_changes_leaves_the_macro_alone(win, qapp, monkeypatch):
    ed = win.editor
    win.go(1)
    m = win.services.macros.create("Untouched")
    m.actions = [A("click", x=1, y=2)]
    win.services.macros.save(m)
    ed.open_macro(m.id)
    monkeypatch.setattr(ScriptDialog, "exec", lambda self: QDialog.Rejected)
    ed._edit_code()
    assert [a.type for a in ed.macro.actions] == ["click"] and not ed.dirty
    monkeypatch.setattr(ScriptDialog, "exec", lambda self: self.apply_btn.click() or QDialog.Accepted)
    ed._edit_code()                                                              # Apply with identical text
    assert not ed.dirty


def test_the_app_field_suggests_names_but_accepts_anything(win, qapp):
    spec = ACTION_SPECS["open_app"]
    form = ActionForm(spec, spec.defaults(), win.services, lambda: "abc123")
    combo = form._widgets["app"]
    assert isinstance(combo, QComboBox) and combo.isEditable()
    keys = [combo.itemData(i) for i in range(combo.count())]
    assert {"notepad", "calculator", "chrome"} <= set(keys)
    assert form.values()["app"] == "notepad"
    combo.setEditText("C:\\Tools\\my program.exe")                               # free text is fine
    assert form.values()["app"] == "C:\\Tools\\my program.exe"
    combo.activated.emit(keys.index("calculator"))                               # picking stores the short name
    assert form.values()["app"] == "calculator"
    form.deleteLater()


def test_the_new_action_forms_show_wait_and_address_fields(win, qapp):
    spec = ACTION_SPECS["open_url"]
    form = ActionForm(spec, spec.defaults(), win.services, lambda: "abc123")
    assert form.values() == {"url": "https://www.google.com", "wait_ms": 2500}
    form._widgets["url"].setText("example.org")
    assert form.values()["url"] == "example.org"
    form.deleteLater()


def test_the_easy_starter_macros_are_in_the_library_exactly_once(win, qapp):
    svc = win.services
    easy = [i.name for i in svc.macros.list_macros() if i.name.startswith("Easy: ")]
    assert len(easy) >= 5 and svc.config.easy_examples_added
    victim = next(i for i in svc.macros.list_macros() if i.name == "Easy: Open Google")
    svc.macros.delete(victim.id)
    svc.ensure_samples()                                                         # next start-up: not brought back
    assert "Easy: Open Google" not in [i.name for i in svc.macros.list_macros()]


def test_an_existing_library_gets_the_starters_once(qapp, tmp_path, popups):
    macros = MacroManager(tmp_path / "old")
    old = macros.create("My old macro")
    old.actions = [A("click")]
    macros.save(old)
    svc = build_services(backend_factory=lambda: FakeBackend(), macros=macros, store=ConfigStore(tmp_path / "c.json"),
                         windows=FakeWindowProbe())
    assert not svc.config.easy_examples_added
    svc.ensure_samples()
    names = [i.name for i in macros.list_macros()]
    assert "My old macro" in names and "Easy: Open Google" in names
    assert not any(n.startswith("Demo: ") for n in names)                        # but not the old demo set
    count = len(names)
    svc.ensure_samples()
    assert len(macros.list_macros()) == count
