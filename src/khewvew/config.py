from __future__ import annotations

import logging
import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AppConfig:
    app_name: str = "KhewVew"
    window_width: int = 180
    window_height: int = 180
    log_level: int = logging.INFO

    def __post_init__(self) -> None:
        if self.window_width < 96 or self.window_height < 96:
            raise ValueError("Pet window dimensions must be at least 96 pixels.")
        if self.log_level not in (
            logging.DEBUG,
            logging.INFO,
            logging.WARNING,
            logging.ERROR,
            logging.CRITICAL,
        ):
            raise ValueError("log_level must be a standard logging level.")

    @classmethod
    def from_environment(cls) -> AppConfig:
        width = _read_dimension("KHEWVEW_WINDOW_WIDTH", 180)
        height = _read_dimension("KHEWVEW_WINDOW_HEIGHT", 180)
        log_level_name = os.getenv("KHEWVEW_LOG_LEVEL", "INFO").upper()
        log_level = logging.getLevelNamesMapping().get(log_level_name)
        if not isinstance(log_level, int):
            raise ValueError(f"Invalid KHEWVEW_LOG_LEVEL: {log_level_name}")
        return cls(window_width=width, window_height=height, log_level=log_level)


def _read_dimension(variable: str, default: int) -> int:
    value = os.getenv(variable)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"{variable} must be an integer.") from error
