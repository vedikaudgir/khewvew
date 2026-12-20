import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QAbstractAnimation, QPoint, QTimer, QSize
from PySide6.QtWidgets import QApplication, QToolButton

from khewvew.config import AppConfig
from khewvew.pets import PET_REGISTRY
from khewvew.storage.pet_state import PetStateStore
from khewvew.ui.character import CharacterMood, CharacterWidget, FeedingPhase
from khewvew.ui.pet_selection import PetSelectionDialog
from khewvew.ui.pet_window import PetWindow


def _application() -> QApplication:
    return QApplication.instance() or QApplication([])


def test_each_pet_loads_its_own_transparent_animation_frames() -> None:
    application = _application()
    expected_counts = {
        "khewvew": {"idle": 4, "blink": 2, "eating": 6},
        "momo": {"idle": 4, "blink": 2, "eating": 2, "shocked": 3},
        "bobo": {"idle": 4, "blink": 2, "eating": 2, "shocked": 4},
        "yume": {
            "idle": 4,
            "blink": 2,
            "shocked": 3,
            "vanishing": 4,
        },
    }
    idle_frames = []

    for pet_id, counts in expected_counts.items():
        character = CharacterWidget(pet_id=pet_id)
        assert character.pet_id == pet_id
        assert character.food_name == PET_REGISTRY[pet_id].food_name
        assert set(PET_REGISTRY[pet_id].mood_clips) == {
            mood.value for mood in CharacterMood
        }
        for animation, count in counts.items():
            frames = character._animation_frames[animation]
            assert len(frames) == count
            assert all(frame.size() == QSize(64, 64) for frame in frames)
            assert all(
                CharacterWidget._alpha_bounds(frame) is not None
                for frame in frames
            )
        idle_frames.append(character._animation_frames["idle"][0].copy())
        character.close()

    assert all(idle_frames[0] != frame for frame in idle_frames[1:])
    bobo = idle_frames[2]
    assert sum(
        1
        for y in range(bobo.height())
        for x in range(bobo.width())
        if (
            (color := bobo.pixelColor(x, y)).green() > color.red()
            and color.green() > color.blue()
        )
    ) > 100
    application.processEvents()


def test_pet_picker_shows_all_sprite_previews_and_selects_immediately() -> None:
    application = _application()
    dialog = PetSelectionDialog("khewvew")
    buttons = dialog.findChildren(QToolButton)

    assert {button.text() for button in buttons} == {
        "KhewVew",
        "Momo",
        "Bobo",
        "Piku",
    }
    assert all(not button.icon().isNull() for button in buttons)

    next(button for button in buttons if button.text() == "Bobo").click()

    assert dialog.selected_pet_id == "bobo"
    assert dialog.result() == dialog.DialogCode.Accepted
    dialog.close()
    application.processEvents()


def test_choosing_a_pet_updates_the_live_window() -> None:
    application = _application()
    window = PetWindow(AppConfig())

    def select_momo() -> None:
        dialog = window.findChild(PetSelectionDialog)
        assert dialog is not None
        next(
            button
            for button in dialog.findChildren(QToolButton)
            if button.text() == "Momo"
        ).click()

    QTimer.singleShot(0, select_momo)
    window.choose_pet()

    assert window.selected_pet_id == "momo"
    assert window._character.pet_id == "momo"

    window.close()
    application.processEvents()


