"""Dashboard: pick a macro, press START, watch it, press STOP.

This page also owns the live-status polling for the whole app (a QTimer that
keeps running while other pages are shown) because three other things depend
on it: the "automation running" badge, minimising the window while a macro
runs, and restoring it afterwards.
"""
from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QMessageBox, QProgressBar, QPushButton, QSpinBox, QVBoxLayout,
                               QWidget)

from ..core.execution_manager import ACTIVE_STATES, RunOptions
from ..core.macro import Macro, RepeatSettings
from ..services import Services
from ..storage.macro_manager import MacroNotFound
from .overlay import RunningBadge
from .widgets import Card, Page, StatusPill, heading, muted, pretty_hotkey, style_kind

SPEED_LABELS = (("", "Use the macro's setting"), ("fast", "Fast"), ("normal", "Normal"), ("precision", "Precision"))


def _clock(ts: float) -> str:
    return time.strftime("%H:%M:%S", time.localtime(ts))


def _mmss(seconds: float) -> str:
    s = max(0, int(round(seconds or 0)))
    return f"{s // 60}:{s % 60:02d}"


class Dashboard(Page):
    run_state_changed = Signal(str)           # emitted whenever the manager's state changes

    def __init__(self, services: Services, parent: QWidget | None = None):
        super().__init__("Dashboard", "Choose a macro, press START, and keep an eye on it here. "
                         "The red STOP button (or the stop shortcut) ends it instantly.", scroll=False, parent=parent)
        self.services = services
        self.manager = services.manager
        self._seq = 0
        self._last_state = "idle"
        self._minimized_by_us = False
        self.badge = RunningBadge()

        # ------------------------------------------------------------ status card
        self.pill = StatusPill()
        self.run_name = QLabel("No macro is running")
        self.run_name.setStyleSheet("font-size: 20px; font-weight: 700;")
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.step_line = muted("")
        self.stat_done, self.stat_time, self.stat_speed = QLabel("0"), QLabel("0:00"), QLabel("-")
        stats = QHBoxLayout()
        for caption, value in (("Actions done", self.stat_done), ("Elapsed", self.stat_time), ("Speed", self.stat_speed)):
            col = QVBoxLayout()
            value.setStyleSheet("font-size: 22px; font-weight: 700;")
            col.addWidget(value)
            col.addWidget(muted(caption))
            stats.addLayout(col)
        stats.addStretch(1)
        self.current = QLabel("")
        self.current.setWordWrap(True)
        self.current.setStyleSheet("font-family: Consolas, 'DejaVu Sans Mono', monospace;")
        status = Card("Status")
        row = QHBoxLayout()
        row.addWidget(self.pill)
        row.addStretch(1)
        status.add(row)
        for w in (self.run_name, self.bar, self.step_line):
            status.add(w)
        status.add(stats)
        status.add(self.current)

        # ------------------------------------------------------------ run options
        self.macro_combo = QComboBox()
        self.macro_combo.setMinimumWidth(200)
        self.macro_combo.currentIndexChanged.connect(self._on_macro_changed)
        self.speed_combo = QComboBox()
        for value, text in SPEED_LABELS:
            self.speed_combo.addItem(text, value)
        self.repeat_spin = QSpinBox()
        self.repeat_spin.setRange(0, 1_000_000)
        self.repeat_spin.setSpecialValueText("As saved in the macro")
        self.dry_run = QCheckBox("Dry run - simulate only, nothing is clicked or typed")
        self.macro_info = muted("")
        options = Card("Run")
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(8)
        grid.addWidget(QLabel("Macro"), 0, 0)
        grid.addWidget(self.macro_combo, 0, 1)
        grid.addWidget(QLabel("Speed mode"), 1, 0)
        grid.addWidget(self.speed_combo, 1, 1)
        grid.addWidget(QLabel("Repeat times"), 2, 0)
        grid.addWidget(self.repeat_spin, 2, 1)
        grid.setColumnStretch(1, 1)
        options.add(grid)
        options.add(self.macro_info)
        options.add(self.dry_run)

        # ------------------------------------------------------------ big buttons
        self.start_btn = style_kind(QPushButton("▶  START AUTOMATION"), "go")
        self.stop_btn = style_kind(QPushButton("■  STOP"), "stop")
        self.pause_btn = style_kind(QPushButton("Pause"), "warn")
        for b in (self.start_btn, self.stop_btn):
            b.setMinimumHeight(64)
            b.setCursor(Qt.PointingHandCursor)
        self.pause_btn.setMinimumHeight(64)
        self.start_btn.clicked.connect(self.start_selected)
        self.stop_btn.clicked.connect(lambda: self.services.emergency.panic())
        self.pause_btn.clicked.connect(lambda: self.manager.toggle_pause())
        buttons = QHBoxLayout()
        buttons.setSpacing(12)
        buttons.addWidget(self.start_btn, 3)
        buttons.addWidget(self.pause_btn, 1)
        buttons.addWidget(self.stop_btn, 2)

        # ------------------------------------------------------------ activity
        self.log = QListWidget()
        self.log.setSelectionMode(QListWidget.NoSelection)
        self.log.setMinimumHeight(140)
        self.show_steps = QCheckBox("Show every step")
        self.show_steps.setToolTip("Off = only important events (start, stop, warnings, results).")
        self._all_events: list[dict] = []
        self.show_steps.toggled.connect(self._rebuild_log)
        clear = QPushButton("Clear")
        clear.clicked.connect(self._clear_log)
        log_head = QHBoxLayout()
        log_head.addWidget(heading("Recent activity"))
        log_head.addStretch(1)
        log_head.addWidget(self.show_steps)
        log_head.addWidget(clear)
        self.hotkey_hint = muted("")

        top = QHBoxLayout()
        top.setSpacing(14)
        top.addWidget(status, 5)
        top.addWidget(options, 5)
        self.body.addLayout(top)
        self.body.addLayout(buttons)
        self.body.addWidget(self.hotkey_hint)
        self.body.addLayout(log_head)
        self.body.addWidget(self.log, 1)

        self.refresh_macros()
        self._update_hint()
        self.timer = QTimer(self)
        self.timer.setInterval(120)
        self.timer.timeout.connect(self.poll)
        self.timer.start()

    # ------------------------------------------------------------------ macros
    def refresh_macros(self, select: str | None = None) -> None:
        wanted = select or self.macro_combo.currentData() or self.services.config.last_macro_id
        self.macro_combo.blockSignals(True)
        self.macro_combo.clear()
        infos = self.services.macros.list_macros()
        for info in infos:
            self.macro_combo.addItem(info.name, info.id)
        if not infos:
            self.macro_combo.addItem("No macros yet - create one in the Macro Editor or Recorder", "")
        idx = self.macro_combo.findData(wanted)
        self.macro_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.macro_combo.blockSignals(False)
        self._on_macro_changed()

    def select_macro(self, macro_id: str) -> None:
        self.refresh_macros(select=macro_id)

    def _on_macro_changed(self) -> None:
        mid = self.macro_combo.currentData()
        self.start_btn.setEnabled(bool(mid) and not self.manager.is_active)
        if not mid:
            self.macro_info.setText("")
            return
        try:
            m = self.services.macros.load(mid)
        except (MacroNotFound, ValueError) as exc:
            self.macro_info.setText(f"Cannot read this macro: {exc}")
            self.start_btn.setEnabled(False)
            return
        r = m.settings.repeat
        repeat = {"count": f"{r.count} time(s)", "infinite": "until stopped" +
                  (f" (max {r.max_duration_s}s)" if r.max_duration_s else ""),
                  "duration": f"for {r.max_duration_s}s"}[r.mode]
        self.macro_info.setText(f"{m.description or 'No description.'}\n"
                                f"{len(m.actions)} actions · saved speed: {m.settings.speed_mode} · repeats: {repeat}")

    def on_show(self) -> None:
        self.refresh_macros()
        self._update_hint()

    def _update_hint(self) -> None:
        cfg = self.services.config
        text = (f"Emergency stop: {pretty_hotkey(cfg.hotkey_stop)}    ·    Pause / resume: "
                f"{pretty_hotkey(cfg.hotkey_pause)}")
        if cfg.failsafe_corner:
            text += "    ·    Slam the mouse into a screen corner to stop"
        if not self.services.emergency.available:
            text += f"\n⚠ {self.services.emergency.error or 'Global shortcuts are not active.'}"
        self.hotkey_hint.setText(text)

    # ------------------------------------------------------------------ run
    def start_selected(self) -> None:
        mid = self.macro_combo.currentData()
        if not mid:
            return
        try:
            macro = self.services.macros.load(mid)
        except (MacroNotFound, ValueError) as exc:
            QMessageBox.warning(self, "Cannot start", str(exc))
            return
        self.start_macro(macro)

    def start_macro(self, macro: Macro, dry_run: bool | None = None) -> bool:
        if self.manager.is_active:
            QMessageBox.information(self, "Already running", "Something is already running. Stop it first.")
            return False
        repeat = None
        if self.repeat_spin.value() > 0:
            base = macro.settings.repeat
            repeat = RepeatSettings(mode="count", count=self.repeat_spin.value(), max_duration_s=base.max_duration_s,
                                    delay_between_s=base.delay_between_s)
        opts = RunOptions(speed_mode=self.speed_combo.currentData() or None, repeat=repeat,
                          dry_run=self.dry_run.isChecked() if dry_run is None else dry_run, source="desktop")
        result = self.manager.start(macro, opts)
        if not result.ok:
            detail = "\n".join(result.issues[:8])
            QMessageBox.warning(self, "Cannot start", result.message + (f"\n\n{detail}" if detail else ""))
            return False
        self.services.config.last_macro_id = macro.id
        self.services.store.save()
        if self.services.config.minimize_on_run and not opts.dry_run:
            top = self.window()
            if top.isVisible() and not top.isMinimized():
                self._minimized_by_us = True
                top.showMinimized()
        self.poll()
        return True

    # ------------------------------------------------------------------ live status
    def poll(self) -> None:
        s = self.manager.status()
        state = s["state"]
        active = state in ACTIVE_STATES or state == "paused"
        self.pill.set_state(state, f"Starting in {s['countdown']}" if state == "countdown" and s.get("countdown") else None)
        self.run_name.setText((s["macro_name"] + ("  (dry run)" if s["dry_run"] else "")) if s["macro_name"]
                              else "No macro is running")
        known = isinstance(s.get("progress"), (int, float))
        self.bar.setRange(0, 1000 if known or not active else 0)
        if known:
            self.bar.setValue(int(s["progress"] * 1000))
        elif not active:
            self.bar.setValue(0)
        if s["steps_total"]:
            line = f"Step {s['step']} of {s['steps_total']}"
            if s.get("iterations_total"):
                line += f"  ·  run {max(1, s['iteration'])} of {s['iterations_total']}"
            elif s["iteration"]:
                line += f"  ·  run {s['iteration']}"
            self.step_line.setText(line)
        else:
            self.step_line.setText("")
        self.stat_done.setText(str(s["completed"]))
        self.stat_time.setText(_mmss(s.get("elapsed_s", 0)))
        self.stat_speed.setText((s["speed_mode"] or "-").title())
        self.current.setText(s["pause_reason"] if state == "paused" and s.get("pause_reason") else
                             (s["current_action"] if active else s["message"] if state != "idle" else ""))
        self.start_btn.setEnabled(bool(self.macro_combo.currentData()) and not active)
        self.stop_btn.setEnabled(active)
        self.pause_btn.setEnabled(state in ("running", "paused"))
        self.pause_btn.setText("Resume" if state == "paused" else "Pause")
        for w in (self.macro_combo, self.speed_combo, self.repeat_spin, self.dry_run):
            w.setEnabled(not active)

        events = self.manager.events_since(self._seq, 200)
        if events:
            self._seq = events[-1]["seq"]
            self._all_events.extend(events)
            del self._all_events[:-600]
            for e in events:
                self._append_event(e)

        if state != self._last_state:
            self._last_state = state
            self.run_state_changed.emit(state)
            if state in ("finished", "stopped", "failed", "idle") and self._minimized_by_us:
                self._minimized_by_us = False
                top = self.window()
                top.showNormal()
                top.raise_()
                top.activateWindow()
        self._update_badge(s, active)

    def _update_badge(self, s: dict, active: bool) -> None:
        cfg = self.services.config
        if active and cfg.show_overlay and not s["dry_run"]:
            self.badge.show_state(s["state"], s["macro_name"] or "macro", pretty_hotkey(cfg.hotkey_stop),
                                  s.get("countdown"))
        elif self.badge.isVisible():
            self.badge.hide()

    # ------------------------------------------------------------------ log
    def _visible(self, e: dict) -> bool:
        return e["kind"] != "action" or self.show_steps.isChecked()

    def _append_event(self, e: dict) -> None:
        if not self._visible(e):
            return
        item = QListWidgetItem(f"{_clock(e['ts'])}   {e.get('message') or e['kind']}")
        if e["level"] == "error":
            item.setForeground(QBrush(QColor("#ef4444")))
        elif e["level"] == "warn":
            item.setForeground(QBrush(QColor("#f59e0b")))
        self.log.addItem(item)
        while self.log.count() > 300:
            self.log.takeItem(0)
        self.log.scrollToBottom()

    def _rebuild_log(self) -> None:
        self.log.clear()
        for e in self._all_events:
            self._append_event(e)

    def _clear_log(self) -> None:
        self._all_events.clear()
        self.log.clear()

    def shutdown(self) -> None:
        self.timer.stop()
        self.badge.hide()
