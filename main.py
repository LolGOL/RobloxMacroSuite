"""Entry point for Roblox Macro & Anti-AFK Suite."""

from __future__ import annotations

import logging
from pathlib import Path
import sys

# Ensure project root is on sys.path in source runs regardless of working directory
if not getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(__file__).resolve().parent
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))

from core.diagnostics import LOCAL, local_diagnostics
from core.paths import resource_path
from core.version import APP_VERSION

logger = logging.getLogger(__name__)
_SINGLE_INSTANCE_KEY = "RobloxMacroSuite_SingleInstance_v1"


def load_stylesheet() -> str:
    """Load bundled QSS stylesheet using PyInstaller sys._MEIPASS-aware path."""
    qss_path = resource_path("assets/style.qss")
    arrow_path = resource_path("assets/arrow_down.png").as_posix()
    if qss_path.is_file():
        qss = qss_path.read_text(encoding="utf-8")
        return qss.replace("__ARROW_DOWN__", arrow_path)
    from ui.theme import build_qss

    return build_qss(arrow_path)


def _notify_existing_instance() -> bool:
    """Return True if another instance is already running and was signaled to show."""
    from PySide6.QtNetwork import QLocalSocket

    socket = QLocalSocket()
    socket.connectToServer(_SINGLE_INSTANCE_KEY)
    if socket.waitForConnected(200):
        socket.write(b"SHOW")
        socket.waitForBytesWritten(200)
        socket.disconnectFromServer()
        return True
    return False


def _run_application() -> int:
    from PySide6.QtNetwork import QLocalServer
    from PySide6.QtWidgets import QApplication

    from core.win_input import enable_dpi_awareness
    from ui.app import RobloxMacroApp
    from ui.theme import make_ui_font

    enable_dpi_awareness()
    app = QApplication(sys.argv)
    app.setApplicationName("Roblox Macro & Anti-AFK Suite")
    app.setApplicationVersion(APP_VERSION)
    app.setQuitOnLastWindowClosed(False)
    app.setFont(make_ui_font(9))

    if _notify_existing_instance():
        return 0

    QLocalServer.removeServer(_SINGLE_INSTANCE_KEY)
    ipc_server = QLocalServer(app)
    if not ipc_server.listen(_SINGLE_INSTANCE_KEY):
        logger.warning("Could not listen for local instance notifications", extra=LOCAL)

    qss = load_stylesheet()
    if qss:
        app.setStyleSheet(qss)

    window = RobloxMacroApp()

    def _on_new_connection() -> None:
        conn = ipc_server.nextPendingConnection()
        if conn is not None:
            conn.waitForReadyRead(100)
            conn.close()
            conn.deleteLater()
        window.restore_from_tray()

    ipc_server.newConnection.connect(_on_new_connection)
    window.start_visibility()
    return app.exec()


def main() -> None:
    with local_diagnostics():
        try:
            return_code = _run_application()
        except Exception:
            logger.error("Application startup or event loop failed", extra=LOCAL, exc_info=True)
            raise
    sys.exit(return_code)


if __name__ == "__main__":
    main()
