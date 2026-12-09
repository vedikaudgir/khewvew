from __future__ import annotations

import math
import re

from khewvew.activity.types import ActivityFeatures, ActivityObservation


_DOCUMENT_CUES = {
    "code",
    "document",
    "editor",
    "lecture",
    "lesson",
    "notebook",
    "presentation",
    "spreadsheet",
    "tutorial",
}
_MEDIA_CUES = {
    "episode",
    "movie",
    "music",
    "podcast",
    "shorts",
    "stream",
    "video",
}
_MEETING_CUES = {"call", "conference", "meeting"}
_URL_PATTERN = re.compile(r"(?:https?://|www\.)", re.IGNORECASE)


class ActivityFeatureExtractor:
    """Create low-retention predictors without storing title text or app names."""

    def extract(self, observation: ActivityObservation) -> ActivityFeatures:
        title = observation.window_title.strip()
        title_tokens = set(re.findall(r"[a-z0-9]+", title.casefold()))
        hour_angle = 2.0 * math.pi * observation.hour_of_day / 24.0
        idle_seconds = observation.system_idle_seconds
        return {
            "session_duration_log": math.log1p(
                min(observation.duration_seconds, 86_400.0)
            ),
            "switch_count_last_minute": observation.switch_count_last_minute,
            "idle_known": idle_seconds is not None,
            "idle_duration_log": math.log1p(
                min(idle_seconds or 0.0, 86_400.0)
            ),
            "hour_sin": math.sin(hour_angle),
            "hour_cos": math.cos(hour_angle),
            "time_of_day": self._time_of_day(observation.hour_of_day),
            "title_length_bucket": self._title_length_bucket(len(title)),
            "title_has_url": bool(_URL_PATTERN.search(title)),
            "title_has_document_cue": bool(title_tokens & _DOCUMENT_CUES),
            "title_has_media_cue": bool(title_tokens & _MEDIA_CUES),
            "title_has_meeting_cue": bool(title_tokens & _MEETING_CUES),
        }

    @staticmethod
    def _time_of_day(hour: int) -> str:
        if 5 <= hour < 12:
            return "morning"
        if 12 <= hour < 17:
            return "afternoon"
        if 17 <= hour < 22:
            return "evening"
        return "night"

    @staticmethod
    def _title_length_bucket(length: int) -> str:
        if length == 0:
            return "empty"
        if length < 24:
            return "short"
        if length < 72:
            return "medium"
        return "long"
