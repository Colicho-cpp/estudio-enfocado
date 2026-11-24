"""Utilidades compartidas por la interfaz: formatos de tiempo, tema y estado del contador."""

from dataclasses import dataclass

WARM_COLOR = "#F2994A"
DISTRACT_COLOR = "#EB5757"
ACCENT = "#5B8DEF"
WARM_MESSAGE_SECONDS = 12  # cuánto se muestra "¡Ya entraste en calor!" antes de pasar a "En ritmo"


def clock(seconds) -> str:
    seconds = int(max(0, seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def duration(seconds) -> str:
    seconds = int(max(0, seconds))
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    if h:
        return f"{h} h {m:02d} min"
    if m:
        return f"{m} min"
    return f"{seconds} s" if seconds else "0 min"


@dataclass
class TimerView:
    time_text: str
    status_text: str
    progress: float   # 0..1 del calentamiento
    warm: bool
    paused: bool
    total_text: str
    distracted: bool = False


def timer_view(session) -> TimerView:
    total = session.total_seconds()
    total_text = f"Total de la sesión: {clock(total)}"
    if not session.running:
        target = session.break_target
        if not target:
            return TimerView(clock(total), "En pausa · al retomar vuelve el calentamiento",
                             0.0, False, True, total_text)
        rest = session.pause_seconds()
        if rest < target:
            status = f"☕ Descanso · {clock(rest)} de {clock(target)}"
        else:
            status = "⏰ Descanso cumplido · ¡a retomar!"
        return TimerView(clock(total), status, min(1.0, rest / target), False, True, total_text)
    seg = session.segment_seconds()
    warm_s = session.warmup_seconds
    progress = min(1.0, seg / warm_s)
    warm = seg >= warm_s
    if session.distracted:
        status = (f"📵 {session.distraction_name} · {clock(session.current_distraction_seconds())}"
                  " · tu meta te espera")
        return TimerView(clock(seg), status, progress, warm, False, total_text, True)
    if not warm:
        return TimerView(clock(seg), f"Calentando · faltan {clock(warm_s - seg)}",
                         progress, False, False, total_text)
    extra = seg - warm_s
    if extra < WARM_MESSAGE_SECONDS:
        status = "🔥 ¡Ya entraste en calor!"
    else:
        status = f"🔥 En ritmo · +{clock(extra)}"
    return TimerView(clock(seg), status, 1.0, True, False, total_text)


STYLESHEET = """
* { font-family: "Segoe UI", sans-serif; font-size: 10.5pt; color: #E6E8EE; }
QMainWindow, QDialog, QWidget#page { background: #16181D; }
QTabWidget::pane { border: none; }
QTabBar::tab {
    background: transparent; color: #8A90A0; padding: 10px 18px;
    border: none; border-bottom: 2px solid transparent; font-weight: 600;
}
QTabBar::tab:selected { color: #E6E8EE; border-bottom: 2px solid #5B8DEF; }
QTabBar::tab:hover { color: #C8CCD6; }

QFrame#card {
    background: #1F2229; border: 1px solid #2A2E37; border-radius: 12px;
}
QFrame#note {
    background: #232733; border: 1px solid #343A48; border-left: 3px solid #5B8DEF;
    border-radius: 8px;
}
QLabel#h1 { font-size: 18pt; font-weight: 700; }
QLabel#h2 { font-size: 12.5pt; font-weight: 700; }
QLabel#muted { color: #8A90A0; }
QLabel#bigTime { font-size: 54pt; font-weight: 300; font-family: "Segoe UI Light", "Segoe UI"; }
QLabel#statValue { font-size: 20pt; font-weight: 700; }

QLineEdit, QComboBox, QSpinBox, QTextEdit, QPlainTextEdit {
    background: #12141A; border: 1px solid #2E333D; border-radius: 8px; padding: 7px 9px;
    selection-background-color: #5B8DEF;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border: 1px solid #5B8DEF;
}
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView {
    background: #1F2229; border: 1px solid #2E333D; selection-background-color: #2E3A55;
}

QPushButton {
    background: #262A33; border: 1px solid #323743; border-radius: 8px; padding: 8px 16px;
    font-weight: 600;
}
QPushButton:hover { background: #2E333D; }
QPushButton:pressed { background: #22262E; }
QPushButton:disabled { color: #5A606C; }
QPushButton#primary { background: #5B8DEF; border: 1px solid #5B8DEF; color: white; }
QPushButton#primary:hover { background: #6E9BF2; }
QPushButton#primary:disabled { background: #34405A; border-color: #34405A; color: #8A90A0; }
QPushButton#big { font-size: 13pt; padding: 12px 28px; }
QPushButton#danger { color: #F08A8A; }
QPushButton#danger:disabled { color: #5A606C; }

QProgressBar {
    background: #12141A; border: none; border-radius: 4px; height: 8px; text-align: center;
}
QProgressBar::chunk { background: #5B8DEF; border-radius: 4px; }
QProgressBar[warm="true"]::chunk { background: #F2994A; }

QTreeWidget, QListWidget {
    background: #1F2229; border: 1px solid #2A2E37; border-radius: 10px; padding: 4px;
    alternate-background-color: #22252D;
}
QTreeWidget::item, QListWidget::item { padding: 6px 4px; }
QTreeWidget::item:selected, QListWidget::item:selected { background: #2E3A55; }
QHeaderView::section {
    background: #1F2229; color: #8A90A0; border: none; padding: 6px; font-weight: 600;
}
QCheckBox::indicator { width: 16px; height: 16px; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #3A3F4B; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #4A505E; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; width: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #3A3F4B; border-radius: 4px; min-width: 30px; }
QToolTip { background: #1F2229; border: 1px solid #343A48; color: #E6E8EE; }
"""
