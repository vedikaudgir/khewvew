from __future__ import annotations

import random
from enum import Enum
from pathlib import Path

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QPropertyAnimation,
    QRectF,
    QSize,
    QTimer,
    Qt,
    Property,
)
from PySide6.QtGui import (
    QColor,
    QHideEvent,
    QImage,
    QPainter,
    QPaintEvent,
    QShowEvent,
)
from PySide6.QtWidgets import QWidget

from khewvew.pets import (
    DEFAULT_PET_ID,
    PetDefinition,
    get_pet_definition,
)


class CharacterMood(str, Enum):
    IDLE = "idle"
    HAPPY = "happy"
    EXCITED = "excited"
    CURIOUS = "curious"
    SUSPICIOUS = "suspicious"
    SLEEPY = "sleepy"
    SLEEPING = "sleeping"
    SHOCKED = "shocked"
    DISAPPOINTED = "disappointed"
    MOUTH_OPEN = "mouth_open"
    EATING_SPIDER = "eating_spider"
    ANGRY = "angry"
    VANISHING = "vanishing"


class FeedingPhase(str, Enum):
    INACTIVE = "inactive"
    APPROACH = "approach"
    TEETH = "teeth"
    EATING = "eating"
    SATISFIED = "satisfied"


_MOOD_RETURN_MS = {
    CharacterMood.HAPPY: 2400,
    CharacterMood.EXCITED: 1800,
    CharacterMood.CURIOUS: 3200,
    CharacterMood.SLEEPY: 7000,
    CharacterMood.SLEEPING: 9000,
    CharacterMood.SHOCKED: 1500,
    CharacterMood.DISAPPOINTED: 2600,
    CharacterMood.MOUTH_OPEN: 850,
    CharacterMood.VANISHING: 2400,
}
_FRAME_INTERVAL_MS = {
    CharacterMood.IDLE: 620,
    CharacterMood.HAPPY: 150,
    CharacterMood.EXCITED: 125,
    CharacterMood.CURIOUS: 420,
    CharacterMood.SUSPICIOUS: 480,
    CharacterMood.SLEEPY: 900,
    CharacterMood.SLEEPING: 1200,
    CharacterMood.SHOCKED: 230,
    CharacterMood.DISAPPOINTED: 480,
    CharacterMood.MOUTH_OPEN: 160,
    CharacterMood.EATING_SPIDER: 180,
    CharacterMood.ANGRY: 470,
    CharacterMood.VANISHING: 260,
}
_CANVAS_SIZE = QSize(64, 64)
_REFERENCE_ALPHA_BOUNDS = (4, 0, 59, 62)


