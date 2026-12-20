from __future__ import annotations

from pathlib import Path

from khewvew.activity.platforms.base import ActivityObservationError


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
            return Path(executable_path.replace("\\", "/")).name or None
        except self._pywintypes.error:
            return None
        finally:
            self._win32api.CloseHandle(process_handle)

    def application_name(self, handle: int) -> str | None:
        return None

    def system_idle_seconds(self) -> float | None:
        try:
            last_input_tick = self._win32api.GetLastInputInfo()
            tick_count = self._win32api.GetTickCount()
        except (AttributeError, self._pywintypes.error):
            return None
        elapsed_ms = (tick_count - last_input_tick) & 0xFFFFFFFF
        return elapsed_ms / 1000.0
