from dataclasses import replace
from math import cos, isfinite, tau

import pytest

from aurum.config import Settings
from aurum.contracts import FEATURE_SCHEMA_VERSION, Bar, FeatureBuilder, HistorySeries
from aurum.data_quality import TIMEFRAME_SECONDS, HistoryPolicy
from aurum.features import FEATURE_COLUMNS, CausalFeatureBuilder

DECISION = 100 * TIMEFRAME_SECONDS["H4"]
BUILDER: FeatureBuilder = CausalFeatureBuilder()


def candle(time, price, slope):
    return Bar(time, price, price + 0.5, price - 0.5, price + slope, 20, 12)


def history(slope=0.25):
    return {
        timeframe: HistorySeries(
            "synthetic",
            "fixture",
            "XAUUSD.a",
            timeframe,
            0.001,
            tuple(
                candle(DECISION + offset * seconds, 100 + offset * slope, slope)
                for offset in range(-68, 2)
            ),
        )
        for timeframe, seconds in TIMEFRAME_SECONDS.items()
    }


def change_last_closed(data, timeframe, **changes):
    series = data[timeframe]
    return data | {
        timeframe: replace(
            series, bars=(*series.bars[:-3], replace(series.bars[-3], **changes), *series.bars[-2:])
        )
    }


def test_versioned_finite_features_and_formula_units():
    data = history()
    batch = BUILDER.build(data, as_of_utc=DECISION)
    row = batch.rows[-1]
    assert (
        batch.schema_version == FEATURE_SCHEMA_VERSION == Settings().feature_schema_version == "1.0"
    )
    assert batch.columns == FEATURE_COLUMNS
    assert (batch.provider, batch.server, batch.symbol, batch.point) == (
        "synthetic",
        "fixture",
        "XAUUSD.a",
        0.001,
    )
    assert row.reason_code == "FEATURES_READY"
    assert row.bar_open_utc == DECISION - 900 and row.decision_utc == DECISION
    assert row.source_close_times_utc == dict.fromkeys(TIMEFRAME_SECONDS, DECISION)
    values = row.values
    assert values is not None and tuple(values) == batch.columns
    assert all(isfinite(value) for value in values.values())
    assert values["ret5"] == pytest.approx(100 / 98.75 - 1)
    assert values["ret8"] == pytest.approx(100 / 98 - 1)
    assert values["rsi14"] == 100
    assert values["adx14"] == 100
    assert values["atr14_pct"] == pytest.approx(1 / 100)
    assert values["spread_to_atr"] == pytest.approx(0.012)
    assert values["body_to_range"] == pytest.approx(0.25)
    assert values["breakout_high20_atr"] == pytest.approx(0)
    assert values["key_low50_atr"] == pytest.approx(13.25)
    assert values["utc_session_cos"] == pytest.approx(cos(tau * (DECISION % 86400) / 86400))
    assert values["h4_ema20_50_pct"] == pytest.approx(3.75 / 100)
    assert batch.rows[62].reason_code == "WARMUP" and batch.rows[62].values is None
    assert batch.rows[63].reason_code == "FEATURES_READY"


@pytest.mark.parametrize(("slope", "expected"), [(-0.25, 0.0), (0.0, 50.0)])
def test_rsi_on_falling_and_flat_prices(slope, expected):
    values = BUILDER.build(history(slope), as_of_utc=DECISION).rows[-1].values
    assert values is not None and values["rsi14"] == expected
    assert values["adx14"] == (100.0 if slope else 0.0)


@pytest.mark.parametrize("mutated_timeframe", TIMEFRAME_SECONDS)
def test_truncated_appended_and_mutated_future_have_identical_feature_prefix(mutated_timeframe):
    all_history = history()
    cutoff = DECISION - 900
    truncated = {
        timeframe: replace(
            series,
            bars=tuple(b for b in series.bars if b.time + TIMEFRAME_SECONDS[timeframe] <= cutoff),
        )
        for timeframe, series in all_history.items()
    }
    mutated = change_last_closed(all_history, mutated_timeframe, close=float("nan"))
    short = BUILDER.build(truncated, as_of_utc=cutoff)
    full = BUILDER.build(all_history, as_of_utc=DECISION + 14400)
    changed = BUILDER.build(mutated, as_of_utc=DECISION + 14400)
    assert BUILDER.build(mutated, as_of_utc=cutoff) == short
    assert short.rows == full.rows[: len(short.rows)] == changed.rows[: len(short.rows)]
    assert short.rows[-1].reason_code == "FEATURES_READY"
    assert short.rows[-1].source_close_times_utc == {
        "M15": cutoff,
        "H1": DECISION - 3600,
        "H4": DECISION - 14400,
    }
    assert changed.rows[len(short.rows)].reason_code == "DATA_PRICE_INVALID"
    assert changed.rows[len(short.rows)].values is None
    assert full.rows[len(short.rows)].source_close_times_utc == dict.fromkeys(
        TIMEFRAME_SECONDS, DECISION
    )


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"spread": 0}, "DATA_SPREAD_UNAVAILABLE"),
        ({"spread": -1}, "DATA_SPREAD_INVALID"),
        ({"tick_volume": -1}, "DATA_VOLUME_INVALID"),
        ({"close": float("nan")}, "DATA_PRICE_INVALID"),
        ({"high": 1}, "DATA_OHLC_INVALID"),
    ],
)
def test_invalid_bar_has_no_feature_vector(changes, reason):
    row = BUILDER.build(change_last_closed(history(), "M15", **changes), as_of_utc=DECISION).rows[
        -1
    ]
    assert row.reason_code == reason and row.values is None


