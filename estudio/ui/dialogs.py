"""Diálogo de cierre de sesión."""

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout,
)

from .common import duration


class StopDialog(QDialog):
    FINISH = 1
    NEXT_GOAL = 2

    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Terminar sesión")
        self.setMinimumWidth(460)
        self.choice = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(10)

        title = QLabel(f"¡Bien! Estudiaste {duration(session.total_seconds())}")
        title.setObjectName("h2")
        lay.addWidget(title)
        if session.goal:
            g = QLabel(f"🎯 {session.goal['title']}")
            g.setWordWrap(True)
            g.setObjectName("muted")
            lay.addWidget(g)

        self.done_check = QCheckBox("Cumplí esta meta")
        lay.addWidget(self.done_check)

        lay.addSpacing(4)
        lbl = QLabel("📌 ¿Dónde te quedaste?")
        lbl.setStyleSheet("font-weight:600;")
        lay.addWidget(lbl)
        hint = QLabel("Una línea para tu yo del futuro: te lo mostraré cuando vuelvas.")
        hint.setObjectName("muted")
        hint.setStyleSheet("font-size:9pt;")
        lay.addWidget(hint)
        self.note = QPlainTextEdit()
        self.note.setPlaceholderText("ej: Terminé el ejercicio 12, sigue variación de parámetros")
        self.note.setFixedHeight(80)
        lay.addWidget(self.note)

        btns = QHBoxLayout()
        cancel = QPushButton("Seguir estudiando")
        cancel.clicked.connect(self.reject)
        nxt = QPushButton("Guardar y nueva meta")
        nxt.clicked.connect(lambda: self._finish(self.NEXT_GOAL))
        fin = QPushButton("Guardar y terminar")
        fin.setObjectName("primary")
        fin.setDefault(True)
        fin.clicked.connect(lambda: self._finish(self.FINISH))
        btns.addWidget(cancel)
        btns.addStretch(1)
        btns.addWidget(nxt)
        btns.addWidget(fin)
        lay.addLayout(btns)
        self.note.setFocus()

    def _finish(self, choice):
        self.choice = choice
        self.accept()

    @property
    def left_off(self):
        return self.note.toPlainText().strip()

    @property
    def goal_done(self):
        return self.done_check.isChecked()
