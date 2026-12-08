import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

from khewvew.config import AppConfig
from khewvew.storage.pet_state import PetStateStore
from khewvew.ui.character import CharacterMood, FeedingPhase
from khewvew.ui.pet_window import PetWindow


def test_interaction_menu_always_offers_spider_feeding(tmp_path) -> None:
    application = QApplication.instance() or QApplication([])
    clock = [1_000.0]
    store = PetStateStore(tmp_path / "pet.sqlite3", clock=lambda: clock[0])
    clock[0] += 100 * 15 * 60
    window = PetWindow(AppConfig(), store)
    press = QMouseEvent(
        QMouseEvent.Type.MouseButtonPress,
        QPoint(20, 20),
        QPoint(120, 120),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    release = QMouseEvent(
        QMouseEvent.Type.MouseButtonRelease,
        QPoint(20, 20),
        QPoint(120, 120),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
    )
    window.mousePressEvent(press)
    window.mouseReleaseEvent(release)
    menu = window._interaction_menu
    assert menu is not None
    assert menu.actions()[0].text() == "Hungry: 100%"
    feed_action = next(action for action in menu.actions() if action.text() == "Feed Spider")
    assert feed_action.isEnabled()

    feed_action.trigger()

    assert window.pet_state.hunger == 65
    assert window.pet_state.spiders_eaten == 1
    assert window._character.feeding_phase is FeedingPhase.APPROACH
    menu.close()
    window.close()
    store.close()
    application.processEvents()


def test_repeated_clicks_have_distinct_reactions(tmp_path) -> None:
    application = QApplication.instance() or QApplication([])
    store = PetStateStore(tmp_path / "pet.sqlite3")
    window = PetWindow(AppConfig(), store)

    window._handle_pet_click(QPoint(10, 10))
    assert window._character.mood is CharacterMood.EXCITED
    window._handle_pet_click(QPoint(10, 10))
    assert window._character.mood is CharacterMood.SHOCKED
    window._handle_pet_click(QPoint(10, 10))
    assert window._character.mood is CharacterMood.DISAPPOINTED

    assert window._interaction_menu is not None
    window._interaction_menu.close()
    window.close()
    store.close()
    application.processEvents()


def test_hunger_triggers_angry_expression(tmp_path) -> None:
    application = QApplication.instance() or QApplication([])
    clock = [0.0]
    store = PetStateStore(tmp_path / "pet.sqlite3", clock=lambda: clock[0])
    window = PetWindow(AppConfig(), store)
    clock[0] += 40 * 15 * 60

    window._refresh_pet_state()

    assert window.pet_state.is_hungry
    assert window._character.mood is CharacterMood.ANGRY
    window.close()
    store.close()
    application.processEvents()
