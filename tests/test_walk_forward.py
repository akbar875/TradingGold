import pytest

from aurum.walk_forward import walk_forward_splits


def test_holdout_and_embargo_use_original_closed_bar_positions_across_gap():
    decisions = [900 * index for index in range(10)] + [20000 + 900 * index for index in range(10)]
    first, second, holdout = walk_forward_splits(
        decisions, folds=2, validation_bars=4, holdout_bars=5, embargo_bars=2
    )
    assert first.train == range(5)
    assert first.embargo == range(5, 7)
    assert first.evaluation == range(7, 11)
    assert first.next_decision_utc == 20900
    assert second.evaluation == range(11, 15)
    assert second.next_decision_utc == decisions[15]
    assert holdout.train == range(13)
    assert holdout.evaluation == range(15, 20)
    assert holdout.next_decision_utc is None


@pytest.mark.parametrize(
    ("timeline", "embargo", "reason"),
    [
        ([1, 2, 2], 1, "SPLIT_TIMELINE_INVALID"),
        ([1, 3, 2], 1, "SPLIT_TIMELINE_INVALID"),
        ([1, 2, 3], 0, "SPLIT_CONFIG_INVALID"),
        ([1, 2, 3], 1, "SPLIT_INSUFFICIENT_HISTORY"),
    ],
)
def test_split_fails_closed(timeline, embargo, reason):
    with pytest.raises(ValueError, match=reason):
        walk_forward_splits(
            timeline, folds=1, validation_bars=1, holdout_bars=1, embargo_bars=embargo
        )
