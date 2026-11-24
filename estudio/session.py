"""Lógica del contador de estudio, independiente de la interfaz.

Cada vez que se empieza o se retoma (después de una pausa) comienza un nuevo
"tramo" con su propio calentamiento: los primeros N minutos (10 por defecto)
son el arranque, y a partir de ahí se cuenta el tiempo extra "en ritmo".

Mientras hay una distracción activa (Instagram, TikTok...) el contador se
congela si está activado "descontar el tiempo distraído": ese rato no es estudio.
"""

import time

from PySide6.QtCore import QObject, QTimer, Signal

SAVE_EVERY = 15  # segundos entre guardados automáticos


def suggested_break(studied_seconds):
    """Descanso proporcional: 1 minuto por cada 5 de estudio (50 min → 10 min).

    Tramos de menos de 5 minutos no sugieren descanso; el máximo es 20 minutos.
    """
    if studied_seconds < 5 * 60:
        return 0
    minutes = round(studied_seconds / 60 / 5)
    return max(3, min(20, minutes)) * 60


class StudySession(QObject):
    tick = Signal()
    warmed_up = Signal()
    state_changed = Signal()
    distraction_changed = Signal()
    break_over = Signal()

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
        self._accum = 0.0          # segundos estudiados en tramos anteriores
        self._seg_start = None     # time.monotonic() del inicio del tramo actual
        self._seg_lost = 0.0       # segundos distraídos descontados en el tramo actual
        self._warm_notified = False
        self._last_save = 0.0
        self.distraction_name = None
        self._distraction_start = None
        self._discount = True
        self.distraction_count = 0
        self.distraction_seconds = 0.0
        self._pause_start = None
        self.break_target = 0
        self._break_notified = False

    # ------------------------------------------------------------ estado
    @property
    def active(self):
        return self.session_id is not None

    @property
    def running(self):
        return self._seg_start is not None

    @property
    def distracted(self):
        return self.distraction_name is not None

    @property
    def warmup_seconds(self):
        try:
            minutes = int(self.db.get_setting("warmup_minutes", 10))
        except (TypeError, ValueError):
            minutes = 10
        return max(1, minutes) * 60

    def current_distraction_seconds(self, now=None):
        if self._distraction_start is None:
            return 0.0
        return (time.monotonic() if now is None else now) - self._distraction_start

    def segment_seconds(self, now=None):
        if self._seg_start is None:
            return 0.0
        now = time.monotonic() if now is None else now
        raw = now - self._seg_start
        if self._discount:
            raw -= self._seg_lost + self.current_distraction_seconds(now)
        return max(0.0, raw)

    def total_seconds(self):
        return self._accum + self.segment_seconds()

    def pause_seconds(self):
        if self._pause_start is None:
            return 0.0
        return time.monotonic() - self._pause_start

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
        self.end_distraction()
        seg = self.segment_seconds()
        self._accum += seg
        self._seg_start = None
        # El timer sigue corriendo durante la pausa para mostrar el descanso.
        self._pause_start = time.monotonic()
        self.break_target = suggested_break(seg)
        self._break_notified = False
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

    def stop(self, left_off=None, goal_done=False, focus=None):
        if not self.active:
            return
        self.end_distraction()
        total = self.total_seconds()
        self.db.finish_session(self.session_id, total, left_off, focus)
        if goal_done and self.goal:
            self.db.set_goal_done(self.goal["id"], True)
        self._timer.stop()
        self._reset()
        self.state_changed.emit()
        return total

    # ------------------------------------------------------------ distracciones
    def begin_distraction(self, name, since=None):
        if not self.running or self.distracted:
            return
        now = time.monotonic()
        since = now if since is None else since
        self.distraction_name = name
        self._distraction_start = max(since, self._seg_start)
        self.distraction_changed.emit()
        self.tick.emit()

    def end_distraction(self, now=None):
        """Cierra la distracción en curso. Devuelve los segundos que duró."""
        if not self.distracted:
            return 0.0
        now = time.monotonic() if now is None else now
        secs = self.current_distraction_seconds(now)
        if self._discount:
            self._seg_lost += secs
        self.distraction_count += 1
        self.distraction_seconds += secs
        self.db.add_distraction(self.session_id, self.distraction_name, secs)
        self.distraction_name = None
        self._distraction_start = None
        self.distraction_changed.emit()
        self.tick.emit()
        return secs

    # ------------------------------------------------------------ interno
    def _begin_segment(self):
        self._pause_start = None
        self.break_target = 0
        self._seg_start = time.monotonic()
        self._seg_lost = 0.0
        self._discount = self.db.flag("discount_distractions", True)
        self._warm_notified = False
        self._timer.start()
        self.state_changed.emit()
        self.tick.emit()

    def _save(self):
        if self.session_id is not None:
            self.db.update_session_time(self.session_id, self.total_seconds())
            self._last_save = time.monotonic()

    def _on_tick(self):
        if not self.running:
            if (self.break_target and not self._break_notified
                    and self.pause_seconds() >= self.break_target):
                self._break_notified = True
                self.break_over.emit()
            self.tick.emit()
            return
        if not self._warm_notified and self.segment_seconds() >= self.warmup_seconds:
            self._warm_notified = True
            self.warmed_up.emit()
        if time.monotonic() - self._last_save >= SAVE_EVERY:
            self._save()
        self.tick.emit()
