import sqlite3
from datetime import datetime, timezone

import pytest

from khewvew.activity.storage import ActivityStore
from khewvew.activity.types import (
    ActivityLabel,
    ActivityObservation,
    ActivityPrediction,
)


def _observation(session_id: str, second: int = 0) -> ActivityObservation:
    observed_at = datetime(2026, 12, 8, 12, 0, second, tzinfo=timezone.utc)
    return ActivityObservation(
        session_id=session_id,
        observed_at=observed_at,
        session_started_at=observed_at,
        application_name="editor",
        executable_name="editor.exe",
        window_title="Sensitive title content",
        duration_seconds=second,
        switch_count_last_minute=1,
        system_idle_seconds=0,
        hour_of_day=12,
    )


def test_observations_predictions_and_user_labels_persist_without_titles(tmp_path) -> None:
    database = tmp_path / "activity.sqlite3"
    store = ActivityStore(database)
    observation = _observation("session-a")
    features = {"session_duration_log": 1.0, "title_length_bucket": "short"}
    store.record_observation(observation, features)
    store.record_observation(_observation("session-a", 1), features)
    prediction = ActivityPrediction(
        label=ActivityLabel.UNKNOWN,
        confidence=0.0,
        trained=False,
        model_version=None,
        probabilities={},
    )
    store.record_prediction(
        "session-a",
        prediction,
        label=ActivityLabel.UNKNOWN,
        low_confidence=True,
        created_at=observation.observed_at,
    )

    assert store.count_labeled_sessions() == 0
    assert store.latest_prediction().label is ActivityLabel.UNKNOWN
    store.add_user_label(
        "session-a",
        ActivityLabel.PRODUCTIVE,
        created_at=observation.observed_at,
    )
    examples = store.labeled_examples()
    assert examples == [(features, ActivityLabel.PRODUCTIVE)]

    persisted = sqlite3.connect(database)
    columns = {
        row[1] for row in persisted.execute("PRAGMA table_info(activity_sessions)")
    }
    values = repr(persisted.execute("SELECT * FROM activity_sessions").fetchone())
    assert "window_title" not in columns
    assert "Sensitive title content" not in values
    persisted.close()
    store.close()

    reopened = ActivityStore(database)
    assert reopened.count_labeled_sessions() == 1
    assert reopened.labeled_examples() == examples
    reopened.close()


def test_unknown_cannot_be_saved_as_a_user_training_label(tmp_path) -> None:
    store = ActivityStore(tmp_path / "activity.sqlite3")
    observation = _observation("session-a")
    store.record_observation(observation, {"time_of_day": "afternoon"})

    with pytest.raises(ValueError, match="UNKNOWN"):
        store.add_user_label(
            "session-a",
            ActivityLabel.UNKNOWN,
            created_at=observation.observed_at,
        )
    assert store.count_labeled_sessions() == 0
    store.close()
