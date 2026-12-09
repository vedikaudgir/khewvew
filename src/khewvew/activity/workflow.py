from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from khewvew.activity.classifier import ActivityClassifier
from khewvew.activity.features import ActivityFeatureExtractor
from khewvew.activity.observer import ActiveWindowCollector
from khewvew.activity.storage import ActivityStore
from khewvew.activity.types import (
    ActivityFeatures,
    ActivityLabel,
    ActivityObservation,
    ActivityPrediction,
    TrainingResult,
    UserCorrection,
)


class ActivityGraphState(TypedDict, total=False):
    observation: ActivityObservation
    features: ActivityFeatures
    prediction: ActivityPrediction
    classification: ActivityLabel
    low_confidence: bool
    activity_context: dict[str, float | str]
    pet_activity_state: str
    reaction: str | None
    reaction_triggered: bool
    user_correction: UserCorrection
    correction_saved: bool
    training_result: TrainingResult


@dataclass(slots=True)
class ActivityContext:
    last_session_id: str | None = None
    last_label: ActivityLabel = ActivityLabel.UNKNOWN
    active_duration_seconds: float = 0.0

    def update(
        self,
        observation: ActivityObservation,
        classification: ActivityLabel,
    ) -> dict[str, float | str]:
        if self.last_session_id == observation.session_id and self.last_label == classification:
            self.active_duration_seconds = max(
                self.active_duration_seconds,
                observation.duration_seconds,
            )
        else:
            self.active_duration_seconds = observation.duration_seconds
        self.last_session_id = observation.session_id
        self.last_label = classification
        return {
            "session_id": observation.session_id,
            "classification": classification.value,
            "active_duration_seconds": self.active_duration_seconds,
        }


@dataclass(slots=True)
class ActivityServices:
    collector: ActiveWindowCollector
    feature_extractor: ActivityFeatureExtractor
    classifier: ActivityClassifier
    store: ActivityStore
    reaction_sink: Callable[[str], None]
    context: ActivityContext = field(default_factory=ActivityContext)
    random_source: random.Random = field(default_factory=random.Random)


