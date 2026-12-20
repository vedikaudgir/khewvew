import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from khewvew.config import AppConfig
from khewvew.ui.pet_window import PetWindow


def test_window_is_transparent_frameless_and_topmost() -> None:
    application = QApplication.instance() or QApplication([])
    window = PetWindow(AppConfig(window_width=200, window_height=190))

    assert window.size().width() == 200
    assert window.size().height() == 190
    assert window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert window.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    assert window.windowFlags() & Qt.WindowType.Tool
    window.close()
    application.quit()


def test_window_moves_by_drag_delta() -> None:
    application = QApplication.instance() or QApplication([])
    window = PetWindow(AppConfig())
    window.move(100, 100)

    press = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress,
        QPoint(10, 10),
        QPoint(110, 110),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    move = QMouseEvent(
        QMouseEvent.Type.MouseMove,
        QPoint(30, 25),
        QPoint(130, 125),
        Qt.MouseButton.NoButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    release = QMouseEvent(
        QMouseEvent.Type.MouseButtonRelease,
        QPoint(30, 25),
        QPoint(130, 125),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )

    window.mousePressEvent(press)
    window.mouseMoveEvent(move)
    window.mouseReleaseEvent(release)

    assert window.pos() == QPoint(120, 115)
    window.close()
    application.quit()


def test_window_starts_and_remains_within_available_screen_geometry() -> None:
    application = QApplication.instance() or QApplication([])
    window = PetWindow(AppConfig())
    screen = application.primaryScreen()
    assert screen is not None
    available = screen.availableGeometry()

    assert window.x() == max(
        available.left(),
        available.right() + 1 - window.width() - 16,
    )
    assert window.y() == max(
        available.top(),
        available.bottom() + 1 - window.height() - 16,
    )

    window.move(available.right() + 400, available.bottom() + 400)
    window._keep_on_screen()
    assert available.contains(window.frameGeometry())

    window.close()
    application.quit()
