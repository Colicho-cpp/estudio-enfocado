"""Pestaña "Estadísticas": tiempo de hoy, de la semana y por materia."""

from datetime import date, datetime, timedelta
from html import escape

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLayout, QScrollArea, QVBoxLayout, QWidget,
)

from .charts import GoalBars, Heatmap, Legend
from .common import ACCENT, clock, duration

DAYS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]


def card(title):
    f = QFrame()
    f.setObjectName("card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(18, 14, 18, 16)
    lay.setSpacing(8)
    t = QLabel(title)
    t.setObjectName("h2")
    lay.addWidget(t)
    return f, lay


class HBars(QWidget):
    """Barras horizontales: (etiqueta, segundos, color)."""

    ROW = 30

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
        if not self.rows:
            p.setPen(QColor("#8A90A0"))
            p.drawText(self.rect(), Qt.AlignLeft | Qt.AlignVCenter, "Sin datos todavía.")
            return
        label_w, value_w = 150, 90
        bar_w = max(10, self.width() - label_w - value_w - 10)
        peak = max(r[1] for r in self.rows) or 1
        for i, (label, secs, color) in enumerate(self.rows):
            y = i * self.ROW
            p.setPen(QColor("#E6E8EE"))
            metrics = p.fontMetrics()
            p.drawText(QRectF(0, y, label_w - 8, self.ROW), Qt.AlignVCenter | Qt.AlignLeft,
                       metrics.elidedText(label, Qt.ElideRight, label_w - 8))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#2A2E37"))
            track = QRectF(label_w, y + 9, bar_w, self.ROW - 18)
            p.drawRoundedRect(track, 5, 5)
            p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(label_w, y + 9, max(6, bar_w * secs / peak), self.ROW - 18), 5, 5)
            p.setPen(QColor("#A8AEBC"))
            p.drawText(QRectF(label_w + bar_w + 10, y, value_w, self.ROW),
                       Qt.AlignVCenter | Qt.AlignLeft, duration(secs))


class DayColumns(QWidget):
    """Columnas verticales para los últimos días: (fecha, segundos)."""

    def __init__(self):
        super().__init__()
        self.days = []
        self.setFixedHeight(190)

    def set_days(self, days):
        self.days = days
        self.update()

    def paintEvent(self, _):
        if not self.days:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        top_pad, bottom_pad = 22, 24
        h = self.height() - top_pad - bottom_pad
        n = len(self.days)
        slot = self.width() / n
        bw = min(46, slot * 0.55)
        peak = max(s for _, s in self.days) or 1
        small = QFont(p.font())
        small.setPointSizeF(8.5)
        today = date.today()
        for i, (d, secs) in enumerate(self.days):
            x = i * slot + (slot - bw) / 2
            bh = h * secs / peak if secs else 0
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#2A2E37"))
            p.drawRoundedRect(QRectF(x, top_pad, bw, h), 6, 6)
            if secs:
                p.setBrush(QColor(ACCENT if d == today else "#3E5A93"))
                p.drawRoundedRect(QRectF(x, top_pad + h - max(bh, 6), bw, max(bh, 6)), 6, 6)
            p.setFont(small)
            p.setPen(QColor("#A8AEBC"))
            if secs:
                hours = secs / 3600
                txt = f"{hours:.1f} h".replace(".", ",") if hours >= 1 else f"{secs // 60} min"
                p.drawText(QRectF(i * slot, 0, slot, top_pad - 4), Qt.AlignCenter, txt)
            p.setPen(QColor("#E6E8EE" if d == today else "#8A90A0"))
            label = "Hoy" if d == today else DAYS[d.weekday()]
            p.drawText(QRectF(i * slot, self.height() - bottom_pad + 4, slot, bottom_pad - 4),
                       Qt.AlignCenter, label)


