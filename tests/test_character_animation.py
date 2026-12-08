import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QAbstractAnimation
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from khewvew.config import AppConfig
from khewvew.ui.character import CharacterMood, CharacterWidget, FeedingPhase
from khewvew.ui.pet_window import PetWindow


def _application() -> QApplication:
    return QApplication.instance() or QApplication([])


def _render(widget: CharacterWidget) -> QImage:
    image = QImage(widget.size(), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    widget.render(image)
    return image


def _changed_bounds(first: QImage, second: QImage) -> tuple[int, int, int, int] | None:
    first = first.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    second = second.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    points = [
        (x, y)
        for y in range(first.height())
        for x in range(first.width())
        if first.pixel(x, y) != second.pixel(x, y)
    ]
    if not points:
        return None
    return (
        min(x for x, _ in points),
        min(y for _, y in points),
        max(x for x, _ in points),
        max(y for _, y in points),
    )


def _alpha_bounds(image: QImage) -> tuple[int, int, int, int]:
    points = [
        (x, y)
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() > 0
    ]
    return (
        min(x for x, _ in points),
        min(y for _, y in points),
        max(x for x, _ in points),
        max(y for _, y in points),
    )


def test_mood_transition_renders_interpolated_aligned_frames() -> None:
    application = _application()
    character = CharacterWidget()
    character.set_mood(CharacterMood.CURIOUS)
    first = _render(character)
    assert character._transition_animation.state() == QAbstractAnimation.State.Running

    QTest.qWait(170)
    middle = _render(character)
    QTest.qWait(230)
    final = _render(character)

    assert character._transition_animation.state() == QAbstractAnimation.State.Stopped
    assert _changed_bounds(first, middle) is not None
    assert _changed_bounds(middle, final) is not None
    bounds = [_alpha_bounds(image) for image in (first, middle, final)]
    assert {(bound[0], bound[2], bound[3]) for bound in bounds} == {
        (bounds[0][0], bounds[0][2], bounds[0][3])
    }
    assert _changed_bounds(
        character._display_image,
        character._sprites[CharacterMood.CURIOUS],
    ) is None
    character.close()
    application.processEvents()


def test_timed_mood_transitions_return_to_idle() -> None:
    application = _application()
    character = CharacterWidget()
    character.show()
    application.processEvents()

    character.set_mood(CharacterMood.HAPPY, duration_ms=60)
    assert character.mood is CharacterMood.HAPPY
    QTest.qWait(130)

    assert character.mood is CharacterMood.IDLE
    character.close()
    application.processEvents()


def test_blink_uses_the_aligned_closed_eye_frame() -> None:
    application = _application()
    character = CharacterWidget()
    character.resize(180, 180)
    character._frame_timer.stop()
    opened = _render(character)

    character._perform_blink()
    assert character._transition_animation.state() == QAbstractAnimation.State.Running
    QTest.qWait(110)
    closed = _render(character)

    changed = _changed_bounds(opened, closed)
    assert changed is not None
    assert changed[0] >= 10
    assert changed[1] >= 10
    assert changed[2] <= 170
    assert changed[3] <= 176
    assert character.mood is CharacterMood.IDLE
    assert _changed_bounds(
        character._display_image,
        character._animation_frames["blink"][-1],
    ) is None
    QTest.qWait(180)
    assert _changed_bounds(
        character._display_image,
        character._sprites[CharacterMood.IDLE],
    ) is None
    character.close()
    application.processEvents()


def test_looking_around_uses_curiosity_frames_and_returns_to_idle() -> None:
    application = _application()
    character = CharacterWidget()
    character.resize(180, 180)
    character._frame_timer.stop()
    neutral = _render(character)

    character._look_around()
    QTest.qWait(210)
    looking = _render(character)

    changed = _changed_bounds(neutral, looking)
    assert changed is not None
    assert character.mood is CharacterMood.IDLE
    QTest.qWait(800)
    assert _changed_bounds(
        character._display_image,
        character._sprites[CharacterMood.IDLE],
    ) is None
    character.close()
    application.processEvents()


def test_breathing_and_bounce_keep_the_character_and_window_anchored() -> None:
    application = _application()
    window = PetWindow(AppConfig())
    window.move(240, 260)
    window.show()
    character = window._character
    character.resize(180, 180)
    application.processEvents()
    desktop_position = window.pos()

    small = _render(character)
    initial_breath = character.bodyScale
    QTest.qWait(180)
    animated_breathing = _render(character)
    assert character.bodyScale != initial_breath
    assert _changed_bounds(small, animated_breathing) is not None

    character.bodyScale = 1.008
    breathing = _render(character)
    assert _changed_bounds(small, breathing) is not None
    small_bounds = _alpha_bounds(small)
    breathing_bounds = _alpha_bounds(breathing)
    assert abs((small_bounds[0] + small_bounds[2]) - 179) <= 2
    assert abs((breathing_bounds[0] + breathing_bounds[2]) - 179) <= 2
    assert small_bounds[3] in (175, 176)
    assert breathing_bounds[3] in (175, 176)

    character._bounce_animation.start()
    QTest.qWait(600)
    assert character._bounce_animation.state() == QAbstractAnimation.State.Stopped
    assert window.pos() == desktop_position
    window.close()
    application.processEvents()


def test_feeding_sequence_uses_each_pose_and_finishes_satisfied() -> None:
    application = _application()
    character = CharacterWidget()

    character.play_feeding()
    assert character.feeding_phase is FeedingPhase.APPROACH
    assert character._spider_animation.state() == QAbstractAnimation.State.Running

    character._feeding_timer.stop()
    character._advance_feeding()
    assert character.feeding_phase is FeedingPhase.TEETH
    assert character.mood is CharacterMood.MOUTH_OPEN

    character._feeding_timer.stop()
    character._advance_feeding()
    assert character.feeding_phase is FeedingPhase.EATING
    assert character.mood is CharacterMood.EATING_SPIDER

    character._feeding_timer.stop()
    character._advance_feeding()
    assert character.feeding_phase is FeedingPhase.SATISFIED
    assert character.mood is CharacterMood.HAPPY

    character._feeding_timer.stop()
    character._advance_feeding()
    assert character.feeding_phase is FeedingPhase.INACTIVE
    assert character.mood is CharacterMood.IDLE
    character.close()
    application.processEvents()


def test_animation_properties_pause_and_resume_with_visibility() -> None:
    application = _application()
    character = CharacterWidget()
    character.show()
    application.processEvents()
    assert character._breathing_animation.state() == QAbstractAnimation.State.Running

    character.set_mood(CharacterMood.CURIOUS)
    character.hide()
    assert character._breathing_animation.state() == QAbstractAnimation.State.Paused
    assert character._transition_animation.state() == QAbstractAnimation.State.Paused

    character.show()

    assert character._breathing_animation.state() == QAbstractAnimation.State.Running
    assert character._transition_animation.state() == QAbstractAnimation.State.Running
    character.close()
    application.processEvents()


def test_hiding_during_a_blink_restores_open_eyes() -> None:
    application = _application()
    character = CharacterWidget()
    character.show()
    character._perform_blink()
    character.hide()

    assert not character._suspend_frame_sequence
    assert _changed_bounds(
        character._display_image,
        character._sprites[CharacterMood.IDLE],
    ) is None
    character.close()
    application.processEvents()
