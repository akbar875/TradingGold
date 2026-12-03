"""Chronological splits on the original closed-bar timeline."""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise


@dataclass(frozen=True)
class Split:
    name: str
    train: range
    evaluation: range
    embargo: range
    next_decision_utc: int | None


def walk_forward_splits(
    decisions: Sequence[int],
    *,
    folds: int,
    validation_bars: int,
    holdout_bars: int,
    embargo_bars: int,
) -> tuple[Split, ...]:
    """Reserve the tail first, then take fixed-size validation windows before it."""
    sizes = (folds, validation_bars, holdout_bars, embargo_bars)
    if any(type(size) is not int or size < 1 for size in sizes):
        raise ValueError("SPLIT_CONFIG_INVALID")
    if any(type(time) is not int or time < 0 for time in decisions) or any(
        first >= second for first, second in pairwise(decisions)
    ):
        raise ValueError("SPLIT_TIMELINE_INVALID")
    holdout_start = len(decisions) - holdout_bars
    first_validation = holdout_start - folds * validation_bars
    if first_validation <= embargo_bars:
        raise ValueError("SPLIT_INSUFFICIENT_HISTORY")

    result = []
    for index in range(folds + 1):
        start = first_validation + index * validation_bars
        final = index == folds
        end = len(decisions) if final else start + validation_bars
        train_end = start - embargo_bars
        result.append(
            Split(
                "holdout" if final else f"fold_{index + 1}",
                range(train_end),
                range(start, end),
                range(train_end, start),
                None if final else decisions[end],
            )
        )
    return tuple(result)
