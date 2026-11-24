"""Mini contador flotante, siempre visible en una esquina de la pantalla."""

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget,
)

from .common import ACCENT, DISTRACT_COLOR, WARM_COLOR, timer_view

# "︎" pide la versión de texto (no emoji) del símbolo.
PAUSE = "❚❚"
PLAY = "▶︎"


class FloatingTimer(QWidget):
    pause_clicked = Signal()
    stop_clicked = Signal()
    open_clicked = Signal()

    def __init__(self, session, db, parent=None):
        super().__init__(parent, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.session = session
        self.db = db
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._drag_offset = None
        self._warm_style = None

        self.frame = QFrame(self)
        self.frame.setObjectName("floatFrame")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.frame)

        lay = QVBoxLayout(self.frame)
        lay.setContentsMargins(14, 10, 10, 10)
        lay.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(6)
        self.dot = QLabel("●")
        self.subject_label = QLabel()
        self.subject_label.setStyleSheet("color:#8A90A0; font-size:9pt; font-weight:600;")
        top.addWidget(self.dot)
        top.addWidget(self.subject_label, 1)
        for text, tip, sig in ((PAUSE, "Pausar / retomar", self.pause_clicked),
                               ("■", "Terminar sesión", self.stop_clicked),
                               ("⤢", "Abrir ventana principal", self.open_clicked)):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.setFixedSize(26, 24)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(
                "QPushButton{background:transparent;border:none;padding:0;color:#A8AEBC;"
                "font-size:11pt;} QPushButton:hover{color:white;background:#2E333D;"
                "border-radius:6px;}"
            )
            b.clicked.connect(sig.emit)
            top.addWidget(b)
            if text == PAUSE:
                self.pause_btn = b
        lay.addLayout(top)

        self.time_label = QLabel()
        self.time_label.setStyleSheet("font-size:24pt; font-weight:300;")
        lay.addWidget(self.time_label)

        self.status_label = QLabel()
        self.status_label.setStyleSheet("font-size:9.5pt;")
        lay.addWidget(self.status_label)

        self.goal_label = QLabel()
        self.goal_label.setStyleSheet("color:#8A90A0; font-size:9pt;")
        self.goal_label.setMaximumWidth(230)
        lay.addWidget(self.goal_label)

        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setRange(0, 1000)
        self.bar.setFixedHeight(4)
        lay.addWidget(self.bar)

        self.setFixedWidth(260)
        self._apply_style(False)
        session.tick.connect(self.refresh)
        session.state_changed.connect(self.refresh)

    # ------------------------------------------------------------ vista
    def _apply_style(self, warm, distracted=False):
        mode = "distracted" if distracted else "warm" if warm else "normal"
        if mode == self._warm_style:
            return
        self._warm_style = mode
        border = {"distracted": DISTRACT_COLOR, "warm": WARM_COLOR}.get(mode, "#2E333D")
        width = 2 if distracted else 1
        bg = "rgba(48,22,24,240)" if distracted else "rgba(22,24,29,235)"
        self.frame.setStyleSheet(
            f"QFrame#floatFrame{{background:{bg}; border:{width}px solid {border};"
            "border-radius:14px;}"
        )
        status_color = {"distracted": "#FF9B9B", "warm": WARM_COLOR}.get(mode, "#A8AEBC")
        self.status_label.setStyleSheet(f"font-size:9.5pt; color:{status_color};")
        chunk = WARM_COLOR if warm else ACCENT
        self.bar.setStyleSheet(
            "QProgressBar{background:#2A2E37;border:none;border-radius:2px;}"
            f"QProgressBar::chunk{{background:{chunk};border-radius:2px;}}"
        )

    def refresh(self):
        if not self.session.active:
            return
        v = timer_view(self.session)
        subj = self.session.subject
        self.dot.setStyleSheet(f"color:{subj['color']}; font-size:10pt;")
        self.subject_label.setText(
            self.subject_label.fontMetrics().elidedText(subj["name"], Qt.ElideRight, 140))
        self.subject_label.setToolTip(subj["name"])
        goal = self.session.goal["title"] if self.session.goal else ""
        metrics = self.goal_label.fontMetrics()
        self.goal_label.setText(metrics.elidedText(goal, Qt.ElideRight, 228))
        self.goal_label.setToolTip(goal)
        self.time_label.setText(v.time_text)
        dim = v.paused or v.distracted
        self.time_label.setStyleSheet(
            f"font-size:24pt; font-weight:300; color:{'#6A707E' if dim else '#E6E8EE'};"
        )
        status = v.status_text
        if v.paused and not self.session.break_target:
            status = "En pausa"
        if v.distracted:
            status = status.replace(" · tu meta te espera", " · ¡vuelve!")
        self.status_label.setText(
            self.status_label.fontMetrics().elidedText(status, Qt.ElideRight, 232))
        self.bar.setValue(int(v.progress * 1000))
        self.pause_btn.setText(PLAY if v.paused else PAUSE)
        self._apply_style(v.warm, v.distracted)

    # ------------------------------------------------------------ posición
    def show_in_corner(self):
        self.refresh()
        self.adjustSize()
        saved = self.db.get_setting("float_pos")
        screen = QGuiApplication.primaryScreen().availableGeometry()
        pos = None
        if saved:
            try:
                x, y = (int(p) for p in saved.split(","))
                if screen.contains(QPoint(x + 20, y + 20)):
                    pos = QPoint(x, y)
            except ValueError:
                pass
        if pos is None:
            pos = QPoint(screen.right() - self.width() - 24, screen.bottom() - self.height() - 24)
        self.move(pos)
        self.show()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_offset = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag_offset is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, e):
        if self._drag_offset is not None:
            self._drag_offset = None
            self.db.set_setting("float_pos", f"{self.x()},{self.y()}")

    def mouseDoubleClickEvent(self, e):
        self.open_clicked.emit()
