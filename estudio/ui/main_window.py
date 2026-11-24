"""Ventana principal: une pestañas, sesión y mini contador."""

from PySide6.QtWidgets import QMainWindow, QMessageBox, QTabWidget

from ..session import StudySession
from .dialogs import StopDialog
from .floating import FloatingTimer
from .goals_tab import GoalsTab
from .stats_tab import StatsTab
from .study_tab import StudyTab
from .subjects_tab import SubjectsTab


class MainWindow(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.setWindowTitle("Estudio Enfocado")
        self.resize(860, 680)
        self.setMinimumSize(720, 560)

        self.session = StudySession(db, self)
        self.floating = FloatingTimer(self.session, db)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.study = StudyTab(db, self.session)
        self.goals = GoalsTab(db)
        self.subjects = SubjectsTab(db)
        self.stats = StatsTab(db)
        self.tabs.addTab(self.study, "Estudiar")
        self.tabs.addTab(self.goals, "Metas")
        self.tabs.addTab(self.subjects, "Materias")
        self.tabs.addTab(self.stats, "Estadísticas")
        self.tabs.currentChanged.connect(self._on_tab)
        self.setCentralWidget(self.tabs)

        self.study.start_requested.connect(self._on_started)
        self.study.stop_requested.connect(self.request_stop)
        self.study.subjects_changed.connect(self._reload_all)
        self.subjects.changed.connect(self._reload_all)
        self.goals.study_goal.connect(self._study_goal)
        self.floating.pause_clicked.connect(self.session.toggle_pause)
        self.floating.stop_clicked.connect(self.request_stop)
        self.floating.open_clicked.connect(self.bring_to_front)
        self.session.tick.connect(self._update_title)

        if not db.subjects():
            self.tabs.setCurrentWidget(self.subjects)
            self.subjects.name.setFocus()

    # ------------------------------------------------------------ navegación
    def _on_tab(self, _):
        w = self.tabs.currentWidget()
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
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _update_title(self):
        from .common import clock
        if self.session.active:
            self.setWindowTitle(f"{clock(self.session.total_seconds())} · Estudio Enfocado")

    # ------------------------------------------------------------ sesión
    def _on_started(self):
        self.tabs.setCurrentWidget(self.study)
        self.floating.show_in_corner()
        if self.db.get_setting("minimize_on_start", "1") == "1":
            self.showMinimized()

    def request_stop(self):
        if not self.session.active:
            return True
        self.bring_to_front()
        dlg = StopDialog(self.session, self)
        if dlg.exec() != StopDialog.Accepted:
            return False
        subject_id = self.session.subject["id"]
        self.session.stop(dlg.left_off, dlg.goal_done)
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
        event.accept()
