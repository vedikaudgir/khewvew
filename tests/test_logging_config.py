import logging

from khewvew.config import AppConfig
from khewvew.logging_config import configure_logging


def test_configure_logging_writes_local_log(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    logger = logging.getLogger("khewvew")
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()

    log_path = configure_logging(AppConfig())
    logger.info("test entry")
    for handler in logger.handlers:
        handler.flush()

    assert log_path == tmp_path / "KhewVew" / "logs" / "khewvew.log"
    assert "test entry" in log_path.read_text(encoding="utf-8")

    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
