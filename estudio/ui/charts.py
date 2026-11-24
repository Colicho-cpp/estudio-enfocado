"""Gráficos pintados a mano: mapa de constancia y barras de metas semanales."""

from datetime import date, timedelta

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QToolTip, QWidget

from .common import duration

MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
# (minutos mínimos, color): de menos a más estudio
LEVELS = [(0, "#2A2E37"), (1, "#26365A"), (30, "#34508C"), (60, "#4A6FC0"),
          (120, "#5B8DEF"), (180, "#9DB8F5")]


def short_hours(seconds):
    """45 min · 3 h · 3,5 h"""
    if seconds < 3600:
        return f"{int(seconds // 60)} min"
    text = f"{seconds / 3600:.1f}".rstrip("0").rstrip(".").replace(".", ",")
    return f"{text} h"


def level_color(seconds):
    minutes = seconds / 60
    color = LEVELS[0][1]
    for threshold, c in LEVELS:
        if seconds and minutes >= threshold:
            color = c
    return color


class Heatmap(QWidget):
    """Calendario tipo "mapa de calor": una columna por semana, una fila por día."""

    CELL, GAP, LEFT, TOP = 13, 3, 22, 18

    def __init__(self):
        super().__init__()
        self.data = {}
        self.setMouseTracking(True)
        self.setFixedHeight(self.TOP + 7 * (self.CELL + self.GAP) + 2)

    def set_data(self, data):
        self.data = data
        self.update()

    def weeks(self):
        return max(8, min(53, (self.width() - self.LEFT) // (self.CELL + self.GAP)))

    def first_day(self):
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        return monday - timedelta(weeks=self.weeks() - 1)

    def _cell_rect(self, week, weekday):
        step = self.CELL + self.GAP
        return QRectF(self.LEFT + week * step, self.TOP + weekday * step, self.CELL, self.CELL)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        small = QFont(p.font())
        small.setPointSizeF(8)
        p.setFont(small)
        today = date.today()
        start = self.first_day()
        p.setPen(QColor("#8A90A0"))
        for weekday, label in ((0, "L"), (2, "X"), (4, "V")):
            r = self._cell_rect(0, weekday)
            p.drawText(QRectF(0, r.y() - 2, self.LEFT - 6, self.CELL + 4),
                       Qt.AlignRight | Qt.AlignVCenter, label)
        last_month = None
        for week in range(self.weeks()):
            monday = start + timedelta(weeks=week)
            if monday.month != last_month:
                last_month = monday.month
                r = self._cell_rect(week, 0)
                p.setPen(QColor("#8A90A0"))
                p.drawText(QRectF(r.x(), 0, 40, self.TOP - 4),
                           Qt.AlignLeft | Qt.AlignVCenter, MONTHS[monday.month - 1])
            for weekday in range(7):
                d = monday + timedelta(days=weekday)
                if d > today:
                    continue
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(level_color(self.data.get(d, 0))))
                p.drawRoundedRect(self._cell_rect(week, weekday), 3, 3)
                if d == today:
                    p.setPen(QColor("#E6E8EE"))
                    p.setBrush(Qt.NoBrush)
                    p.drawRoundedRect(self._cell_rect(week, weekday).adjusted(-1, -1, 1, 1), 4, 4)

    def mouseMoveEvent(self, e):
        step = self.CELL + self.GAP
        x, y = e.position().x() - self.LEFT, e.position().y() - self.TOP
        if x < 0 or y < 0:
            QToolTip.hideText()
            return
        week, weekday = int(x // step), int(y // step)
        if week >= self.weeks() or weekday > 6:
            QToolTip.hideText()
            return
        d = self.first_day() + timedelta(weeks=week, days=weekday)
        if d > date.today():
            QToolTip.hideText()
            return
        secs = self.data.get(d, 0)
        QToolTip.showText(e.globalPosition().toPoint(),
                          f"{d.strftime('%d/%m/%Y')}: {duration(secs) if secs else 'sin estudio'}",
                          self)


class Legend(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(190, 16)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        small = QFont(p.font())
        small.setPointSizeF(8)
        p.setFont(small)
        p.setPen(QColor("#8A90A0"))
        p.drawText(QRectF(0, 0, 44, 16), Qt.AlignVCenter | Qt.AlignRight, "Menos")
        x = 50
        p.setPen(Qt.NoPen)
        for _, c in LEVELS:
            p.setBrush(QColor(c))
            p.drawRoundedRect(QRectF(x, 2, 12, 12), 3, 3)
            x += 15
        p.setPen(QColor("#8A90A0"))
        p.drawText(QRectF(x + 4, 0, 40, 16), Qt.AlignVCenter | Qt.AlignLeft, "Más")


class GoalBars(QWidget):
    """Progreso hacia la meta semanal: (nombre, color, segundos hechos, segundos meta)."""

    ROW = 32

    def __init__(self):
        super().__init__()
        self.rows = []

    def set_rows(self, rows):
        self.rows = rows
        self.setFixedHeight(max(1, len(rows)) * self.ROW + 4)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        label_w, value_w = 150, 130
        bar_w = max(10, self.width() - label_w - value_w - 10)
        for i, (name, color, done, goal) in enumerate(self.rows):
            y = i * self.ROW
            ratio = min(1.0, done / goal) if goal else 0
            p.setPen(QColor("#E6E8EE"))
            p.drawText(QRectF(0, y, label_w - 8, self.ROW), Qt.AlignVCenter | Qt.AlignLeft,
                       p.fontMetrics().elidedText(name, Qt.ElideRight, label_w - 8))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#2A2E37"))
            p.drawRoundedRect(QRectF(label_w, y + 10, bar_w, self.ROW - 20), 6, 6)
            if ratio:
                p.setBrush(QColor("#27AE60" if ratio >= 1 else color))
                p.drawRoundedRect(QRectF(label_w, y + 10, max(8, bar_w * ratio), self.ROW - 20), 6, 6)
            p.setPen(QColor("#6FCF97" if ratio >= 1 else "#A8AEBC"))
            text = f"{short_hours(done)} de {short_hours(goal)}" + ("  ✓" if ratio >= 1 else "")
            p.drawText(QRectF(label_w + bar_w + 10, y, value_w, self.ROW),
                       Qt.AlignVCenter | Qt.AlignLeft, text)
