"""Explicit price and cash cost assumptions for offline bid-bar replay."""

from dataclasses import dataclass
from math import isfinite
from typing import Any


def number(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("BACKTEST_NUMBER_INVALID")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError("BACKTEST_NUMBER_INVALID") from exc
    if not isfinite(result):
        raise ValueError("BACKTEST_NUMBER_INVALID")
    return result


@dataclass(frozen=True)
class Costs:
    spread_points: int | None  # None uses the previous contiguous closed M15 bar.
    slippage_points_per_side: float
    commission_round_trip_per_lot: float
    swap_events: tuple[tuple[int, float, float], ...]

    @classmethod
    def from_json(cls, raw: Any) -> "Costs":
        if set(raw) != {
            "spread_points",
            "slippage_points_per_side",
            "commission_round_trip_per_lot",
            "swap_events",
        }:
            raise ValueError("BACKTEST_COST_FIELDS_INVALID")
        spread = raw["spread_points"]
        slippage = number(raw["slippage_points_per_side"])
        commission = number(raw["commission_round_trip_per_lot"])
        if (
            (spread is not None and (type(spread) is not int or number(spread) <= 0))
            or min(slippage, commission) < 0
            or not isinstance(raw["swap_events"], list)
        ):
            raise ValueError("BACKTEST_COST_INVALID")
        events = []
        previous = -1
        for event in raw["swap_events"]:
            time = event["time_utc"]
            if type(time) is not int or time <= previous or time % 900:
                raise ValueError("BACKTEST_SWAP_TIME_INVALID")
            events.append((time, number(event["buy_per_lot"]), number(event["sell_per_lot"])))
            previous = time
        return cls(spread, slippage, commission, tuple(events))
