from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from khewvew.config import AppConfig
from khewvew.platforms import application_data_directory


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
