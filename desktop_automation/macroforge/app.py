"""Starts the desktop application."""
from __future__ import annotations

import sys

from . import APP_NAME
from .remote.server import RemoteServer
from .services import Services, build_services
from .utils.logging_setup import get_logger, setup_logging
from .utils.paths import resource_path

log = get_logger("app")


def run_gui(argv: list[str] | None = None, services: Services | None = None) -> int:
    """Open the main window.  Returns the process exit code."""
    try:
        from PySide6.QtGui import QGuiApplication, QIcon
        from PySide6.QtWidgets import QApplication, QMessageBox
    except Exception as exc:                          # PySide6 missing / no Qt platform plugin
        print(f"The window could not start ({exc}).\nInstall the requirements: pip install -r requirements.txt\n"
              "You can still use the command line: python main.py --help", file=sys.stderr)
        return 2

    setup_logging()
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(True)
    app.setStyle("Fusion")
    icon_file = resource_path("icon.png")
    icon = QIcon(str(icon_file)) if icon_file.exists() else QIcon()
    app.setWindowIcon(icon)

    from .interface.main_window import MainWindow
    from .interface.theme import stylesheet

    services = services or build_services()
    services.ensure_samples()
    cfg = services.config
    app.setStyleSheet(stylesheet(cfg.theme))
    screens = [(int(s.geometry().x() * s.devicePixelRatio()), int(s.geometry().y() * s.devicePixelRatio()),
                int(s.geometry().width() * s.devicePixelRatio()), int(s.geometry().height() * s.devicePixelRatio()),
                s is QGuiApplication.primaryScreen()) for s in QGuiApplication.screens()]
    services.monitors.refresh(screens)

    remote = RemoteServer(services)
    if cfg.remote.enabled and not remote.start():
        log.warning(remote.error)

    services.emergency.start()                         # global stop / pause shortcuts
    window = MainWindow(services, remote, icon)
    window.show()
    if cfg.remote.enabled and remote.error:
        QMessageBox.warning(window, "Phone app", remote.error)
    try:
        return app.exec()
    finally:
        services.manager.stop("Application closed")
        services.emergency.shutdown()
        remote.stop()
        services.store.save()
