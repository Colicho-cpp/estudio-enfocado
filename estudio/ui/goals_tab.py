"""Pestaña "Metas": cola de metas por materia y tiempo invertido en cada una."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
    QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from .common import duration


class GoalsTab(QWidget):
    study_goal = Signal(int, int)  # subject_id, goal_id

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setObjectName("page")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 20, 28, 24)
        lay.setSpacing(12)

        t = QLabel("Metas")
        t.setObjectName("h1")
        s = QLabel("Anota tus metas por adelantado: al sentarte solo eliges una y arrancas.")
        s.setObjectName("muted")
        lay.addWidget(t)
        lay.addWidget(s)

        add = QHBoxLayout()
        self.subject_combo = QComboBox()
        self.subject_combo.setMinimumWidth(170)
        self.new_goal = QLineEdit()
        self.new_goal.setPlaceholderText("Nueva meta, ej: Resolver ejercicios 1 al 10 de la guía 3")
        self.new_goal.returnPressed.connect(self._add)
        add_btn = QPushButton("Agregar")
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self._add)
        add.addWidget(self.subject_combo)
        add.addWidget(self.new_goal, 1)
        add.addWidget(add_btn)
        lay.addLayout(add)

        filt = QHBoxLayout()
        filt.addWidget(QLabel("Ver:"))
        self.filter_combo = QComboBox()
        self.filter_combo.currentIndexChanged.connect(self.reload_list)
        self.show_done = QCheckBox("Mostrar completadas")
        self.show_done.toggled.connect(self.reload_list)
        filt.addWidget(self.filter_combo)
        filt.addWidget(self.show_done)
        filt.addStretch(1)
        lay.addLayout(filt)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Meta", "Materia", "Tiempo", "Sesiones", "Estado"])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        h = self.tree.header()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for i in range(1, 5):
            h.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self.tree.itemDoubleClicked.connect(lambda *_: self._study())
        self.tree.itemSelectionChanged.connect(self._update_buttons)
        lay.addWidget(self.tree, 1)

        btns = QHBoxLayout()
        self.study_btn = QPushButton("▶ Estudiar esta meta")
        self.study_btn.setObjectName("primary")
        self.study_btn.clicked.connect(self._study)
        self.done_btn = QPushButton("Marcar completada")
        self.done_btn.clicked.connect(self._toggle_done)
        self.rename_btn = QPushButton("Renombrar")
        self.rename_btn.clicked.connect(self._rename)
        self.del_btn = QPushButton("Eliminar")
        self.del_btn.setObjectName("danger")
        self.del_btn.clicked.connect(self._delete)
        btns.addWidget(self.study_btn)
        btns.addWidget(self.done_btn)
        btns.addWidget(self.rename_btn)
        btns.addStretch(1)
        btns.addWidget(self.del_btn)
        lay.addLayout(btns)
        self.reload()

    def reload(self):
        subjects = self.db.subjects()
        for combo, with_all in ((self.subject_combo, False), (self.filter_combo, True)):
            cur = combo.currentData()
            combo.blockSignals(True)
            combo.clear()
            if with_all:
                combo.addItem("Todas las materias", None)
            for s in subjects:
                combo.addItem(s["name"], s["id"])
            idx = combo.findData(cur)
            combo.setCurrentIndex(idx if idx >= 0 else 0)
            combo.blockSignals(False)
        self.reload_list()

    def reload_list(self):
        sel = self._selected()
        sel_id = sel["id"] if sel else None
        self.tree.clear()
        for g in self.db.goals(self.filter_combo.currentData(), self.show_done.isChecked()):
            item = QTreeWidgetItem([
                g["title"], g["subject_name"], duration(g["total_seconds"]),
                str(g["session_count"]), "✓ Completada" if g["done"] else "Pendiente",
            ])
            item.setData(0, Qt.UserRole, dict(g))
            item.setForeground(1, QColor(g["subject_color"]))
            if g["done"]:
                for c in (0, 4):
                    item.setForeground(c, QColor("#6FCF97" if c == 4 else "#8A90A0"))
            self.tree.addTopLevelItem(item)
            if g["id"] == sel_id:
                item.setSelected(True)
        self._update_buttons()

    def _selected(self):
        items = self.tree.selectedItems()
        return items[0].data(0, Qt.UserRole) if items else None

    def _update_buttons(self):
        g = self._selected()
        for b in (self.study_btn, self.done_btn, self.rename_btn, self.del_btn):
            b.setEnabled(g is not None)
        self.done_btn.setText("Marcar pendiente" if g and g["done"] else "Marcar completada")

    def _add(self):
        sid = self.subject_combo.currentData()
        title = self.new_goal.text().strip()
        if sid is None:
            QMessageBox.information(self, "Metas", "Primero crea una materia en la pestaña Materias.")
            return
        if not title:
            return
        self.db.add_goal(sid, title)
        self.new_goal.clear()
        self.reload_list()

    def _study(self):
        g = self._selected()
        if g:
            if g["done"]:
                self.db.set_goal_done(g["id"], False)
            self.study_goal.emit(g["subject_id"], g["id"])

    def _toggle_done(self):
        g = self._selected()
        if g:
            self.db.set_goal_done(g["id"], not g["done"])
            self.reload_list()

    def _rename(self):
        g = self._selected()
        if not g:
            return
        title, ok = QInputDialog.getText(self, "Renombrar meta", "Meta:", text=g["title"])
        if ok and title.strip():
            self.db.rename_goal(g["id"], title)
            self.reload_list()

    def _delete(self):
        g = self._selected()
        if not g:
            return
        if QMessageBox.question(
            self, "Eliminar meta",
            f"¿Eliminar «{g['title']}»?\nEl tiempo estudiado se conserva en la materia.",
        ) == QMessageBox.Yes:
            self.db.delete_goal(g["id"])
            self.reload_list()
