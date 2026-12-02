"""Versioned, offline features evaluated at the close of each M15 bar."""

from bisect import bisect_right
from collections.abc import Mapping, Sequence
from math import cos, isfinite, sin, tau
from statistics import fmean
from types import MappingProxyType

from aurum.contracts import FEATURE_SCHEMA_VERSION, Bar, FeatureBatch, FeatureRow, HistorySeries
from aurum.data_quality import (
    DEFAULT_HISTORY_POLICY,
    TIMEFRAME_SECONDS,
    HistoryPolicy,
    history_gaps,
    spread_to_price,
    validate_closed_bars,
)

FEATURE_COLUMNS = (
    "ret1",
    "ret3",
    "ret5",
    "ret8",
    "ema20_gap_atr",
    "ema50_gap_atr",
    "ema20_slope3_atr",
    "rsi14",
    "macd_hist_atr",
    "atr14_pct",
    "adx14",
    "body_to_range",
    "upper_wick_to_range",
    "lower_wick_to_range",
    "atr_rel20",
    "breakout_high20_atr",
    "breakout_low20_atr",
    "key_high50_atr",
    "key_low50_atr",
    "spread_to_atr",
    "tick_volume_rel20",
    "utc_session_sin",
    "utc_session_cos",
    "h1_ema20_gap_pct",
    "h1_ema20_50_pct",
    "h4_ema20_gap_pct",
    "h4_ema20_50_pct",
)
_LOOKBACK = {"M15": 64, "H1": 50, "H4": 50}


def _smooth(values: Sequence[float], period: int, alpha: float) -> list[float]:
    """Seed with a simple mean, then apply the supplied exponential decay."""
    average = fmean(values[:period])
    result = [average]
    for value in values[period:]:
        average += alpha * (value - average)
        result.append(average)
    return result


def _ema(values: Sequence[float], period: int) -> list[float]:
    return _smooth(values, period, 2.0 / (period + 1))


def _wilder14(values: Sequence[float]) -> list[float]:
    return _smooth(values, 14, 1.0 / 14)


def _rsi(changes: Sequence[float]) -> float:
    gain = _wilder14([max(change, 0.0) for change in changes])[-1]
    loss = _wilder14([max(-change, 0.0) for change in changes])[-1]
    return 100.0 * gain / (gain + loss) if gain or loss else 50.0


def _adx(bars: Sequence[Bar]) -> float:
    up = []
    down = []
    for previous, current in zip(bars[:-1], bars[1:], strict=True):
        high_change = current.high - previous.high
        low_change = previous.low - current.low
        up.append(high_change if high_change > max(low_change, 0.0) else 0.0)
        down.append(low_change if low_change > max(high_change, 0.0) else 0.0)
    # The common true-range divisor cancels in DX.
    dx = [
        100.0 * abs(plus - minus) / (plus + minus) if plus or minus else 0.0
        for plus, minus in zip(_wilder14(up), _wilder14(down), strict=True)
    ]
    return _wilder14(dx)[-1]


def _m15_features(bars: Sequence[Bar], decision: int, point: float) -> dict[str, float]:
    bar = bars[-1]
    spread = spread_to_price(bar.spread, point)
    if spread is None or spread <= 0:
        raise ValueError("DATA_SPREAD_UNAVAILABLE")

    closes = [item.close for item in bars]
    changes = [cur - prev for prev, cur in zip(closes[:-1], closes[1:], strict=True)]
    true_ranges = [
        max(current.high - current.low, abs(current.high - prev), abs(current.low - prev))
        for prev, current in zip(closes[:-1], bars[1:], strict=True)
    ]
    atr_values = _wilder14(true_ranges)
    atr = atr_values[-1]
    prior_atr = fmean(atr_values[-21:-1])
    if atr <= 0 or prior_atr <= 0:
        raise ValueError("FEATURE_ATR_UNDEFINED")
    prior_volume = fmean(item.tick_volume for item in bars[-21:-1])
    if prior_volume <= 0:
        raise ValueError("FEATURE_VOLUME_BASELINE_UNDEFINED")

    ema20 = _ema(closes, 20)
    ema50 = _ema(closes, 50)[-1]
    ema12, ema26 = _ema(closes, 12), _ema(closes, 26)
    macd = [fast - slow for fast, slow in zip(ema12[-len(ema26) :], ema26, strict=True)]
    macd_signal = _ema(macd, 9)[-1]
    price_range = bar.high - bar.low
    angle = tau * (decision % 86400) / 86400
    prior20 = bars[-21:-1]
    prior50 = bars[-51:-1]
    return {
        "ret1": bar.close / closes[-2] - 1,
        "ret3": bar.close / closes[-4] - 1,
        "ret5": bar.close / closes[-6] - 1,
        "ret8": bar.close / closes[-9] - 1,
        "ema20_gap_atr": (bar.close - ema20[-1]) / atr,
        "ema50_gap_atr": (bar.close - ema50) / atr,
        "ema20_slope3_atr": (ema20[-1] - ema20[-4]) / atr,
        "rsi14": _rsi(changes),
        "macd_hist_atr": (macd[-1] - macd_signal) / atr,
        "atr14_pct": atr / bar.close,
        "adx14": _adx(bars),
        "body_to_range": (bar.close - bar.open) / price_range if price_range else 0.0,
        "upper_wick_to_range": (bar.high - max(bar.open, bar.close)) / price_range
        if price_range
        else 0.0,
        "lower_wick_to_range": (min(bar.open, bar.close) - bar.low) / price_range
        if price_range
        else 0.0,
        "atr_rel20": atr / prior_atr,
        "breakout_high20_atr": (bar.close - max(item.high for item in prior20)) / atr,
        "breakout_low20_atr": (bar.close - min(item.low for item in prior20)) / atr,
        "key_high50_atr": (bar.close - max(item.high for item in prior50)) / atr,
        "key_low50_atr": (bar.close - min(item.low for item in prior50)) / atr,
        "spread_to_atr": spread / atr,
        "tick_volume_rel20": bar.tick_volume / prior_volume,
        "utc_session_sin": sin(angle),
        "utc_session_cos": cos(angle),
    }


