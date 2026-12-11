"""Recorder: capture what you do, review it, then replay or save it as a macro.

Flow: Start -> (window minimises) -> do the task -> stop with the global
shortcut or by returning to the window -> review/edit the recorded actions ->
Replay (dry run or real) and/or Save.

Privacy: typing is recorded as text unless *hide typing* is on (button or
global shortcut).  While it is on the recorder keeps no key values at all, and
the review shows a "type text supplied at run time" action instead, so a
password never reaches the saved macro.
"""
from __future__ import annotations

import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QPushButton, QWidget)

from ..core.actions import Action
from ..core.emergency_controller import hotkey_keyset, to_pynput
from ..core.errors import BackendUnavailable
from ..recorder.converter import ConvertOptions
from ..recorder.input_recorder import InputRecorder
from ..recorder.playback import build_macro, replay
from ..services import Services
from .overlay import RunningBadge
from .widgets import Card, Page, muted, pretty_hotkey, style_kind


class _Signals(QObject):
    changed = Signal()
    stop_requested = Signal()
    pause_requested = Signal()


class RecorderPage(Page):
    saved = Signal(str)
    open_in_editor = Signal(str)
    show_dashboard = Signal()

    def __init__(self, services: Services, parent: QWidget | None = None):
        super().__init__("Recorder", "Do a task once while MacroForge watches, then replay it or turn it into a macro.",
                         scroll=False, parent=parent)
        self.services = services
        self.recorder: InputRecorder | None = None
        self.actions: list[Action] = []
        self._privacy_listener = None
        self._started_at = 0.0
        self._minimized_by_us = False
        self.sig = _Signals()
        self.sig.changed.connect(self._refresh_live)
        self.sig.stop_requested.connect(self.stop)
        self.sig.pause_requested.connect(self.toggle_pause)
        self.badge = RunningBadge()
        # the global stop / pause shortcuts also control the recorder while it is active
        services.emergency.add_stop_handler(self._hotkey_stop)
        services.emergency.add_pause_handler(self._hotkey_pause)

        # ------------------------------------------------------------ controls
        self.start_btn = style_kind(QPushButton("●  Start recording"), "go")
        self.pause_btn = QPushButton("Pause")
        self.stop_btn = style_kind(QPushButton("■  Stop"), "stop")
        self.privacy_btn = QPushButton("Hide typing")
        self.privacy_btn.setCheckable(True)
        self.privacy_btn.setToolTip("While on, keys you press are not recorded at all (use it for passwords)")
        for b in (self.start_btn, self.stop_btn):
            b.setMinimumHeight(52)
        self.start_btn.clicked.connect(self.start)
        self.pause_btn.clicked.connect(self.toggle_pause)
        self.stop_btn.clicked.connect(self.stop)
        self.privacy_btn.clicked.connect(self._toggle_privacy)
        self.timing = QComboBox()
        self.timing.addItem("Keep my timing (exact)", "exact")
        self.timing.addItem("Shorten long pauses (compressed)", "compressed")
        self.timing.addItem("No waits between actions", "none")
        self.trim = QComboBox()
        self.trim.addItem("Ignore my last second of clicks (the Stop click)", 1.0)
        self.trim.addItem("Keep everything", 0.0)
        self.status = QLabel("Not recording.")
        self.status.setStyleSheet("font-size: 15px; font-weight: 600;")
        self.counter = muted("")

        ctl = Card("Record")
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(self.start_btn, 2)
        row.addWidget(self.pause_btn, 1)
        row.addWidget(self.stop_btn, 1)
        ctl.add(row)
        ctl.add(self.status)
        ctl.add(self.counter)
        opt = QHBoxLayout()
        opt.addWidget(QLabel("Timing"))
        opt.addWidget(self.timing, 1)
        opt.addWidget(self.trim, 1)
        opt.addWidget(self.privacy_btn)
        ctl.add(opt)
        self.hint = muted("")
        ctl.add(self.hint)
        warn = QLabel("⚠ Anything you type is recorded as text. Before typing a password press “Hide typing” or "
                      "the privacy shortcut - the recorder then keeps no key values at all.")
        warn.setWordWrap(True)
        warn.setProperty("warn", True)
        ctl.add(warn)
        self.body.addWidget(ctl)

        # ------------------------------------------------------------ review
        self.review = QListWidget()
        self.review.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.review_title = QLabel("RECORDED ACTIONS")
        self.review_title.setProperty("heading", True)
        self.del_btn = style_kind(QPushButton("Delete selected"), "danger")
        self.del_btn.clicked.connect(self._delete_selected)
        self.dry_btn = QPushButton("Replay as dry run")
        self.dry_btn.clicked.connect(lambda: self._replay(True))
        self.replay_btn = style_kind(QPushButton("Replay for real"), "primary")
        self.replay_btn.clicked.connect(lambda: self._replay(False))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Name for the new macro")
        self.save_btn = style_kind(QPushButton("Save as macro"), "primary")
        self.save_btn.clicked.connect(lambda: self._save(False))
        self.edit_btn = QPushButton("Save and edit…")
        self.edit_btn.clicked.connect(lambda: self._save(True))
        head = QHBoxLayout()
        head.addWidget(self.review_title)
        head.addStretch(1)
        head.addWidget(self.del_btn)
        head.addWidget(self.dry_btn)
        head.addWidget(self.replay_btn)
        save_row = QHBoxLayout()
        save_row.addWidget(self.name_edit, 1)
        save_row.addWidget(self.save_btn)
        save_row.addWidget(self.edit_btn)
        self.body.addLayout(head)
        self.body.addWidget(self.review, 1)
        self.body.addLayout(save_row)

        self.tick = QTimer(self)
        self.tick.setInterval(500)
        self.tick.timeout.connect(self._refresh_live)
        self._sync()

    # ================================================================== state
    @property
    def recording(self) -> bool:
        return self.recorder is not None and self.recorder.state != InputRecorder.IDLE

    def on_show(self) -> None:
        cfg = self.services.config
        self.hint.setText(f"While recording: {pretty_hotkey(cfg.hotkey_stop)} stops · {pretty_hotkey(cfg.hotkey_pause)} "
                          f"pauses/resumes · {pretty_hotkey(cfg.hotkey_privacy)} toggles “Hide typing”.")

    def can_leave(self) -> bool:
        if self.recording:
            QMessageBox.information(self, "Recording", "Stop the recording before leaving this page.")
            return False
        if self.actions and not self._saved_or_discarded():
            return False
        return True

    def _saved_or_discarded(self) -> bool:
        box = QMessageBox(QMessageBox.Question, "Recording not saved",
                          "You have a recording that is not saved. Leave it behind?",
                          QMessageBox.Discard | QMessageBox.Cancel, self)
        box.setDefaultButton(QMessageBox.Cancel)
        if box.exec() == QMessageBox.Discard:
            self.actions = []
            self._fill_review()
            return True
        return False

    # ================================================================== control
    def start(self) -> None:
        if self.recording:
            return
        if self.services.manager.is_active:
            QMessageBox.information(self, "Busy", "Stop the running macro before recording.")
            return
        if self.actions and QMessageBox.question(
                self, "Replace the current recording?",
                "Starting a new recording discards the one on screen. Continue?") != QMessageBox.Yes:
            return
        cfg = self.services.config
        control = [hotkey_keyset(h) for h in (cfg.hotkey_stop, cfg.hotkey_pause, cfg.hotkey_privacy)]
        self.recorder = InputRecorder(control_hotkeys=control, on_change=self.sig.changed.emit)
        self.actions = []
        self._fill_review()
        self.privacy_btn.setChecked(False)
        # minimise first so the click on "Start" and the window itself are not part of the recording
        top = self.window()
        self._minimized_by_us = top.isVisible() and not top.isMinimized()
        if self._minimized_by_us:
            top.showMinimized()
        QTimer.singleShot(700, self._begin)
        self.status.setText("Starting… get ready.")
        self.start_btn.setEnabled(False)

    def _begin(self) -> None:
        if self.recorder is None:
            return
        try:
            self.recorder.start()
        except BackendUnavailable as exc:
            self._restore_window()
            self.recorder = None
            self._sync()
            QMessageBox.warning(self, "Recording unavailable", str(exc))
            return
        self._started_at = time.monotonic()
        self._start_privacy_listener()
        self.tick.start()
        cfg = self.services.config
        self.badge.show_text(f"MacroForge is RECORDING  ·  {pretty_hotkey(cfg.hotkey_stop)} to stop  ·  "
                             f"{pretty_hotkey(cfg.hotkey_privacy)} hides typing", "#ef4444")
        self._sync()

    def toggle_pause(self) -> None:
        if not self.recording:
            return
        self.recorder.toggle_pause()
        self._sync()

    def stop(self) -> None:
        if self.recorder is None or self.recorder.state == InputRecorder.IDLE:
            return
        events = self.recorder.stop()
        self.tick.stop()
        self._stop_privacy_listener()
        self.badge.hide()
        self._restore_window()
        opts = ConvertOptions(timing=self.timing.currentData(), trim_tail_s=float(self.trim.currentData()))
        self.actions = self.recorder.convert(events, opts)
        self.name_edit.setText(f"Recording {time.strftime('%Y-%m-%d %H:%M')}")
        self._fill_review()
        self._sync()

    def _restore_window(self) -> None:
        if self._minimized_by_us:
            self._minimized_by_us = False
            top = self.window()
            top.showNormal()
            top.raise_()
            top.activateWindow()

    # -- called from the global-hotkey thread: only emit signals ---------------
    def _hotkey_stop(self) -> bool:
        if self.recording:
            self.sig.stop_requested.emit()
            return True
        return False

    def _hotkey_pause(self) -> bool:
        if self.recording:
            self.sig.pause_requested.emit()
            return True
        return False

    # -- privacy ---------------------------------------------------------------
    def _start_privacy_listener(self) -> None:
        try:
            from pynput import keyboard
            self._privacy_listener = keyboard.GlobalHotKeys(
                {to_pynput(self.services.config.hotkey_privacy): self._hotkey_privacy})
            self._privacy_listener.daemon = True
            self._privacy_listener.start()
        except Exception:
            self._privacy_listener = None

    def _stop_privacy_listener(self) -> None:
        if self._privacy_listener is not None:
            try:
                self._privacy_listener.stop()
            except Exception:
                pass
            self._privacy_listener = None

    def _hotkey_privacy(self) -> None:
        if self.recording:
            self.recorder.toggle_privacy()          # emits changed -> the UI follows

    def _toggle_privacy(self) -> None:
        if self.recording and self.recorder.privacy != self.privacy_btn.isChecked():
            self.recorder.toggle_privacy()
        self._refresh_live()

    # ================================================================== display
    def _refresh_live(self) -> None:
        r = self.recorder
        if r is None or r.state == InputRecorder.IDLE:
            return
        paused = r.state == InputRecorder.PAUSED
        elapsed = int(time.monotonic() - self._started_at)
        self.status.setText(("⏸ Paused" if paused else "● Recording") + (" - typing is hidden" if r.privacy else ""))
        self.counter.setText(f"{r.count} input events captured · {elapsed // 60}:{elapsed % 60:02d}")
        self.privacy_btn.setChecked(r.privacy)
        self.pause_btn.setText("Resume" if paused else "Pause")
        if self.badge.isVisible():
            self.badge.show_text(("PAUSED  ·  " if paused else "MacroForge is RECORDING  ·  ") +
                                 (f"typing hidden  ·  " if r.privacy else "") +
                                 f"{pretty_hotkey(self.services.config.hotkey_stop)} to stop",
                                 "#f59e0b" if paused else "#ef4444")

    def _sync(self) -> None:
        rec = self.recording
        self.start_btn.setEnabled(not rec)
        self.pause_btn.setEnabled(rec)
        self.stop_btn.setEnabled(rec)
        self.privacy_btn.setEnabled(rec)
        has = bool(self.actions)
        for w in (self.dry_btn, self.replay_btn, self.save_btn, self.edit_btn, self.del_btn, self.name_edit):
            w.setEnabled(has and not rec)
        if not rec:
            self.status.setText("Not recording." if not has else f"Recorded {len(self.actions)} actions - review below.")
            self.counter.setText("" if not has else "Delete anything you don't want, then replay or save.")
            self.pause_btn.setText("Pause")

    def _fill_review(self) -> None:
        self.review.clear()
        for a in self.actions:
            spec = a.spec
            item = QListWidgetItem(f"{spec.icon if spec else '?'}  {a.summary()}")
            if a.type == "prompt_type":
                item.setToolTip("Typing was hidden here - you will be asked for the text each time the macro runs.")
            self.review.addItem(item)
        self.review_title.setText(f"RECORDED ACTIONS ({len(self.actions)})")
        self._sync()

    def _delete_selected(self) -> None:
        rows = sorted({i.row() for i in self.review.selectedIndexes()}, reverse=True)
        for r in rows:
            del self.actions[r]
        self._fill_review()

    # ================================================================== replay / save
    def _replay(self, dry: bool) -> None:
        if not self.actions or self.recording:
            return
        speed = self.services.config.speed_mode
        result = replay(self.services.manager, self.actions, speed_mode=speed, dry_run=dry)
        if not result.ok:
            QMessageBox.warning(self, "Cannot replay", result.message + "\n" + "\n".join(result.issues[:6]))
            return
        self.show_dashboard.emit()

    def _save(self, edit: bool) -> None:
        if not self.actions:
            return
        name = self.services.macros.unique_name(self.name_edit.text().strip() or "Recording")
        macro = build_macro(self.actions, name, self.services.config.speed_mode)
        self.services.macros.save(macro)
        self.saved.emit(macro.id)
        self.actions = []
        self._fill_review()
        QMessageBox.information(self, "Saved", f"Saved as “{name}”. Find it under Saved Macros.")
        if edit:
            self.open_in_editor.emit(macro.id)

    def shutdown(self) -> None:
        if self.recording:
            self.recorder.stop()
        self._stop_privacy_listener()
        self.badge.hide()
