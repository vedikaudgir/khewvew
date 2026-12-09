from __future__ import annotations

import logging
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, QThread, QTimer, Qt, Signal, Slot

from khewvew.activity.classifier import ActivityClassifier
from khewvew.activity.features import ActivityFeatureExtractor
from khewvew.activity.observer import (
    ActiveWindowCollector,
    ActivityObservationError,
)
from khewvew.activity.storage import ActivityStore
from khewvew.activity.types import (
    ActivityLabel,
    ActivityPredictionRecord,
    UserCorrection,
)
from khewvew.activity.workflow import ActivityServices, build_activity_graph


_LOGGER = logging.getLogger("khewvew.activity.monitor")


class ActivityWorker(QObject):
    prediction_ready = Signal(str, str, float, bool)
    reaction_requested = Signal(str)
    state_changed = Signal(str)
    error_occurred = Signal(str)
    finished = Signal()

    def __init__(
        self,
        database_path: Path,
        model_directory: Path,
        interval_ms: int,
        collector_factory: Callable[[], ActiveWindowCollector],
    ) -> None:
        super().__init__()
        self._database_path = database_path
        self._model_directory = model_directory
        self._interval_ms = interval_ms
        self._collector_factory = collector_factory
        self._timer: QTimer | None = None
        self._store: ActivityStore | None = None
        self._classifier: ActivityClassifier | None = None
        self._services: ActivityServices | None = None
        self._graph = None
        self._paused = False
        self._last_error: str | None = None

    @Slot()
    def start(self) -> None:
        self._timer = QTimer(self)
        self._timer.setInterval(self._interval_ms)
        self._timer.timeout.connect(self._process_observation)
        self._timer.start()
        self._process_observation()

    @Slot()
    def pause(self) -> None:
        self._paused = True
        if self._timer is not None:
            self._timer.stop()
        if self._store is not None:
            try:
                self._store.close_open_sessions(datetime.now().astimezone())
            except sqlite3.Error as error:
                self._report_error(f"Unable to close activity sessions: {error}")
        if self._services is not None:
            self._services.collector.reset_session_tracking()
        self.state_changed.emit("paused")

    @Slot()
    def resume(self) -> None:
        self._paused = False
        if self._timer is not None:
            self._timer.start()
        self.state_changed.emit("starting")
        self._process_observation()

    @Slot(str, str)
    def apply_correction(self, session_id: str, label_value: str) -> None:
        if self._graph is None:
            self.error_occurred.emit(
                "Activity observation is not ready; the correction was not saved."
            )
            return
        try:
            self._graph.invoke(
                {
                    "user_correction": UserCorrection(
                        session_id=session_id,
                        label=ActivityLabel(label_value),
                    )
                }
            )
        except (ValueError, sqlite3.Error, RuntimeError) as error:
            _LOGGER.exception("Unable to save activity correction.")
            self.error_occurred.emit(f"Unable to save correction: {error}")

    @Slot()
    def stop(self) -> None:
        if self._timer is not None:
            self._timer.stop()
        if self._store is not None:
            try:
                self._store.close_open_sessions(datetime.now().astimezone())
            except sqlite3.Error as error:
                self._report_error(f"Unable to close activity sessions: {error}")
            finally:
                self._store.close()
            self._store = None
        self.state_changed.emit("stopped")
        self.finished.emit()

    @Slot()
    def _process_observation(self) -> None:
        if self._paused:
            return
        try:
            self._ensure_ready()
            if self._graph is None:
                return
            result = self._graph.invoke({})
            observation = result["observation"]
            prediction = result["prediction"]
            label = result["classification"]
            low_confidence = result["low_confidence"]
            self.prediction_ready.emit(
                observation.session_id,
                label.value,
                prediction.confidence,
                low_confidence,
            )
            if result.get("reaction_triggered"):
                reaction = result.get("reaction")
                if reaction is not None:
                    self.reaction_requested.emit(reaction)
            self._last_error = None
            self.state_changed.emit("running")
        except (ActivityObservationError, OSError, sqlite3.Error, RuntimeError, ValueError) as error:
            self._report_error(str(error))
            self.state_changed.emit("unavailable")

    def _ensure_ready(self) -> None:
        if self._store is None:
            self._store = ActivityStore(self._database_path)
        if self._classifier is None:
            self._classifier = ActivityClassifier(
                self._store,
                self._model_directory,
            )
        if self._services is None:
            collector = self._collector_factory()
            self._services = ActivityServices(
                collector=collector,
                feature_extractor=ActivityFeatureExtractor(),
                classifier=self._classifier,
                store=self._store,
                reaction_sink=self.reaction_requested.emit,
            )
            self._graph = build_activity_graph(self._services)

    def _report_error(self, message: str) -> None:
        if message != self._last_error:
            _LOGGER.warning("Activity observation is unavailable: %s", message)
            self.error_occurred.emit(message)
            self._last_error = message


