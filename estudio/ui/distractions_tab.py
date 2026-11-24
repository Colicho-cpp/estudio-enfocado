"""Pestaña "Distracciones": qué se detecta y cómo se avisa."""

import os

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMessageBox, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QWidget,
)

from ..distractions import foreground_window, match_rule


class RuleDialog(QDialog):
    def __init__(self, parent=None, name="", keywords=""):
        super().__init__(parent)
        self.setWindowTitle("Distracción")
        self.setMinimumWidth(420)
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit(name)
        self.name.setPlaceholderText("ej: YouTube")
        self.keywords = QLineEdit(keywords)
        self.keywords.setPlaceholderText("ej: youtube, shorts")
        form.addRow("Nombre", self.name)
        form.addRow("Palabras clave", self.keywords)
        lay.addLayout(form)
        hint = QLabel("Separadas por coma. Se buscan en el título de la ventana activa "
                      "(en el navegador, el título de la pestaña) y en el nombre del programa.")
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        hint.setStyleSheet("font-size:9pt;")
        lay.addWidget(hint)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Ok).setText("Guardar")
        btns.button(QDialogButtonBox.Cancel).setText("Cancelar")
        btns.accepted.connect(self._ok)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def _ok(self):
        if self.name.text().strip() and self.keywords.text().strip():
            self.accept()


class DistractionsTab(QWidget):
    rules_changed = Signal()

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setObjectName("page")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 20, 28, 24)
        lay.setSpacing(10)

        t = QLabel("Distracciones")
        t.setObjectName("h1")
        s = QLabel("Mientras estudias, la app mira qué ventana tienes al frente. "
                   "No bloquea nada: te avisa y lo anota.")
        s.setObjectName("muted")
        s.setWordWrap(True)
        lay.addWidget(t)
        lay.addWidget(s)

        for key, text in (
            ("detect_distractions", "Detectar distracciones mientras estudio"),
            ("discount_distractions", "Congelar el contador mientras estoy distraído "
                                      "(ese tiempo no cuenta como estudio)"),
            ("notify_distractions", "Mostrar notificación de Windows al detectar una distracción"),
        ):
            cb = QCheckBox(text)
            cb.setChecked(self.db.flag(key, True))
            cb.toggled.connect(lambda v, k=key: self.db.set_setting(k, int(v)))
            lay.addWidget(cb)

        lay.addSpacing(6)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Distracción", "Palabras clave"])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tree.header().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tree.itemChanged.connect(self._on_item_changed)
        self.tree.itemDoubleClicked.connect(lambda *_: self._edit())
        self.tree.itemSelectionChanged.connect(self._update_buttons)
        lay.addWidget(self.tree, 1)

        btns = QHBoxLayout()
        add = QPushButton("+ Agregar")
        add.clicked.connect(self._add)
        self.edit_btn = QPushButton("Editar")
        self.edit_btn.clicked.connect(self._edit)
        self.del_btn = QPushButton("Eliminar")
        self.del_btn.setObjectName("danger")
        self.del_btn.clicked.connect(self._delete)
        btns.addWidget(add)
        btns.addWidget(self.edit_btn)
        btns.addStretch(1)
        btns.addWidget(self.del_btn)
        lay.addLayout(btns)

        # Vista en vivo de la ventana activa, para armar reglas fácilmente.
        live = QFrame()
        live.setObjectName("note")
        ll = QVBoxLayout(live)
        ll.setContentsMargins(14, 10, 14, 10)
        ll.setSpacing(2)
        lt = QLabel("🔎 Ventana activa ahora")
        lt.setStyleSheet("font-weight:700; color:#9DB8F5;")
        self.live_label = QLabel("—")
        self.live_label.setWordWrap(True)
        self.live_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lh = QLabel("Cambia a otra ventana para ver qué detecta. Útil para elegir palabras clave.")
        lh.setObjectName("muted")
        lh.setStyleSheet("font-size:9pt;")
        ll.addWidget(lt)
        ll.addWidget(self.live_label)
        ll.addWidget(lh)
        lay.addWidget(live)

        note = QLabel("ℹ️ El celular no se puede detectar desde el PC: usa el modo "
                      "No molestar o Bienestar digital mientras estudias.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        note.setStyleSheet("font-size:9pt;")
        lay.addWidget(note)

        self._live_timer = QTimer(self)
        self._live_timer.setInterval(1000)
        self._live_timer.timeout.connect(self._update_live)
        self._own_pid = os.getpid()
        self._last_external = None
        self.reload()

    # ------------------------------------------------------------ lista
    def reload(self):
        self.tree.blockSignals(True)
        self.tree.clear()
        for r in self.db.rules():
            item = QTreeWidgetItem([r["name"], r["keywords"]])
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(0, Qt.Checked if r["enabled"] else Qt.Unchecked)
            item.setData(0, Qt.UserRole, dict(r))
            self.tree.addTopLevelItem(item)
        self.tree.blockSignals(False)
        self._update_buttons()

    def _selected(self):
        items = self.tree.selectedItems()
        return items[0].data(0, Qt.UserRole) if items else None

    def _update_buttons(self):
        has = self._selected() is not None
        self.edit_btn.setEnabled(has)
        self.del_btn.setEnabled(has)

    def _on_item_changed(self, item, column):
        if column != 0:
            return
        rule = item.data(0, Qt.UserRole)
        enabled = item.checkState(0) == Qt.Checked
        if bool(rule["enabled"]) != enabled:
            self.db.update_rule(rule["id"], enabled=enabled)
            rule["enabled"] = int(enabled)
            item.setData(0, Qt.UserRole, rule)
            self.rules_changed.emit()

    def _add(self):
        dlg = RuleDialog(self)
        if dlg.exec() == QDialog.Accepted:
            self.db.add_rule(dlg.name.text(), dlg.keywords.text())
            self.reload()
            self.rules_changed.emit()

    def _edit(self):
        r = self._selected()
        if not r:
            return
        dlg = RuleDialog(self, r["name"], r["keywords"])
        if dlg.exec() == QDialog.Accepted:
            self.db.update_rule(r["id"], name=dlg.name.text(), keywords=dlg.keywords.text())
            self.reload()
            self.rules_changed.emit()

    def _delete(self):
        r = self._selected()
        if r and QMessageBox.question(
                self, "Eliminar", f"¿Dejar de detectar «{r['name']}»?") == QMessageBox.Yes:
            self.db.delete_rule(r["id"])
            self.reload()
            self.rules_changed.emit()

    # ------------------------------------------------------------ vista en vivo
    def set_live(self, on):
        if on:
            self._update_live()
            self._live_timer.start()
        else:
            self._live_timer.stop()

    def _update_live(self):
        info = foreground_window()
        if info is not None and info.pid != self._own_pid:
            self._last_external = info
        info = self._last_external
        if info is None:
            self.live_label.setText("(cambia a otra ventana y vuelve)")
            return
        hit = match_rule(info, [dict(r) for r in self.db.rules(only_enabled=True)])
        verdict = f"  →  📵 se detectaría como {hit}" if hit else "  →  ✓ no es distracción"
        self.live_label.setText(f"{info.title or '(sin título)'}  ·  {info.process}{verdict}")
