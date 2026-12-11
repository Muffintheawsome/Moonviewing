"""Settings: speed, safety, emergency shortcuts, appearance, displays and the phone app."""
from __future__ import annotations

import io

from PySide6.QtCore import QTimer, QUrl, Qt, Signal
from PySide6.QtGui import QCursor, QDesktopServices, QGuiApplication, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGridLayout,
                               QHBoxLayout, QLabel, QMessageBox, QPushButton, QSlider, QSpinBox, QVBoxLayout,
                               QWidget)

from ..core.emergency_controller import hotkey_problems
from ..remote.server import RemoteServer
from ..services import Services
from ..utils.configuration import data_dir
from .key_capture import capture_key
from .widgets import Card, Page, muted, pretty_hotkey, style_kind


class _Slider(QWidget):
    """A slider with a live value label."""

    def __init__(self, lo: int, hi: int, step: int, fmt: str, on_change):
        super().__init__()
        self.fmt = fmt
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(lo, hi)
        self.slider.setSingleStep(step)
        self.slider.setPageStep(step * 5)
        self.value_label = QLabel()
        self.value_label.setMinimumWidth(70)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.slider, 1)
        lay.addWidget(self.value_label)
        self.slider.valueChanged.connect(lambda v: (self.value_label.setText(self.fmt.format(v)), on_change(v)))

    def set(self, v: int) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(v)
        self.slider.blockSignals(False)
        self.value_label.setText(self.fmt.format(v))