class ActivityMonitor(QObject):
    pause_requested = Signal()
    resume_requested = Signal()
    stop_requested = Signal()
    correction_requested = Signal(str, str)
    prediction_changed = Signal(str, str, float, bool)
    reaction_requested = Signal(str)
    state_changed = Signal(str)
    error_occurred = Signal(str)

    def __init__(
        self,
        database_path: str | Path,
        model_directory: str | Path,
        *,
        interval_ms: int = 5000,
        collector_factory: Callable[[], ActiveWindowCollector] = ActiveWindowCollector,
    ) -> None:
        super().__init__()
        if interval_ms < 1000:
            raise ValueError("Activity polling interval must be at least one second.")
        self._repository = ActivityStore(database_path)
        self._state = "stopped"
        self._last_error: str | None = None
        self._thread = QThread(self)
        self._worker = ActivityWorker(
            Path(database_path),
            Path(model_directory),
            interval_ms,
            collector_factory,
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.start)
        self.pause_requested.connect(self._worker.pause)
        self.resume_requested.connect(self._worker.resume)
        self.stop_requested.connect(self._worker.stop)
        self.correction_requested.connect(self._worker.apply_correction)
        self._worker.prediction_ready.connect(self.prediction_changed)
        self._worker.reaction_requested.connect(self.reaction_requested)
        self._worker.state_changed.connect(self._set_state)
        self._worker.error_occurred.connect(self.error_occurred)
        self._worker.finished.connect(
            self._thread.quit,
            Qt.ConnectionType.DirectConnection,
        )
        self._thread.finished.connect(self._worker.deleteLater)
        self.error_occurred.connect(self._handle_error)

    @property
    def state(self) -> str:
        return self._state

    @property
    def last_error(self) -> str | None:
        return self._last_error

    @property
    def latest_prediction(self) -> ActivityPredictionRecord | None:
        return self._repository.latest_prediction()

    def start(self) -> None:
        if self._thread.isRunning():
            return
        self._state = "starting"
        self.state_changed.emit(self._state)
        self._thread.start()

    def pause(self) -> None:
        if self._state in ("paused", "stopped"):
            return
        self._state = "paused"
        self.state_changed.emit(self._state)
        self.pause_requested.emit()

    def resume(self) -> None:
        if self._state == "stopped":
            return
        self._state = "starting"
        self.state_changed.emit(self._state)
        self.resume_requested.emit()

    def correct_latest_prediction(self, label: ActivityLabel) -> bool:
        if label == ActivityLabel.UNKNOWN:
            raise ValueError("UNKNOWN cannot be submitted as a training correction.")
        prediction = self.latest_prediction
        if prediction is None:
            return False
        self.correction_requested.emit(
            prediction.session_id,
            label.value,
        )
        return True

    def close(self) -> None:
        if self._thread.isRunning():
            self.stop_requested.emit()
            if not self._thread.wait(5000):
                raise RuntimeError("Activity worker did not stop within five seconds.")
        else:
            self._repository.close()
        if self._state != "stopped":
            self._state = "stopped"
            self.state_changed.emit(self._state)
        self._repository.close()

    @Slot(str)
    def _set_state(self, state: str) -> None:
        self._state = state
        self.state_changed.emit(state)

    @Slot(str)
    def _handle_error(self, message: str) -> None:
        self._last_error = message
        _LOGGER.warning("%s", message)
