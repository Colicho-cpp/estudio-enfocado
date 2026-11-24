"""Genera estudio/assets/icono.ico (y .png) dibujándolo con Qt.

Uso: python herramientas/generar_icono.py
"""

import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPainterPath, QPen

ASSETS = Path(__file__).resolve().parent.parent / "estudio" / "assets"


def draw(size: int) -> QImage:
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    s = size / 256

    # Fondo redondeado oscuro
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#1F2229"))
    p.drawRoundedRect(QRectF(8 * s, 8 * s, 240 * s, 240 * s), 56 * s, 56 * s)

    # Anillo de progreso: azul (calentamiento) que termina en naranja (en calor)
    rect = QRectF(40 * s, 40 * s, 176 * s, 176 * s)
    pen = QPen(QColor("#2E333D"), 20 * s, Qt.SolidLine, Qt.RoundCap)
    p.setPen(pen)
    p.drawEllipse(rect)
    pen.setColor(QColor("#5B8DEF"))
    p.setPen(pen)
    p.drawArc(rect, 90 * 16, -200 * 16)
    pen.setColor(QColor("#F2994A"))
    p.setPen(pen)
    p.drawArc(rect, (90 - 200) * 16, -110 * 16)

    # Llama
    c = QPointF(128 * s, 128 * s)
    flame = QPainterPath()
    flame.moveTo(c.x(), c.y() - 62 * s)
    flame.cubicTo(c.x() + 52 * s, c.y() - 10 * s, c.x() + 44 * s, c.y() + 50 * s, c.x(), c.y() + 52 * s)
    flame.cubicTo(c.x() - 44 * s, c.y() + 50 * s, c.x() - 52 * s, c.y() - 4 * s, c.x() - 14 * s, c.y() - 30 * s)
    flame.cubicTo(c.x() - 12 * s, c.y() - 10 * s, c.x() - 4 * s, c.y() - 4 * s, c.x() + 2 * s, c.y() - 12 * s)
    flame.cubicTo(c.x() + 10 * s, c.y() - 26 * s, c.x() + 6 * s, c.y() - 46 * s, c.x(), c.y() - 62 * s)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#F2994A"))
    p.drawPath(flame)

    inner = QPainterPath()
    inner.moveTo(c.x(), c.y() - 4 * s)
    inner.cubicTo(c.x() + 26 * s, c.y() + 18 * s, c.x() + 20 * s, c.y() + 44 * s, c.x(), c.y() + 44 * s)
    inner.cubicTo(c.x() - 20 * s, c.y() + 44 * s, c.x() - 24 * s, c.y() + 20 * s, c.x(), c.y() - 4 * s)
    p.setBrush(QColor("#F2C94C"))
    p.drawPath(inner)
    p.end()
    return img


def main():
    QGuiApplication(sys.argv)
    ASSETS.mkdir(parents=True, exist_ok=True)
    draw(256).save(str(ASSETS / "icono.png"))
    if not draw(256).save(str(ASSETS / "icono.ico")):
        raise SystemExit("Qt no pudo escribir el .ico")
    print("Ícono generado en", ASSETS)


if __name__ == "__main__":
    main()
