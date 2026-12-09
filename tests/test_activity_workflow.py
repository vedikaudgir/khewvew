from datetime import datetime, timezone
from typing import Any

import pytest

from khewvew.activity.features import ActivityFeatureExtractor
from khewvew.activity.storage import ActivityStore
from khewvew.activity.types import (
    ActivityLabel,
    ActivityObservation,
    ActivityPrediction,
    TrainingResult,
    UserCorrection,
)
from khewvew.activity.workflow import ActivityServices, build_activity_graph


class UnusedCollector:
    def collect(self) -> ActivityObservation:
        raise AssertionError("The test supplies an observation directly.")


class FixedClassifier:
    def __init__(self, prediction: ActivityPrediction) -> None:
        self.prediction = prediction
        self.retrain_calls = 0

    def predict(self, features: dict[str, Any]) -> ActivityPrediction:
        return self.prediction

    def maybe_retrain(self) -> TrainingResult:
        self.retrain_calls += 1
        return TrainingResult(False, "insufficient labels", 1, None, {})


class FixedRandom:
    def random(self) -> float:
        return 0.99


def _observation() -> ActivityObservation:
    current_time = datetime(2026, 12, 8, 10, tzinfo=timezone.utc)
    return ActivityObservation(
        session_id="session-a",
        observed_at=current_time,
        session_started_at=current_time,
        application_name="browser",
        executable_name="browser.exe",
        window_title="private lecture title",
        duration_seconds=300,
        switch_count_last_minute=1,
        system_idle_seconds=5,
        hour_of_day=10,
    )


def _workflow(
    tmp_path,
    prediction: ActivityPrediction,
) -> tuple[Any, ActivityStore, list[str], FixedClassifier]:
    store = ActivityStore(tmp_path / "activity.sqlite3")
    reactions: list[str] = []
    classifier = FixedClassifier(prediction)
    services = ActivityServices(
        collector=UnusedCollector(),
        feature_extractor=ActivityFeatureExtractor(),
        classifier=classifier,
        store=store,
        reaction_sink=reactions.append,
        random_source=FixedRandom(),
    )
    return build_activity_graph(services), store, reactions, classifier


@pytest.mark.parametrize(
    ("label", "expected_reaction"),
    [
        (ActivityLabel.PRODUCTIVE, "happy"),
        (ActivityLabel.DISTRACTION, "curious"),
        (ActivityLabel.NEUTRAL, "idle"),
    ],
)
def test_graph_routes_known_predictions_to_category_reactions(
    tmp_path,
    label: ActivityLabel,
    expected_reaction: str,
) -> None:
    graph, store, reactions, _ = _workflow(
        tmp_path,
        ActivityPrediction(label, 0.95, True, None, {label.value: 0.95}),
    )

    result = graph.invoke({"observation": _observation()})

    assert result["classification"] is label
    assert result["reaction_triggered"] is True
    assert reactions == [expected_reaction]
    assert store.latest_prediction().label is label
    assert store.labeled_examples() == []
    store.close()


def test_graph_routes_low_confidence_to_unknown_without_reaction_or_label(
    tmp_path,
) -> None:
    graph, store, reactions, _ = _workflow(
        tmp_path,
        ActivityPrediction(
            ActivityLabel.PRODUCTIVE,
            0.41,
            True,
            None,
            {ActivityLabel.PRODUCTIVE.value: 0.41},
        ),
    )

    result = graph.invoke({"observation": _observation()})

    assert result["low_confidence"] is True
    assert result["classification"] is ActivityLabel.UNKNOWN
    assert result.get("reaction_triggered", False) is False
    assert reactions == []
    assert store.latest_prediction().label is ActivityLabel.UNKNOWN
    assert store.count_labeled_sessions() == 0
    store.close()


def test_graph_saves_only_explicit_user_correction_and_requests_retraining(
    tmp_path,
) -> None:
    graph, store, _, classifier = _workflow(
        tmp_path,
        ActivityPrediction(
            ActivityLabel.UNKNOWN,
            0.0,
            False,
            None,
            {},
        ),
    )
    graph.invoke({"observation": _observation()})
    assert store.count_labeled_sessions() == 0

    result = graph.invoke(
        {
            "user_correction": UserCorrection(
                session_id="session-a",
                label=ActivityLabel.PRODUCTIVE,
            )
        }
    )

    assert result["correction_saved"] is True
    assert classifier.retrain_calls == 1
    assert store.labeled_examples()[0][1] is ActivityLabel.PRODUCTIVE
    store.close()
