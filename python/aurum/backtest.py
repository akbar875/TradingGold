"""Deterministic, broker-free execution of versioned M15 replay decisions."""

from bisect import bisect_right
from collections.abc import Sequence, Set
from dataclasses import asdict, dataclass
from itertools import pairwise
from math import ceil, floor, isclose
from typing import Any

from aurum.backtest_input import BAR_SECONDS, Decision, Plan, Replay
from aurum.config import Settings
from aurum.contracts import Action, Bar
from aurum.data_quality import spread_to_price

STRATEGIES = ("rules_only", "ml_only", "rules_plus_ml", "wait")


def _side(action: Action) -> int:
    return 1 if action == Action.BUY else -1


def _on_grid(value: float) -> bool:
    return abs(value - round(value)) <= 1e-8


def _adverse_price(price: float, side: int, tick: float) -> float:
    ticks = price / tick
    if _on_grid(ticks):
        return round(ticks) * tick
    return (ceil(ticks) if side > 0 else floor(ticks)) * tick


@dataclass(frozen=True)
class QuoteBar:
    bid: Bar
    spread: float
    slippage: float
    tick: float

    def protective_quote(self, bid: float, side: int) -> float:
        return bid if side > 0 else bid + self.spread

    def entry(self, side: int) -> float:
        price = self.bid.open + (self.spread if side > 0 else 0)
        return _adverse_price(price + side * self.slippage, side, self.tick)

    def exit(self, quote: float, side: int) -> float:
        return _adverse_price(quote - side * self.slippage, -side, self.tick)


@dataclass
class Position:
    decision_utc: int
    entry_utc: int
    action: Action
    plan: Plan
    entry_price: float
    entry_bid: float
    entry_spread: float
    entry_slippage: float
    initial_risk: float
    margin: float
    swap: float = 0.0


@dataclass(frozen=True)
class Exit:
    quote: float
    reason: str
    at_open: bool = False


def _choose(row: Decision, strategy: str) -> Action:
    if strategy == "rules_only":
        return row.rules
    if strategy == "ml_only":
        return row.ml
    if strategy == "rules_plus_ml" and row.rules == row.ml:
        return row.rules
    return Action.WAIT


def _try_entry(
    row: Decision,
    action: Action,
    quote: QuoteBar,
    balance: float,
    replay: Replay,
    settings: Settings,
) -> tuple[Position | None, str]:
    if action == Action.WAIT:
        return None, "WAIT"
    if settings.require_news_filter and row.news_status != "CLEAR":
        return None, f"NEWS_{row.news_status}"
    if settings.require_ai and row.ai_status != "VALID":
        return None, f"AI_{row.ai_status}"
    if quote.bid.time >= row.expiry_utc:
        return None, "SIGNAL_EXPIRED"
    if quote.bid.time < row.available_utc:
        return None, "NO_OPEN_QUOTE_AFTER_SIGNAL"
    plan = row.plans.get(action)
    if plan is None:
        return None, "PLAN_UNAVAILABLE"

    broker, point = replay.broker, replay.history.point
    side = _side(action)
    lots = plan.lots
    if not broker.min_lot <= lots <= min(broker.max_lot, settings.max_lot) or not _on_grid(
        (lots - broker.min_lot) / broker.lot_step
    ):
        return None, "BROKER_VOLUME_INVALID"
    entry = quote.entry(side)
    reference_entry = quote.bid.open + (quote.spread if side > 0 else 0)
    if not (
        plan.zone_low <= entry <= plan.zone_high
        and plan.zone_low <= reference_entry <= plan.zone_high
    ):
        return None, "ENTRY_OUTSIDE_ZONE"
    protection = quote.protective_quote(quote.bid.open, side)
    distances = (side * (protection - plan.stop), side * (plan.target - protection))
    minimum = min(distances)
    stop_distance, freeze_distance = point * broker.stops_points, point * broker.freeze_points
    if (
        not all(_on_grid(level / broker.tick_size) for level in (plan.stop, plan.target))
        or not minimum > 0
        or (minimum < stop_distance and not isclose(minimum, stop_distance, abs_tol=1e-9))
        or (
            freeze_distance
            and (minimum < freeze_distance or isclose(minimum, freeze_distance, abs_tol=1e-9))
        )
    ):
        return None, "BROKER_STOP_INVALID"

    if settings.require_leverage_2000 and broker.leverage != 2000:
        return None, "BROKER_LEVERAGE_INVALID"
    units = lots * broker.contract_size
    commission = lots * replay.costs.commission_round_trip_per_lot
    margin = units * entry * broker.margin_rate / broker.leverage
    liquidation = quote.exit(protection, side)
    free_equity = balance + side * (liquidation - entry) * units - commission
    if margin > free_equity:
        return None, "MARGIN_INSUFFICIENT"
    stop_fill = quote.exit(plan.stop, side)
    risk = side * (entry - stop_fill) * units + commission
    if risk <= 0 or risk > balance * settings.risk_percent_per_trade / 100:
        return None, "RISK_BUDGET_EXCEEDED"
    return Position(
        row.decision_utc,
        quote.bid.time,
        action,
        plan,
        entry,
        quote.bid.open,
        quote.spread,
        side * (entry - reference_entry),
        risk,
        margin,
    ), "FILLED"


