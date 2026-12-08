import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QAbstractAnimation, Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from khewvew.config import AppConfig
from khewvew.ui.character import CharacterMood
from khewvew.ui.pet_window import PetWindow


def _different_pixels(first, second) -> int:
    first = first.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    second = second.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    return sum(
        first.pixel(x, y) != second.pixel(x, y)
        for y in range(first.height())
        for x in range(first.width())
    )


@pytest.mark.parametrize(
    ("key", "mood"),
    [
        (Qt.Key.Key_1, CharacterMood.IDLE),
        (Qt.Key.Key_2, CharacterMood.SLEEPY),
        (Qt.Key.Key_3, CharacterMood.HAPPY),
        (Qt.Key.Key_4, CharacterMood.CURIOUS),
    ],
)
def test_number_shortcut_activates_distinct_reference_expression(
    key: Qt.Key,
    mood: CharacterMood,
) -> None:
    application = QApplication.instance() or QApplication([])
    window = PetWindow(AppConfig())
    character = window._character
    character.resize(180, 180)
    window.show()
    window.activateWindow()
    application.processEvents()

    initial_mood = CharacterMood.HAPPY if mood == CharacterMood.IDLE else CharacterMood.IDLE
    character.set_mood(initial_mood)
    QTest.qWait(400)
    QTest.keyClick(window, key)
    QTest.qWait(400)
    application.processEvents()

    assert character.mood is mood
    assert character._transition_animation.state() == QAbstractAnimation.State.Stopped
    image = character._display_image
    idle_image = character._sprites[CharacterMood.IDLE]
    if mood == CharacterMood.IDLE:
        assert _different_pixels(image, idle_image) == 0
    else:
        assert _different_pixels(image, idle_image) > 100
    window.close()
    application.processEvents()
