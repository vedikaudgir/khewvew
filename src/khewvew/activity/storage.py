from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from khewvew.activity.types import (
    ActivityFeatures,
    ActivityLabel,
    ActivityObservation,
    ActivityPrediction,
    ActivityPredictionRecord,
)


_LABELS = tuple(label.value for label in ActivityLabel)


class ActivityStore:
    """Persist minimized activity context and explicit user corrections locally."""

    def __init__(self, database_path: str | Path) -> None:
        path_string = str(database_path)
        if path_string != ":memory:":
            path = Path(path_string)
            path.parent.mkdir(parents=True, exist_ok=True)
            path_string = str(path)
        self._connection: sqlite3.Connection | None = sqlite3.connect(
            path_string,
            timeout=5.0,
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("PRAGMA journal_mode = WAL")
        self._connection.execute("PRAGMA busy_timeout = 5000")
        self._initialize()

    def _initialize(self) -> None:
        connection = self._connection_or_raise()
        labels_sql = ", ".join(f"'{label}'" for label in _LABELS)
        with connection:
            connection.executescript(
                f"""
                CREATE TABLE IF NOT EXISTS activity_sessions (
                    session_id TEXT PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    ended_at TEXT,
                    last_seen_at TEXT NOT NULL,
                    duration_seconds REAL NOT NULL CHECK (duration_seconds >= 0),
                    application_name TEXT NOT NULL,
                    executable_name TEXT NOT NULL,
                    switch_count_last_minute INTEGER NOT NULL
                        CHECK (switch_count_last_minute >= 0)
                );

                CREATE TABLE IF NOT EXISTS activity_features (
                    id INTEGER PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES activity_sessions(session_id),
                    observed_at TEXT NOT NULL,
                    features_json TEXT NOT NULL,
                    feature_schema INTEGER NOT NULL DEFAULT 1,
                    UNIQUE (session_id, observed_at)
                );

                CREATE TABLE IF NOT EXISTS user_labels (
                    id INTEGER PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES activity_sessions(session_id),
                    label TEXT NOT NULL CHECK (label IN ({labels_sql})),
                    created_at TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'user'
                );

                CREATE TABLE IF NOT EXISTS model_versions (
                    version TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    training_samples INTEGER NOT NULL CHECK (training_samples >= 0),
                    accuracy REAL NOT NULL,
                    precision REAL NOT NULL,
                    recall REAL NOT NULL,
                    f1 REAL NOT NULL,
                    artifact_path TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 0 CHECK (is_active IN (0, 1))
                );

                CREATE TABLE IF NOT EXISTS predictions (
                    id INTEGER PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES activity_sessions(session_id),
                    model_version TEXT REFERENCES model_versions(version),
                    label TEXT NOT NULL CHECK (label IN ({labels_sql})),
                    confidence REAL NOT NULL CHECK (confidence BETWEEN 0 AND 1),
                    low_confidence INTEGER NOT NULL CHECK (low_confidence IN (0, 1)),
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_activity_features_session
                    ON activity_features(session_id, observed_at);
                CREATE INDEX IF NOT EXISTS idx_user_labels_session
                    ON user_labels(session_id, id);
                CREATE INDEX IF NOT EXISTS idx_predictions_created
                    ON predictions(created_at, id);
                """
            )

    def record_observation(
        self,
        observation: ActivityObservation,
        features: ActivityFeatures,
    ) -> None:
        connection = self._connection_or_raise()
        started_at = observation.session_started_at.isoformat()
        observed_at = observation.observed_at.isoformat()
        feature_json = json.dumps(
            features,
            ensure_ascii=True,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        with connection:
            self._close_other_sessions(
                connection,
                observation.session_id,
                observation.session_started_at,
            )
            connection.execute(
                """
                INSERT INTO activity_sessions (
                    session_id, started_at, ended_at, last_seen_at,
                    duration_seconds, application_name, executable_name,
                    switch_count_last_minute
                ) VALUES (?, ?, NULL, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    last_seen_at = excluded.last_seen_at,
                    duration_seconds = excluded.duration_seconds,
                    application_name = excluded.application_name,
                    executable_name = excluded.executable_name,
                    switch_count_last_minute = excluded.switch_count_last_minute
                """,
                (
                    observation.session_id,
                    started_at,
                    observed_at,
                    observation.duration_seconds,
                    observation.application_name,
                    observation.executable_name,
                    observation.switch_count_last_minute,
                ),
            )
            connection.execute(
                """
                INSERT INTO activity_features (
                    session_id, observed_at, features_json
                ) VALUES (?, ?, ?)
                ON CONFLICT(session_id, observed_at) DO UPDATE SET
                    features_json = excluded.features_json
                """,
                (observation.session_id, observed_at, feature_json),
            )

    def record_prediction(
        self,
        session_id: str,
        prediction: ActivityPrediction,
        *,
        label: ActivityLabel,
        low_confidence: bool,
        created_at: datetime,
    ) -> None:
        connection = self._connection_or_raise()
        with connection:
            connection.execute(
                """
                INSERT INTO predictions (
                    session_id, model_version, label, confidence,
                    low_confidence, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    prediction.model_version,
                    label.value,
                    prediction.confidence,
                    int(low_confidence),
                    created_at.isoformat(),
                ),
            )

    def add_user_label(
        self,
        session_id: str,
        label: ActivityLabel,
        *,
        created_at: datetime,
    ) -> None:
        if label == ActivityLabel.UNKNOWN:
            raise ValueError("UNKNOWN is not a user training label.")
        connection = self._connection_or_raise()
        with connection:
            exists = connection.execute(
                "SELECT 1 FROM activity_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if exists is None:
                raise ValueError(f"Unknown activity session: {session_id}")
            connection.execute(
                """
                INSERT INTO user_labels (session_id, label, created_at, source)
                VALUES (?, ?, ?, 'user')
                """,
                (session_id, label.value, created_at.isoformat()),
            )

    def labeled_examples(self) -> list[tuple[ActivityFeatures, ActivityLabel]]:
        connection = self._connection_or_raise()
        rows = connection.execute(
            """
            SELECT labels.label, features.features_json
            FROM user_labels AS labels
            JOIN activity_features AS features
              ON features.id = (
                  SELECT latest_features.id
                  FROM activity_features AS latest_features
                  WHERE latest_features.session_id = labels.session_id
                  ORDER BY latest_features.observed_at DESC, latest_features.id DESC
                  LIMIT 1
              )
            WHERE labels.id = (
                SELECT latest_label.id
                FROM user_labels AS latest_label
                WHERE latest_label.session_id = labels.session_id
                ORDER BY latest_label.id DESC
                LIMIT 1
            )
            ORDER BY labels.id
            """
        ).fetchall()
        examples: list[tuple[ActivityFeatures, ActivityLabel]] = []
        for row in rows:
            features = json.loads(row["features_json"])
            if not isinstance(features, dict):
                raise ValueError("Stored activity features are not a JSON object.")
            examples.append((features, ActivityLabel(row["label"])))
        return examples

    def count_labeled_sessions(self) -> int:
        row = self._connection_or_raise().execute(
            "SELECT COUNT(DISTINCT session_id) AS count FROM user_labels"
        ).fetchone()
        if row is None:
            raise RuntimeError("Unable to count labeled activity sessions.")
        return int(row["count"])

    def save_model_version(
        self,
        *,
        version: str,
        created_at: datetime,
        training_samples: int,
        metrics: dict[str, float],
        artifact_path: Path,
    ) -> None:
        required_metrics = ("accuracy", "precision", "recall", "f1")
        if any(metric not in metrics for metric in required_metrics):
            raise ValueError("All validation metrics are required.")
        connection = self._connection_or_raise()
        with connection:
            connection.execute("UPDATE model_versions SET is_active = 0")
            connection.execute(
                """
                INSERT INTO model_versions (
                    version, created_at, training_samples, accuracy,
                    precision, recall, f1, artifact_path, is_active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    version,
                    created_at.isoformat(),
                    training_samples,
                    metrics["accuracy"],
                    metrics["precision"],
                    metrics["recall"],
                    metrics["f1"],
                    str(artifact_path),
                ),
            )

    def active_model_version(self) -> sqlite3.Row | None:
        return self._connection_or_raise().execute(
            """
            SELECT version, artifact_path, training_samples, accuracy,
                   precision, recall, f1
            FROM model_versions WHERE is_active = 1
            ORDER BY created_at DESC LIMIT 1
            """
        ).fetchone()

    def latest_prediction(self) -> ActivityPredictionRecord | None:
        row = self._connection_or_raise().execute(
            """
            SELECT session_id, label, confidence, low_confidence, created_at,
                   model_version
            FROM predictions ORDER BY id DESC LIMIT 1
            """
        ).fetchone()
        if row is None:
            return None
        return ActivityPredictionRecord(
            session_id=str(row["session_id"]),
            label=ActivityLabel(row["label"]),
            confidence=float(row["confidence"]),
            low_confidence=bool(row["low_confidence"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            model_version=row["model_version"],
        )

    def close_open_sessions(self, ended_at: datetime) -> None:
        connection = self._connection_or_raise()
        with connection:
            rows = connection.execute(
                "SELECT session_id, started_at, duration_seconds "
                "FROM activity_sessions WHERE ended_at IS NULL"
            ).fetchall()
            for row in rows:
                started = datetime.fromisoformat(row["started_at"])
                duration = max(
                    float(row["duration_seconds"]),
                    max(0.0, (ended_at - started).total_seconds()),
                )
                connection.execute(
                    """
                    UPDATE activity_sessions
                    SET ended_at = ?, duration_seconds = ?
                    WHERE session_id = ?
                    """,
                    (ended_at.isoformat(), duration, row["session_id"]),
                )

    def close(self) -> None:
        connection = self._connection
        if connection is not None:
            connection.close()
            self._connection = None

    @staticmethod
    def _close_other_sessions(
        connection: sqlite3.Connection,
        current_session_id: str,
        ended_at: datetime,
    ) -> None:
        rows = connection.execute(
            """
            SELECT session_id, started_at, duration_seconds
            FROM activity_sessions
            WHERE ended_at IS NULL AND session_id != ?
            """,
            (current_session_id,),
        ).fetchall()
        for row in rows:
            started = datetime.fromisoformat(row["started_at"])
            duration = max(
                float(row["duration_seconds"]),
                max(0.0, (ended_at - started).total_seconds()),
            )
            connection.execute(
                """
                UPDATE activity_sessions
                SET ended_at = ?, duration_seconds = ?
                WHERE session_id = ?
                """,
                (ended_at.isoformat(), duration, row["session_id"]),
            )

    def _connection_or_raise(self) -> sqlite3.Connection:
        if self._connection is None:
            raise RuntimeError("ActivityStore is closed.")
        return self._connection
