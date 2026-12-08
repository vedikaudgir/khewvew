import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from khewvew.ui.character import CharacterWidget


def test_placeholder_character_renders_to_transparent_surface() -> None:
    application = QApplication.instance() or QApplication([])
    character = CharacterWidget()
    character.resize(180, 180)
    image = QImage(
        character.size(),
        QImage.Format.Format_ARGB32_Premultiplied,
    )
    image.fill(0)

    character.render(image)

    assert image.pixelColor(90, 110).alpha() > 0
    assert image.pixelColor(0, 0).alpha() == 0
    character.close()
    application.quit()
