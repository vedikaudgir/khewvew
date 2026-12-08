import logging

import pytest

from khewvew.config import AppConfig


def test_config_reads_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KHEWVEW_WINDOW_WIDTH", "220")
    monkeypatch.setenv("KHEWVEW_WINDOW_HEIGHT", "200")
    monkeypatch.setenv("KHEWVEW_LOG_LEVEL", "debug")

    config = AppConfig.from_environment()

    assert (config.window_width, config.window_height) == (220, 200)
    assert config.log_level == logging.DEBUG


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("KHEWVEW_WINDOW_WIDTH", "wide"),
        ("KHEWVEW_WINDOW_HEIGHT", "0"),
        ("KHEWVEW_LOG_LEVEL", "verbose"),
    ],
)
def test_config_rejects_invalid_environment(
    monkeypatch: pytest.MonkeyPatch, variable: str, value: str
) -> None:
    monkeypatch.setenv(variable, value)

    with pytest.raises(ValueError):
        AppConfig.from_environment()