class StatsTab(QWidget):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.setObjectName("page")

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("page")
        scroll.setWidget(inner)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        lay = QVBoxLayout(inner)
        # Sin esto el contenido se aplasta en vez de hacer scroll en ventanas bajas.
        lay.setSizeConstraint(QLayout.SetMinimumSize)
        lay.setContentsMargins(28, 20, 28, 24)
        lay.setSpacing(14)
        t = QLabel("Estadísticas")
        t.setObjectName("h1")
        lay.addWidget(t)

        tiles = QGridLayout()
        tiles.setHorizontalSpacing(12)
        self.tiles = {}
        for col, (key, title) in enumerate((("today", "Hoy"), ("week", "Esta semana"),
                                            ("avg", "Promedio diario"),
                                            ("focus", "Concentración"))):
            f, l = card(title)
            l.itemAt(0).widget().setObjectName("muted")
            value = QLabel("—")
            value.setObjectName("statValue")
            sub = QLabel("")
            sub.setObjectName("muted")
            l.addWidget(value)
            l.addWidget(sub)
            self.tiles[key] = (value, sub)
            tiles.addWidget(f, 0, col)
        lay.addLayout(tiles)

        f, l = card("Constancia")
        self.streak_label = QLabel()
        self.streak_label.setTextFormat(Qt.RichText)
        l.addWidget(self.streak_label)
        self.heatmap = Heatmap()
        l.addWidget(self.heatmap)
        leg = QHBoxLayout()
        self.streak_hint = QLabel()
        self.streak_hint.setObjectName("muted")
        self.streak_hint.setStyleSheet("font-size:9pt;")
        leg.addWidget(self.streak_hint, 1)
        leg.addWidget(Legend())
        l.addLayout(leg)
        lay.addWidget(f)

        f, l = card("Metas semanales")
        self.weekly_hint = QLabel("Define cuántas horas por semana quieres dedicar a cada "
                                  "materia en la pestaña Materias.")
        self.weekly_hint.setObjectName("muted")
        self.weekly_hint.setWordWrap(True)
        self.weekly_bars = GoalBars()
        l.addWidget(self.weekly_hint)
        l.addWidget(self.weekly_bars)
        lay.addWidget(f)

        f, l = card("Últimos 7 días")
        self.days_chart = DayColumns()
        l.addWidget(self.days_chart)
        lay.addWidget(f)

        row = QHBoxLayout()
        row.setSpacing(12)
        f, l = card("Hoy por materia")
        self.today_bars = HBars()
        l.addWidget(self.today_bars)
        l.addStretch(1)
        row.addWidget(f, 1)
        f, l = card("Esta semana por materia")
        self.week_bars = HBars()
        l.addWidget(self.week_bars)
        l.addStretch(1)
        row.addWidget(f, 1)
        lay.addLayout(row)

        f, l = card("Distracciones esta semana")
        self.distract_summary = QLabel()
        self.distract_summary.setObjectName("muted")
        self.distract_bars = HBars()
        l.addWidget(self.distract_summary)
        l.addWidget(self.distract_bars)
        lay.addWidget(f)

        f, l = card("Tus estimaciones")
        self.estimate_label = QLabel()
        self.estimate_label.setWordWrap(True)
        self.estimate_label.setTextFormat(Qt.RichText)
        l.addWidget(self.estimate_label)
        lay.addWidget(f)

        f, l = card("Sesiones de hoy")
        self.sessions_box = QVBoxLayout()
        self.sessions_box.setSpacing(6)
        l.addLayout(self.sessions_box)
        lay.addWidget(f)
        lay.addStretch(1)

    def reload(self):
        today = date.today()
        monday = today - timedelta(days=today.weekday())

        t_total, t_n = self.db.total_between(today, today)
        w_total, w_n = self.db.total_between(monday, today)
        days = self.db.daily_totals(7)
        avg = sum(s for _, s in days) / 7
        self.tiles["today"][0].setText(duration(t_total))
        self.tiles["today"][1].setText(f"{t_n} sesión{'es' if t_n != 1 else ''}")
        self.tiles["week"][0].setText(duration(w_total))
        self.tiles["week"][1].setText(f"desde el lunes · {w_n} {'sesión' if w_n == 1 else 'sesiones'}")
        self.tiles["avg"][0].setText(duration(avg))
        self.tiles["avg"][1].setText(f"{sum(1 for _, s in days if s)} de 7 días")
        f_avg, f_n = self.db.focus_average(monday, today)
        self.tiles["focus"][0].setText(f"{f_avg:.1f} / 5".replace(".", ",") if f_n else "—")
        self.tiles["focus"][1].setText(
            f"semana · {f_n} {'sesión' if f_n == 1 else 'sesiones'}" if f_n
            else "califica al terminar")

        # ---- constancia
        threshold = int(self.db.get_setting("warmup_minutes", 10)) * 60
        current, best, today_counts = self.db.streaks(threshold)
        if current:
            self.streak_label.setText(
                f"<span style='font-size:15pt'>🔥 <b>{current}</b> "
                f"{'día' if current == 1 else 'días'} seguidos</span>"
                f"<span style='color:#8A90A0'> &nbsp;·&nbsp; mejor racha: {best}</span>")
        else:
            self.streak_label.setText(
                f"<span style='font-size:13pt'>Empieza una racha hoy</span>"
                f"<span style='color:#8A90A0'> &nbsp;·&nbsp; mejor racha: {best}</span>")
        mins = threshold // 60
        self.streak_hint.setText(
            f"Un día cuenta si estudiaste al menos {mins} min (tu calentamiento)."
            + ("" if today_counts or not current else " ¡Estudia hoy para no cortarla!"))
        self.heatmap.set_data(self.db.daily_map(today - timedelta(weeks=54), today))

        # ---- metas semanales
        weekly = self.db.weekly_progress()
        self.weekly_hint.setVisible(not weekly)
        self.weekly_bars.setVisible(bool(weekly))
        self.weekly_bars.set_rows(
            [(s["name"], s["color"], done, s["weekly_minutes"] * 60) for s, done in weekly])

        # ---- estimaciones
        ratio, n = self.db.estimate_accuracy()
        if not n:
            self.estimate_label.setText(
                "<span style='color:#8A90A0'>Cuando completes metas con tiempo estimado, "
                "aquí verás si sueles calcular bien cuánto te toma estudiar.</span>")
        else:
            x = f"{ratio:.1f}".replace(".", ",")
            if ratio > 1.15:
                tip = f"Sueles tardar más de lo que piensas: suma un {round((ratio - 1) * 100)} % a tus próximas estimaciones."
            elif ratio < 0.85:
                tip = "Terminas antes de lo que estimas: puedes ponerte metas un poco más ambiciosas."
            else:
                tip = "Tus estimaciones son muy acertadas. 👌"
            self.estimate_label.setText(
                f"En {n} {'meta completada' if n == 1 else 'metas completadas'} tardaste en "
                f"promedio <b>{x}×</b> lo estimado.<br><span style='color:#A8AEBC'>{tip}</span>")

        d_n, d_t = self.db.distraction_summary(monday, today)
        td_n, td_t = self.db.distraction_summary(today, today)
        if d_n:
            self.distract_summary.setText(
                f"Hoy: {td_n} {'vez' if td_n == 1 else 'veces'} ({duration(td_t)}) · "
                f"Semana: {d_n} {'vez' if d_n == 1 else 'veces'} ({duration(d_t)})")
        else:
            self.distract_summary.setText("Ninguna distracción detectada esta semana. 💪")
        self.distract_bars.set_rows(
            [(f"{r['name']} ({r['n']})", r["total_seconds"], "#EB5757")
             for r in self.db.distractions_by_name(monday, today)])
        self.distract_bars.setVisible(d_n > 0)

        self.days_chart.set_days(days)
        self.today_bars.set_rows([(r["name"], r["total_seconds"], r["color"])
                                  for r in self.db.totals_by_subject(today, today)])
        self.week_bars.set_rows([(r["name"], r["total_seconds"], r["color"])
                                 for r in self.db.totals_by_subject(monday, today)])

        while self.sessions_box.count():
            w = self.sessions_box.takeAt(0).widget()
            if w:
                w.deleteLater()
        rows = self.db.sessions_on(today)
        if not rows:
            empty = QLabel("Todavía no hay sesiones hoy.")
            empty.setObjectName("muted")
            self.sessions_box.addWidget(empty)
        for r in rows:
            start = datetime.strptime(r["started_at"], "%Y-%m-%d %H:%M:%S").strftime("%H:%M")
            goal = escape(r["goal_title"] or "Sin meta")
            extras = ""
            if r["focus"]:
                extras += f" · <span style='color:#F2C94C'>★ {r['focus']}</span>"
            if r["distraction_count"]:
                extras += f" · <span style='color:#FF9B9B'>📵 {r['distraction_count']}</span>"
            lbl = QLabel(
                f"<span style='color:{r['subject_color']}'>●</span>&nbsp; "
                f"<b>{start}</b> · {clock(r['active_seconds'])} · "
                f"{escape(r['subject_name'])} — <span style='color:#A8AEBC'>{goal}</span>"
                f"{extras}")
            lbl.setTextFormat(Qt.RichText)
            lbl.setWordWrap(True)
            self.sessions_box.addWidget(lbl)
