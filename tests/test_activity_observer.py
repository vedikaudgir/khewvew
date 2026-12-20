from datetime import datetime, timedelta, timezone

from khewvew.activity.observer import ActiveWindowCollector


class FakeWindowApi:
    def __init__(self) -> None:
        self.handle = 1
        self.title = "Lecture - private note"
        self.window_class_name = "Chrome_WidgetWin_1"
        self.executable = r"C:\Apps\browser.exe"
        self.idle_seconds = 42.0

    def foreground_window(self) -> int | None:
        return self.handle

    def window_title(self, handle: int) -> str:
        return self.title

    def window_class(self, handle: int) -> str:
        return self.window_class_name

    def executable_name(self, handle: int) -> str | None:
        return self.executable

    def application_name(self, handle: int) -> str | None:
        return self.executable.replace("\\", "/").rsplit("/", 1)[-1].removesuffix(
            ".exe"
        )

    def system_idle_seconds(self) -> float | None:
        return self.idle_seconds


def test_observer_tracks_app_duration_and_switch_frequency() -> None:
    api = FakeWindowApi()
    monotonic = [100.0]
    wall_clock = [datetime(2026, 12, 8, 9, tzinfo=timezone.utc)]
    collector = ActiveWindowCollector(
        api,
        monotonic=lambda: monotonic[0],
        wall_clock=lambda: wall_clock[0],
    )

    first = collector.collect()
    monotonic[0] += 25
    wall_clock[0] += timedelta(seconds=25)
    continued = collector.collect()

    assert first.application_name == "browser"
    assert first.executable_name == "browser.exe"
    assert first.duration_seconds == 0
    assert continued.session_id == first.session_id
    assert continued.duration_seconds == 25
    assert continued.switch_count_last_minute == 0
    assert continued.system_idle_seconds == 42
    assert continued.hour_of_day == 9

    api.executable = r"C:\Apps\editor.exe"
    monotonic[0] += 10
    wall_clock[0] += timedelta(seconds=10)
    switched = collector.collect()
    assert switched.session_id != continued.session_id
    assert switched.application_name == "editor"
    assert switched.duration_seconds == 0
    assert switched.switch_count_last_minute == 1


def test_observer_handles_missing_window_and_idle_metadata() -> None:
    api = FakeWindowApi()
    api.handle = None
    api.idle_seconds = None
    collector = ActiveWindowCollector(api)

    observation = collector.collect()

    assert observation.application_name == "unknown"
    assert observation.executable_name == "unknown"
    assert observation.window_title == ""
    assert observation.system_idle_seconds is None
