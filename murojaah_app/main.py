"""Application entry point for Murojaah Ceria."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure murojaah_app is on sys.path whether run directly or via package path.
_APP_DIR = Path(__file__).resolve().parent
if str(_APP_DIR) not in sys.path:
    sys.path.insert(0, str(_APP_DIR))

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QApplication

from core.constants import APP_TITLE
from core.game_engine import GameEngine
from data.file_manager import FileManager
from ui.custom_widgets import load_bundled_fonts
from ui.main_window import MainWindow


def main() -> int:
    """Initialize Qt, load local data and fonts, then launch the main window."""
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setFont(QFont("Segoe UI", 10))
    load_bundled_fonts()

    engine = GameEngine(file_manager=FileManager())
    window = MainWindow(engine=engine)
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
