"""Pestaña "Materias": crear, renombrar, cambiar color y archivar materias."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
    QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from .common import duration


class SubjectsTab(QWidget):
    changed = Signal()

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setObjectName("page")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 20, 28, 24)
        lay.setSpacing(12)

        t = QLabel("Materias")
        t.setObjectName("h1")
        s = QLabel("Tus bloques principales. Cada sesión suma tiempo a una materia.")
        s.setObjectName("muted")
        lay.addWidget(t)
        lay.addWidget(s)

        add = QHBoxLayout()
        self.name = QLineEdit()
        self.name.setPlaceholderText("Nombre, ej: Ecuaciones Diferenciales")
        self.name.returnPressed.connect(self._add)
        add_btn = QPushButton("Agregar materia")
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self._add)
        add.addWidget(self.name, 1)
        add.addWidget(add_btn)
        lay.addLayout(add)

        self.show_archived = QCheckBox("Mostrar archivadas")
        self.show_archived.toggled.connect(self.reload)
        lay.addWidget(self.show_archived)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Materia", "Meta semanal", "Tiempo total", "Estado"])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        h = self.tree.header()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for i in (1, 2, 3):
            h.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self.tree.itemSelectionChanged.connect(self._update_buttons)
        self.tree.itemDoubleClicked.connect(lambda *_: self._weekly())
        lay.addWidget(self.tree, 1)

        btns = QHBoxLayout()
        self.weekly_btn = QPushButton("Meta semanal…")
        self.weekly_btn.clicked.connect(self._weekly)
        self.rename_btn = QPushButton("Renombrar")
        self.rename_btn.clicked.connect(self._rename)
        self.color_btn = QPushButton("Cambiar color")
        self.color_btn.clicked.connect(self._color)
        self.archive_btn = QPushButton("Archivar")
        self.archive_btn.clicked.connect(self._archive)
        btns.addWidget(self.weekly_btn)
        btns.addWidget(self.rename_btn)
        btns.addWidget(self.color_btn)
        btns.addStretch(1)
        btns.addWidget(self.archive_btn)
        lay.addLayout(btns)
        self.reload()

    def reload(self):
        self.tree.clear()
        for s in self.db.subjects(include_archived=self.show_archived.isChecked()):
            weekly = duration(s["weekly_minutes"] * 60) if s["weekly_minutes"] else "—"
            item = QTreeWidgetItem([f"●  {s['name']}", weekly, duration(s["total_seconds"]),
                                    "Archivada" if s["archived"] else "Activa"])
            item.setForeground(0, QColor(s["color"]))
            item.setData(0, Qt.UserRole, dict(s))
            self.tree.addTopLevelItem(item)
        self._update_buttons()

    def _selected(self):
        items = self.tree.selectedItems()
        return items[0].data(0, Qt.UserRole) if items else None

    def _update_buttons(self):
        s = self._selected()
        for b in (self.weekly_btn, self.rename_btn, self.color_btn, self.archive_btn):
            b.setEnabled(s is not None)
        self.archive_btn.setText("Reactivar" if s and s["archived"] else "Archivar")

    def _weekly(self):
        s = self._selected()
        if not s:
            return
        current = (s["weekly_minutes"] or 0) / 60
        hours, ok = QInputDialog.getDouble(
            self, "Meta semanal",
            f"¿Cuántas horas por semana quieres dedicar a {s['name']}?\n(0 = sin meta)",
            current, 0, 80, 1, step=0.5)
        if ok:
            self.db.set_weekly_goal(s["id"], round(hours * 60))
            self.reload()
            self.changed.emit()

    def _add(self):
        name = self.name.text().strip()
        if not name:
            return
        try:
            self.db.add_subject(name)
        except Exception:
            QMessageBox.warning(self, "Materias", "Ya existe una materia con ese nombre.")
            return
        self.name.clear()
        self.reload()
        self.changed.emit()

    def _rename(self):
        s = self._selected()
        if not s:
            return
        name, ok = QInputDialog.getText(self, "Renombrar materia", "Nombre:", text=s["name"])
        if ok and name.strip():
            try:
                self.db.update_subject(s["id"], name=name)
            except Exception:
                QMessageBox.warning(self, "Materias", "Ya existe una materia con ese nombre.")
                return
            self.reload()
            self.changed.emit()

    def _color(self):
        s = self._selected()
        if not s:
            return
        color = QColorDialog.getColor(QColor(s["color"]), self, "Color de la materia")
        if color.isValid():
            self.db.update_subject(s["id"], color=color.name())
            self.reload()
            self.changed.emit()

    def _archive(self):
        s = self._selected()
        if s:
            self.db.update_subject(s["id"], archived=not s["archived"])
            self.reload()
            self.changed.emit()
