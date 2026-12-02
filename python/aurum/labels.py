"""Build offline training targets from subsequent closed M15 candles."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import isfinite

from aurum.config import Settings
from aurum.contracts import Action, Bar, FeatureBatch, FeatureRow, HistorySeries
from aurum.data_quality import TIMEFRAME_SECONDS, HistoryPolicy, history_gaps, validate_closed_bars
from aurum.features import CausalFeatureBuilder

LABEL_SCHEMA_VERSION = "1.0"
_M15_SECONDS = TIMEFRAME_SECONDS["M15"]


@dataclass(frozen=True)
class LabelRow:
    bar_open_utc: int
    decision_utc: int
    target: Action | None
    reason_code: str
    horizon_end_utc: int | None = None
    event_utc: int | None = None


@dataclass(frozen=True)
class TrainingLabelBatch:
    schema_version: str
    horizon_bars: int
    barrier_atr: float
    features: FeatureBatch
    labels: tuple[LabelRow, ...]


def _first_touch(window: Sequence[Bar], upper: float, lower: float) -> tuple[Action, str, int]:
    for bar in window:
        above = bar.high >= upper
        below = bar.low <= lower
        event = bar.time + _M15_SECONDS
        if above and below:
            return Action.WAIT, "BARRIERS_AMBIGUOUS", event
        if above:
            return Action.BUY, "UPPER_BARRIER_TOUCHED", event
        if below:
            return Action.SELL, "LOWER_BARRIER_TOUCHED", event
    return Action.WAIT, "HORIZON_EXPIRED", window[-1].time + _M15_SECONDS


def _label_row(
    feature: FeatureRow,
    closed: Sequence[Bar],
    index: int,
    horizon: int,
    barrier_atr: float,
    point: float,
    policy: HistoryPolicy,
) -> LabelRow:
    key = (feature.bar_open_utc, feature.decision_utc)
    end = index + horizon
    if end >= len(closed):
        return LabelRow(*key, None, "HORIZON_INCOMPLETE")
    horizon_end = closed[end].time + _M15_SECONDS
    if feature.values is None:
        return LabelRow(*key, None, feature.reason_code, horizon_end)

    close = closed[index].close
    distance = (feature.values["atr14_pct"] * close) * barrier_atr
    upper, lower = close + distance, close - distance
    if not (isfinite(upper) and 0 < lower < close < upper):
        return LabelRow(*key, None, "LABEL_BARRIER_INVALID", horizon_end)

    window = closed[index : end + 1]
    try:
        validate_closed_bars(
            window, now_utc=horizon_end, seconds=_M15_SECONDS, point=point, policy=policy
        )
        if any(
            gap.kind == "UNKNOWN"
            for gap in history_gaps(window, seconds=_M15_SECONDS, policy=policy)
        ):
            raise ValueError("DATA_GAP_UNEXPLAINED")
    except ValueError as exc:
        return LabelRow(*key, None, str(exc), horizon_end)

    target, reason, event = _first_touch(window[1:], upper, lower)
    return LabelRow(*key, target, reason, horizon_end, event)


def build_training_labels(
    history: Mapping[str, HistorySeries],
    *,
    as_of_utc: int,
    settings: Settings | None = None,
) -> TrainingLabelBatch:
    """Build features and labels from the same snapshot to preserve row alignment."""
    if settings is None:
        settings = Settings()
    policy = settings.history_policy()
    features = CausalFeatureBuilder().build(history, as_of_utc=as_of_utc, policy=policy)
    closed = tuple(bar for bar in history["M15"].bars if bar.time + _M15_SECONDS <= as_of_utc)
    horizon = settings.label_horizon_bars
    labels = tuple(
        _label_row(
            feature,
            closed,
            index,
            horizon,
            settings.label_barrier_atr,
            features.point,
            policy,
        )
        for index, feature in enumerate(features.rows)
    )
    return TrainingLabelBatch(
        LABEL_SCHEMA_VERSION, horizon, settings.label_barrier_atr, features, labels
    )
