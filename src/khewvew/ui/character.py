from __future__ import annotations

import math

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QColor, QPaintEvent, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget


class CharacterWidget(QWidget):
    """Temporary vector-drawn character artwork, replaceable with final assets."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(80)
        self._timer.timeout.connect(self._breathe)
        self._timer.start()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def _breathe(self) -> None:
        self._phase = (self._phase + 0.12) % (2 * math.pi)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(0, math.sin(self._phase) * 2.0)

        outline = QPen(QColor("#402a55"), 4)
        outline.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(outline)
        painter.setBrush(QColor("#b783d2"))
        body = QPainterPath()
        body.moveTo(24, 82)
        body.lineTo(31, 51)
        body.lineTo(48, 61)
        body.quadTo(90, 31, 132, 61)
        body.lineTo(149, 51)
        body.lineTo(156, 82)
        body.quadTo(166, 112, 149, 143)
        body.quadTo(90, 169, 31, 143)
        body.quadTo(14, 112, 24, 82)
        painter.drawPath(body)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#fff5d8"))
        painter.drawEllipse(53, 78, 20, 25)
        painter.drawEllipse(107, 78, 20, 25)
        painter.setBrush(QColor("#382544"))
        painter.drawEllipse(60, 87, 8, 11)
        painter.drawEllipse(114, 87, 8, 11)

        mouth_pen = QPen(QColor("#402a55"), 3)
        mouth_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(mouth_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(77, 104, 28, 19, 200 * 16, 140 * 16)
        painter.end()
