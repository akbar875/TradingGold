"""Validate local monitoring inputs before they become dashboard data."""

import json
import re
from math import isclose, isfinite
from pathlib import Path
from typing import Any

from aurum.backtest import STRATEGIES
from aurum.model_quality import choose_action

SNAPSHOT_MAX_AGE = 30
# Keep timestamps representable by the nanosecond datetime series used by Streamlit.
_MAX_UTC = 9223372036
_CODE = re.compile(r"[A-Z][A-Z0-9_]{0,63}")
_SHA = re.compile(r"[0-9a-f]{64}")
_MASK = re.compile(r"\*{3}(?:[A-Za-z0-9]{2})?")
_RISK_FIELDS = ("daily", "history", "positions", "entries", "cooldown")
_PLAN_FIELDS = ("entry", "zone_low", "zone_high", "sl", "tp", "rr", "lots", "risk", "margin")
_MARKET_FIELDS = ("ema_fast", "ema_slow", "rsi", "macd", "adx", "atr", "spread")
_TRADE_PRICES = ("lots", "entry", "stop", "target", "exit")


class MonitorError(ValueError):
    """A fixed reason code safe to show without source paths or raw input."""


def _require(value: bool) -> None:
    if not value:
        raise ValueError("invalid monitoring input")


def _object(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ValueError("object required")
    return value


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        _require(key not in result)
        result[key] = value
    return result


def _invalid_constant(_: str) -> Any:
    raise ValueError("invalid JSON constant")


def _read(path: Path, limit: int, kind: str) -> dict[str, Any]:
    try:
        with path.open("rb") as handle:
            payload = handle.read(limit + 1)
    except FileNotFoundError as exc:
        raise MonitorError(f"{kind}_MISSING") from exc
    except OSError as exc:
        raise MonitorError(f"{kind}_UNREADABLE") from exc
    try:
        _require(len(payload) <= limit)
        return _object(
            json.loads(
                payload.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid_constant
            )
        )
    except (ValueError, RecursionError) as exc:
        raise MonitorError(f"{kind}_INVALID") from exc


def _choice(value: Any, choices: tuple[str, ...]) -> str:
    if not isinstance(value, str) or value not in choices:
        raise ValueError("invalid choice")
    return value


def _text(value: Any, pattern: re.Pattern[str]) -> str:
    if not isinstance(value, str) or pattern.fullmatch(value) is None:
        raise ValueError("invalid text")
    return value


def _integer(value: Any, lower: int, upper: int) -> int:
    if type(value) is not int or not lower <= value <= upper:
        raise ValueError("invalid integer")
    return value


def _number(value: Any) -> float:
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError("invalid number")
    return float(value)


def _positive(value: Any) -> float:
    result = _number(value)
    _require(result > 0)
    return result


def _bool(value: Any) -> bool:
    if type(value) is not bool:
        raise ValueError("invalid boolean")
    return value


def _utc(value: Any) -> int:
    return _integer(value, 1, _MAX_UTC)


def _snapshot_ai(raw: Any) -> dict[str, Any]:
    ai = _object(raw)
    status = _text(ai["status"], _CODE)
    required = _bool(ai["required"])
    if status != "BRIDGE_VALID":
        _require(ai["prediction"] is None)
        return {"status": status, "required": required, "prediction": None}
    prediction = _object(ai["prediction"])
    values = {key: _number(prediction[key]) for key in ("p_buy", "p_sell", "p_wait")}
    _require(all(0 <= value <= 1 for value in values.values()))
    _require(isclose(sum(values.values()), 1.0, abs_tol=0.000001))
    action = _choice(prediction["action"], ("BUY", "SELL", "WAIT"))
    _require(action == choose_action((values["p_buy"], values["p_sell"], values["p_wait"])))
    return {
        "status": status,
        "required": required,
        "prediction": {
            **values,
            "action": action,
            "model": _text(prediction["model"], _SHA),
            "expiry_utc": _utc(prediction["expiry_utc"]),
        },
    }


def _snapshot_safety(raw: Any) -> dict[str, Any]:
    safety = _object(raw)
    risk = safety["risk"]
    return {
        "kill_switch": _bool(safety["kill_switch"]),
        "news_required": _bool(safety["news_required"]),
        "news": _choice(safety["news"], ("CLEAR", "BLOCKED", "UNKNOWN", "NOT_REQUIRED")),
        "spread": _text(safety["spread"], _CODE),
        "session": _text(safety["session"], _CODE),
        "risk": {key: _text(_object(risk)[key], _CODE) for key in _RISK_FIELDS}
        if risk is not None
        else None,
    }


def _snapshot_market(raw: Any) -> dict[str, Any] | None:
    if raw is None:
        return None
    market = _object(raw)
    frames = _object(market["frames"])
    return {
        "regime": _text(market["regime"], _CODE),
        "direction": _text(market["direction"], _CODE),
        "setup": _text(market["setup"], _CODE),
        "setup_status": _text(market["setup_status"], _CODE),
        "score": _integer(market["score"], -1, 100),
        "frames": {
            frame: {key: _number(_object(frames[frame])[key]) for key in names}
            for frame, names in (
                ("M15", _MARKET_FIELDS),
                ("H1", _MARKET_FIELDS[:2]),
                ("H4", _MARKET_FIELDS[:2]),
            )
        },
    }


def _snapshot_plan(raw: Any, action: str) -> dict[str, float]:
    data = _object(raw)
    plan = {key: _positive(data[key]) for key in _PLAN_FIELDS}
    _require(plan["zone_low"] <= plan["entry"] <= plan["zone_high"] and plan["rr"] >= 2)
    if action == "BUY":
        _require(plan["sl"] < plan["entry"] < plan["tp"])
    else:
        _require(plan["tp"] < plan["entry"] < plan["sl"])
    return plan


def load_snapshot(path: Path, symbol: str, *, now: int) -> dict[str, Any]:
    raw = _read(path, 32_768, "SNAPSHOT")
    try:
        _require(raw["kind"] == "aurum-dashboard")
        _integer(raw["schema_version"], 1, 1)
        _require(raw["timeframe"] == "M15")
        if raw["symbol"] != symbol:
            raise MonitorError("SNAPSHOT_SYMBOL_MISMATCH")
        updated = _utc(raw["observed_utc"])
        if not 0 <= now - updated <= SNAPSHOT_MAX_AGE:
            raise MonitorError("SNAPSHOT_STALE")
        connected = _bool(raw["connected"])
        account = _object(raw["account"])
        account_view = {
            "login": _text(account["login"], re.compile(r"\*{3}(?:[0-9]{2})?")),
            "server": _text(account["server"], _MASK),
            "type": _choice(account["type"], ("DEMO", "CONTEST", "REAL", "UNKNOWN")),
            "leverage": _integer(account["leverage"], 0, 1_000_000),
        }
        mode = _choice(raw["mode"], ("SIGNAL_ONLY", "DEMO_AUTO"))
        action = _choice(raw["action"], ("BUY", "SELL", "WAIT"))
        reasons = raw["reasons"]
        _require(isinstance(reasons, list) and len(reasons) <= 20)
        reasons = [_text(reason, _CODE) for reason in reasons]
        ai = _snapshot_ai(raw["ai"])
        safety = _snapshot_safety(raw["safety"])
        decision = raw["decision_utc"]
        if decision is not None:
            decision = _utc(decision)
            _require(decision % 900 == 0 and decision <= updated < decision + 900)
        market = _snapshot_market(raw["market"])
        expiry, plan = raw["expiry_utc"], raw["plan"]
        if action == "WAIT":
            _require(bool(reasons) and expiry is None and plan is None)
        else:
            expiry = _utc(expiry)
            _require(decision is not None and updated < expiry <= decision + 900)
            if now >= expiry:
                raise MonitorError("SNAPSHOT_EXPIRED")
            _require(
                connected
                and not reasons
                and market is not None
                and not safety["kill_switch"]
                and safety["session"] == safety["spread"] == "CLEAR"
                and safety["news"] == ("CLEAR" if safety["news_required"] else "NOT_REQUIRED")
                and safety["risk"] is not None
                and all(value == "RISK_ACCOUNT_READY" for value in safety["risk"].values())
                and (mode == "SIGNAL_ONLY" or account_view["type"] == "DEMO")
            )
            prediction = ai["prediction"]
            _require(not ai["required"] or prediction is not None)
            if prediction is not None:
                _require(prediction["action"] == action and expiry <= prediction["expiry_utc"])
            plan = _snapshot_plan(plan, action)
        return {
            "observed_utc": updated,
            "symbol": symbol,
            "connected": connected,
            "account": account_view,
            "mode": mode,
            "action": action,
            "reasons": reasons,
            "decision_utc": decision,
            "expiry_utc": expiry,
            "plan": plan,
            "ai": ai,
            "safety": safety,
            "market": market,
        }
    except MonitorError:
        raise
    except (ArithmeticError, KeyError, ValueError) as exc:
        raise MonitorError("SNAPSHOT_INVALID") from exc


def _curve(raw: Any, start: int, end: int, initial: float) -> list[dict[str, float | int]]:
    _require(isinstance(raw, list) and len(raw) >= 2)
    points: list[dict[str, float | int]] = []
    previous, peak = start - 1, initial
    for row in raw:
        data = _object(row)
        time = _utc(data["time_utc"])
        _require(previous < time <= end and time % 900 == 0)
        previous = time
        equity, balance = _number(data["equity"]), _number(data["balance"])
        peak = max(peak, equity)
        dd = _number(peak - equity)
        points.append(
            {
                "time_utc": time,
                "equity": equity,
                "balance": balance,
                "drawdown": dd,
                "drawdown_percent": _number(100 * dd / peak),
            }
        )
    _require(
        points[0]["time_utc"] == start
        and points[-1]["time_utc"] == end
        and points[0]["balance"] == points[0]["equity"] == initial
        and points[-1]["balance"] == points[-1]["equity"]
    )
    return points


def _trades(raw: Any, start: int, end: int) -> list[dict[str, Any]]:
    _require(isinstance(raw, list))
    trades = []
    previous = start
    for row in raw:
        item = _object(row)
        entry, exit_time = _utc(item["entry_utc"]), _utc(item["exit_observed_utc"])
        decision = _utc(item["decision_utc"])
        _require(previous <= entry <= exit_time <= end and start <= decision <= entry)
        previous = exit_time
        trades.append(
            {
                "decision_utc": decision,
                "entry_utc": entry,
                "exit_observed_utc": exit_time,
                "side": _choice(item["side"], ("BUY", "SELL")),
                "reason_code": _text(item["reason_code"], _CODE),
                **{key: _positive(item[key]) for key in _TRADE_PRICES},
                **{
                    key: _number(item[key])
                    for key in (
                        "net_pl",
                        "r_multiple",
                        "gross_bid_pl",
                        "commission",
                        "spread_cost",
                        "slippage_cost",
                        "swap",
                    )
                },
            }
        )
    return trades


def _strategy(raw: Any, start: int, end: int, initial: float) -> dict[str, Any]:
    strategy = _object(raw)
    trades = _trades(strategy["trades"], start, end)
    points = _curve(strategy["equity"], start, end, initial)
    original = _object(strategy["metrics"])
    count = len(trades)
    gains = sum(max(0, trade["net_pl"]) for trade in trades)
    losses = sum(max(0, -trade["net_pl"]) for trade in trades)
    _require(_integer(original["trade_count"], 0, count) == count)
    expected = {
        "net_pl": points[-1]["balance"] - initial,
        "max_drawdown": max(point["drawdown"] for point in points),
        "max_drawdown_percent": max(point["drawdown_percent"] for point in points),
        "win_rate": sum(trade["net_pl"] > 0 for trade in trades) / count if count else None,
        "expectancy_r": sum(trade["r_multiple"] for trade in trades) / count if count else None,
        "profit_factor": gains / losses if losses else None,
    }
    metrics: dict[str, float | int | None] = {"trade_count": count}
    for key, value in expected.items():
        reported = original[key]
        if value is None:
            _require(reported is None)
            metrics[key] = None
        else:
            actual = _number(reported)
            _require(isfinite(value) and isclose(value, actual, rel_tol=1e-9, abs_tol=1e-8))
            metrics[key] = actual
    exposure = _number(original["exposure_bar_fraction"])
    _require(0 <= exposure <= 1)
    _require(isclose(points[-1]["balance"], initial + gains - losses, rel_tol=1e-9, abs_tol=1e-8))
    return {"trades": trades, "equity": points, "metrics": {**metrics, "exposure": exposure}}


def _label(value: Any) -> str:
    # Only token-like metadata is rendered. In particular, paths and account IDs
    # from arbitrary report metadata aren't included in the view.
    return _text(value, re.compile(r"[A-Za-z][A-Za-z0-9_. -]{0,59}"))


def load_backtest(path: Path) -> dict[str, Any]:
    raw = _read(path, 32 * 1024 * 1024, "BACKTEST")
    try:
        _require(raw["status"] == "BACKTESTED" and raw["action"] == "WAIT")
        _require(raw["mode"] == "SIGNAL_ONLY" and raw["execution_available"] is False)
        dataset = _text(raw["dataset_sha256"], _SHA)
        settings = _text(raw["settings_sha256"], _SHA)
        oos = None if raw["oos_report_sha256"] is None else _text(raw["oos_report_sha256"], _SHA)
        report = _object(raw["report"])
        _require(report["report_schema_version"] == "1.0")
        source, period = _object(report["source"]), _object(report["period"])
        start, end = _utc(period["start_utc"]), _utc(period["end_utc"])
        _require(start < end and source["as_of_utc"] == end)
        quality = _object(source["data_quality"])
        _require(quality["status"] == "VALIDATED")
        _require(source["timeframe"] == "M15" and source["timezone"] == "UTC")
        initial = _positive(report["initial_equity"])
        strategies = _object(report["strategies"])
        _require(set(strategies) == set(STRATEGIES))
        costs = _object(report["costs"])
        spread = costs["spread_points"]
        swap_events = costs["swap_events"]
        _require(isinstance(swap_events, list))
        slippage = _number(costs["slippage_points_per_side"])
        commission = _number(costs["commission_round_trip_per_lot"])
        _require(slippage >= 0 and commission >= 0)
        return {
            "symbol": _text(source["symbol"], re.compile(r"[A-Za-z0-9_.+#!@:$-]{1,64}")),
            "provider": _label(source["provider"]),
            "start_utc": start,
            "end_utc": end,
            "currency": _text(_object(report["broker"])["currency"], re.compile(r"[A-Z]{3,8}")),
            "spread_points": None if spread is None else _positive(spread),
            "slippage_points_per_side": slippage,
            "commission_round_trip_per_lot": commission,
            "swap_events": len(swap_events),
            "dataset_sha256": dataset,
            "settings_sha256": settings,
            "oos_report_sha256": oos,
            "strategies": {
                name: _strategy(strategies[name], start, end, initial) for name in STRATEGIES
            },
        }
    except (ArithmeticError, KeyError, ValueError) as exc:
        raise MonitorError("BACKTEST_INVALID") from exc
