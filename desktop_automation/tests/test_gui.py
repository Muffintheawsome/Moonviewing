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
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from macroforge.core.actions import ACTION_SPECS, new_action as A  # noqa: E402
from macroforge.core.input_backend import FakeBackend  # noqa: E402
from macroforge.core.macro import Macro  # noqa: E402
from macroforge.interface import key_capture  # noqa: E402
from macroforge.interface.field_form import ActionForm  # noqa: E402
from macroforge.interface.main_window import MainWindow  # noqa: E402
from macroforge.interface.prompts_ui import ConfirmDialog  # noqa: E402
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
