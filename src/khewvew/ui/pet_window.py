from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QCloseEvent, QMouseEvent
from PySide6.QtWidgets import QWidget

from khewvew.config import AppConfig
from khewvew.ui.character import CharacterWidget


class PetWindow(QWidget):
    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self._drag_position: QPoint | None = None
        self._hide_on_close = False
        self.setWindowTitle(config.app_name)
        self.setToolTip("KhewVew")
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(config.window_width, config.window_height)
        self._character = CharacterWidget(self)
        self._character.setGeometry(self.rect())

    def set_hide_on_close(self, enabled: bool) -> None:
        self._hide_on_close = enabled

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_position = event.globalPosition().toPoint()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_position is not None and event.buttons() & Qt.MouseButton.LeftButton:
            current_position = event.globalPosition().toPoint()
            self.move(self.pos() + current_position - self._drag_position)
            self._drag_position = current_position
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_position = None
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._hide_on_close:
            self.hide()
            event.ignore()
            return
        event.accept()
