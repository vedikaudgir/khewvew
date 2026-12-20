from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtWidgets import QWidget

from khewvew.activity.platforms.base import ActivityObservationError, WindowMetadataApi


def current_platform() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "unsupported"


def create_window_metadata_api() -> WindowMetadataApi:
    platform_name = current_platform()
    if platform_name == "windows":
        from khewvew.platforms.windows import Win32WindowMetadataApi

        return Win32WindowMetadataApi()
    if platform_name == "macos":
        from khewvew.platforms.macos import MacOSWindowMetadataApi

        return MacOSWindowMetadataApi()
    raise ActivityObservationError(
        f"Foreground activity observation is not supported on {sys.platform}."
    )


def application_data_directory() -> Path:
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        base_directory = Path(
            local_app_data
            if local_app_data
            else Path.home() / "AppData" / "Local"
        )
    elif sys.platform == "darwin":
        base_directory = Path.home() / "Library" / "Application Support"
    else:
        state_directory = os.environ.get("XDG_STATE_HOME")
        base_directory = (
            Path(state_directory)
            if state_directory
            else Path.home() / ".local" / "state"
        )
    return base_directory / "KhewVew"


def configure_pet_window(window: QWidget) -> None:
    if current_platform() == "macos":
        from khewvew.platforms.macos import configure_pet_window as configure_macos_window

        configure_macos_window(window)
