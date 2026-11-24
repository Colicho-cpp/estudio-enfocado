"""Diálogo de cierre de sesión."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
    QVBoxLayout,
)

from .common import duration

FOCUS_LABELS = {
    1: "Muy disperso",
    2: "Me costó",
    3: "Normal",
    4: "Bien enfocado",
    5: "Súper enfocado",
}


class StopDialog(QDialog):
    FINISH = 1
    NEXT_GOAL = 2

    def __init__(self, session, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Terminar sesión")
        self.setMinimumWidth(480)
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
        if session.distraction_count:
            n = session.distraction_count
            d = QLabel(
                f"📵 Te distrajiste {n} {'vez' if n == 1 else 'veces'} "
                f"({duration(session.distraction_seconds)})"
                + (", ya descontado del tiempo." if session.db.flag("discount_distractions") else ".")
            )
            d.setStyleSheet("color:#FF9B9B;")
            d.setWordWrap(True)
            lay.addWidget(d)

        self.done_check = QCheckBox("Cumplí esta meta")
        lay.addWidget(self.done_check)

        # ---- concentración 1..5
        lay.addSpacing(4)
        lbl = QLabel("¿Qué tan concentrado estuviste?")
        lbl.setStyleSheet("font-weight:600;")
        lay.addWidget(lbl)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.focus_group = QButtonGroup(self)
        self.focus_group.setExclusive(True)
        for value in range(1, 6):
            b = QPushButton(str(value))
            b.setCheckable(True)
            b.setFixedSize(42, 36)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(FOCUS_LABELS[value])
            b.setStyleSheet(
                "QPushButton:checked{background:#5B8DEF;border-color:#5B8DEF;color:white;}")
            self.focus_group.addButton(b, value)
            row.addWidget(b)
        self.focus_hint = QLabel("Opcional")
        self.focus_hint.setObjectName("muted")
        row.addSpacing(8)
        row.addWidget(self.focus_hint)
        row.addStretch(1)
        self.focus_group.idClicked.connect(
            lambda v: self.focus_hint.setText(FOCUS_LABELS[v]))
        lay.addLayout(row)

        # ---- dónde me quedé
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

    @property
    def focus(self):
        value = self.focus_group.checkedId()
        return value if value > 0 else None
