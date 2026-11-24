"""Pestaña "Estudiar": elegir materia y meta, y el contador en marcha."""

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QHBoxLayout, QInputDialog, QLabel, QMessageBox,
    QProgressBar, QPushButton, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from .common import WARM_COLOR, clock, duration, timer_view


def card():
    f = QFrame()
    f.setObjectName("card")
    return f


def left_off_box():
    box = QFrame()
    box.setObjectName("note")
    lay = QVBoxLayout(box)
    lay.setContentsMargins(14, 10, 14, 10)
    lay.setSpacing(2)
    title = QLabel("📌 Dónde te quedaste")
    title.setStyleSheet("font-weight:700; color:#9DB8F5;")
    text = QLabel()
    text.setWordWrap(True)
    meta = QLabel()
    meta.setObjectName("muted")
    meta.setStyleSheet("font-size:9pt;")
    lay.addWidget(title)
    lay.addWidget(text)
    lay.addWidget(meta)
    box.text_label, box.meta_label = text, meta
    return box


class StudyTab(QWidget):
    start_requested = Signal()
    stop_requested = Signal()
    subjects_changed = Signal()

    def __init__(self, db, session, parent=None):
        super().__init__(parent)
        self.db = db
        self.session = session
        self.setObjectName("page")

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_setup())
        self.stack.addWidget(self._build_running())
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 24)
        root.addWidget(self.stack)

        session.tick.connect(self._refresh_running)
        session.state_changed.connect(self._on_state)
        self.reload()

    # ================================================================ preparación
    def _build_setup(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(14)

        self.greeting = QLabel()
        self.greeting.setObjectName("h1")
        self.streak_label = QLabel()
        self.streak_label.setStyleSheet(f"color:{WARM_COLOR}; font-weight:700; font-size:12pt;")
        head = QHBoxLayout()
        head.addWidget(self.greeting)
        head.addStretch(1)
        head.addWidget(self.streak_label)
        sub = QLabel("Solo comprométete con los primeros minutos. El resto viene solo.")
        sub.setObjectName("muted")
        lay.addLayout(head)
        lay.addWidget(sub)

        c = card()
        cl = QVBoxLayout(c)
        cl.setContentsMargins(20, 18, 20, 20)
        cl.setSpacing(8)

        cl.addWidget(self._field_label("Materia"))
        row = QHBoxLayout()
        self.subject_combo = QComboBox()
        self.subject_combo.currentIndexChanged.connect(self._on_subject_changed)
        add_subj = QPushButton("+ Nueva")
        add_subj.clicked.connect(self._quick_add_subject)
        row.addWidget(self.subject_combo, 1)
        row.addWidget(add_subj)
        cl.addLayout(row)
        self.weekly_row = QWidget()
        wl = QHBoxLayout(self.weekly_row)
        wl.setContentsMargins(0, 2, 0, 0)
        self.weekly_bar = QProgressBar()
        self.weekly_bar.setRange(0, 1000)
        self.weekly_bar.setTextVisible(False)
        self.weekly_bar.setFixedHeight(6)
        self.weekly_text = QLabel()
        self.weekly_text.setObjectName("muted")
        self.weekly_text.setStyleSheet("font-size:9pt;")
        wl.addWidget(self.weekly_bar, 1)
        wl.addWidget(self.weekly_text)
        cl.addWidget(self.weekly_row)

        cl.addSpacing(6)
        cl.addWidget(self._field_label("Meta de esta sesión"))
        goal_row = QHBoxLayout()
        self.goal_combo = QComboBox()
        self.goal_combo.setEditable(True)
        self.goal_combo.setInsertPolicy(QComboBox.NoInsert)
        self.goal_combo.lineEdit().setPlaceholderText(
            "¿Qué vas a lograr? ej: Leer sección 4.6 de EDO")
        self.goal_combo.currentTextChanged.connect(self._on_goal_text)
        self.goal_combo.lineEdit().returnPressed.connect(self._try_start)
        self.estimate_spin = QSpinBox()
        self.estimate_spin.setRange(0, 600)
        self.estimate_spin.setSingleStep(5)
        self.estimate_spin.setSpecialValueText("Sin estimar")
        self.estimate_spin.setSuffix(" min")
        self.estimate_spin.setToolTip("¿Cuánto crees que te va a llevar esta meta en total?")
        self.estimate_spin.setMinimumWidth(115)
        goal_row.addWidget(self.goal_combo, 1)
        goal_row.addWidget(self.estimate_spin)
        cl.addLayout(goal_row)
        hint = QLabel("Escribe una meta nueva o elige una pendiente. A la derecha, cuánto "
                      "crees que te llevará (opcional).")
        hint.setObjectName("muted")
        hint.setStyleSheet("font-size:9pt;")
        cl.addWidget(hint)

        self.setup_left_off = left_off_box()
        cl.addSpacing(4)
        cl.addWidget(self.setup_left_off)
        lay.addWidget(c)

        opts = QHBoxLayout()
        opts.addWidget(QLabel("Calentamiento:"))
        self.warmup_spin = QSpinBox()
        self.warmup_spin.setRange(1, 60)
        self.warmup_spin.setSuffix(" min")
        self.warmup_spin.setValue(int(self.db.get_setting("warmup_minutes", 10)))
        self.warmup_spin.valueChanged.connect(
            lambda v: self.db.set_setting("warmup_minutes", v))
        opts.addWidget(self.warmup_spin)
        opts.addSpacing(18)
        self.minimize_check = QCheckBox("Minimizar y dejar solo el mini contador")
        self.minimize_check.setChecked(self.db.get_setting("minimize_on_start", "1") == "1")
        self.minimize_check.toggled.connect(
            lambda v: self.db.set_setting("minimize_on_start", int(v)))
        opts.addWidget(self.minimize_check)
        opts.addStretch(1)
        lay.addLayout(opts)

        self.start_btn = QPushButton("Empezar")
        self.start_btn.setObjectName("primary")
        self.start_btn.setProperty("class", "big")
        self.start_btn.setStyleSheet("font-size:13pt; padding:12px 34px;")
        self.start_btn.setCursor(Qt.PointingHandCursor)
        self.start_btn.clicked.connect(self._try_start)
        b = QHBoxLayout()
        b.addStretch(1)
        b.addWidget(self.start_btn)
        lay.addLayout(b)

        self.today_label = QLabel()
        self.today_label.setObjectName("muted")
        self.today_label.setAlignment(Qt.AlignRight)
        lay.addWidget(self.today_label)
        lay.addStretch(1)
        return page

    @staticmethod
    def _field_label(text):
        l = QLabel(text)
        l.setStyleSheet("font-weight:600; color:#A8AEBC;")
        return l

    # ================================================================ en marcha
    def _build_running(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(10)

        head = QHBoxLayout()
        self.run_dot = QLabel("●")
        self.run_subject = QLabel()
        self.run_subject.setObjectName("h2")
        head.addWidget(self.run_dot)
        head.addWidget(self.run_subject)
        head.addStretch(1)
        lay.addLayout(head)

        self.run_goal = QLabel()
        self.run_goal.setWordWrap(True)
        self.run_goal.setStyleSheet("font-size:13pt;")
        lay.addWidget(self.run_goal)
        self.run_estimate = QLabel()
        self.run_estimate.setObjectName("muted")
        lay.addWidget(self.run_estimate)

        c = card()
        cl = QVBoxLayout(c)
        cl.setContentsMargins(24, 22, 24, 22)
        cl.setSpacing(8)
        self.big_time = QLabel("00:00")
        self.big_time.setObjectName("bigTime")
        self.big_time.setAlignment(Qt.AlignCenter)
        self.run_status = QLabel()
        self.run_status.setAlignment(Qt.AlignCenter)
        self.run_status.setStyleSheet("font-size:12pt;")
        self.run_bar = QProgressBar()
        self.run_bar.setRange(0, 1000)
        self.run_bar.setTextVisible(False)
        self.run_bar.setFixedHeight(8)
        self.run_total = QLabel()
        self.run_total.setObjectName("muted")
        self.run_total.setAlignment(Qt.AlignCenter)
        cl.addWidget(self.big_time)
        cl.addWidget(self.run_status)
        cl.addSpacing(6)
        cl.addWidget(self.run_bar)
        cl.addWidget(self.run_total)
        lay.addWidget(c)

        self.run_left_off = left_off_box()
        lay.addWidget(self.run_left_off)

        btns = QHBoxLayout()
        btns.addStretch(1)
        self.pause_btn = QPushButton("Pausar")
        self.pause_btn.clicked.connect(self.session.toggle_pause)
        self.stop_btn = QPushButton("Terminar sesión")
        self.stop_btn.setObjectName("primary")
        self.stop_btn.clicked.connect(self.stop_requested.emit)
        btns.addWidget(self.pause_btn)
        btns.addWidget(self.stop_btn)
        btns.addStretch(1)
        lay.addLayout(btns)
        lay.addStretch(1)
        return page

    # ================================================================ datos
    def reload(self, keep_subject_id=None):
        current = keep_subject_id or self.subject_combo.currentData()
        self.subject_combo.blockSignals(True)
        self.subject_combo.clear()
        for s in self.db.subjects():
            self.subject_combo.addItem(f"●  {s['name']}", s["id"])
            self.subject_combo.setItemData(
                self.subject_combo.count() - 1, s["color"], Qt.ForegroundRole)
        if current is not None:
            idx = self.subject_combo.findData(current)
            if idx >= 0:
                self.subject_combo.setCurrentIndex(idx)
        self.subject_combo.blockSignals(False)
        self._on_subject_changed()
        self._refresh_greeting()

    def _refresh_greeting(self):
        h = datetime.now().hour
        self.greeting.setText(
            "Buenos días 👋" if h < 12 else "Buenas tardes 👋" if h < 20 else "Buenas noches 👋")
        from datetime import date
        threshold = int(self.db.get_setting("warmup_minutes", 10)) * 60
        streak, _, today_counts = self.db.streaks(threshold)
        self.streak_label.setText(
            f"🔥 {streak} {'día' if streak == 1 else 'días'}" if streak else "")
        self.streak_label.setToolTip(
            "Racha de días seguidos estudiando al menos el calentamiento"
            + ("" if today_counts else ". ¡Estudia hoy para mantenerla!"))
        total, n = self.db.total_between(date.today(), date.today())
        self.today_label.setText(
            f"Hoy llevas {duration(total)} en {n} sesión{'es' if n != 1 else ''}"
            if n else "Todavía no estudiaste hoy. ¡Es un buen momento!")

    def _on_subject_changed(self, *_):
        subject_id = self.subject_combo.currentData()
        self.goal_combo.blockSignals(True)
        self.goal_combo.clear()
        if subject_id is not None:
            for g in self.db.goals(subject_id):
                self.goal_combo.addItem(g["title"], g["id"])
        self.goal_combo.setCurrentIndex(-1)
        self.goal_combo.setEditText("")
        self.goal_combo.blockSignals(False)
        self.estimate_spin.setValue(0)
        self._refresh_weekly(subject_id)
        self._on_goal_text()

    def _refresh_weekly(self, subject_id):
        row = next((r for r in self.db.weekly_progress() if r[0]["id"] == subject_id), None)
        self.weekly_row.setVisible(row is not None)
        if row is not None:
            subject, done = row
            goal = subject["weekly_minutes"] * 60
            ratio = min(1.0, done / goal)
            self.weekly_bar.setValue(int(ratio * 1000))
            self.weekly_bar.setProperty("warm", ratio >= 1)
            self.weekly_bar.style().unpolish(self.weekly_bar)
            self.weekly_bar.style().polish(self.weekly_bar)
            self.weekly_text.setText(
                f"Esta semana: {duration(done)} de {duration(goal)}" + (" ✓" if ratio >= 1 else ""))

    def _selected_goal_id(self):
        text = self.goal_combo.currentText().strip()
        idx = self.goal_combo.findText(text, Qt.MatchFixedString)
        return self.goal_combo.itemData(idx) if idx >= 0 else None

    def _on_goal_text(self, *_):
        has_subject = self.subject_combo.currentData() is not None
        self.start_btn.setEnabled(has_subject and bool(self.goal_combo.currentText().strip()))
        goal_id = self._selected_goal_id()
        if goal_id is not None:
            goal = self.db.goal(goal_id)
            self.estimate_spin.setValue(goal["estimate_minutes"] or 0)
        self._fill_left_off(self.setup_left_off, self.subject_combo.currentData(), goal_id)

    def _fill_left_off(self, box, subject_id, goal_id):
        row = None
        if subject_id is not None:
            if goal_id is not None:
                row = self.db.last_left_off(subject_id, goal_id)
            if row is None:
                row = self.db.last_left_off(subject_id)
        box.setVisible(row is not None)
        if row is not None:
            box.text_label.setText(row["left_off"])
            when = datetime.strptime(row["started_at"], "%Y-%m-%d %H:%M:%S")
            extra = f" · {row['goal_title']}" if row["goal_title"] else ""
            box.meta_label.setText(when.strftime("%d/%m %H:%M") + extra)

    def select(self, subject_id, goal_id=None):
        idx = self.subject_combo.findData(subject_id)
        if idx >= 0:
            self.subject_combo.setCurrentIndex(idx)
        if goal_id is not None:
            gidx = self.goal_combo.findData(goal_id)
            if gidx >= 0:
                self.goal_combo.setCurrentIndex(gidx)
        self.goal_combo.setFocus()

    def _quick_add_subject(self):
        name, ok = QInputDialog.getText(self, "Nueva materia", "Nombre de la materia:")
        name = name.strip()
        if not ok or not name:
            return
        try:
            sid = self.db.add_subject(name)
        except Exception:
            QMessageBox.warning(self, "Nueva materia", "Ya existe una materia con ese nombre.")
            return
        self.reload(keep_subject_id=sid)
        self.subjects_changed.emit()
        self.goal_combo.setFocus()

    def _try_start(self):
        subject_id = self.subject_combo.currentData()
        title = self.goal_combo.currentText().strip()
        if subject_id is None:
            QMessageBox.information(self, "Empezar", "Primero crea o elige una materia.")
            return
        if not title:
            self.goal_combo.setFocus()
            return
        estimate = self.estimate_spin.value() or None
        goal_id = self._selected_goal_id()
        if goal_id is None:
            goal_id = self.db.add_goal(subject_id, title, estimate)
        else:
            self.db.set_goal_estimate(goal_id, estimate)
        self._goal_prev_seconds = self.db.goal_seconds(goal_id)
        subject = self.db.subject(subject_id)
        goal = self.db.goal(goal_id)
        self._fill_left_off(self.run_left_off, subject_id, goal_id)
        self.session.start(subject, goal)
        self.start_requested.emit()

    # ================================================================ refresco
    def _on_state(self):
        self.stack.setCurrentIndex(1 if self.session.active else 0)
        if self.session.active:
            s, g = self.session.subject, self.session.goal
            self.run_dot.setStyleSheet(f"color:{s['color']}; font-size:13pt;")
            self.run_subject.setText(s["name"])
            self.run_goal.setText(f"🎯 {g['title']}" if g else "")
            self.pause_btn.setText("Retomar" if not self.session.running else "Pausar")
        else:
            self.reload()

    def _refresh_running(self):
        if not self.session.active:
            return
        v = timer_view(self.session)
        self.big_time.setText(v.time_text)
        dim = v.paused or v.distracted
        self.big_time.setStyleSheet(f"color:{'#6A707E' if dim else '#E6E8EE'};")
        self.run_status.setText(v.status_text)
        color = "#FF9B9B" if v.distracted else WARM_COLOR if v.warm else "#A8AEBC"
        self.run_status.setStyleSheet(f"font-size:12pt; color:{color};")
        self.run_bar.setValue(int(v.progress * 1000))
        if self.run_bar.property("warm") != v.warm:
            self.run_bar.setProperty("warm", v.warm)
            self.run_bar.style().unpolish(self.run_bar)
            self.run_bar.style().polish(self.run_bar)
        tramo_differs = abs(self.session.total_seconds() - self.session.segment_seconds()) >= 1
        self.run_total.setText(v.total_text if (tramo_differs or v.paused) else "")
        goal = self.session.goal
        est = goal["estimate_minutes"] if goal else None
        if est:
            spent = getattr(self, "_goal_prev_seconds", 0) + self.session.total_seconds()
            over = spent > est * 60
            self.run_estimate.setText(
                f"⏱ Estimado {duration(est * 60)} · llevas {duration(spent)} en esta meta"
                + (" (te pasaste, ¡no pasa nada!)" if over else ""))
            self.run_estimate.setVisible(True)
        else:
            self.run_estimate.setVisible(False)
