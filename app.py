"""Punto de entrada: python app.py"""

import ctypes
import sys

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
    db = Database()
    win = MainWindow(db)
    win.show()
    code = app.exec()
    db.close()
    sys.exit(code)


if __name__ == "__main__":
    main()
