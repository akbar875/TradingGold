"""Module boundaries for later phases; no fabricated predictions or fills."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from aurum.data_quality import HistoryPolicy


FEATURE_SCHEMA_VERSION = "1.0"


class Action(StrEnum):
    BUY = "BUY"
    SELL = "SELL"
    WAIT = "WAIT"


@dataclass(frozen=True)
class Bar:
    """UTC epoch seconds; spread is in broker points, not price units."""

    time: int
    open: float
    high: float
    low: float
    close: float
    tick_volume: int
    spread: float


@dataclass(frozen=True)
class Decision:
    action: Action = Action.WAIT
    reason_code: str = "ENGINE_NOT_IMPLEMENTED"


@dataclass(frozen=True)
class HistorySeries:
    """Bars and their provenance, using the units returned by fetch_history."""

    provider: str
    server: str
    symbol: str
    timeframe: str
    point: float
    bars: Sequence[Bar]


@dataclass(frozen=True)
class FeatureRow:
    bar_open_utc: int
    decision_utc: int
    reason_code: str
    source_close_times_utc: Mapping[str, int]
    values: Mapping[str, float] | None = None


@dataclass(frozen=True)
class FeatureBatch:
    schema_version: str
    columns: tuple[str, ...]
    provider: str
    server: str
    symbol: str
    point: float
    rows: tuple[FeatureRow, ...]


class FeatureBuilder(Protocol):
    def build(
        self,
        history: Mapping[str, HistorySeries],
        *,
        as_of_utc: int,
        policy: "HistoryPolicy" = ...,
    ) -> FeatureBatch: ...


class Predictor(Protocol):
    def predict(self, features: Mapping[str, float], *, now_utc: int) -> Decision: ...