class SettingsPage(Page):
    theme_changed = Signal(str)

    def __init__(self, services: Services, remote: RemoteServer, parent: QWidget | None = None):
        super().__init__("Settings", "Changes are saved automatically.", parent=parent)
        self.services = services
        self.remote = remote
        self.cfg = services.config
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(400)
        self._save_timer.timeout.connect(self.services.store.save)
        self._loading = True

        # ------------------------------------------------------------ speed
        self.speed = QComboBox()
        for v, t in (("fast", "Fast"), ("normal", "Normal"), ("precision", "Precision")):
            self.speed.addItem(t, v)
        self.mouse = _Slider(25, 400, 5, "{}%", lambda v: self._set("mouse_speed_pct", v))
        self.typing = _Slider(25, 400, 5, "{}%", lambda v: self._set("typing_speed_pct", v))
        self.delay = QSpinBox()
        self.delay.setRange(0, 60_000)
        self.delay.setSuffix(" ms")
        self.repeat = QSpinBox()
        self.repeat.setRange(1, 1_000_000)
        self.countdown = QSpinBox()
        self.countdown.setRange(0, 60)
        self.countdown.setSuffix(" s")
        self.speed.currentIndexChanged.connect(lambda _i: self._set("speed_mode", self.speed.currentData()))
        self.delay.valueChanged.connect(lambda v: self._set("execution_delay_ms", v))
        self.repeat.valueChanged.connect(lambda v: self._set("default_repeat_count", v))
        self.countdown.valueChanged.connect(lambda v: self._set("start_countdown_s", v))
        speed_card = Card("Speed")
        form = QFormLayout()
        form.addRow("Default speed mode", self.speed)
        form.addRow("Mouse speed", self.mouse)
        form.addRow("Typing speed", self.typing)
        form.addRow("Extra pause after every action", self.delay)
        form.addRow("Default repeat count", self.repeat)
        form.addRow("“Get ready” countdown before a run", self.countdown)
        speed_card.add(form)
        speed_card.add(muted(
            "Fast = quick moves, tiny pauses (forgiving apps). Normal = balanced. Precision = slow, steady moves "
            "and a check that the pointer really arrived. Sliders scale every macro on top of its mode. "
            "Speed is limited by the application you automate - it can only react as fast as it redraws; "
            "no setting makes it faster than that, and a too-fast macro on a slow app simply misses clicks."))
        self.body.addWidget(speed_card)

        # ------------------------------------------------------------ safety
        self.failsafe = QCheckBox("Fail-safe: moving the mouse into a screen corner stops everything")
        self.overlay = QCheckBox("Show an always-on-top “automation running” badge")
        self.user_mouse = QCheckBox("Pause if I move the mouse myself during a run")
        self.preflight = QCheckBox("Show a safety review before running macros with risky actions")
        self.minimize = QCheckBox("Minimise this window while a macro runs")
        self.max_hours = QDoubleSpinBox()
        self.max_hours.setRange(0.01, 72)
        self.max_hours.setDecimals(2)
        self.max_hours.setSuffix(" hours")
        for cb, key in ((self.failsafe, "failsafe_corner"), (self.overlay, "show_overlay"),
                        (self.user_mouse, "abort_on_user_mouse"), (self.preflight, "preflight_review"),
                        (self.minimize, "minimize_on_run")):
            cb.toggled.connect(lambda v, k=key: self._set(k, bool(v)))
        self.max_hours.valueChanged.connect(lambda v: self._set("max_run_hours", float(v)))
        safety = Card("Safety")
        for cb in (self.failsafe, self.overlay, self.user_mouse, self.preflight, self.minimize):
            safety.add(cb)
        row = QHBoxLayout()
        row.addWidget(QLabel("Hard time limit for any single run"))
        row.addWidget(self.max_hours)
        row.addStretch(1)
        safety.add(row)
        self.body.addWidget(safety)

        # ------------------------------------------------------------ hotkeys
        self.hotkey_labels: dict[str, QLabel] = {}
        hk = Card("Global shortcuts")
        grid = QGridLayout()
        for r, (key, caption) in enumerate((("hotkey_stop", "Emergency STOP"), ("hotkey_pause", "Pause / resume"),
                                            ("hotkey_privacy", "Recorder: hide typing"))):
            label = QLabel()
            label.setStyleSheet("font-weight: 700;")
            self.hotkey_labels[key] = label
            btn = QPushButton("Change…")
            btn.clicked.connect(lambda _=False, k=key, c=caption: self._change_hotkey(k, c))
            grid.addWidget(QLabel(caption), r, 0)
            grid.addWidget(label, r, 1)
            grid.addWidget(btn, r, 2)
        grid.setColumnStretch(1, 1)
        hk.add(grid)
        self.hotkey_status = muted("")
        hk.add(self.hotkey_status)
        self.body.addWidget(hk)

        # ------------------------------------------------------------ appearance
        self.theme = QComboBox()
        self.theme.addItem("Dark", "dark")
        self.theme.addItem("Light", "light")
        self.theme.currentIndexChanged.connect(self._theme_picked)
        look = Card("Appearance")
        row = QHBoxLayout()
        row.addWidget(QLabel("Theme"))
        row.addWidget(self.theme)
        row.addStretch(1)
        look.add(row)
        self.body.addWidget(look)

        # ------------------------------------------------------------ displays
        self.displays = QLabel()
        self.displays.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.cursor_label = QLabel()
        self.cursor_label.setStyleSheet("font-family: 'DejaVu Sans Mono', Consolas, monospace; font-weight: 700;")
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self._refresh_displays)
        disp = Card("Displays")
        disp.add(self.displays)
        disp.add(muted("Macros use these pixel coordinates. Monitor 0 = the whole desktop; 1, 2… = relative to that "
                       "monitor. Percent units keep working if the resolution changes."))
        row = QHBoxLayout()
        row.addWidget(QLabel("Mouse pointer is at"))
        row.addWidget(self.cursor_label)
        row.addStretch(1)
        row.addWidget(refresh)
        disp.add(row)
        self.body.addWidget(disp)
        self.cursor_timer = QTimer(self)
        self.cursor_timer.setInterval(150)
        self.cursor_timer.timeout.connect(self._tick_cursor)

        # ------------------------------------------------------------ phone app
        self.remote_on = QCheckBox("Enable the phone app (iPhone companion)")
        self.remote_lan = QCheckBox("Allow other devices on my Wi-Fi (needed for an iPhone)")
        self.remote_port = QSpinBox()
        self.remote_port.setRange(1024, 65535)
        self.regen = QPushButton("New pairing token")
        self.copy_btn = QPushButton("Copy pairing link")
        self.remote_status = QLabel("")
        self.remote_status.setWordWrap(True)
        self.remote_status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.qr = QLabel()
        self.qr.setFixedSize(190, 190)
        self.qr.setAlignment(Qt.AlignCenter)
        self.qr.setStyleSheet("background: white; border-radius: 8px;")
        self.remote_on.toggled.connect(self._remote_toggled)
        self.remote_lan.toggled.connect(lambda v: self._remote_changed("lan", bool(v)))
        self.remote_port.editingFinished.connect(lambda: self._remote_changed("port", self.remote_port.value()))
        self.regen.clicked.connect(self._regen)
        self.copy_btn.clicked.connect(self._copy_link)
        phone = Card("Phone app")
        left = QVBoxLayout()
        left.addWidget(self.remote_on)
        left.addWidget(self.remote_lan)
        prow = QHBoxLayout()
        prow.addWidget(QLabel("Port"))
        prow.addWidget(self.remote_port)
        prow.addStretch(1)
        left.addLayout(prow)
        left.addWidget(self.remote_status)
        brow = QHBoxLayout()
        brow.addWidget(self.regen)
        brow.addWidget(self.copy_btn)
        brow.addStretch(1)
        left.addLayout(brow)
        left.addStretch(1)
        both = QHBoxLayout()
        both.addLayout(left, 1)
        both.addWidget(self.qr, 0, Qt.AlignTop)
        phone.add(both)
        phone.add(muted(
            "On the iPhone: join the same Wi-Fi, scan the code with the Camera app, open the link in Safari, then "
            "Share → Add to Home Screen. The phone can start/stop/pause macros, edit them and answer yes/no "
            "questions - it cannot create or change “Launch program” actions or answer password prompts. "
            "Traffic is not encrypted: use it on a network you trust or over a VPN, and switch it off when unused."))
        self.body.addWidget(phone)

        data = QPushButton("Open data folder")
        data.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir()))))
        row = QHBoxLayout()
        row.addWidget(data)
        row.addStretch(1)
        self.body.addLayout(row)
        self.body.addStretch(1)
        self.load()

    # ================================================================== load / save
    def load(self) -> None:
        self._loading = True
        c = self.cfg
        self.speed.setCurrentIndex(max(0, self.speed.findData(c.speed_mode)))
        self.mouse.set(c.mouse_speed_pct)
        self.typing.set(c.typing_speed_pct)
        self.delay.setValue(c.execution_delay_ms)
        self.repeat.setValue(c.default_repeat_count)
        self.countdown.setValue(c.start_countdown_s)
        self.failsafe.setChecked(c.failsafe_corner)
        self.overlay.setChecked(c.show_overlay)
        self.user_mouse.setChecked(c.abort_on_user_mouse)
        self.preflight.setChecked(c.preflight_review)
        self.minimize.setChecked(c.minimize_on_run)
        self.max_hours.setValue(c.max_run_hours)
        self.theme.setCurrentIndex(max(0, self.theme.findData(c.theme)))
        for key, label in self.hotkey_labels.items():
            label.setText(pretty_hotkey(getattr(c, key)))
        self.remote_on.setChecked(self.remote.running)
        self.remote_lan.setChecked(c.remote.lan)
        self.remote_port.setValue(c.remote.port)
        self._loading = False
        self._refresh_remote()
        self._refresh_hotkey_status()
        self._refresh_displays()

    def _set(self, key: str, value) -> None:
        if self._loading:
            return
        setattr(self.cfg, key, value)
        self._save_timer.start()

    def on_show(self) -> None:
        self._refresh_displays()
        self._refresh_hotkey_status()
        self.cursor_timer.start()

    def hideEvent(self, e) -> None:
        self.cursor_timer.stop()
        super().hideEvent(e)

    def showEvent(self, e) -> None:
        self.cursor_timer.start()
        super().showEvent(e)

    # ================================================================== hotkeys
    def _change_hotkey(self, key: str, caption: str) -> None:
        text = capture_key(self, "hotkey", f"Shortcut for: {caption}")
        if not text:
            return
        problems = hotkey_problems(text)
        others = {getattr(self.cfg, k) for k in self.hotkey_labels if k != key}
        if problems:
            QMessageBox.warning(self, "Cannot use this shortcut", problems[0])
            return
        if text in others:
            QMessageBox.warning(self, "Already used", "Another MacroForge shortcut already uses this combination.")
            return
        setattr(self.cfg, key, text)
        self.hotkey_labels[key].setText(pretty_hotkey(text))
        self.services.store.save()
        self.services.emergency.start()
        self._refresh_hotkey_status()

    def _refresh_hotkey_status(self) -> None:
        em = self.services.emergency
        self.hotkey_status.setText("✔ Global shortcuts are active - they work even when MacroForge is in the "
                                   "background." if em.available else
                                   f"⚠ {em.error or 'Global shortcuts are not active.'}")

    # ================================================================== theme
    def _theme_picked(self) -> None:
        if self._loading:
            return
        self.cfg.theme = self.theme.currentData()
        self.services.store.save()
        self.theme_changed.emit(self.cfg.theme)

    # ================================================================== displays
    def _refresh_displays(self) -> None:
        screens = [(int(s.geometry().x() * s.devicePixelRatio()), int(s.geometry().y() * s.devicePixelRatio()),
                    int(s.geometry().width() * s.devicePixelRatio()), int(s.geometry().height() * s.devicePixelRatio()),
                    s is QGuiApplication.primaryScreen()) for s in QGuiApplication.screens()]
        monitors = self.services.monitors.refresh(screens)
        lines = [f"Monitor {m.index}{' (primary)' if m.primary else ''}: {m.width} × {m.height} at ({m.x}, {m.y})"
                 for m in monitors]
        scale = QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 1.0
        if abs(scale - 1.0) > 0.01:
            lines.append(f"Display scaling: {int(scale * 100)}% - coordinates above are real screen pixels.")
        self.displays.setText("\n".join(lines))

    def _tick_cursor(self) -> None:
        try:
            import pyautogui
            p = pyautogui.position()
            self.cursor_label.setText(f"{int(p.x)}, {int(p.y)}")
        except (Exception, SystemExit):
            p = QCursor.pos()
            self.cursor_label.setText(f"{p.x()}, {p.y()}")

    # ================================================================== phone app
    def _remote_toggled(self, on: bool) -> None:
        if self._loading:
            return
        self.cfg.remote.enabled = on
        if on:
            if not self.remote.start():
                self.cfg.remote.enabled = False
                self._loading = True
                self.remote_on.setChecked(False)
                self._loading = False
                QMessageBox.warning(self, "Phone app", self.remote.error or "The phone server could not start.")
        else:
            self.remote.stop()
        self.services.store.save()
        self._refresh_remote()

    def _remote_changed(self, key: str, value) -> None:
        if self._loading:
            return
        setattr(self.cfg.remote, key, value)
        self.services.store.save()
        if self.remote.running:
            self.remote.stop()
            if not self.remote.start():
                QMessageBox.warning(self, "Phone app", self.remote.error)
        self._refresh_remote()

    def _regen(self) -> None:
        if QMessageBox.question(self, "New pairing token", "Phones that are already paired will be disconnected "
                                "and must scan the new code. Continue?") != QMessageBox.Yes:
            return
        self.cfg.remote.token = ""
        self.cfg.remote.ensure_token()
        self.services.store.save()
        self._refresh_remote()

    def _copy_link(self) -> None:
        QApplication.clipboard().setText(self.remote.pairing_url())
        self.remote_status.setText(self.remote_status.text() + "\n(link copied)")

    def _refresh_remote(self) -> None:
        running = self.remote.running
        self.copy_btn.setEnabled(running)
        self.regen.setEnabled(True)
        self.remote_lan.setEnabled(True)
        if not running:
            self.remote_status.setText(self.remote.error or "The phone app is off. Nothing is listening on the network.")
            self.qr.clear()
            self.qr.setText("off")
            return
        urls = self.remote.urls()
        lines = ["Running at:  " + "   ".join(urls)]
        if not self.cfg.remote.lan:
            lines.append("⚠ Only this computer can connect. Tick “Allow other devices on my Wi-Fi” for the iPhone.")
        else:
            lines.append("⚠ Anyone on this network who gets the pairing token can control this computer.")
        self.remote_status.setText("\n".join(lines))
        self._draw_qr(self.remote.pairing_url())

    def _draw_qr(self, url: str) -> None:
        try:
            import segno
            buf = io.BytesIO()
            segno.make(url, error="m").save(buf, kind="png", scale=5, border=2)
            pix = QPixmap()
            pix.loadFromData(buf.getvalue(), "PNG")
            self.qr.setPixmap(pix.scaled(180, 180, Qt.KeepAspectRatio, Qt.FastTransformation))
        except Exception:
            self.qr.setText("QR code unavailable\n(install 'segno')")
