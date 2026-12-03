"""Calibration and predeclared acceptance policy for three-class probabilities."""

from collections.abc import Mapping, Sequence
from math import isfinite
from typing import Any

from aurum.config import Settings
from aurum.contracts import Action

CLASSES = (Action.BUY, Action.SELL, Action.WAIT)
TEMPERATURES = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0)


def is_number(value: Any, low: float, high: float) -> bool:
    return type(value) in (int, float) and low <= value <= high and isfinite(value)


def check_probabilities(values: Sequence[float]) -> None:
    if (
        len(values) != len(CLASSES)
        or not all(is_number(value, 0, 1) for value in values)
        or abs(sum(values) - 1) > 1e-6
    ):
        raise ValueError("MODEL_PROBABILITIES_INVALID")


def calibrate(values: Sequence[float], temperature: float) -> tuple[float, ...]:
    check_probabilities(values)
    weights = tuple(value ** (1 / temperature) for value in values)
    total = sum(weights)
    return tuple(weight / total for weight in weights)


def brier(probabilities: Sequence[Sequence[float]], actual: Sequence[Action]) -> float:
    return sum(
        sum((p - (label == target)) ** 2 for p, label in zip(row, CLASSES, strict=True))
        for row, target in zip(probabilities, actual, strict=True)
    ) / len(actual)


def choose_action(probabilities: Sequence[float]) -> Action:
    highest = max(probabilities)
    return (
        CLASSES[probabilities.index(highest)] if probabilities.count(highest) == 1 else Action.WAIT
    )


def quality_passes(metrics: Mapping[str, Any], settings: Settings) -> bool:
    supports = (metrics["support"], metrics["calibration_support"])
    return (
        all(
            set(support) == set(CLASSES)
            and all(
                type(count) is int and count >= settings.model_min_holdout_per_class
                for count in support.values()
            )
            for support in supports
        )
        and is_number(metrics["balanced_accuracy"], settings.model_min_balanced_accuracy, 1)
        and is_number(metrics["data_coverage"], settings.model_min_holdout_coverage, 1)
        and is_number(metrics["prior_brier"], 0, 2)
        and is_number(metrics["raw_brier"], 0, 2)
        and is_number(
            metrics["calibrated_brier"], 0, min(metrics["prior_brier"], settings.model_max_brier)
        )
    )
