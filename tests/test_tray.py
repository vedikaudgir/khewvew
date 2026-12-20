import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from khewvew.config import AppConfig
from khewvew.ui.pet_window import PetWindow
from khewvew.ui.tray import PetTrayIcon


def test_tray_menu_controls_pet_visibility() -> None:
    application = QApplication.instance() or QApplication([])
    window = PetWindow(AppConfig())
    tray = PetTrayIcon(window)
    actions = tray.contextMenu().actions()
    labels = [action.text() for action in actions]

    assert labels == [
        "Show KhewVew",
        "Hide KhewVew",
        "",
        "Choose Your Pet",
        "Activity observation",
        "",
        "Quit",
    ]
    actions[0].trigger()
    assert window.isVisible()
    actions[1].trigger()
    assert not window.isVisible()

    tray.hide()
    window.close()
    application.quit()


def test_tray_names_follow_the_selected_pet() -> None:
    application = QApplication.instance() or QApplication([])
    window = PetWindow(AppConfig())
    tray = PetTrayIcon(window)

    window.set_selected_pet("momo")

    assert tray._show_action.text() == "Show Momo"
    assert tray._hide_action.text() == "Hide Momo"
    assert tray.toolTip() == "Momo"

    tray.hide()
    window.close()
    application.quit()


def test_close_hides_pet_when_tray_is_enabled() -> None:
    application = QApplication.instance() or QApplication([])
    window = PetWindow(AppConfig())
    window.set_hide_on_close(True)
    window.show()

    window.close()

    assert not window.isVisible()
    tray = PetTrayIcon(window)
    tray.hide()
    application.quit()
