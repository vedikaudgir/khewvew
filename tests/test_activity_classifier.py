from datetime import datetime, timedelta, timezone

from khewvew.activity.classifier import ActivityClassifier
from khewvew.activity.storage import ActivityStore
from khewvew.activity.types import (
    ActivityLabel,
    ActivityObservation,
)


def _features(index: int, label: ActivityLabel) -> dict[str, bool | float | int | str]:
    productive = label == ActivityLabel.PRODUCTIVE
    return {
        "session_duration_log": 4.0 if productive else 1.0,
        "switch_count_last_minute": 0 if productive else 5,
        "idle_known": True,
        "idle_duration_log": 0.1 if productive else 0.8,
        "hour_sin": float(index % 3) / 3,
        "hour_cos": 0.5,
        "time_of_day": "morning" if productive else "evening",
        "title_length_bucket": "medium",
        "title_has_url": False,
        "title_has_document_cue": productive,
        "title_has_media_cue": not productive,
        "title_has_meeting_cue": False,
    }


def _add_labeled_sessions(store: ActivityStore, count: int) -> None:
    start = datetime(2026, 12, 8, tzinfo=timezone.utc)
    for index in range(count):
        label = (
            ActivityLabel.PRODUCTIVE
            if index % 2 == 0
            else ActivityLabel.DISTRACTION
        )
        observed_at = start + timedelta(minutes=index)
        session_id = f"session-{index}"
        observation = ActivityObservation(
            session_id=session_id,
            observed_at=observed_at,
            session_started_at=observed_at,
            application_name=f"app-{index}",
            executable_name=f"app-{index}.exe",
            window_title=f"private title {index}",
            duration_seconds=index * 10,
            switch_count_last_minute=index % 4,
            system_idle_seconds=1,
            hour_of_day=observed_at.hour,
        )
        store.record_observation(observation, _features(index, label))
        store.add_user_label(
            session_id,
            label,
            created_at=observed_at,
        )


def test_classifier_requires_labeled_examples_and_falls_back_to_unknown(tmp_path) -> None:
    store = ActivityStore(tmp_path / "activity.sqlite3")
    _add_labeled_sessions(store, 4)
    classifier = ActivityClassifier(store, tmp_path / "models")

    result = classifier.train()
    prediction = classifier.predict(_features(0, ActivityLabel.PRODUCTIVE))

    assert not result.trained
    assert "At least 8" in result.reason
    assert not prediction.trained
    assert prediction.label is ActivityLabel.UNKNOWN
    assert prediction.confidence == 0.0
    assert list((tmp_path / "models").glob("*.joblib")) == []
    store.close()


def test_classifier_trains_only_on_user_labels_and_persists_metrics(tmp_path) -> None:
    database = tmp_path / "activity.sqlite3"
    model_directory = tmp_path / "models"
    store = ActivityStore(database)
    _add_labeled_sessions(store, 12)
    classifier = ActivityClassifier(store, model_directory, random_state=7)

    result = classifier.maybe_retrain()
    prediction = classifier.predict(_features(0, ActivityLabel.PRODUCTIVE))

    assert result.trained
    assert result.sample_count == 12
    assert set(result.metrics) == {"accuracy", "precision", "recall", "f1"}
    assert all(0.0 <= metric <= 1.0 for metric in result.metrics.values())
    assert prediction.trained
    assert prediction.label in {
        ActivityLabel.PRODUCTIVE,
        ActivityLabel.DISTRACTION,
    }
    assert abs(sum(prediction.probabilities.values()) - 1.0) < 1e-8
    assert (model_directory / f"{result.model_version}.joblib").is_file()
    store.close()

    reopened_store = ActivityStore(database)
    reloaded = ActivityClassifier(reopened_store, model_directory)
    restored_prediction = reloaded.predict(
        _features(0, ActivityLabel.PRODUCTIVE)
    )
    assert restored_prediction.trained
    assert restored_prediction.model_version == result.model_version
    reopened_store.close()
