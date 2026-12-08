import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import logging

from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from khewvew.main import run


def test_application_runs_and_logs_shutdown(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(QApplication, "exec", lambda self: 0)
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: False))
    logger = logging.getLogger("khewvew")
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()

    assert run([]) == 0

    log_path = tmp_path / "KhewVew" / "logs" / "khewvew.log"
    assert (tmp_path / "KhewVew" / "pet_state.sqlite3").exists()
    assert "Starting KhewVew" in log_path.read_text(encoding="utf-8")
    assert "KhewVew stopped with exit code 0" in log_path.read_text(encoding="utf-8")
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
