import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from khewvew.ui.character import CharacterMood, CharacterWidget


def test_reference_sprite_renders_on_a_transparent_surface() -> None:
    application = QApplication.instance() or QApplication([])
    character = CharacterWidget()
    character.resize(180, 180)
    image = QImage(character.size(), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)

    character.render(image)

    visible_pixels = 0
    brown_pixels = 0
    for y in range(image.height()):
        for x in range(image.width()):
            color = image.pixelColor(x, y)
            if color.alpha() > 0:
                visible_pixels += 1
                if color.red() > color.blue() * 1.15 and color.red() > 40:
                    brown_pixels += 1

    assert visible_pixels > 3000
    assert brown_pixels > 1000
    assert image.pixelColor(0, 0).alpha() == 0
    assert image.pixelColor(179, 179).alpha() == 0
    character.close()
    application.quit()


def test_all_reference_expressions_have_transparent_assets() -> None:
    application = QApplication.instance() or QApplication([])
    character = CharacterWidget()

    assert set(character._sprites) == set(CharacterMood)
    assert all(
        image.size().width() == 64
        and image.size().height() == 64
        and image.hasAlphaChannel()
        and image.pixelColor(0, 0).alpha() == 0
        for image in character._sprites.values()
    )
    bounds = [character._alpha_bounds(image) for image in character._sprites.values()]
    assert all(bound is not None for bound in bounds)
    assert {
        (bound[0], bound[2], bound[3]) for bound in bounds if bound is not None
    } == {(4, 59, 62)}
    assert len(character._animation_frames["idle"]) == 4
    assert len(character._animation_frames["blink"]) == 2
    assert len(character._animation_frames["eating"]) == 6
    assert len(character._animation_frames["mouth_open"]) == 4
    character.close()
    application.quit()


def test_widget_scales_pixel_art_with_nearest_neighbor_sampling() -> None:
    application = QApplication.instance() or QApplication([])
    character = CharacterWidget()
    character.resize(180, 180)
    character.bodyScale = 1.0
    character.bodyOffsetY = 0.0

    rendered = QImage(character.size(), QImage.Format.Format_ARGB32_Premultiplied)
    rendered.fill(0)
    character.render(rendered)
    expected = character._sprites[CharacterMood.IDLE].scaled(
        180,
        180,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.FastTransformation,
    )
    rendered = rendered.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    expected = expected.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)

    assert all(
        rendered.pixel(x, y) == expected.pixel(x, y)
        for y in range(180)
        for x in range(180)
    )
    character.close()
    application.quit()
