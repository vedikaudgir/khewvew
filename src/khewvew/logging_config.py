from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path

from khewvew.config import AppConfig


def application_data_directory() -> Path:
    if os.name == "nt":
        base_directory = os.getenv("LOCALAPPDATA")
        base_path = Path(base_directory) if base_directory else Path.home() / "AppData" / "Local"
    else:
        state_directory = os.getenv("XDG_STATE_HOME")
        base_path = Path(state_directory) if state_directory else Path.home() / ".local" / "state"
    return base_path / "KhewVew"


def configure_logging(config: AppConfig) -> Path:
    log_directory = application_data_directory() / "logs"
    log_directory.mkdir(parents=True, exist_ok=True)
    log_path = log_directory / "khewvew.log"

    logger = logging.getLogger("khewvew")
    logger.setLevel(config.log_level)
    logger.propagate = False
    if not logger.handlers:
        handler = RotatingFileHandler(
            log_path,
            maxBytes=1_000_000,
            backupCount=3,
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        logger.addHandler(handler)
    return log_path
