import logging
import sys

from khewvew.config import AppConfig
from khewvew.logging_config import configure_logging


def test_configure_logging_writes_local_log(monkeypatch, tmp_path) -> None:
    if sys.platform == "win32":
        monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
        expected_directory = tmp_path / "KhewVew"
    else:
        monkeypatch.setenv("HOME", str(tmp_path))
        if sys.platform == "darwin":
            expected_directory = tmp_path / "Library" / "Application Support" / "KhewVew"
        else:
            monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / ".local" / "state"))
            expected_directory = tmp_path / ".local" / "state" / "KhewVew"
    logger = logging.getLogger("khewvew")
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()

    log_path = configure_logging(AppConfig())
    logger.info("test entry")
    for handler in logger.handlers:
        handler.flush()

    assert log_path == expected_directory / "logs" / "khewvew.log"
    assert "test entry" in log_path.read_text(encoding="utf-8")

    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
