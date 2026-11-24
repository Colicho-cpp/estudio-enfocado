"""Lógica del contador de estudio, independiente de la interfaz.

Cada vez que se empieza o se retoma (después de una pausa) comienza un nuevo
"tramo" con su propio calentamiento: los primeros N minutos (10 por defecto)
son el arranque, y a partir de ahí se cuenta el tiempo extra "en ritmo".
"""

import time

from PySide6.QtCore import QObject, QTimer, Signal

SAVE_EVERY = 15  # segundos entre guardados automáticos


class StudySession(QObject):
    tick = Signal()
    warmed_up = Signal()
    state_changed = Signal()

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._on_tick)
        self._reset()

    def _reset(self):
        self.session_id = None
        self.subject = None
        self.goal = None
        self._accum = 0.0          # segundos de tramos anteriores
        self._seg_start = None     # time.monotonic() del tramo actual
        self._warm_notified = False
        self._last_save = 0.0
        self.warmed_at = None      # segundos del tramo en que se entró en calor

    # ------------------------------------------------------------ estado
    @property
    def active(self):
        return self.session_id is not None

    @property
    def running(self):
        return self._seg_start is not None

    @property
    def warmup_seconds(self):
        try:
            minutes = int(self.db.get_setting("warmup_minutes", 10))
        except (TypeError, ValueError):
            minutes = 10
        return max(1, minutes) * 60

    def segment_seconds(self):
        if self._seg_start is None:
            return 0.0
        return time.monotonic() - self._seg_start

    def total_seconds(self):
        return self._accum + self.segment_seconds()

    def is_warm(self):
        return self.running and self.segment_seconds() >= self.warmup_seconds

    # ------------------------------------------------------------ acciones
    def start(self, subject, goal):
        if self.active:
            return
        self._reset()
        self.subject = subject
        self.goal = goal
        self.session_id = self.db.start_session(subject["id"], goal["id"] if goal else None)
        self._begin_segment()

    def pause(self):
        if not self.running:
            return
        self._accum += self.segment_seconds()
        self._seg_start = None
        self._timer.stop()
        self._save()
        self.state_changed.emit()
        self.tick.emit()

    def resume(self):
        if not self.active or self.running:
            return
        self._begin_segment()

    def toggle_pause(self):
        if self.running:
            self.pause()
        else:
            self.resume()

    def stop(self, left_off=None, goal_done=False):
        if not self.active:
            return
        total = self.total_seconds()
        self.db.finish_session(self.session_id, total, left_off)
        if goal_done and self.goal:
            self.db.set_goal_done(self.goal["id"], True)
        self._timer.stop()
        self._reset()
        self.state_changed.emit()
        return total

    # ------------------------------------------------------------ interno
    def _begin_segment(self):
        self._seg_start = time.monotonic()
        self._warm_notified = False
        self.warmed_at = None
        self._timer.start()
        self.state_changed.emit()
        self.tick.emit()

    def _save(self):
        if self.session_id is not None:
            self.db.update_session_time(self.session_id, self.total_seconds())
            self._last_save = time.monotonic()

    def _on_tick(self):
        if not self._warm_notified and self.segment_seconds() >= self.warmup_seconds:
            self._warm_notified = True
            self.warmed_at = self.segment_seconds()
            self.warmed_up.emit()
        if time.monotonic() - self._last_save >= SAVE_EVERY:
            self._save()
        self.tick.emit()
