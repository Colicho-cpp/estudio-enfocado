"""Punto de entrada: python app.py"""

import ctypes
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from estudio.db import Database
from estudio.ui.common import STYLESHEET
from estudio.ui.main_window import MainWindow


def main():
    if sys.platform == "win32":
        # Para que Windows muestre la app con su propio ícono en la barra de tareas.
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("EstudioEnfocado")
    app = QApplication(sys.argv)
    app.setApplicationName("Estudio Enfocado")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLESHEET)
    icon = Path(__file__).resolve().parent / "estudio" / "assets" / "icono.ico"
    if icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    db = Database()
    win = MainWindow(db)
    win.showMaximized()
    code = app.exec()
    db.close()
    sys.exit(code)


if __name__ == "__main__":
    main()