def test_spread_ratio_uses_explicit_broker_point():
    data = history()
    other = {tf: replace(series, point=0.01) for tf, series in data.items()}
    baseline = BUILDER.build(data, as_of_utc=DECISION).rows[-1].values
    scaled = BUILDER.build(other, as_of_utc=DECISION).rows[-1].values
    assert baseline is not None and scaled is not None
    assert scaled["spread_to_atr"] == pytest.approx(10 * baseline["spread_to_atr"])
    assert {**scaled, "spread_to_atr": baseline["spread_to_atr"]} == baseline


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"server": "different"}, "FEATURE_SOURCE_MISMATCH"),
        ({"symbol": "XAUUSD"}, "FEATURE_SOURCE_MISMATCH"),
        ({"point": 0.01}, "FEATURE_SOURCE_MISMATCH"),
        ({"point": 0.0}, "SYMBOL_METADATA_INVALID"),
        ({"timeframe": "H4"}, "FEATURE_SOURCE_INVALID"),
    ],
)
def test_mixed_or_invalid_provenance_rejects_the_batch(changes, reason):
    data = history()
    data["H1"] = replace(data["H1"], **changes)
    with pytest.raises(ValueError, match=f"^{reason}$"):
        BUILDER.build(data, as_of_utc=DECISION)


def test_invalid_cutoff_missing_frame_and_duplicate_timestamp_fail_closed():
    data = history()
    with pytest.raises(ValueError, match="^DATA_TIMESTAMP_INVALID$"):
        BUILDER.build(data, as_of_utc=True)
    with pytest.raises(ValueError, match="^WARMUP$"):
        BUILDER.build(data, as_of_utc=0)
    with pytest.raises(ValueError, match="^FEATURE_TIMEFRAMES_INVALID$"):
        BUILDER.build({"M15": data["M15"], "H1": data["H1"]}, as_of_utc=DECISION)
    data["H1"] = replace(data["H1"], bars=(*data["H1"].bars, data["H1"].bars[-3]))
    with pytest.raises(ValueError, match="^DATA_TIMESTAMP_INVALID$"):
        BUILDER.build(data, as_of_utc=DECISION)


def test_stale_h4_at_exact_boundary_cannot_create_a_feature_vector():
    data = history()
    data["H4"] = replace(data["H4"], bars=data["H4"].bars[:-3])
    rows = BUILDER.build(data, as_of_utc=DECISION).rows
    assert rows[-2].reason_code == "FEATURES_READY"
    assert rows[-1].reason_code == "DATA_STALE" and rows[-1].values is None


def test_unexplained_gap_requires_explicit_schedule():
    data = history()
    m15 = data["M15"]
    missing = m15.bars[-4].time
    data["M15"] = replace(m15, bars=(*m15.bars[:-4], *m15.bars[-3:]))
    blocked = BUILDER.build(data, as_of_utc=DECISION).rows[-1]
    assert blocked.reason_code == "DATA_GAP_UNEXPLAINED" and blocked.values is None
    policy = HistoryPolicy(session_closures_utc=((missing, missing + 900),))
    row = BUILDER.build(data, as_of_utc=DECISION, policy=policy).rows[-1]
    assert row.reason_code == "FEATURES_READY"


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"open": 100, "close": 100, "high": 100, "low": 100}, "FEATURE_ATR_UNDEFINED"),
        ({"tick_volume": 0}, "FEATURE_VOLUME_BASELINE_UNDEFINED"),
        ({"tick_volume": 10**400}, "FEATURE_NONFINITE"),
    ],
)
def test_undefined_inputs_cannot_emit_a_nonfinite_feature_vector(changes, reason):
    data = history(slope=0)
    series = data["M15"]
    data["M15"] = replace(series, bars=tuple(replace(bar, **changes) for bar in series.bars))
    row = BUILDER.build(data, as_of_utc=DECISION).rows[-1]
    assert row.reason_code == reason and row.values is None
