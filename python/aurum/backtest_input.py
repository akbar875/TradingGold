"""Versioned input for one chronological, broker-free replay window."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

from aurum.config import Settings
from aurum.contracts import Action, HistorySeries
from aurum.costs import Costs, number
from aurum.data_quality import history_gaps, validate_closed_bars
from aurum.research_input import (
    load_research_document,
    parse_history_series,
    read_research_json,
    research_text,
)

BAR_SECONDS = 900


@dataclass(frozen=True)
class Broker:
    source: str
    currency: str
    tick_size: float
    contract_size: float
    stops_points: int
    freeze_points: int
    min_lot: float
    max_lot: float
    lot_step: float
    leverage: int
    margin_rate: float

    @classmethod
    def from_json(cls, raw: Any) -> "Broker":
        result = cls(
            research_text(raw["source"]),
            research_text(raw["currency"]),
            number(raw["tick_size"]),
            number(raw["contract_size"]),
            raw["stops_points"],
            raw["freeze_points"],
            number(raw["min_lot"]),
            number(raw["max_lot"]),
            number(raw["lot_step"]),
            raw["leverage"],
            number(raw["margin_rate"]),
        )
        if (
            any(
                type(value) is not int or value < 0
                for value in (
                    result.stops_points,
                    result.freeze_points,
                    result.leverage,
                )
            )
            or result.leverage == 0
            or min(
                result.tick_size,
                result.contract_size,
                result.min_lot,
                result.lot_step,
                result.margin_rate,
            )
            <= 0
            or result.max_lot < result.min_lot
        ):
            raise ValueError("BACKTEST_BROKER_INVALID")
        return result


@dataclass(frozen=True)
class Plan:
    zone_low: float
    zone_high: float
    stop: float
    target: float
    lots: float

    @classmethod
    def from_json(cls, raw: Any, side: Action) -> "Plan":
        result = cls(
            *(
                number(raw[key])
                for key in (
                    "zone_low",
                    "zone_high",
                    "stop",
                    "target",
                    "lots",
                )
            )
        )
        low, high = sorted((result.stop, result.target))
        if (
            min(low, result.lots) <= 0
            or not low < result.zone_low <= result.zone_high < high
            or (result.stop < result.target) != (side == Action.BUY)
        ):
            raise ValueError("BACKTEST_PLAN_INVALID")
        return result


@dataclass(frozen=True)
class Decision:
    decision_utc: int
    available_utc: int
    expiry_utc: int
    rules: Action
    ml: Action
    news_status: str
    ai_status: str
    plans: dict[Action, Plan]

    @classmethod
    def from_json(cls, raw: Any) -> "Decision":
        decision, available, expiry = (
            raw[key] for key in ("decision_utc", "available_utc", "expiry_utc")
        )
        if (
            any(type(value) is not int for value in (decision, available, expiry))
            or not 0 < decision <= available < expiry <= decision + BAR_SECONDS
        ):
            raise ValueError("BACKTEST_DECISION_TIMING_INVALID")
        rules, ml = Action(raw["rules"]), Action(raw["ml"])
        news, ai = raw["news_status"], raw["ai_status"]
        if (
            news not in ("CLEAR", "BLOCKED", "UNKNOWN")
            or ai not in ("VALID", "INVALID", "UNAVAILABLE")
            or (ai != "VALID" and ml != Action.WAIT)
        ):
            raise ValueError("BACKTEST_GATE_STATUS_INVALID")
        plans = {
            Action(side): Plan.from_json(plan, Action(side)) for side, plan in raw["plans"].items()
        }
        if not plans.keys() <= ({rules, ml} - {Action.WAIT}):
            raise ValueError("BACKTEST_PLAN_SIDE_INVALID")
        return cls(decision, available, expiry, rules, ml, news, ai, plans)


@dataclass(frozen=True)
class Replay:
    history: HistorySeries
    broker: Broker
    costs: Costs
    strategy_version: str
    settings_source: str
    fold: str
    model_version: str | None
    model_seed: int | None
    train_max_horizon_end_utc: int | None
    start_utc: int
    end_utc: int
    initial_equity: float
    decisions: tuple[Decision, ...]


def load_replay(path: Path, settings: Settings) -> tuple[Replay, bytes]:
    raw, payload = load_research_document(path)
    try:
        if raw["kind"] != "aurum-backtest" or raw["timezone"] != "UTC":
            raise ValueError("BACKTEST_SCHEMA_INVALID")
        history = parse_history_series(raw["history"], "M15")
        spec = raw["replay"]
        if history.symbol != settings.symbol or (
            spec["provider"],
            spec["server"],
            spec["symbol"],
        ) != (history.provider, history.server, history.symbol):
            raise ValueError("BACKTEST_SOURCE_MISMATCH")
        start, end = spec["start_utc"], spec["end_utc"]
        if type(start) is not int or type(end) is not int or not 0 < start < end:
            raise ValueError("BACKTEST_WINDOW_INVALID")
        policy = settings.history_policy()
        bars = history.bars
        validate_closed_bars(bars, now_utc=end, policy=policy, point=history.point)
        if any(bar.time % BAR_SECONDS for bar in bars) or bars[-1].time + BAR_SECONDS != end:
            raise ValueError("BACKTEST_WINDOW_INVALID")
        gaps = history_gaps(bars, policy=policy)
        if any(gap.kind == "UNKNOWN" for gap in gaps):
            raise ValueError("BACKTEST_DATA_GAP")
        if _bars_overlap_closures(history, settings):
            raise ValueError("BACKTEST_DATA_DURING_CLOSURE")
        decisions = tuple(Decision.from_json(row) for row in spec["decisions"])
        eligible = [bar.time + BAR_SECONDS for bar in bars if start <= bar.time + BAR_SECONDS < end]
        if (
            not eligible
            or eligible[0] != start
            or [row.decision_utc for row in decisions] != eligible
        ):
            raise ValueError("BACKTEST_REPLAY_COVERAGE_INVALID")
        model = spec["model"]
        version = seed = train_end = None
        if model is not None:
            version = research_text(model["version"])
            seed, train_end = model["seed"], model["train_max_horizon_end_utc"]
            if type(seed) is not int or not 0 <= seed < 2**32:
                raise ValueError("BACKTEST_MODEL_SEED_INVALID")
            if type(train_end) is not int or not 0 <= train_end < start:
                raise ValueError("BACKTEST_OOS_BOUNDARY_INVALID")
        if model is None and any(row.ai_status == "VALID" for row in decisions):
            raise ValueError("BACKTEST_MODEL_PROVENANCE_REQUIRED")
        equity = number(raw["initial_equity"])
        if equity <= 0:
            raise ValueError("BACKTEST_EQUITY_INVALID")
        return Replay(
            history,
            Broker.from_json(raw["broker"]),
            Costs.from_json(raw["costs"]),
            research_text(spec["strategy_version"]),
            research_text(spec["source"]),
            research_text(spec["fold"]),
            version,
            seed,
            train_end,
            start,
            end,
            equity,
            decisions,
        ), payload
    except (AttributeError, KeyError, TypeError, OverflowError) as exc:
        raise ValueError("BACKTEST_INPUT_INVALID") from exc


def verify_oos_replay(path: Path, replay: Replay) -> str:
    document, payload = read_research_json(path)
    try:
        report = document["report"]
        if document["status"] != "EVALUATED" or report["report_schema_version"] != "1.0":
            raise ValueError("BACKTEST_OOS_REPORT_INVALID")
        history = replay.history
        if (report["provider"], report["server"], report["symbol"], report["point"]) != (
            history.provider,
            history.server,
            history.symbol,
            history.point,
        ):
            raise ValueError("BACKTEST_OOS_SOURCE_MISMATCH")
        matches = [
            fold for fold in [*report["folds"], report["holdout"]] if fold["name"] == replay.fold
        ]
        if len(matches) != 1:
            raise ValueError("BACKTEST_OOS_FOLD_INVALID")
        (fold,) = matches
        proof = fold["oos_replay"]
        if (
            not fold["evaluation_start_utc"]
            <= replay.start_utc
            < replay.end_utc
            <= fold["evaluation_end_utc"]
            or replay.model_version != proof["model_version"]
            or replay.model_seed != report["parameters"]["random_state"]
            or replay.train_max_horizon_end_utc != fold["train_max_horizon_end_utc"]
        ):
            raise ValueError("BACKTEST_OOS_PROVENANCE_MISMATCH")
        predictions = {}
        for row in proof["decisions"]:
            timestamp = row["decision_utc"]
            if type(timestamp) is not int or timestamp in predictions:
                raise ValueError("BACKTEST_OOS_REPORT_INVALID")
            predictions[timestamp] = (row["ml"], row["ai_status"])
        for decision in replay.decisions:
            if predictions.get(decision.decision_utc) != (decision.ml, decision.ai_status):
                raise ValueError("BACKTEST_OOS_DECISION_MISMATCH")
    except (KeyError, TypeError) as exc:
        raise ValueError("BACKTEST_OOS_REPORT_INVALID") from exc
    return sha256(payload).hexdigest()


def _bars_overlap_closures(history: HistorySeries, settings: Settings) -> bool:
    closures = iter(settings.history_policy().session_closures_utc)
    interval = next(closures, None)
    for bar in history.bars:
        while interval is not None and interval[1] <= bar.time:
            interval = next(closures, None)
        if interval is not None and interval[0] < bar.time + BAR_SECONDS:
            return True
    return False