def _htf_features(windows: Mapping[str, Sequence[Bar]]) -> dict[str, float]:
    result = {}
    for timeframe in ("H1", "H4"):
        closes = [bar.close for bar in windows[timeframe]]
        ema20, ema50 = _ema(closes, 20)[-1], _ema(closes, 50)[-1]
        prefix = timeframe.lower()
        result[f"{prefix}_ema20_gap_pct"] = (closes[-1] - ema20) / closes[-1]
        result[f"{prefix}_ema20_50_pct"] = (ema20 - ema50) / closes[-1]
    return result


def _closed_inputs(
    history: Mapping[str, HistorySeries], as_of_utc: int
) -> dict[str, tuple[list[int], list[Bar]]]:
    if type(as_of_utc) is not int or as_of_utc < 0:
        raise ValueError("DATA_TIMESTAMP_INVALID")
    if set(history) != TIMEFRAME_SECONDS.keys():
        raise ValueError("FEATURE_TIMEFRAMES_INVALID")
    primary = history["M15"]
    inputs = {}
    for timeframe, seconds in TIMEFRAME_SECONDS.items():
        series = history[timeframe]
        if series.timeframe != timeframe or any(
            not isinstance(value, str) or not value.strip() or not value.isprintable()
            for value in (series.provider, series.server, series.symbol)
        ):
            raise ValueError("FEATURE_SOURCE_INVALID")
        spread_to_price(0, series.point)
        if (series.provider, series.server, series.symbol, series.point) != (
            primary.provider,
            primary.server,
            primary.symbol,
            primary.point,
        ):
            raise ValueError("FEATURE_SOURCE_MISMATCH")

        closes: list[int] = []
        bars: list[Bar] = []
        for bar in series.bars:
            if not isinstance(bar, Bar):
                raise ValueError("FEATURE_BAR_INVALID")
            if type(bar.time) is not int or bar.time < 0:
                raise ValueError("DATA_TIMESTAMP_INVALID")
            close_utc = bar.time + seconds
            if close_utc > as_of_utc:
                continue
            if closes and close_utc <= closes[-1]:
                raise ValueError("DATA_TIMESTAMP_INVALID")
            closes.append(close_utc)
            bars.append(bar)
        inputs[timeframe] = (closes, bars)
    return inputs


def _feature_row(
    decision: int,
    inputs: Mapping[str, tuple[list[int], list[Bar]]],
    point: float,
    policy: HistoryPolicy,
) -> FeatureRow:
    windows = {}
    source_closes: dict[str, int] = {}
    values = None
    try:
        for timeframe, seconds in TIMEFRAME_SECONDS.items():
            closes, bars = inputs[timeframe]
            end = bisect_right(closes, decision)
            if not end:
                raise ValueError("WARMUP")
            source_closes[timeframe] = closes[end - 1]
            if decision - source_closes[timeframe] >= seconds:
                raise ValueError("DATA_STALE")
            lookback = _LOOKBACK[timeframe]
            # The predecessor seeds AU-006's movement check at the window boundary.
            available = bars[max(0, end - lookback - 1) : end]
            validate_closed_bars(
                available, now_utc=decision, seconds=seconds, point=point, policy=policy
            )
            if any(
                gap.kind == "UNKNOWN"
                for gap in history_gaps(available, seconds=seconds, policy=policy)
            ):
                raise ValueError("DATA_GAP_UNEXPLAINED")
            windows[timeframe] = available[-lookback:]
        if any(len(windows[timeframe]) < count for timeframe, count in _LOOKBACK.items()):
            raise ValueError("WARMUP")
        features = _m15_features(windows["M15"], decision, point) | _htf_features(windows)
        if not all(isfinite(value) for value in features.values()):
            raise ValueError("FEATURE_NONFINITE")
        values = MappingProxyType({column: features[column] for column in FEATURE_COLUMNS})
        reason = "FEATURES_READY"
    except ValueError as exc:
        reason = str(exc)
    except ArithmeticError:
        reason = "FEATURE_NONFINITE"
    return FeatureRow(
        decision - TIMEFRAME_SECONDS["M15"],
        decision,
        reason,
        MappingProxyType(source_closes),
        values,
    )


class CausalFeatureBuilder:
    """Build historical rows; each output describes exactly one M15 decision."""

    def build(
        self,
        history: Mapping[str, HistorySeries],
        *,
        as_of_utc: int,
        policy: HistoryPolicy = DEFAULT_HISTORY_POLICY,
    ) -> FeatureBatch:
        inputs = _closed_inputs(history, as_of_utc)
        source = history["M15"]
        decisions, _ = inputs["M15"]
        if not decisions:
            raise ValueError("WARMUP")
        return FeatureBatch(
            FEATURE_SCHEMA_VERSION,
            FEATURE_COLUMNS,
            source.provider,
            source.server,
            source.symbol,
            source.point,
            tuple(_feature_row(decision, inputs, source.point, policy) for decision in decisions),
        )
