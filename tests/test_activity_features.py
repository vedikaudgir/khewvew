from datetime import datetime, timezone

from khewvew.activity.features import ActivityFeatureExtractor
from khewvew.activity.types import ActivityObservation


def test_features_are_structured_and_do_not_retain_raw_title_or_app_name() -> None:
    observation = ActivityObservation(
        session_id="session-a",
        observed_at=datetime(2026, 12, 8, 9, tzinfo=timezone.utc),
        session_started_at=datetime(2026, 12, 8, 8, 30, tzinfo=timezone.utc),
        application_name="private-browser-profile",
        executable_name="browser.exe",
        window_title="Lecture lesson - https://example.test/?token=secret-value",
        duration_seconds=1800,
        switch_count_last_minute=3,
        system_idle_seconds=12,
        hour_of_day=9,
    )

    features = ActivityFeatureExtractor().extract(observation)
    serialized = repr(features)

    assert features["title_has_document_cue"] is True
    assert features["title_has_url"] is True
    assert features["title_length_bucket"] == "medium"
    assert features["switch_count_last_minute"] == 3
    assert "secret-value" not in serialized
    assert "private-browser-profile" not in serialized
    assert "application_name" not in features
    assert "executable_name" not in features
