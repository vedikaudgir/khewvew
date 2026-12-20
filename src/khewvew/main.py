from __future__ import annotations

import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from khewvew.activity.monitor import ActivityMonitor
from khewvew.config import AppConfig
from khewvew.logging_config import application_data_directory, configure_logging
from khewvew.storage.pet_state import PetStateStore
from khewvew.ui.pet_window import PetWindow
from khewvew.ui.tray import PetTrayIcon


def create_application(arguments: Sequence[str] | None = None) -> QApplication:
    existing_application = QApplication.instance()
    if existing_application is not None:
        return existing_application
    application = QApplication(list(arguments) if arguments is not None else sys.argv)
    application.setApplicationName("KhewVew")
    application.setOrganizationName("KhewVew")
    icon_path = Path(__file__).parent / "assets" / "sprites" / "idle" / "frame_00.png"
    application.setWindowIcon(QIcon(str(icon_path)))
    return application


def run(arguments: Sequence[str] | None = None) -> int:
    config = AppConfig.from_environment()
    log_path = configure_logging(config)
    logger = logging.getLogger("khewvew")
    logger.info("Starting KhewVew; log file: %s", log_path)

    application = create_application(arguments)
    data_directory = application_data_directory()
    state_store = PetStateStore(data_directory / "pet_state.sqlite3")
    activity_monitor: ActivityMonitor | None = None
    tray_icon: PetTrayIcon | None = None
    try:
        activity_monitor = ActivityMonitor(
            data_directory / "activity.sqlite3",
            data_directory / "models",
        )
        pet_window = PetWindow(config, state_store, activity_monitor)
        activity_monitor.start()
        if QSystemTrayIcon.isSystemTrayAvailable():
            tray_icon = PetTrayIcon(pet_window)
            tray_icon.show()
            pet_window.set_hide_on_close(True)
            application.setQuitOnLastWindowClosed(False)
        else:
            logger.warning("System tray is unavailable; closing the pet will exit the app.")
            application.setQuitOnLastWindowClosed(True)

        pet_window.show()
        return_code = application.exec()
        logger.info("KhewVew stopped with exit code %s", return_code)
        return return_code
    finally:
        if tray_icon is not None:
            tray_icon.hide()
        if activity_monitor is not None:
            activity_monitor.close()
        state_store.close()


def main() -> int:
    try:
        return run()
    except Exception:
        logging.getLogger("khewvew").exception("KhewVew failed to start or run.")
        raise
