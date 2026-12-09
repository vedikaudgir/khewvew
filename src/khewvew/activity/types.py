from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class ActivityLabel(str, Enum):
    PRODUCTIVE = "PRODUCTIVE"
    DISTRACTION = "DISTRACTION"
    NEUTRAL = "NEUTRAL"
    UNKNOWN = "UNKNOWN"


ActivityFeatures = dict[str, bool | float | int | str]


@dataclass(frozen=True, slots=True)
class ActivityObservation:
    session_id: str
    observed_at: datetime
    session_started_at: datetime
    application_name: str
    executable_name: str
    window_title: str
    duration_seconds: float
    switch_count_last_minute: int
    system_idle_seconds: float | None
    hour_of_day: int

    def __post_init__(self) -> None:
        if self.duration_seconds < 0:
            raise ValueError("duration_seconds cannot be negative.")
        if self.switch_count_last_minute < 0:
            raise ValueError("switch_count_last_minute cannot be negative.")
        if self.system_idle_seconds is not None and self.system_idle_seconds < 0:
            raise ValueError("system_idle_seconds cannot be negative.")
        if not 0 <= self.hour_of_day <= 23:
            raise ValueError("hour_of_day must be between 0 and 23.")


@dataclass(frozen=True, slots=True)
class ActivityPrediction:
    label: ActivityLabel
    confidence: float
    trained: bool
    model_version: str | None
    probabilities: dict[str, float]


@dataclass(frozen=True, slots=True)
class ActivityPredictionRecord:
    session_id: str
    label: ActivityLabel
    confidence: float
    low_confidence: bool
    created_at: datetime
    model_version: str | None


@dataclass(frozen=True, slots=True)
class TrainingResult:
    trained: bool
    reason: str | None
    sample_count: int
    model_version: str | None
    metrics: dict[str, float]


@dataclass(frozen=True, slots=True)
class UserCorrection:
    session_id: str
    label: ActivityLabel
