from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from khewvew.ui.pet_window import PetWindow


def create_tray_icon() -> QIcon:
    pixmap = QPixmap(32, 32)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QColor("#402a55"))
    painter.setBrush(QColor("#b783d2"))
    painter.drawEllipse(3, 5, 26, 24)
    painter.setBrush(QColor("#fff5d8"))
    painter.drawEllipse(9, 12, 4, 6)
    painter.drawEllipse(19, 12, 4, 6)
    painter.end()
    return QIcon(pixmap)


class PetTrayIcon(QSystemTrayIcon):
    def __init__(self, pet_window: PetWindow) -> None:
        super().__init__(create_tray_icon(), pet_window)
        self._pet_window = pet_window
        menu = QMenu()
        show_action = menu.addAction("Show KhewVew")
        show_action.triggered.connect(self._pet_window.show)
        hide_action = menu.addAction("Hide KhewVew")
        hide_action.triggered.connect(self._pet_window.hide)
        menu.addSeparator()
        self._pet_window.add_activity_controls(menu)
        menu.addSeparator()
        quit_action = menu.addAction("Quit")
        quit_action.triggered.connect(self._quit)
        self.setContextMenu(menu)
        self.activated.connect(self._on_activated)
        self.setToolTip("KhewVew")

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._pet_window.show()
            self._pet_window.raise_()
            self._pet_window.activateWindow()

    def _quit(self) -> None:
        self._pet_window.set_hide_on_close(False)
        self._pet_window.close()
        self.hide()
        from PySide6.QtWidgets import QApplication

        application = QApplication.instance()
        if application is not None:
            application.quit()
