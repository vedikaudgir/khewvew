from __future__ import annotations

import logging
import math
import sqlite3
import uuid
from collections import Counter
from datetime import datetime
from pathlib import Path

import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction import DictVectorizer
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from khewvew.activity.storage import ActivityStore
from khewvew.activity.types import (
    ActivityFeatures,
    ActivityLabel,
    ActivityPrediction,
    TrainingResult,
)


_LOGGER = logging.getLogger("khewvew.activity.classifier")
_MINIMUM_TRAINING_SESSIONS = 8
_MINIMUM_EXAMPLES_PER_LABEL = 2
_RETRAIN_AFTER_NEW_LABELS = 5
_MODEL_FEATURE_NAMES = frozenset(
    {
        "session_duration_log",
        "switch_count_last_minute",
        "idle_known",
        "idle_duration_log",
        "hour_sin",
        "hour_cos",
        "time_of_day",
        "title_length_bucket",
        "title_has_url",
        "title_has_document_cue",
        "title_has_media_cue",
        "title_has_meeting_cue",
    }
)


class ActivityClassifier:
    """Train and predict with scikit-learn using only explicit user labels."""

    def __init__(
        self,
        store: ActivityStore,
        model_directory: str | Path,
        *,
        random_state: int = 42,
        minimum_training_sessions: int = _MINIMUM_TRAINING_SESSIONS,
    ) -> None:
        self._store = store
        self._model_directory = Path(model_directory)
        self._random_state = random_state
        self._minimum_training_sessions = minimum_training_sessions
        self._pipeline: Pipeline | None = None
        self._model_version: str | None = None
        self._trained_samples = 0
        self._next_training_sample_count = minimum_training_sessions
        self._load_active_model()

    def predict(self, features: ActivityFeatures) -> ActivityPrediction:
        self._validate_model_features(features)
        if self._pipeline is None:
            return ActivityPrediction(
                label=ActivityLabel.UNKNOWN,
                confidence=0.0,
                trained=False,
                model_version=None,
                probabilities={},
            )

        classifier = self._pipeline.named_steps["classifier"]
        probabilities = self._pipeline.predict_proba([features])[0]
        probability_map = {
            str(label): float(probability)
            for label, probability in zip(classifier.classes_, probabilities)
        }
        predicted_label = max(probability_map, key=probability_map.__getitem__)
        return ActivityPrediction(
            label=ActivityLabel(predicted_label),
            confidence=probability_map[predicted_label],
            trained=True,
            model_version=self._model_version,
            probabilities=probability_map,
        )

    def maybe_retrain(self) -> TrainingResult:
        sample_count = self._store.count_labeled_sessions()
        if sample_count < self._next_training_sample_count:
            return TrainingResult(
                trained=False,
                reason="The periodic retraining threshold has not been reached.",
                sample_count=sample_count,
                model_version=self._model_version,
                metrics={},
            )
        result = self.train()
        if result.trained:
            self._next_training_sample_count = (
                result.sample_count + _RETRAIN_AFTER_NEW_LABELS
            )
        else:
            self._next_training_sample_count = max(
                self._minimum_training_sessions,
                result.sample_count + 1,
            )
        return result

    def train(self) -> TrainingResult:
        examples = [
            (features, label)
            for features, label in self._store.labeled_examples()
            if label != ActivityLabel.UNKNOWN
        ]
        sample_count = len(examples)
        if sample_count < self._minimum_training_sessions:
            return self._insufficient_data(
                sample_count,
                f"At least {self._minimum_training_sessions} distinct "
                "user-labeled sessions are required.",
            )

        features, labels = zip(*examples)
        label_counts = Counter(labels)
        if len(label_counts) < 2:
            return self._insufficient_data(
                sample_count,
                "User labels must include at least two activity categories.",
            )
        if any(
            count < _MINIMUM_EXAMPLES_PER_LABEL
            for count in label_counts.values()
        ):
            return self._insufficient_data(
                sample_count,
                "Each activity category needs at least two labeled sessions.",
            )

        test_count = max(len(label_counts), math.ceil(sample_count * 0.2))
        if test_count > sample_count - len(label_counts):
            return self._insufficient_data(
                sample_count,
                "There are not enough labeled sessions for a stratified validation split.",
            )

        try:
            train_features, validation_features, train_labels, validation_labels = (
                train_test_split(
                    list(features),
                    list(labels),
                    test_size=test_count,
                    random_state=self._random_state,
                    stratify=list(labels),
                )
            )
        except ValueError as error:
            return self._insufficient_data(
                sample_count,
                f"Unable to create a stratified validation split: {error}",
            )

        pipeline = self._new_pipeline(self._random_state)
        pipeline.fit(train_features, [label.value for label in train_labels])
        validation_predictions = pipeline.predict(validation_features)
        metrics = {
            "accuracy": float(
                accuracy_score(
                    [label.value for label in validation_labels],
                    validation_predictions,
                )
            ),
            "precision": float(
                precision_score(
                    [label.value for label in validation_labels],
                    validation_predictions,
                    average="macro",
                    zero_division=0,
                )
            ),
            "recall": float(
                recall_score(
                    [label.value for label in validation_labels],
                    validation_predictions,
                    average="macro",
                    zero_division=0,
                )
            ),
            "f1": float(
                f1_score(
                    [label.value for label in validation_labels],
                    validation_predictions,
                    average="macro",
                    zero_division=0,
                )
            ),
        }

        final_pipeline = self._new_pipeline(self._random_state)
        final_pipeline.fit(list(features), [label.value for label in labels])
        version = f"{datetime.now().astimezone():%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:8]}"
        self._model_directory.mkdir(parents=True, exist_ok=True)
        artifact_path = self._model_directory / f"{version}.joblib"
        temporary_path = artifact_path.with_suffix(".joblib.tmp")
        try:
            joblib.dump(final_pipeline, temporary_path)
            temporary_path.replace(artifact_path)
            self._store.save_model_version(
                version=version,
                created_at=datetime.now().astimezone(),
                training_samples=sample_count,
                metrics=metrics,
                artifact_path=artifact_path,
            )
        except (OSError, sqlite3.Error) as error:
            temporary_path.unlink(missing_ok=True)
            artifact_path.unlink(missing_ok=True)
            raise RuntimeError("Unable to persist the trained activity model.") from error

        self._pipeline = final_pipeline
        self._model_version = version
        self._trained_samples = sample_count
        return TrainingResult(
            trained=True,
            reason=None,
            sample_count=sample_count,
            model_version=version,
            metrics=metrics,
        )

    @staticmethod
    def _new_pipeline(random_state: int) -> Pipeline:
        return Pipeline(
            [
                ("features", DictVectorizer()),
                (
                    "classifier",
                    RandomForestClassifier(
                        n_estimators=100,
                        class_weight="balanced",
                        random_state=random_state,
                        n_jobs=1,
                    ),
                ),
            ]
        )

    @staticmethod
    def _validate_model_features(features: ActivityFeatures) -> None:
        unexpected = set(features) - _MODEL_FEATURE_NAMES
        if unexpected:
            raise ValueError(
                "Model features contain unsupported fields: "
                + ", ".join(sorted(unexpected))
            )

    def _insufficient_data(self, sample_count: int, reason: str) -> TrainingResult:
        return TrainingResult(
            trained=False,
            reason=reason,
            sample_count=sample_count,
            model_version=self._model_version,
            metrics={},
        )

    def _load_active_model(self) -> None:
        row = self._store.active_model_version()
        if row is None:
            return
        artifact_path = Path(row["artifact_path"]).resolve()
        model_directory = self._model_directory.resolve()
        if not artifact_path.is_relative_to(model_directory):
            _LOGGER.error("Refusing to load model artifact outside the model directory.")
            return
        if not artifact_path.is_file():
            _LOGGER.warning("Saved activity model is missing: %s", artifact_path)
            return
        try:
            pipeline = joblib.load(artifact_path)
        except (OSError, EOFError, ValueError, ImportError, AttributeError) as error:
            _LOGGER.error("Unable to load saved activity model: %s", error)
            return
        if not isinstance(pipeline, Pipeline):
            _LOGGER.error("Saved activity model has an unsupported format.")
            return
        self._pipeline = pipeline
        self._model_version = str(row["version"])
        self._trained_samples = int(row["training_samples"])
        self._next_training_sample_count = (
            self._trained_samples + _RETRAIN_AFTER_NEW_LABELS
        )
