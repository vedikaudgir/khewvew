from __future__ import annotations

import logging

from PySide6.QtCore import QPoint, QRect, QTimer, Qt, Signal
from PySide6.QtGui import (
    QCloseEvent,
    QKeySequence,
    QMouseEvent,
    QScreen,
    QShortcut,
    QShowEvent,
)
from PySide6.QtWidgets import QApplication, QDialog, QMenu, QWidget

from khewvew.activity.monitor import ActivityMonitor
from khewvew.activity.types import ActivityLabel
from khewvew.config import AppConfig
from khewvew.pets import DEFAULT_PET_ID, get_pet_definition
from khewvew.platforms import configure_pet_window
from khewvew.storage.pet_state import PetState, PetStateStore
from khewvew.ui.character import CharacterMood, CharacterWidget, FeedingPhase
from khewvew.ui.pet_selection import PetSelectionDialog


_LOGGER = logging.getLogger("khewvew.ui.pet_window")


class PetWindow(QWidget):
    pet_changed = Signal(str)

    def __init__(
        self,
        config: AppConfig,
        state_store: PetStateStore | None = None,
        activity_monitor: ActivityMonitor | None = None,
    ) -> None:
        super().__init__()
        self._drag_position: QPoint | None = None
        self._press_position: QPoint | None = None
        self._is_dragging = False
        self._hide_on_close = False
        self._platform_window_configured = False
        self._connected_screens: list[QScreen] = []
        self._owns_state_store = state_store is None
        self._state_store = state_store or PetStateStore(":memory:")
        self._activity_monitor = activity_monitor
        self._pet_state = self._state_store.load()
        self._selected_pet_id = self._state_store.get_selected_pet(DEFAULT_PET_ID)
        self._selected_pet = get_pet_definition(self._selected_pet_id)
        self._recent_clicks = 0
        self._interaction_menu: QMenu | None = None
        self.setWindowTitle(config.app_name)
        self.setToolTip(self._selected_pet.name)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(config.window_width, config.window_height)
        self._place_at_screen_corner()
        self._connect_screen_geometry()
        self._character = CharacterWidget(
            self,
            pet_id=self._selected_pet_id,
        )
        self._character.setGeometry(self.rect())
        self._hunger_timer = QTimer(self)
        self._hunger_timer.setInterval(60_000)
        self._hunger_timer.timeout.connect(self._refresh_pet_state)
        self._click_reset_timer = QTimer(self)
        self._click_reset_timer.setSingleShot(True)
        self._click_reset_timer.setInterval(1800)
        self._click_reset_timer.timeout.connect(self._reset_recent_clicks)
        self._hunger_timer.start()
        if self._activity_monitor is not None:
            self._activity_monitor.reaction_requested.connect(
                self._handle_activity_reaction
            )
        self._mood_shortcuts: list[QShortcut] = []
        for key, mood in (
            ("1", CharacterMood.IDLE),
            ("2", CharacterMood.SLEEPY),
            ("3", CharacterMood.HAPPY),
            ("4", CharacterMood.CURIOUS),
        ):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
            shortcut.activated.connect(
                lambda selected_mood=mood: self._character.set_mood(selected_mood)
            )
            self._mood_shortcuts.append(shortcut)
        if self._selected_pet.food_name is not None and self._pet_state.is_hungry:
            self._character.set_mood(CharacterMood.ANGRY)

    def set_hide_on_close(self, enabled: bool) -> None:
        self._hide_on_close = enabled

    @property
    def pet_state(self) -> PetState:
        return self._pet_state

    @property
    def selected_pet_id(self) -> str:
        return self._selected_pet_id

    def set_selected_pet(self, pet_id: str) -> None:
        pet = get_pet_definition(pet_id)
        if pet.pet_id == self._selected_pet_id:
            return
        self._character.set_pet(pet.pet_id)
        self._state_store.set_selected_pet(pet.pet_id)
        self._selected_pet_id = pet.pet_id
        self._selected_pet = pet
        self.setToolTip(pet.name)
        if pet.food_name is not None and self._pet_state.is_hungry:
            self._character.set_mood(CharacterMood.ANGRY)
        self.pet_changed.emit(pet.pet_id)

    def choose_pet(self) -> None:
        dialog = PetSelectionDialog(self._selected_pet_id, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.set_selected_pet(dialog.selected_pet_id)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_position = event.globalPosition().toPoint()
            self._drag_position = self._press_position
            self._is_dragging = False
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_position is not None and event.buttons() & Qt.MouseButton.LeftButton:
            current_position = event.globalPosition().toPoint()
            if (
                not self._is_dragging
                and self._press_position is not None
                and (current_position - self._press_position).manhattanLength()
                < QApplication.startDragDistance()
            ):
                event.accept()
                return
            self._is_dragging = True
            self.move(self.pos() + current_position - self._drag_position)
            self._drag_position = current_position
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            was_click = not self._is_dragging
            self._drag_position = None
            self._press_position = None
            self._is_dragging = False
            if was_click:
                self._handle_pet_click(event.globalPosition().toPoint())
            else:
                self._keep_on_screen()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if not self._platform_window_configured:
            QTimer.singleShot(0, self._configure_platform_window)

    def _configure_platform_window(self) -> None:
        self._platform_window_configured = True
        configure_pet_window(self)

    def _place_at_screen_corner(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        # QScreen geometry is in device-independent coordinates, including on Retina.
        geometry = screen.availableGeometry()
        margin = 16
        self.move(
            max(geometry.left(), geometry.right() + 1 - self.width() - margin),
            max(geometry.top(), geometry.bottom() + 1 - self.height() - margin),
        )

    def _connect_screen_geometry(self) -> None:
        application = QApplication.instance()
        if application is None:
            return
        for screen in application.screens():
            self._connect_screen(screen)
        application.screenAdded.connect(self._connect_screen)
        application.screenRemoved.connect(self._handle_screen_removed)

    def _connect_screen(self, screen: QScreen) -> None:
        if screen in self._connected_screens:
            return
        screen.geometryChanged.connect(self._keep_on_screen)
        screen.availableGeometryChanged.connect(self._keep_on_screen)
        screen.logicalDotsPerInchChanged.connect(self._keep_on_screen)
        self._connected_screens.append(screen)

    def _handle_screen_removed(self, _screen: QScreen) -> None:
        self._keep_on_screen()

    def _keep_on_screen(self, *_: object) -> None:
        screens = QApplication.screens()
        if not screens:
            return
        center = self.frameGeometry().center()
        screen = QApplication.screenAt(center)
        if screen is None:
            screen = min(
                screens,
                key=lambda candidate: self._distance_to_screen(
                    center,
                    candidate.availableGeometry(),
                ),
            )
        geometry = screen.availableGeometry()
        maximum_x = max(geometry.left(), geometry.right() + 1 - self.width())
        maximum_y = max(geometry.top(), geometry.bottom() + 1 - self.height())
        self.move(
            min(max(self.x(), geometry.left()), maximum_x),
            min(max(self.y(), geometry.top()), maximum_y),
        )

    @staticmethod
    def _distance_to_screen(position: QPoint, geometry: QRect) -> int:
        nearest_x = min(max(position.x(), geometry.left()), geometry.right())
        nearest_y = min(max(position.y(), geometry.top()), geometry.bottom())
        return abs(position.x() - nearest_x) + abs(position.y() - nearest_y)

    def _handle_pet_click(self, position: QPoint) -> None:
        self._refresh_pet_state()
        if self._interaction_menu is not None:
            self._interaction_menu.close()
        self._recent_clicks += 1
        self._click_reset_timer.start()
        if self._selected_pet.food_name is not None and self._pet_state.is_hungry:
            self._character.set_mood(CharacterMood.ANGRY)
        elif self._recent_clicks == 1:
            self._character.set_mood(CharacterMood.EXCITED)
        elif self._recent_clicks == 2:
            self._character.set_mood(CharacterMood.SHOCKED)
        else:
            self._character.set_mood(CharacterMood.DISAPPOINTED)
        menu = self._build_interaction_menu()
        self._interaction_menu = menu
        menu.popup(position)

    def _build_interaction_menu(self) -> QMenu:
        self._refresh_pet_state()
        menu = QMenu(self)
        if self._selected_pet.food_name is not None:
            hunger_label = "Hungry" if self._pet_state.is_hungry else "Hunger"
            status = menu.addAction(f"{hunger_label}: {self._pet_state.hunger}%")
            status.setEnabled(False)
            menu.addSeparator()
            feed_action = menu.addAction(
                f"Feed {self._selected_pet.food_name.capitalize()}"
            )
            feed_action.triggered.connect(self.feed_pet)
        else:
            status = menu.addAction(
                f"{self._selected_pet.name} is happily floating"
            )
            status.setEnabled(False)
        menu.addSeparator()
        choose_pet_action = menu.addAction("Choose Pet")
        choose_pet_action.triggered.connect(self.choose_pet)
        menu.addSeparator()
        self.add_activity_controls(menu)
        return menu

    def add_activity_controls(self, menu: QMenu) -> None:
        controls = menu.addMenu("Activity observation")
        monitor = self._activity_monitor
        if monitor is None:
            unavailable = controls.addAction("Observation is not configured")
            unavailable.setEnabled(False)
            return

        state = monitor.state
        status_text = f"Status: {state.capitalize()}"
        if state == "unavailable" and monitor.last_error:
            status_text = f"Unavailable: {monitor.last_error}"
        status = controls.addAction(status_text)
        status.setEnabled(False)

        pause_action = controls.addAction("Pause observation")
        pause_action.setEnabled(state in ("starting", "running"))
        pause_action.triggered.connect(lambda: monitor.pause())
        resume_action = controls.addAction("Resume observation")
        resume_action.setEnabled(state in ("paused", "unavailable"))
        resume_action.triggered.connect(lambda: monitor.resume())

        controls.addSeparator()
        latest = monitor.latest_prediction
        corrections = controls.addMenu("Correct latest prediction")
        if latest is None:
            no_prediction = corrections.addAction("No prediction available yet")
            no_prediction.setEnabled(False)
            return

        prediction_label = latest.label
        confidence = latest.confidence
        summary = controls.addAction(
            f"Latest: {prediction_label.value} ({confidence:.0%})"
        )
        summary.setEnabled(False)
        for label in (
            ActivityLabel.PRODUCTIVE,
            ActivityLabel.DISTRACTION,
            ActivityLabel.NEUTRAL,
        ):
            action = corrections.addAction(f"Correct to {label.value}")
            action.triggered.connect(
                lambda checked=False, selected=label: (
                    monitor.correct_latest_prediction(selected)
                )
            )

    def _handle_activity_reaction(self, reaction: str) -> None:
        self._refresh_pet_state()
        if (
            (
                self._selected_pet.food_name is not None
                and self._pet_state.is_hungry
            )
            or self._character.feeding_phase != FeedingPhase.INACTIVE
        ):
            return
        reaction_moods = {
            "happy": CharacterMood.HAPPY,
            "curious": CharacterMood.CURIOUS,
            "suspicious": CharacterMood.SUSPICIOUS,
            "idle": CharacterMood.IDLE,
        }
        mood = reaction_moods.get(reaction)
        if mood is not None:
            self._character.set_mood(mood)
        elif reaction == "nudge":
            self._character.set_mood(CharacterMood.CURIOUS)
            self._character.play_nudge()
        elif reaction != "leave_alone":
            _LOGGER.warning("Ignored unsupported activity reaction: %s", reaction)

    def feed_spider(self) -> None:
        self.feed_pet()

    def feed_pet(self) -> None:
        food_name = self._selected_pet.food_name
        if food_name is None:
            raise RuntimeError(f"{self._selected_pet.name} does not eat food.")
        self._pet_state = self._state_store.feed_food(food_name)
        self._character.play_feeding()

    def _refresh_pet_state(self) -> None:
        self._pet_state = self._state_store.load()
        if self._selected_pet.food_name is None:
            return
        if (
            self._pet_state.is_hungry
            and self._character.feeding_phase == FeedingPhase.INACTIVE
            and self._character.mood != CharacterMood.ANGRY
        ):
            self._character.set_mood(CharacterMood.ANGRY)
        elif (
            not self._pet_state.is_hungry
            and self._character.mood == CharacterMood.ANGRY
        ):
            self._character.set_mood(CharacterMood.IDLE)

    def _reset_recent_clicks(self) -> None:
        self._recent_clicks = 0

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._hide_on_close:
            self.hide()
            event.ignore()
            return
        self._hunger_timer.stop()
        if self._owns_state_store:
            self._state_store.close()
        event.accept()
