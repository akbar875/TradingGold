from dataclasses import replace

import pytest

from aurum.config import Settings, load_config
from aurum.contracts import Action, Bar, HistorySeries
from aurum.data_quality import TIMEFRAME_SECONDS
from aurum.labels import build_training_labels

M15 = TIMEFRAME_SECONDS["M15"]
DECISION = 100 * TIMEFRAME_SECONDS["H4"]
DEFAULT_CUTOFF = DECISION + 8 * M15


def history(**changes):
    data = {
        frame: HistorySeries(
            "synthetic",
            "fixture",
            "XAUUSD.a",
            frame,
            0.001,
            tuple(
                Bar(DECISION + offset * seconds, 100, 101, 99, 100, 20, 12)
                for offset in range(-68, 12)
            ),
        )
        for frame, seconds in TIMEFRAME_SECONDS.items()
    }
    if changes:
        series = data["M15"]
        data["M15"] = replace(
            series,
            bars=tuple(
                replace(bar, **changes.get(f"bar{index - 68}", {}))
                for index, bar in enumerate(series.bars)
            ),
        )
    return data


def at_decision(batch):
    return next(row for row in batch.labels if row.decision_utc == DECISION)


@pytest.mark.parametrize(
    ("changes", "target", "reason", "event_offset"),
    [
        ({"bar0": {"high": 103}}, Action.BUY, "UPPER_BARRIER_TOUCHED", 1),
        ({"bar0": {"low": 97}, "bar1": {"high": 104}}, Action.SELL, "LOWER_BARRIER_TOUCHED", 1),
        ({"bar7": {"high": 103}}, Action.BUY, "UPPER_BARRIER_TOUCHED", 8),
        ({"bar8": {"high": 104}}, Action.WAIT, "HORIZON_EXPIRED", 8),
        (
            {"bar0": {"high": 103, "low": 97}, "bar1": {"high": 104}},
            Action.WAIT,
            "BARRIERS_AMBIGUOUS",
            1,
        ),
        ({"bar0": {"open": 104, "high": 105}}, Action.BUY, "UPPER_BARRIER_TOUCHED", 1),
        ({"bar0": {"open": 104, "high": 105, "low": 96}}, Action.WAIT, "BARRIERS_AMBIGUOUS", 1),
        ({"bar0": {"open": 96, "low": 95}}, Action.SELL, "LOWER_BARRIER_TOUCHED", 1),
    ],
)
def test_first_touch_and_opening_gap(changes, target, reason, event_offset):
    config = load_config("config/default.yaml")
    batch = build_training_labels(
        history(**changes), as_of_utc=DEFAULT_CUTOFF + M15, settings=config
    )
    row = at_decision(batch)
    assert (batch.schema_version, batch.horizon_bars, batch.barrier_atr) == ("1.0", 8, 1.5)
    assert (row.target, row.reason_code) == (target, reason)
    assert row.bar_open_utc == DECISION - M15
    assert row.horizon_end_utc == DEFAULT_CUTOFF
    assert row.event_utc == DECISION + event_offset * M15


def test_configured_barriers_use_decision_close_and_exclude_decision_candle():
    config = Settings(label_horizon_bars=1, label_barrier_atr=0.5)
    data = history(
        bar0={"open": 101, "high": 101.5, "low": 100.5, "close": 100.5},
        bar1={"high": 105},
        **{"bar-1": {"open": 99, "close": 101, "high": 105}},
    )
    batch = build_training_labels(data, as_of_utc=DECISION + 2 * M15, settings=config)
    row = at_decision(batch)
    assert (batch.horizon_bars, batch.barrier_atr) == (1, 0.5)
    assert (row.target, row.reason_code, row.horizon_end_utc) == (
        Action.WAIT,
        "HORIZON_EXPIRED",
        DECISION + M15,
    )


def test_tail_with_an_early_touch_stays_unlabeled_until_last_candle_closes():
    data = history(bar0={"high": 103}, bar7={"low": float("nan")})
    before_close = build_training_labels(data, as_of_utc=DEFAULT_CUTOFF - 1)
    row = at_decision(before_close)
    assert (row.target, row.reason_code, row.horizon_end_utc, row.event_utc) == (
        None,
        "HORIZON_INCOMPLETE",
        None,
        None,
    )
    assert all(row.target is None for row in before_close.labels[-8:])
    after_close = build_training_labels(data, as_of_utc=DEFAULT_CUTOFF)
    assert at_decision(after_close).reason_code == "DATA_PRICE_INVALID"
    assert at_decision(after_close).target is None


def test_scheduled_gap_uses_real_horizon_close_and_unexplained_gap_masks():
    data = history(bar0={"high": 103})
    series = data["M15"]
    data["M15"] = replace(
        series, bars=tuple(bar for bar in series.bars if bar.time != DECISION + M15)
    )
    cutoff = DEFAULT_CUTOFF + M15
    unknown = at_decision(build_training_labels(data, as_of_utc=cutoff))
    assert (unknown.target, unknown.reason_code) == (None, "DATA_GAP_UNEXPLAINED")
    config = Settings(history_session_closures_utc=((DECISION + M15, DECISION + 2 * M15),))
    scheduled = at_decision(build_training_labels(data, as_of_utc=cutoff, settings=config))
    assert (scheduled.target, scheduled.event_utc, scheduled.horizon_end_utc) == (
        Action.BUY,
        DECISION + M15,
        cutoff,
    )


def test_target_lives_outside_features_and_is_bounded_by_horizon():
    base, within, outside = (
        build_training_labels(data, as_of_utc=DEFAULT_CUTOFF + M15)
        for data in (history(), history(bar7={"high": 103}), history(bar8={"low": 97}))
    )
    cutoff_features = tuple(row for row in base.features.rows if row.decision_utc <= DECISION)
    for batch in (within, outside):
        assert cutoff_features == tuple(
            row for row in batch.features.rows if row.decision_utc <= DECISION
        )
    assert at_decision(base) == at_decision(outside)
    assert at_decision(base).target == Action.WAIT
    assert at_decision(within).target == Action.BUY
    assert tuple((row.bar_open_utc, row.decision_utc) for row in base.labels) == tuple(
        (row.bar_open_utc, row.decision_utc) for row in base.features.rows
    )


def test_invalid_barriers_and_unavailable_features_mask_targets():
    batch = build_training_labels(
        history(), as_of_utc=DEFAULT_CUTOFF, settings=Settings(label_barrier_atr=1e308)
    )
    assert (batch.labels[0].target, batch.labels[0].reason_code) == (None, "WARMUP")
    assert (at_decision(batch).target, at_decision(batch).reason_code) == (
        None,
        "LABEL_BARRIER_INVALID",
    )


def test_mixed_provenance_rejected_before_labeling():
    data = history()
    data["H1"] = replace(data["H1"], symbol="XAUUSD")
    with pytest.raises(ValueError, match="FEATURE_SOURCE_MISMATCH"):
        build_training_labels(data, as_of_utc=DEFAULT_CUTOFF)