def _bar_exit(position: Position, quote: QuoteBar, final: bool) -> Exit | None:
    stop, target = position.plan.stop, position.plan.target
    side, bar = _side(position.action), quote.bid
    opened = quote.protective_quote(bar.open, side)
    if side * (opened - stop) <= 0:
        return Exit(opened, "STOP_GAP", at_open=True)
    if side * (opened - target) >= 0:
        return Exit(target, "TARGET_AT_OPEN", at_open=True)
    against, favorable = (bar.low, bar.high) if side > 0 else (bar.high, bar.low)
    stop_touched = side * (quote.protective_quote(against, side) - stop) <= 0
    target_touched = side * (quote.protective_quote(favorable, side) - target) >= 0
    if stop_touched:
        return Exit(stop, "AMBIGUOUS_STOP_FIRST" if target_touched else "STOP")
    if target_touched:
        return Exit(target, "TARGET")
    if final:
        return Exit(quote.protective_quote(bar.close, side), "END_OF_WINDOW")
    return None


def _trade(position: Position, outcome: Exit, quote: QuoteBar, replay: Replay) -> dict[str, Any]:
    side, plan = _side(position.action), position.plan
    exit_price = quote.exit(outcome.quote, side)
    exit_bid = outcome.quote - (quote.spread if side < 0 else 0)
    units = plan.lots * replay.broker.contract_size
    gross = side * (exit_bid - position.entry_bid) * units
    spread_cost = (position.entry_spread if side > 0 else quote.spread) * units
    exit_slippage = side * (outcome.quote - exit_price)
    slippage_cost = (position.entry_slippage + exit_slippage) * units
    commission = plan.lots * replay.costs.commission_round_trip_per_lot
    net = gross - spread_cost - slippage_cost - commission + position.swap
    if min(exit_price, exit_bid) <= 0:
        raise ValueError("BACKTEST_PRICE_AFTER_COST_INVALID")
    return {
        "decision_utc": position.decision_utc,
        "entry_utc": position.entry_utc,
        "exit_observed_utc": quote.bid.time if outcome.at_open else quote.bid.time + BAR_SECONDS,
        "exit_bar_open_utc": quote.bid.time,
        "side": position.action,
        "lots": plan.lots,
        "entry": position.entry_price,
        "stop": plan.stop,
        "target": plan.target,
        "exit": exit_price,
        "reason_code": outcome.reason,
        "margin": position.margin,
        "initial_risk": position.initial_risk,
        "entry_spread_price": position.entry_spread,
        "exit_spread_price": quote.spread,
        "gross_bid_pl": gross,
        "spread_cost": spread_cost,
        "slippage_cost": slippage_cost,
        "commission": commission,
        "swap": position.swap,
        "net_pl": net,
        "r_multiple": net / position.initial_risk,
    }


def _quotes(replay: Replay, extra_spread_points: int = 0) -> list[tuple[int, QuoteBar]]:
    quotes = []
    point = replay.history.point
    for prior, bar in pairwise(replay.history.bars):
        cutoff = prior.time + BAR_SECONDS
        if cutoff < replay.start_utc:
            continue
        points = replay.costs.spread_points
        if points is None and cutoff == bar.time:
            points = int(prior.spread)
        spread = (
            spread_to_price(points + extra_spread_points, point) if points is not None else None
        )
        if spread is None:
            raise ValueError("BACKTEST_SPREAD_UNAVAILABLE")
        slippage = replay.costs.slippage_points_per_side * point
        if slippage >= bar.low:
            raise ValueError("BACKTEST_PRICE_AFTER_COST_INVALID")
        quotes.append((cutoff, QuoteBar(bar, spread, slippage, replay.broker.tick_size)))
    return quotes


