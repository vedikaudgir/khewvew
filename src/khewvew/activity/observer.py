from __future__ import annotations

import time
import uuid
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Callable, Protocol

from khewvew.activity.types import ActivityObservation


class ActivityObservationError(RuntimeError):
    """Raised when local foreground-window observation cannot be initialized."""


class WindowMetadataApi(Protocol):
    def foreground_window(self) -> int | None: ...

    def window_title(self, handle: int) -> str: ...

    def window_class(self, handle: int) -> str: ...

    def executable_name(self, handle: int) -> str | None: ...

    def system_idle_seconds(self) -> float | None: ...


class Win32WindowMetadataApi:
    def __init__(self) -> None:
        try:
            import pywintypes
            import win32api
            import win32con
            import win32gui
            import win32process
        except ImportError as error:
            raise ActivityObservationError(
                "PyWin32 is required for local Windows activity observation."
            ) from error

        self._pywintypes = pywintypes
        self._win32api = win32api
        self._win32con = win32con
        self._win32gui = win32gui
        self._win32process = win32process

    def foreground_window(self) -> int | None:
        try:
            return self._win32gui.GetForegroundWindow() or None
        except self._pywintypes.error:
            return None

    def window_title(self, handle: int) -> str:
        try:
            return self._win32gui.GetWindowText(handle) or ""
        except self._pywintypes.error:
            return ""

    def window_class(self, handle: int) -> str:
        try:
            return self._win32gui.GetClassName(handle) or ""
        except self._pywintypes.error:
            return ""

    def executable_name(self, handle: int) -> str | None:
        try:
            _, process_id = self._win32process.GetWindowThreadProcessId(handle)
            access = (
                self._win32con.PROCESS_QUERY_INFORMATION
                | self._win32con.PROCESS_VM_READ
            )
            process_handle = self._win32api.OpenProcess(access, False, process_id)
        except self._pywintypes.error:
            return None
        if not process_handle:
            return None
        try:
            executable_path = self._win32process.GetModuleFileNameEx(
                process_handle,
                0,
            )
            return Path(executable_path).name or None
        except self._pywintypes.error:
            return None
        finally:
            self._win32api.CloseHandle(process_handle)

    def system_idle_seconds(self) -> float | None:
        try:
            last_input_tick = self._win32api.GetLastInputInfo()
            tick_count = self._win32api.GetTickCount()
        except (AttributeError, self._pywintypes.error):
            return None
        elapsed_ms = (tick_count - last_input_tick) & 0xFFFFFFFF
        return elapsed_ms / 1000.0


class ActiveWindowCollector:
    def __init__(
        self,
        api: WindowMetadataApi | None = None,
        *,
        monotonic: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], datetime] = lambda: datetime.now().astimezone(),
    ) -> None:
        self._api = api or Win32WindowMetadataApi()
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
        executable_name = Path(executable).name if executable else ""
        application_name = (
            Path(executable_name).stem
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
