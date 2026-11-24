"""Ventana principal: une pestañas, sesión, detector de distracciones y mini contador."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QMenu, QMessageBox, QSystemTrayIcon, QTabWidget,
)

from ..distractions import DistractionMonitor
from ..session import StudySession
from .common import clock
from .dialogs import StopDialog
from .distractions_tab import DistractionsTab
from .floating import FloatingTimer
from .goals_tab import GoalsTab
from .stats_tab import StatsTab
from .study_tab import StudyTab
from .subjects_tab import SubjectsTab

REMIND_EVERY = 120  # segundos: si la distracción sigue, se vuelve a avisar


class MainWindow(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.setWindowTitle("Estudio Enfocado")
        self.resize(860, 700)
        self.setMinimumSize(720, 560)

        self.session = StudySession(db, self)
        self.monitor = DistractionMonitor(db, self.session, self)
        self.floating = FloatingTimer(self.session, db)
        self._next_reminder = REMIND_EVERY

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.study = StudyTab(db, self.session)
        self.goals = GoalsTab(db)
        self.subjects = SubjectsTab(db)
        self.stats = StatsTab(db)
        self.distractions = DistractionsTab(db)
        self.tabs.addTab(self.study, "Estudiar")
        self.tabs.addTab(self.goals, "Metas")
        self.tabs.addTab(self.subjects, "Materias")
        self.tabs.addTab(self.stats, "Estadísticas")
        self.tabs.addTab(self.distractions, "Distracciones")
        self.tabs.currentChanged.connect(self._on_tab)
        self.setCentralWidget(self.tabs)

        self._build_tray()

        self.study.start_requested.connect(self._on_started)
        self.study.stop_requested.connect(self.request_stop)
        self.study.subjects_changed.connect(self._reload_all)
        self.subjects.changed.connect(self._reload_all)
        self.goals.study_goal.connect(self._study_goal)
        self.distractions.rules_changed.connect(self.monitor.reload_rules)
        self.floating.pause_clicked.connect(self.session.toggle_pause)
        self.floating.stop_clicked.connect(self.request_stop)
        self.floating.open_clicked.connect(self.bring_to_front)
        self.session.tick.connect(self._on_tick)
        self.monitor.started.connect(self._on_distraction)
        self.session.break_over.connect(self._on_break_over)

        if not db.subjects():
            self.tabs.setCurrentWidget(self.subjects)
            self.subjects.name.setFocus()

    # ------------------------------------------------------------ bandeja
    def _build_tray(self):
        self.tray = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(QApplication.windowIcon(), self)
        self.tray.setToolTip("Estudio Enfocado")
        menu = QMenu()
        menu.addAction("Abrir", self.bring_to_front)
        menu.addAction("Pausar / retomar", self.session.toggle_pause)
        menu.addSeparator()
        menu.addAction("Salir", self.close)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: self.bring_to_front()
            if reason == QSystemTrayIcon.Trigger else None)
        self.tray.messageClicked.connect(self.bring_to_front)
        self.tray.show()

    def notify(self, title, text, setting="notify_distractions"):
        if self.tray is not None and self.db.flag(setting, True):
            self.tray.showMessage(title, text, QSystemTrayIcon.Information, 6000)

    def _on_break_over(self):
        goal = self.session.goal["title"] if self.session.goal else "tu meta"
        self.notify("⏰ Descanso cumplido",
                    f"Cuando quieras, retoma «{goal}». Arranca con otro calentamiento.",
                    setting="notify_breaks")

    def _on_distraction(self, name):
        self._next_reminder = REMIND_EVERY
        subject = self.session.subject["name"] if self.session.subject else "tu meta"
        self.notify(f"📵 {name}", f"Se detectó {name}. ¿Volvemos a {subject}?")

    def _on_tick(self):
        if self.session.active:
            self.setWindowTitle(f"{clock(self.session.total_seconds())} · Estudio Enfocado")
        if self.session.distracted:
            secs = self.session.current_distraction_seconds()
            if secs >= self._next_reminder:
                self._next_reminder += REMIND_EVERY
                self.notify(f"📵 {self.session.distraction_name}",
                            f"Ya van {int(secs // 60)} min aquí. Tu meta te espera.")

    # ------------------------------------------------------------ navegación
    def _on_tab(self, _):
        w = self.tabs.currentWidget()
        self.distractions.set_live(w is self.distractions)
        if w is self.stats:
            self.stats.reload()
        elif w is self.goals:
            self.goals.reload()
        elif w is self.subjects:
            self.subjects.reload()
        elif w is self.study and not self.session.active:
            self.study.reload()

    def _reload_all(self):
        self.study.reload()
        self.goals.reload()

    def _study_goal(self, subject_id, goal_id):
        if self.session.active:
            QMessageBox.information(self, "Sesión en curso",
                                    "Termina la sesión actual antes de empezar otra meta.")
            return
        self.tabs.setCurrentWidget(self.study)
        self.study.reload(keep_subject_id=subject_id)
        self.study.select(subject_id, goal_id)

    def bring_to_front(self):
        # Quita solo "minimizada": si estaba maximizada, vuelve maximizada.
        self.setWindowState(self.windowState() & ~Qt.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    # ------------------------------------------------------------ sesión
    def _on_started(self):
        self.tabs.setCurrentWidget(self.study)
        self.floating.show_in_corner()
        if self.db.flag("minimize_on_start", True):
            self.showMinimized()

    def request_stop(self):
        if not self.session.active:
            return True
        self.session.end_distraction()
        self.bring_to_front()
        dlg = StopDialog(self.session, self)
        if dlg.exec() != StopDialog.Accepted:
            return False
        subject_id = self.session.subject["id"]
        self.session.stop(dlg.left_off, dlg.goal_done, dlg.focus)
        self.floating.hide()
        self.setWindowTitle("Estudio Enfocado")
        self.tabs.setCurrentWidget(self.study)
        self.study.reload(keep_subject_id=subject_id)
        if dlg.choice == StopDialog.NEXT_GOAL:
            self.study.select(subject_id)
        return True

    def closeEvent(self, event):
        if self.session.active and not self.request_stop():
            event.ignore()
            return
        self.floating.close()
        if self.tray is not None:
            self.tray.hide()
        event.accept()
