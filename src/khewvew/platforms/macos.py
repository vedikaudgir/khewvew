from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Any

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget
from khewvew.activity.platforms.base import ActivityObservationError


_LOGGER = logging.getLogger("khewvew.platforms.macos")


class MacOSWindowMetadataApi:
    def __init__(self) -> None:
        try:
            import objc
            from AppKit import NSRunningApplication, NSWorkspace
            import Quartz
        except ImportError as error:
            raise ActivityObservationError(
                "PyObjC Cocoa and Quartz are required for macOS activity observation."
            ) from error

        self._workspace = NSWorkspace.sharedWorkspace()
        self._running_application = NSRunningApplication
        self._quartz = Quartz
        self._objc_error = objc.error
        self._reported_metadata_errors: set[str] = set()

    def foreground_window(self) -> int | None:
        try:
            application = self._workspace.frontmostApplication()
            if application is None:
                return None
            return int(application.processIdentifier())
        except (self._objc_error, TypeError, ValueError) as error:
            self._warn_metadata_error("foreground application", error)
            return None

    def window_title(self, handle: int) -> str:
        try:
            windows = self._window_list()
            for window in windows:
                if (
                    int(window.get(self._quartz.kCGWindowOwnerPID, -1)) == handle
                    and int(window.get(self._quartz.kCGWindowLayer, -1)) == 0
                ):
                    title = window.get(self._quartz.kCGWindowName)
                    if isinstance(title, str):
                        return title
        except (self._objc_error, TypeError, ValueError) as error:
            self._warn_metadata_error("foreground window title", error)
        return ""

    def window_class(self, handle: int) -> str:
        return ""

    def executable_name(self, handle: int) -> str | None:
        try:
            application = self._application_for_pid(handle)
            if application is None:
                return None
            executable_url = application.executableURL()
            if executable_url is None:
                return None
            executable_path = executable_url.path()
            return Path(str(executable_path)).name or None
        except (self._objc_error, TypeError, ValueError) as error:
            self._warn_metadata_error("application executable", error)
            return None

    def application_name(self, handle: int) -> str | None:
        try:
            application = self._application_for_pid(handle)
            if application is None:
                return None
            name = application.localizedName()
            return str(name) if name else None
        except (self._objc_error, TypeError, ValueError) as error:
            self._warn_metadata_error("application name", error)
            return None

    def system_idle_seconds(self) -> float | None:
        try:
            seconds = self._quartz.CGEventSourceSecondsSinceLastEventType(
                self._quartz.kCGEventSourceStateCombinedSessionState,
                self._quartz.kCGAnyInputEventType,
            )
            if seconds is None:
                return None
            value = float(seconds)
        except (self._objc_error, TypeError, ValueError) as error:
            self._warn_metadata_error("system idle time", error)
            return None
        return value if math.isfinite(value) and value >= 0 else None

    def _warn_metadata_error(self, metadata: str, error: Exception) -> None:
        if metadata not in self._reported_metadata_errors:
            _LOGGER.warning("Unable to read macOS %s metadata: %s", metadata, error)
            self._reported_metadata_errors.add(metadata)

    def _application_for_pid(self, process_id: int) -> Any | None:
        return self._running_application.runningApplicationWithProcessIdentifier_(
            process_id
        )

    def _window_list(self) -> list[Any]:
        windows = self._quartz.CGWindowListCopyWindowInfo(
            self._quartz.kCGWindowListOptionOnScreenOnly
            | self._quartz.kCGWindowListExcludeDesktopElements,
            self._quartz.kCGNullWindowID,
        )
        return list(windows) if windows is not None else []


def configure_pet_window(window: QWidget) -> None:
    if QGuiApplication.platformName() != "cocoa":
        return
    try:
        import objc
        from AppKit import (
            NSWindowCollectionBehaviorCanJoinAllSpaces,
            NSWindowCollectionBehaviorFullScreenAuxiliary,
            NSWindowCollectionBehaviorStationary,
        )
    except ImportError as error:
        _LOGGER.warning("Unable to configure the macOS desktop window: %s", error)
        return

    try:
        native_view = objc.objc_object(c_void_p=int(window.winId()))
        native_window = native_view.window()
        if native_window is None:
            return
        behavior = (
            NSWindowCollectionBehaviorCanJoinAllSpaces
            | NSWindowCollectionBehaviorFullScreenAuxiliary
            | NSWindowCollectionBehaviorStationary
        )
        native_window.setCollectionBehavior_(behavior)
    except (objc.error, TypeError, ValueError) as error:
        _LOGGER.warning("Unable to configure macOS desktop-space behavior: %s", error)