class CharacterWidget(QWidget):
    """Render the aligned pixel-art character and its animation clips."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        pet_id: str = DEFAULT_PET_ID,
    ) -> None:
        super().__init__(parent)
        self._pet_definition = get_pet_definition(pet_id)
        self._animation_frames = self._load_animation_frames(self._pet_definition)
        self._food_sprite = self._load_food_sprite(
            self._pet_definition,
            self._animation_frames,
        )
        self._spider_sprite = self._food_sprite
        self._sprites = {
            mood: self._frames_for_mood(mood)[0] for mood in CharacterMood
        }
        self._mood = CharacterMood.IDLE
        self._active_frames = self._frames_for_mood(self._mood)
        self._frame_index = 0
        self._display_image = self._active_frames[0].copy()
        self._transition_from = self._display_image.copy()
        self._transition_target = self._display_image.copy()
        self._expression_opacity = 1.0
        self._suspend_frame_sequence = False
        self._frame_remaining = 0
        self._transition_animation = QPropertyAnimation(
            self,
            b"expressionOpacity",
            self,
        )
        self._transition_animation.setDuration(360)
        self._transition_animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._transition_animation.finished.connect(self._finish_transition)
        self._frame_timer = QTimer(self)
        self._frame_timer.setSingleShot(True)
        self._frame_timer.timeout.connect(self._advance_animation_frame)

        self._body_scale = 1.0
        self._body_offset_y = 0.0
        self._ghost_offset_y = 0.0
        self._ghost_opacity = 1.0
        self._spider_progress = 0.0
        self._feeding_phase = FeedingPhase.INACTIVE
        self._feeding_remaining = 0
        self._mood_return_remaining = 0
        self._rng = random.Random()

        self._breathing_animation = QPropertyAnimation(self, b"bodyScale", self)
        self._breathing_animation.setDuration(2800)
        self._breathing_animation.setLoopCount(-1)
        self._breathing_animation.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._breathing_animation.setKeyValueAt(0.0, 0.992)
        self._breathing_animation.setKeyValueAt(0.5, 1.008)
        self._breathing_animation.setKeyValueAt(1.0, 0.992)

        self._bounce_animation = QPropertyAnimation(self, b"bodyOffsetY", self)
        self._bounce_animation.setDuration(520)
        self._bounce_animation.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._bounce_animation.setKeyValueAt(0.0, 0.0)
        self._bounce_animation.setKeyValueAt(0.42, -2.4)
        self._bounce_animation.setKeyValueAt(1.0, 0.0)

        self._ghost_float_animation = QPropertyAnimation(
            self,
            b"ghostOffsetY",
            self,
        )
        self._ghost_float_animation.setDuration(3000)
        self._ghost_float_animation.setLoopCount(-1)
        self._ghost_float_animation.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._ghost_float_animation.setKeyValueAt(0.0, 0.0)
        self._ghost_float_animation.setKeyValueAt(0.5, -4.0)
        self._ghost_float_animation.setKeyValueAt(1.0, 0.0)

        self._ghost_opacity_animation = QPropertyAnimation(
            self,
            b"ghostOpacity",
            self,
        )
        self._ghost_opacity_animation.setDuration(3800)
        self._ghost_opacity_animation.setLoopCount(-1)
        self._ghost_opacity_animation.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._ghost_opacity_animation.setKeyValueAt(0.0, 1.0)
        self._ghost_opacity_animation.setKeyValueAt(0.5, 0.72)
        self._ghost_opacity_animation.setKeyValueAt(1.0, 1.0)

        self._blink_timer = QTimer(self)
        self._blink_timer.setSingleShot(True)
        self._blink_timer.timeout.connect(self._perform_blink)
        self._blink_hold_timer = QTimer(self)
        self._blink_hold_timer.setSingleShot(True)
        self._blink_hold_timer.setInterval(110)
        self._blink_hold_timer.timeout.connect(self._open_eyes)

        self._gaze_timer = QTimer(self)
        self._gaze_timer.setSingleShot(True)
        self._gaze_timer.timeout.connect(self._look_around)
        self._gaze_hold_timer = QTimer(self)
        self._gaze_hold_timer.setSingleShot(True)
        self._gaze_hold_timer.setInterval(620)
        self._gaze_hold_timer.timeout.connect(self._finish_looking_around)

        self._idle_action_timer = QTimer(self)
        self._idle_action_timer.setSingleShot(True)
        self._idle_action_timer.timeout.connect(self._perform_idle_action)
        self._mood_return_timer = QTimer(self)
        self._mood_return_timer.setSingleShot(True)
        self._mood_return_timer.timeout.connect(self._return_to_idle)

        self._spider_animation = QPropertyAnimation(self, b"spiderProgress", self)
        self._spider_animation.setDuration(760)
        self._spider_animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._spider_animation.setStartValue(0.0)
        self._spider_animation.setEndValue(1.0)
        self._feeding_timer = QTimer(self)
        self._feeding_timer.setSingleShot(True)
        self._feeding_timer.timeout.connect(self._advance_feeding)

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    @Property(float)
    def bodyScale(self) -> float:
        return self._body_scale

    @bodyScale.setter
    def bodyScale(self, value: float) -> None:
        self._body_scale = value
        self.update()

    @Property(float)
    def bodyOffsetY(self) -> float:
        return self._body_offset_y

    @bodyOffsetY.setter
    def bodyOffsetY(self, value: float) -> None:
        self._body_offset_y = value
        self.update()

    @Property(float)
    def ghostOffsetY(self) -> float:
        return self._ghost_offset_y

    @ghostOffsetY.setter
    def ghostOffsetY(self, value: float) -> None:
        self._ghost_offset_y = value
        self.update()

    @Property(float)
    def ghostOpacity(self) -> float:
        return self._ghost_opacity

    @ghostOpacity.setter
    def ghostOpacity(self, value: float) -> None:
        self._ghost_opacity = max(0.0, min(1.0, value))
        self.update()

    @Property(float)
    def expressionOpacity(self) -> float:
        return self._expression_opacity

    @expressionOpacity.setter
    def expressionOpacity(self, value: float) -> None:
        self._expression_opacity = max(0.0, min(1.0, value))
        self._refresh_display_image()
        self.update()

    @Property(float)
    def spiderProgress(self) -> float:
        return self._spider_progress

    @spiderProgress.setter
    def spiderProgress(self, value: float) -> None:
        self._spider_progress = max(0.0, min(1.0, value))
        self.update()

    @property
    def mood(self) -> CharacterMood:
        return self._mood

    @property
    def feeding_phase(self) -> FeedingPhase:
        return self._feeding_phase

    @property
    def pet_id(self) -> str:
        return self._pet_definition.pet_id

    @property
    def food_name(self) -> str | None:
        return self._pet_definition.food_name

    def set_pet(self, pet_id: str) -> None:
        pet = get_pet_definition(pet_id)
        if pet.pet_id == self.pet_id:
            return

        self._cancel_feeding()
        for timer in (
            self._frame_timer,
            self._gaze_timer,
            self._gaze_hold_timer,
            self._blink_timer,
            self._blink_hold_timer,
            self._idle_action_timer,
            self._mood_return_timer,
        ):
            timer.stop()
        self._transition_animation.stop()
        self._pet_definition = pet
        self._animation_frames = self._load_animation_frames(pet)
        self._food_sprite = self._load_food_sprite(pet, self._animation_frames)
        self._spider_sprite = self._food_sprite
        self._sprites = {
            mood: self._frames_for_mood(mood)[0] for mood in CharacterMood
        }
        self._mood = CharacterMood.IDLE
        self._active_frames = self._frames_for_mood(self._mood)
        self._frame_index = 0
        self._suspend_frame_sequence = False
        self._display_image = self._active_frames[0].copy()
        self._transition_from = self._display_image.copy()
        self._transition_target = self._display_image.copy()
        self._expression_opacity = 1.0
        self._update_special_animations()
        self.update()
        if self.isVisible():
            self._schedule_frame_advance()
            self._schedule_eye_behaviors()
            self._schedule_idle_action()

    @staticmethod
    def _load_animation_frames(
        pet: PetDefinition,
    ) -> dict[str, tuple[QImage, ...]]:
        assets_directory = Path(__file__).resolve().parent.parent / "assets"
        directory = assets_directory / pet.sprite_directory
        groups = set(pet.mood_clips.values()) | {"blink"}
        if pet.pet_id == DEFAULT_PET_ID:
            groups.add("spider")
        clips: dict[str, tuple[QImage, ...]] = {}
        for group in groups:
            group_directory = directory / group
            paths = sorted(group_directory.glob("frame_*.png"))
            if not paths:
                raise OSError(f"Missing pixel-art animation frames: {group_directory}")

            frames: list[QImage] = []
            for path in paths:
                image = QImage(str(path))
                if image.isNull() or not image.hasAlphaChannel():
                    raise OSError(f"Missing or invalid transparent sprite: {path}")
                if image.size() != _CANVAS_SIZE:
                    raise ValueError(
                        f"Pixel-art frame must be {_CANVAS_SIZE}: {path}"
                    )
                bounds = CharacterWidget._alpha_bounds(image)
                if bounds is None:
                    raise ValueError(f"Pixel-art frame is fully transparent: {path}")
                if pet.pet_id == DEFAULT_PET_ID and (
                    bounds[0] != _REFERENCE_ALPHA_BOUNDS[0]
                    or bounds[2:] != _REFERENCE_ALPHA_BOUNDS[2:]
                ):
                    raise ValueError(
                        f"Pixel-art frame is not aligned to the shared canvas: {path}"
                    )
                frames.append(image)
            clips[group] = tuple(frames)
        return clips

    @staticmethod
    def _load_food_sprite(
        pet: PetDefinition,
        animation_frames: dict[str, tuple[QImage, ...]],
    ) -> QImage:
        if pet.food_sprite is None:
            return QImage()
        if pet.pet_id == DEFAULT_PET_ID:
            sprite = animation_frames["spider"][0]
        else:
            path = Path(__file__).resolve().parent.parent / "assets" / pet.food_sprite
            sprite = QImage(str(path))
            if sprite.isNull() or not sprite.hasAlphaChannel():
                raise OSError(f"Missing or invalid food sprite: {path}")
        bounds = CharacterWidget._alpha_bounds(sprite)
        if bounds is None:
            raise ValueError(f"The {pet.food_name} sprite is fully transparent.")
        x0, y0, x1, y1 = bounds
        return sprite.copy(x0, y0, x1 - x0 + 1, y1 - y0 + 1)

    def _frames_for_mood(self, mood: CharacterMood) -> tuple[QImage, ...]:
        clip = self._pet_definition.mood_clips[mood.value]
        frames = self._animation_frames[clip]
        if mood == CharacterMood.SLEEPING:
            return (frames[-1],)
        return frames

    @staticmethod
    def _alpha_bounds(image: QImage) -> tuple[int, int, int, int] | None:
        visible = [
            (x, y)
            for y in range(image.height())
            for x in range(image.width())
            if image.pixelColor(x, y).alpha() > 0
        ]
        if not visible:
            return None
        return (
            min(x for x, _ in visible),
            min(y for _, y in visible),
            max(x for x, _ in visible),
            max(y for _, y in visible),
        )

    def set_mood(self, mood: CharacterMood, *, duration_ms: int | None = None) -> None:
        if not isinstance(mood, CharacterMood):
            raise TypeError("mood must be a CharacterMood value.")

        self._cancel_feeding()
        self._mood_return_timer.stop()
        self._mood_return_remaining = 0
        self._frame_timer.stop()
        self._gaze_timer.stop()
        self._gaze_hold_timer.stop()
        self._blink_timer.stop()
        self._blink_hold_timer.stop()
        self._idle_action_timer.stop()
        self._suspend_frame_sequence = False
        self._mood = mood
        self._transition_to(mood, duration_ms or 360)

        return_after = duration_ms
        if return_after is None:
            return_after = _MOOD_RETURN_MS.get(mood)
        if return_after is not None:
            self._mood_return_timer.start(return_after)
        elif mood == CharacterMood.IDLE:
            self._schedule_idle_action()
            self._schedule_eye_behaviors()

        if mood in (CharacterMood.HAPPY, CharacterMood.EXCITED):
            self._bounce_animation.start()

    def _transition_to(self, mood: CharacterMood, duration_ms: int) -> None:
        self._active_frames = self._frames_for_mood(mood)
        self._frame_index = 0
        self._transition_to_image(self._active_frames[0], duration_ms)

    def _transition_to_image(self, image: QImage, duration_ms: int) -> None:
        self._transition_animation.stop()
        self._transition_from = self._display_image.copy()
        self._transition_target = image
        self.expressionOpacity = 0.0
        self._transition_animation.setDuration(max(1, duration_ms))
        self._transition_animation.setStartValue(0.0)
        self._transition_animation.setEndValue(1.0)
        self._transition_animation.start()

    def _refresh_display_image(self) -> None:
        image = QImage(
            _CANVAS_SIZE,
            QImage.Format.Format_ARGB32_Premultiplied,
        )
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setOpacity(1.0 - self._expression_opacity)
        painter.drawImage(0, 0, self._transition_from)
        painter.setOpacity(self._expression_opacity)
        painter.drawImage(0, 0, self._transition_target)
        painter.end()
        self._display_image = image

    def _finish_transition(self) -> None:
        self._display_image = self._transition_target.copy()
        self.expressionOpacity = 1.0
        self._schedule_frame_advance()

    def _schedule_frame_advance(self) -> None:
        if (
            self.isVisible()
            and not self._suspend_frame_sequence
            and len(self._active_frames) > 1
        ):
            interval = _FRAME_INTERVAL_MS[self._mood]
            self._frame_timer.start(interval)

    def _advance_animation_frame(self) -> None:
        if self._suspend_frame_sequence or len(self._active_frames) <= 1:
            return
        self._frame_index = (self._frame_index + 1) % len(self._active_frames)
        interval = _FRAME_INTERVAL_MS[self._mood]
        transition_ms = min(90, max(35, interval // 3))
        self._transition_to_image(
            self._active_frames[self._frame_index],
            transition_ms,
        )

    def _schedule_eye_behaviors(self) -> None:
        if self.isVisible() and self._mood == CharacterMood.IDLE:
            if not self._blink_timer.isActive():
                self._schedule_blink()
            if not self._gaze_timer.isActive():
                self._gaze_timer.start(self._rng.randint(2200, 4800))

    def _schedule_blink(self) -> None:
        if self.isVisible() and self._mood == CharacterMood.IDLE:
            self._blink_timer.start(self._rng.randint(2400, 5600))

    def _perform_blink(self) -> None:
        if self._mood != CharacterMood.IDLE:
            return
        self._frame_timer.stop()
        self._suspend_frame_sequence = True
        self._transition_to_image(self._animation_frames["blink"][-1], 75)
        self._blink_hold_timer.start()

    def _open_eyes(self) -> None:
        if self._mood != CharacterMood.IDLE:
            return
        self._suspend_frame_sequence = False
        self._transition_to_image(self._active_frames[self._frame_index], 85)
        self._schedule_blink()

    def _look_around(self) -> None:
        if self._mood != CharacterMood.IDLE:
            return
        self._frame_timer.stop()
        self._suspend_frame_sequence = True
        curious_frames = self._animation_frames["curious"]
        self._transition_to_image(self._rng.choice(curious_frames), 180)
        self._gaze_hold_timer.start()

    def _finish_looking_around(self) -> None:
        if self._mood != CharacterMood.IDLE:
            return
        self._suspend_frame_sequence = False
        self._transition_to_image(self._active_frames[self._frame_index], 180)
        self._gaze_timer.start(self._rng.randint(2200, 4800))

    def _schedule_idle_action(self) -> None:
        if self.isVisible() and self._mood == CharacterMood.IDLE:
            self._idle_action_timer.start(self._rng.randint(18000, 36000))

    def _perform_idle_action(self) -> None:
        if self._mood != CharacterMood.IDLE or self._feeding_phase != FeedingPhase.INACTIVE:
            return
        actions = ("curious", "curious", "sleep", "bounce", "scare")
        if self._pet_definition.special_behavior == "float_vanish":
            actions += ("vanish",)
        action = self._rng.choice(actions)
        if action == "curious":
            self.set_mood(CharacterMood.CURIOUS)
        elif action == "sleep":
            self.set_mood(CharacterMood.SLEEPING)
        elif action == "scare":
            self.set_mood(CharacterMood.MOUTH_OPEN)
        elif action == "vanish":
            self.set_mood(CharacterMood.VANISHING)
        else:
            self._bounce_animation.start()
            self._schedule_idle_action()

    def _return_to_idle(self) -> None:
        if self._mood != CharacterMood.IDLE and self._feeding_phase == FeedingPhase.INACTIVE:
            self.set_mood(CharacterMood.IDLE)

    def play_feeding(self) -> None:
        if self._food_sprite.isNull():
            raise RuntimeError(f"{self._pet_definition.name} does not eat food.")
        self._cancel_feeding()
        self._mood_return_timer.stop()
        self._idle_action_timer.stop()
        self._gaze_timer.stop()
        self._gaze_hold_timer.stop()
        self._blink_timer.stop()
        self._blink_hold_timer.stop()
        self._frame_timer.stop()
        self._mood_return_remaining = 0
        self._suspend_frame_sequence = False
        self._feeding_phase = FeedingPhase.APPROACH
        self._mood = CharacterMood.CURIOUS
        self._transition_to(CharacterMood.CURIOUS, 240)
        self.spiderProgress = 0.0
        self._spider_animation.start()
        self._feeding_timer.start(760)

    def play_nudge(self) -> None:
        self._bounce_animation.start()

    def _advance_feeding(self) -> None:
        if self._feeding_phase == FeedingPhase.APPROACH:
            self._feeding_phase = FeedingPhase.TEETH
            self.spiderProgress = 1.0
            self._mood = CharacterMood.MOUTH_OPEN
            self._transition_to(CharacterMood.MOUTH_OPEN, 180)
            self._feeding_timer.start(900)
        elif self._feeding_phase == FeedingPhase.TEETH:
            self._feeding_phase = FeedingPhase.EATING
            self._mood = CharacterMood.EATING_SPIDER
            eating_frames = self._animation_frames[
                self._pet_definition.mood_clips[CharacterMood.EATING_SPIDER.value]
            ]
            self._active_frames = eating_frames[1:] or eating_frames
            self._frame_index = 0
            self._transition_to_image(self._active_frames[0], 200)
            self._feeding_timer.start(1450)
        elif self._feeding_phase == FeedingPhase.EATING:
            self._feeding_phase = FeedingPhase.SATISFIED
            self._mood = CharacterMood.HAPPY
            self._transition_to(CharacterMood.HAPPY, 220)
            self._bounce_animation.start()
            self._mood_return_timer.start(_MOOD_RETURN_MS[CharacterMood.HAPPY])
            self._feeding_timer.start(_MOOD_RETURN_MS[CharacterMood.HAPPY])
        elif self._feeding_phase == FeedingPhase.SATISFIED:
            self._feeding_phase = FeedingPhase.INACTIVE
            if self._mood == CharacterMood.HAPPY:
                self.set_mood(CharacterMood.IDLE)
            self._schedule_eye_behaviors()
            self._schedule_idle_action()

    def _cancel_feeding(self) -> None:
        self._feeding_timer.stop()
        self._spider_animation.stop()
        self._feeding_phase = FeedingPhase.INACTIVE
        self._feeding_remaining = 0
        self.spiderProgress = 0.0

    def _pause_animation(self, animation: QPropertyAnimation) -> None:
        if animation.state() == QAbstractAnimation.State.Running:
            animation.pause()

    def _resume_animation(self, animation: QPropertyAnimation) -> None:
        if animation.state() == QAbstractAnimation.State.Paused:
            animation.resume()

    def _update_special_animations(self) -> None:
        if self._pet_definition.special_behavior == "float_vanish":
            if not self.isVisible():
                self._pause_animation(self._ghost_float_animation)
                self._pause_animation(self._ghost_opacity_animation)
                return
            for animation in (
                self._ghost_float_animation,
                self._ghost_opacity_animation,
            ):
                if animation.state() == QAbstractAnimation.State.Stopped:
                    animation.start()
                else:
                    self._resume_animation(animation)
            return

        self._ghost_float_animation.stop()
        self._ghost_opacity_animation.stop()
        self.ghostOffsetY = 0.0
        self.ghostOpacity = 1.0

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        if self._breathing_animation.state() == QAbstractAnimation.State.Stopped:
            self._breathing_animation.start()
        else:
            self._resume_animation(self._breathing_animation)
        for animation in (
            self._transition_animation,
            self._bounce_animation,
            self._spider_animation,
            self._ghost_float_animation,
            self._ghost_opacity_animation,
        ):
            self._resume_animation(animation)
        self._update_special_animations()
        if self._frame_remaining:
            self._frame_timer.start(self._frame_remaining)
            self._frame_remaining = 0
        else:
            self._schedule_frame_advance()
        if self._feeding_remaining:
            self._feeding_timer.start(self._feeding_remaining)
            self._feeding_remaining = 0
        if self._mood_return_remaining:
            self._mood_return_timer.start(self._mood_return_remaining)
            self._mood_return_remaining = 0
        self._schedule_eye_behaviors()
        self._schedule_idle_action()

    def hideEvent(self, event: QHideEvent) -> None:
        self._frame_remaining = (
            self._frame_timer.remainingTime() if self._frame_timer.isActive() else 0
        )
        self._pause_animation(self._breathing_animation)
        for animation in (
            self._transition_animation,
            self._bounce_animation,
            self._spider_animation,
            self._ghost_float_animation,
            self._ghost_opacity_animation,
        ):
            self._pause_animation(animation)
        for timer in (
            self._frame_timer,
            self._gaze_timer,
            self._gaze_hold_timer,
            self._blink_timer,
            self._blink_hold_timer,
            self._idle_action_timer,
        ):
            timer.stop()
        if self._feeding_timer.isActive():
            self._feeding_remaining = self._feeding_timer.remainingTime()
            self._feeding_timer.stop()
        if self._mood_return_timer.isActive():
            self._mood_return_remaining = self._mood_return_timer.remainingTime()
            self._mood_return_timer.stop()
        if self._suspend_frame_sequence:
            self._transition_animation.stop()
            self._suspend_frame_sequence = False
            self._display_image = self._active_frames[self._frame_index].copy()
            self._transition_target = self._display_image.copy()
            self.expressionOpacity = 1.0
        super().hideEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.scale(self.width() / 180, self.height() / 180)
        painter.setClipRect(QRectF(0, 0, 180, 180))
        painter.translate(90, 180 + self.bodyOffsetY)
        painter.scale(self.bodyScale, self.bodyScale)
        painter.translate(-90, -180)
        if self._pet_definition.special_behavior == "float_vanish":
            painter.setOpacity(self.ghostOpacity)
            painter.translate(0, self.ghostOffsetY)
        painter.drawImage(QRectF(0, 0, 180, 180), self._display_image)
        if self._feeding_phase in (FeedingPhase.APPROACH, FeedingPhase.TEETH):
            self._draw_approaching_food(painter)
        painter.end()

    def _draw_approaching_food(self, painter: QPainter) -> None:
        progress = self.spiderProgress
        start_x, start_y = 168.0, 92.0
        target_x, target_y = 105.0, 122.0
        x = start_x + (target_x - start_x) * progress
        y = start_y + (target_y - start_y) * progress
        painter.drawImage(QRectF(x - 10, y - 10, 20, 20), self._food_sprite)
