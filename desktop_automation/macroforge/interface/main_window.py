"""The main window: a sidebar of pages, a status bar and the tray icon."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QCloseEvent, QIcon
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QMenu,
                               QMessageBox, QPushButton, QStackedWidget, QSystemTrayIcon, QVBoxLayout, QWidget)

from .. import APP_NAME, __version__
from ..core.execution_manager import ACTIVE_STATES
from ..remote.server import RemoteServer
from ..services import Services
from .about_page import AboutPage
from .dashboard import Dashboard
from .editor_page import EditorPage
from .library_page import LibraryPage
from .prompts_ui import PromptBridge, PromptPresenter
from .recorder_page import RecorderPage
from .settings_page import SettingsPage
from .theme import stylesheet

PAGES = ["Dashboard", "Macro Editor", "Recorder", "Saved Macros", "Settings", "About"]


class MainWindow(QMainWindow):
    def __init__(self, services: Services, remote: RemoteServer, icon: QIcon | None = None):
        super().__init__()
        self.services = services
        self.remote = remote
        self.setWindowTitle(f"{APP_NAME}")
        if icon is not None:
            self.setWindowIcon(icon)
        self.resize(1180, 780)
        self.setMinimumSize(980, 640)

        # ------------------------------------------------------------ pages
        self.dashboard = Dashboard(services)
        self.editor = EditorPage(services)
        self.recorder = RecorderPage(services)
        self.library = LibraryPage(services)
        self.settings = SettingsPage(services, remote)
        self.about = AboutPage()
        self.pages: list[QWidget] = [self.dashboard, self.editor, self.recorder, self.library, self.settings, self.about]
        self.stack = QStackedWidget()
        for p in self.pages:
            self.stack.addWidget(p)

        # ------------------------------------------------------------ sidebar
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(0, 18, 0, 14)
        sl.setSpacing(0)
        brand = QLabel(f"  {APP_NAME}")
        brand.setStyleSheet("font-size: 19px; font-weight: 800; padding: 6px 18px 16px 14px;")
        sl.addWidget(brand)
        self.nav = QButtonGroup(self)
        self.nav.setExclusive(True)
        self.nav_buttons: list[QPushButton] = []
        for i, name in enumerate(PAGES):
            b = QPushButton(name)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, idx=i: self.go(idx))
            self.nav.addButton(b, i)
            self.nav_buttons.append(b)
            sl.addWidget(b)
        sl.addStretch(1)
        self.emergency_note = QLabel("")
        self.emergency_note.setWordWrap(True)
        self.emergency_note.setProperty("muted", True)
        self.emergency_note.setStyleSheet("padding: 0 16px 6px 16px; font-size: 12px;")
        sl.addWidget(self.emergency_note)
        self.side_stop = QPushButton("■  STOP")
        self.side_stop.setProperty("kind", "stop")
        self.side_stop.setStyleSheet("margin: 0 14px; font-size: 15px; padding: 12px;")
        self.side_stop.clicked.connect(lambda: services.emergency.panic())
        sl.addWidget(self.side_stop)

        central = QWidget()
        lay = QHBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(sidebar)
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(central)
        self.status_label = QLabel("")
        self.statusBar().addPermanentWidget(self.status_label, 1)

        # ------------------------------------------------------------ prompts (confirmations, text entry)
        self.prompt_bridge = PromptBridge(services.prompts, self)
        self.presenter = PromptPresenter(self.prompt_bridge, self)
        self.prompt_bridge.notify.connect(self._notify)

        # ------------------------------------------------------------ wiring between pages
        self.editor.saved.connect(self._library_changed)
        self.editor.show_dashboard.connect(self._show_dashboard_for)
        self.library.changed.connect(self._library_changed)
        self.library.edit_requested.connect(self._edit_macro)
        self.library.dashboard_requested.connect(self._show_dashboard_for)
        self.recorder.saved.connect(self._library_changed)
        self.recorder.open_in_editor.connect(self._edit_macro)
        self.recorder.show_dashboard.connect(lambda: self.go(0))
        self.settings.theme_changed.connect(self.apply_theme)
        self.dashboard.run_state_changed.connect(self._run_state_changed)

        # ------------------------------------------------------------ tray
        self.tray: QSystemTrayIcon | None = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(icon or QIcon(), self)
            menu = QMenu()
            menu.addAction("Show MacroForge", self._raise)
            menu.addAction("Emergency STOP", lambda: services.emergency.panic())
            menu.addSeparator()
            menu.addAction("Quit", self.close)
            self.tray.setContextMenu(menu)
            self.tray.setToolTip(APP_NAME)
            self.tray.activated.connect(lambda reason: self._raise() if reason == QSystemTrayIcon.Trigger else None)
            self.tray.show()

        self.go(0)
        self._run_state_changed("idle")

    # ================================================================== navigation
    def go(self, index: int) -> bool:
        current = self.stack.currentIndex()
        if current != index and 0 <= current < len(self.pages) and not self.pages[current].can_leave():
            self.nav_buttons[current].setChecked(True)
            return False
        self.stack.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)
        self.pages[index].on_show()
        return True

    def _show_dashboard_for(self, macro_id: str) -> None:
        if self.go(0) and macro_id:
            self.dashboard.select_macro(macro_id)

    def _edit_macro(self, macro_id: str) -> None:
        if self.go(1):
            self.editor.open_macro(macro_id)

    def _library_changed(self, _macro_id: str = "") -> None:
        self.library.refresh()
        self.dashboard.refresh_macros()

    # ================================================================== run state / notifications
    def _run_state_changed(self, state: str) -> None:
        active = state in ACTIVE_STATES or state == "paused"
        self.side_stop.setEnabled(active)
        cfg = self.services.config
        from .widgets import pretty_hotkey
        self.emergency_note.setText(f"Stop anywhere: {pretty_hotkey(cfg.hotkey_stop)}")
        names = {"idle": "Ready", "preflight": "Waiting for approval", "countdown": "Starting…", "running": "Running",
                 "paused": "Paused", "stopping": "Stopping…", "finished": "Finished", "stopped": "Stopped",
                 "failed": "Failed"}
        self.status_label.setText(f"  {names.get(state, state)}   ·   {self.services.macros.macros_dir}")
        if self.tray:
            self.tray.setToolTip(f"{APP_NAME} - {names.get(state, state)}")

    def _notify(self, payload: dict) -> None:
        text = payload.get("message", "")
        self.statusBar().showMessage(text, 8000)
        if self.tray and self.tray.supportsMessages() and (not self.isActiveWindow() or self.isMinimized()):
            level = {"error": QSystemTrayIcon.Critical, "warning": QSystemTrayIcon.Warning}.get(
                payload.get("level"), QSystemTrayIcon.Information)
            self.tray.showMessage(payload.get("title", APP_NAME), text, level, 6000)

    def _raise(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    # ================================================================== theme / close
    def apply_theme(self, theme: str) -> None:
        QApplication.instance().setStyleSheet(stylesheet(theme))

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.services.manager.is_active:
            box = QMessageBox(QMessageBox.Warning, "Automation is running",
                              "A macro is still running. Stop it and quit?",
                              QMessageBox.Yes | QMessageBox.No, self)
            box.setDefaultButton(QMessageBox.No)
            if box.exec() != QMessageBox.Yes:
                event.ignore()
                return
            self.services.manager.stop("Application closed")
            self.services.manager.wait(3)
        if not self.stack.currentWidget().can_leave():
            event.ignore()
            return
        if self.editor.dirty and not self.editor.can_leave():
            event.ignore()
            return
        self.dashboard.shutdown()
        self.recorder.shutdown()
        self.prompt_bridge.close()
        if self.tray:
            self.tray.hide()
        super().closeEvent(event)
