from __future__ import annotations

import time
import uuid
from collections import deque
from datetime import datetime
from typing import Callable

from khewvew.activity.platforms.base import (
    ActivityObservationError,
    WindowMetadataApi,
)
from khewvew.activity.types import ActivityObservation
from khewvew.platforms import create_window_metadata_api


class ActiveWindowCollector:
    def __init__(
        self,
        api: WindowMetadataApi | None = None,
        *,
        monotonic: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], datetime] = lambda: datetime.now().astimezone(),
    ) -> None:
        self._api = api if api is not None else create_window_metadata_api()
        self._monotonic = monotonic
        self._wall_clock = wall_clock
        self._active_identity: str | None = None
        self._session_id = ""
        self._session_started_at = wall_clock()
        self._session_started_monotonic = monotonic()
        self._switches: deque[float] = deque()

    def collect(self) -> ActivityObservation:
        now_monotonic = self._monotonic()
        observed_at = self._wall_clock()
        handle = self._api.foreground_window()
        title = self._api.window_title(handle) if handle is not None else ""
        window_class = self._api.window_class(handle) if handle is not None else ""
        executable = self._api.executable_name(handle) if handle is not None else None
        executable_name = (
            executable.replace("\\", "/").rsplit("/", maxsplit=1)[-1]
            if executable
            else ""
        )
        application_name = (
            self._api.application_name(handle)
            if handle is not None
            else None
        ) or (
            executable_name.rsplit(".", maxsplit=1)[0]
            if executable_name
            else window_class.strip() or "unknown"
        )
        identity = executable_name.casefold() or application_name.casefold()

        if identity != self._active_identity:
            if self._active_identity is not None:
                self._switches.append(now_monotonic)
            self._active_identity = identity
            self._session_id = str(uuid.uuid4())
            self._session_started_at = observed_at
            self._session_started_monotonic = now_monotonic

        cutoff = now_monotonic - 60.0
        while self._switches and self._switches[0] < cutoff:
            self._switches.popleft()

        idle_seconds = self._api.system_idle_seconds()
        return ActivityObservation(
            session_id=self._session_id,
            observed_at=observed_at,
            session_started_at=self._session_started_at,
            application_name=application_name,
            executable_name=executable_name or "unknown",
            window_title=title,
            duration_seconds=max(0.0, now_monotonic - self._session_started_monotonic),
            switch_count_last_minute=len(self._switches),
            system_idle_seconds=idle_seconds,
            hour_of_day=observed_at.hour,
        )

    def reset_session_tracking(self) -> None:
        self._active_identity = None
        self._session_id = ""
        self._switches.clear()