def build_activity_graph(
    services: ActivityServices,
    *,
    confidence_threshold: float = 0.58,
):
    if not 0.0 <= confidence_threshold <= 1.0:
        raise ValueError("confidence_threshold must be between 0 and 1.")

    def observe_activity(state: ActivityGraphState) -> dict[str, object]:
        observation = state.get("observation")
        if observation is None:
            observation = services.collector.collect()
        return {"observation": observation}

    def extract_features(state: ActivityGraphState) -> dict[str, object]:
        return {
            "features": services.feature_extractor.extract(state["observation"])
        }

    def classify_activity(state: ActivityGraphState) -> dict[str, object]:
        return {"prediction": services.classifier.predict(state["features"])}

    def evaluate_confidence(state: ActivityGraphState) -> dict[str, object]:
        prediction = state["prediction"]
        low_confidence = (
            not prediction.trained
            or prediction.label == ActivityLabel.UNKNOWN
            or prediction.confidence < confidence_threshold
        )
        return {
            "classification": (
                ActivityLabel.UNKNOWN if low_confidence else prediction.label
            ),
            "low_confidence": low_confidence,
        }

    def mark_unknown(_: ActivityGraphState) -> dict[str, object]:
        return {"classification": ActivityLabel.UNKNOWN}

    def update_activity_context(state: ActivityGraphState) -> dict[str, object]:
        context = services.context.update(
            state["observation"],
            state["classification"],
        )
        return {"activity_context": context}

    def evaluate_pet_state(state: ActivityGraphState) -> dict[str, object]:
        activity_state = {
            ActivityLabel.PRODUCTIVE: "focused",
            ActivityLabel.DISTRACTION: "alert",
            ActivityLabel.NEUTRAL: "idle",
            ActivityLabel.UNKNOWN: "unclassified",
        }[state["classification"]]
        return {"pet_activity_state": activity_state}

    def choose_reaction(state: ActivityGraphState) -> dict[str, object]:
        classification = state["classification"]
        if classification == ActivityLabel.PRODUCTIVE:
            reaction = (
                "leave_alone"
                if services.random_source.random() < 0.25
                else "happy"
            )
        elif classification == ActivityLabel.DISTRACTION:
            chance = services.random_source.random()
            reaction = (
                "nudge"
                if chance < 0.15
                else "suspicious"
                if chance < 0.45
                else "curious"
            )
        elif classification == ActivityLabel.NEUTRAL:
            reaction = "idle"
        else:
            reaction = None
        return {"reaction": reaction}

    def trigger_reaction(state: ActivityGraphState) -> dict[str, object]:
        reaction = state.get("reaction")
        if reaction is not None:
            services.reaction_sink(reaction)
        return {"reaction_triggered": reaction is not None}

    def persist_results(state: ActivityGraphState) -> dict[str, object]:
        observation = state["observation"]
        prediction = state["prediction"]
        services.store.record_observation(observation, state["features"])
        services.store.record_prediction(
            observation.session_id,
            prediction,
            label=state["classification"],
            low_confidence=state["low_confidence"],
            created_at=observation.observed_at,
        )
        return {}

    def apply_user_correction(state: ActivityGraphState) -> dict[str, object]:
        correction = state["user_correction"]
        services.store.add_user_label(
            correction.session_id,
            correction.label,
            created_at=datetime.now().astimezone(),
        )
        return {
            "correction_saved": True,
            "training_result": services.classifier.maybe_retrain(),
        }

    def route_input(state: ActivityGraphState) -> str:
        return "correction" if "user_correction" in state else "observe"

    def route_confidence(state: ActivityGraphState) -> str:
        return "low_confidence" if state["low_confidence"] else "accepted"

    def route_reaction(state: ActivityGraphState) -> str:
        if state["classification"] == ActivityLabel.UNKNOWN:
            return "unknown"
        if state.get("reaction") == "leave_alone":
            return "leave_alone"
        return state["classification"].value

    graph = StateGraph(ActivityGraphState)
    graph.add_node("observe_activity", observe_activity)
    graph.add_node("extract_features", extract_features)
    graph.add_node("classify_activity", classify_activity)
    graph.add_node("evaluate_confidence", evaluate_confidence)
    graph.add_node("mark_unknown", mark_unknown)
    graph.add_node("update_activity_context", update_activity_context)
    graph.add_node("evaluate_pet_state", evaluate_pet_state)
    graph.add_node("choose_reaction", choose_reaction)
    graph.add_node("trigger_reaction", trigger_reaction)
    graph.add_node("persist_results", persist_results)
    graph.add_node("apply_user_correction", apply_user_correction)

    graph.add_conditional_edges(
        START,
        route_input,
        {"observe": "observe_activity", "correction": "apply_user_correction"},
    )
    graph.add_edge("observe_activity", "extract_features")
    graph.add_edge("extract_features", "classify_activity")
    graph.add_edge("classify_activity", "evaluate_confidence")
    graph.add_conditional_edges(
        "evaluate_confidence",
        route_confidence,
        {
            "low_confidence": "mark_unknown",
            "accepted": "update_activity_context",
        },
    )
    graph.add_edge("mark_unknown", "update_activity_context")
    graph.add_edge("update_activity_context", "evaluate_pet_state")
    graph.add_edge("evaluate_pet_state", "choose_reaction")
    graph.add_conditional_edges(
        "choose_reaction",
        route_reaction,
        {
            ActivityLabel.PRODUCTIVE.value: "trigger_reaction",
            ActivityLabel.DISTRACTION.value: "trigger_reaction",
            ActivityLabel.NEUTRAL.value: "trigger_reaction",
            "unknown": "persist_results",
            "leave_alone": "persist_results",
        },
    )
    graph.add_edge("trigger_reaction", "persist_results")
    graph.add_edge("persist_results", END)
    graph.add_edge("apply_user_correction", END)
    return graph.compile()