def _simulate(
    replay: Replay,
    quotes: Sequence[tuple[int, QuoteBar]],
    strategy: str,
    settings: Settings,
    entry_times: Set[int] | None,
) -> dict[str, Any]:
    trades: list[dict[str, Any]] = []
    events = []
    balance = peak = replay.initial_equity
    max_dd = max_dd_percent = 0.0
    exposure_bars = 0
    equity = [{"time_utc": replay.start_utc, "equity": balance, "balance": balance}]
    position: Position | None = None
    swap_times = [event[0] for event in replay.costs.swap_events]
    for row, (cutoff, quote) in zip(replay.decisions, quotes, strict=True):
        assert row.decision_utc == cutoff
        opened = quote.bid.time
        action = _choose(row, strategy)
        if position is None:
            if action != Action.WAIT and entry_times is not None and cutoff not in entry_times:
                reason = "BENCHMARK_ENTRY_FILTERED"
            else:
                position, reason = _try_entry(row, action, quote, balance, replay, settings)
        else:
            start = bisect_right(swap_times, cutoff - 1)
            stop = bisect_right(swap_times, opened)
            swap_side = 1 if position.action == Action.BUY else 2
            position.swap += position.plan.lots * sum(
                event[swap_side] for event in replay.costs.swap_events[start:stop]
            )
            reason = "WAIT" if action == Action.WAIT else "POSITION_OPEN"
        events.append(
            {
                "decision_utc": cutoff,
                "available_utc": row.available_utc,
                "expiry_utc": row.expiry_utc,
                "quote_utc": opened,
                "action": action,
                "reason_code": reason,
                "news_status": row.news_status,
                "ai_status": row.ai_status,
            }
        )

        observed = opened + BAR_SECONDS
        marked = balance
        if position is not None:
            exposure_bars += 1
            outcome = _bar_exit(position, quote, final=observed == replay.end_utc)
            if outcome is not None:
                trade = _trade(position, outcome, quote, replay)
                trades.append(trade)
                balance += trade["net_pl"]
                marked = balance
                position = None
            else:
                at_close = quote.protective_quote(quote.bid.close, _side(position.action))
                marked += _trade(position, Exit(at_close, "MARK"), quote, replay)["net_pl"]
        equity.append({"time_utc": observed, "equity": marked, "balance": balance})
        peak = max(peak, marked)
        max_dd = max(max_dd, peak - marked)
        max_dd_percent = max(max_dd_percent, 100 * (peak - marked) / peak)

    wins = sum(max(0, trade["net_pl"]) for trade in trades)
    losses = sum(max(0, -trade["net_pl"]) for trade in trades)
    count = len(trades)
    return {
        "metrics": {
            "trade_count": count,
            "net_pl": balance - replay.initial_equity,
            "profit_factor": wins / losses if losses else None,
            "expectancy_r": sum(trade["r_multiple"] for trade in trades) / count if count else None,
            "win_rate": sum(trade["net_pl"] > 0 for trade in trades) / count if count else None,
            "max_drawdown": max_dd,
            "max_drawdown_percent": max_dd_percent,
            "exposure_bar_fraction": exposure_bars / len(quotes),
        },
        "trades": trades,
        "equity": equity,
        "decisions": events,
    }


def run_backtest(
    replay: Replay,
    settings: Settings,
    *,
    extra_spread_points: int = 0,
    entry_times: Set[int] | None = None,
) -> dict[str, Any]:
    quotes = _quotes(replay, extra_spread_points)
    return {
        "report_schema_version": "1.0",
        "source": {
            "provider": replay.history.provider,
            "server": replay.history.server,
            "symbol": replay.history.symbol,
            "timeframe": "M15",
            "timezone": "UTC",
            "point": replay.history.point,
            "first_bar_utc": replay.history.bars[0].time,
            "as_of_utc": replay.end_utc,
            "data_quality": {"status": "VALIDATED", "closed_bars": len(replay.history.bars)},
        },
        "period": {
            "start_utc": replay.start_utc,
            "end_utc": replay.end_utc,
            "fold": replay.fold,
            "model_version": replay.model_version,
            "model_seed": replay.model_seed,
            "train_max_horizon_end_utc": replay.train_max_horizon_end_utc,
        },
        "initial_equity": replay.initial_equity,
        "strategy_version": replay.strategy_version,
        "replay_source": replay.settings_source,
        "broker": asdict(replay.broker),
        "costs": asdict(replay.costs),
        "strategies": {
            strategy: _simulate(replay, quotes, strategy, settings, entry_times)
            for strategy in STRATEGIES
        },
    }