def test_widget_interaction_menu_switches_to_piku_and_persists(tmp_path) -> None:
    application = _application()
    store = PetStateStore(tmp_path / "pet.sqlite3")
    window = PetWindow(AppConfig(), store)
    window._handle_pet_click(QPoint(10, 10))
    menu = window._interaction_menu
    assert menu is not None
    choose_action = next(
        action for action in menu.actions() if action.text() == "Choose Pet"
    )

    def select_piku() -> None:
        dialog = window.findChild(PetSelectionDialog)
        assert dialog is not None
        next(
            button
            for button in dialog.findChildren(QToolButton)
            if button.text() == "Piku"
        ).click()

    QTimer.singleShot(0, select_piku)
    choose_action.trigger()

    assert window.selected_pet_id == "yume"
    assert store.get_selected_pet() == "yume"
    assert window.toolTip() == "Piku"
    assert window._character.pet_id == "yume"
    assert window._character.food_name is None
    assert window._character._active_frames is window._character._animation_frames[
        "idle"
    ]

    menu.close()
    window.close()
    store.close()
    application.processEvents()


def test_selection_updates_the_widget_and_persists_after_reopening(tmp_path) -> None:
    application = _application()
    database = tmp_path / "pet.sqlite3"
    store = PetStateStore(database)
    window = PetWindow(AppConfig(), store)

    for pet_id in ("momo", "bobo", "yume", "khewvew"):
        window.set_selected_pet(pet_id)
        assert window.selected_pet_id == pet_id
        assert window._character.pet_id == pet_id
        assert window._character.mood is CharacterMood.IDLE
        assert window._character._display_image == window._character._sprites[
            CharacterMood.IDLE
        ]

    window.set_selected_pet("yume")
    window.close()
    store.close()

    reopened_store = PetStateStore(database)
    reopened_window = PetWindow(AppConfig(), reopened_store)
    assert reopened_store.get_selected_pet() == "yume"
    assert reopened_window.selected_pet_id == "yume"
    assert reopened_window._character.pet_id == "yume"
    assert reopened_window._character.food_name is None
    reopened_window.close()
    reopened_store.close()
    application.processEvents()


@pytest.mark.parametrize(
    ("pet_id", "food_name"),
    (("momo", "Rat"), ("bobo", "Strawberry")),
)
def test_each_eating_pet_gets_its_own_food_interaction(
    tmp_path,
    pet_id: str,
    food_name: str,
) -> None:
    application = _application()
    store = PetStateStore(tmp_path / f"{pet_id}.sqlite3")
    window = PetWindow(AppConfig(), store)
    window.set_selected_pet(pet_id)

    menu = window._build_interaction_menu()
    feed_action = next(
        action for action in menu.actions() if action.text() == f"Feed {food_name}"
    )
    feed_action.trigger()

    assert window.pet_state.hunger == 0
    assert window.pet_state.spiders_eaten == 0
    assert window._character.feeding_phase is FeedingPhase.APPROACH

    menu.close()
    window.close()
    store.close()
    application.processEvents()


def test_piku_has_no_food_interaction_and_uses_vanishing_animation() -> None:
    application = _application()
    window = PetWindow(AppConfig())
    window.set_selected_pet("yume")

    menu = window._build_interaction_menu()
    labels = [action.text() for action in menu.actions()]
    window._character.set_mood(CharacterMood.VANISHING)
    window.show()
    application.processEvents()

    assert "Piku is happily floating" in labels
    assert not any(label.startswith("Feed ") for label in labels)
    assert window._character._active_frames == window._character._animation_frames[
        "vanishing"
    ]
    assert (
        window._character._ghost_float_animation.state()
        == QAbstractAnimation.State.Running
    )
    assert (
        window._character._ghost_opacity_animation.state()
        == QAbstractAnimation.State.Running
    )
    window.hide()
    assert (
        window._character._ghost_float_animation.state()
        == QAbstractAnimation.State.Paused
    )
    window.show()
    assert (
        window._character._ghost_float_animation.state()
        == QAbstractAnimation.State.Running
    )
    window._character._ghost_float_animation.setCurrentTime(1500)
    window._character._ghost_opacity_animation.setCurrentTime(1900)
    assert window._character.ghostOffsetY == pytest.approx(-4.0, abs=0.1)
    assert window._character.ghostOpacity == pytest.approx(0.72, abs=0.05)

    menu.close()
    window.close()
    application.processEvents()
