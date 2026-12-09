import os
import time
from datetime import datetime, timezone
from typing import Callable

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMenu

from khewvew.activity.monitor import ActivityMonitor
from khewvew.activity.types import ActivityObservation
from khewvew.config import AppConfig
from khewvew.ui.pet_window import PetWindow


def _wait_for(
    application: QApplication,
    predicate: Callable[[], bool],
    timeout_seconds: float,
) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        application.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    application.processEvents()
    return predicate()


class FakeCollector:
    def __init__(self) -> None:
        self._counter = 0

    def collect(self) -> ActivityObservation:
        now = datetime.now(timezone.utc)
        self._counter += 1
        return ActivityObservation(
            session_id=f"session-{self._counter}",
            observed_at=now,
            session_started_at=now,
            application_name="test-app",
            executable_name="test-app.exe",
            window_title="private test title",
            duration_seconds=0,
            switch_count_last_minute=0,
            system_idle_seconds=0,
            hour_of_day=now.hour,
        )

    def reset_session_tracking(self) -> None:
        return


def test_monitor_runs_in_background_and_exposes_pause_resume(tmp_path) -> None:
    application = QApplication.instance() or QApplication([])
    monitor = ActivityMonitor(
        tmp_path / "activity.sqlite3",
        tmp_path / "models",
        interval_ms=1000,
        collector_factory=FakeCollector,
    )
    predictions: list[tuple[object, ...]] = []
    monitor.prediction_changed.connect(
        lambda *values: predictions.append(values)
    )
    window = PetWindow(AppConfig(), activity_monitor=monitor)

    try:
        monitor.start()
        assert _wait_for(application, lambda: bool(predictions), 3.0)
        assert predictions[0][1] == "UNKNOWN"
        assert predictions[0][3] is True
        assert monitor.latest_prediction.label.value == "UNKNOWN"

        menu = QMenu()
        window.add_activity_controls(menu)
        observation_menu = next(
            action.menu()
            for action in menu.actions()
            if action.text() == "Activity observation"
        )
        pause_action = next(
            action for action in observation_menu.actions()
            if action.text() == "Pause observation"
        )
        resume_action = next(
            action for action in observation_menu.actions()
            if action.text() == "Resume observation"
        )
        assert pause_action.isEnabled()
        assert not resume_action.isEnabled()

        pause_started = time.monotonic()
        pause_action.trigger()
        assert monitor.state == "paused"
        assert _wait_for(
            application,
            lambda: time.monotonic() >= pause_started + 1.1,
            1.2,
        )
        paused_count = len(predictions)
        assert paused_count == 1

        resumed_menu = QMenu()
        window.add_activity_controls(resumed_menu)
        observation_menu = next(
            action.menu()
            for action in resumed_menu.actions()
            if action.text() == "Activity observation"
        )
        resume_action = next(
            action for action in observation_menu.actions()
            if action.text() == "Resume observation"
        )
        resume_action.trigger()
        assert _wait_for(
            application,
            lambda: len(predictions) > paused_count,
            3.0,
        )
        assert monitor.state == "running"
    finally:
        monitor.close()
        window.close()
        application.processEvents()
