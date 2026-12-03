"""Read-only MT5 diagnostics and closed-bar history."""

import importlib
import math
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import asdict
from numbers import Integral, Real
from pathlib import Path
from types import ModuleType
from typing import Any

from aurum.contracts import Bar
from aurum.data_quality import (
    DEFAULT_HISTORY_POLICY,
    TIMEFRAME_SECONDS,
    HistoryPolicy,
    closed_snapshot,
    history_gaps,
    spread_to_price,
    validate_closed_bars,
)

MAX_HISTORY_BARS = 100_000
DOCTOR_HISTORY_BARS = 2
MAX_TICK_AGE_SECONDS = 120

# ENUM_SYMBOL_TRADE_MODE. Directional modes each permit one entry direction.
ENTRY_DIRECTIONS = {1: ["BUY"], 2: ["SELL"], 4: ["BUY", "SELL"]}


class _Unavailable(Exception):
    """A public reason code with no raw terminal details."""


def _status(status: str, reason: str) -> dict[str, Any]:
    return {
        "status": status,
        "reason_code": reason,
        "action": "WAIT",
        "execution_available": False,
    }


@contextmanager
def _session() -> Iterator[ModuleType]:
    try:
        mt5 = importlib.import_module("MetaTrader5")
    except ImportError as exc:
        raise _Unavailable("MT5_PACKAGE_MISSING") from exc
    if not mt5.initialize():
        raise _Unavailable("MT5_INITIALIZE_FAILED")
    try:
        yield mt5
    finally:
        mt5.shutdown()


def _connected(mt5: ModuleType) -> tuple[Any, Any]:
    terminal, account = mt5.terminal_info(), mt5.account_info()
    if terminal is None or account is None or terminal.connected is not True:
        raise _Unavailable("MT5_DISCONNECTED")
    return terminal, account


def _identity(account: Any) -> tuple[int, str, int]:
    login, server, mode = account.login, account.server, account.trade_mode
    if (
        type(login) is not int
        or login <= 0
        or not isinstance(server, str)
        or not server.strip()
        or type(mode) is not int
        or mode not in (0, 1, 2)
    ):
        raise _Unavailable("MT5_ACCOUNT_INVALID")
    return login, server, mode


def _verify_identity(mt5: ModuleType, expected: tuple[int, str, int]) -> None:
    _, account = _connected(mt5)
    if _identity(account) != expected:
        raise _Unavailable("MT5_ACCOUNT_CHANGED")


def _select_symbol(mt5: ModuleType, symbol: str) -> Any:
    if not mt5.symbol_select(symbol, True):
        raise _Unavailable("SYMBOL_UNAVAILABLE")
    info = mt5.symbol_info(symbol)
    if info is None:
        raise _Unavailable("SYMBOL_DATA_MISSING")
    return info


def _finite(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _account_report(terminal: Any, account: Any, login: int) -> dict[str, Any]:
    if (
        type(account.leverage) is not int
        or account.leverage <= 0
        or not isinstance(account.currency, str)
        or not account.currency.strip()
        or not all(
            _finite(value)
            for value in (account.balance, account.equity, account.margin, account.margin_free)
        )
        or account.margin < 0
        or type(terminal.trade_allowed) is not bool
        or type(account.trade_allowed) is not bool
        or type(account.trade_expert) is not bool
    ):
        raise _Unavailable("MT5_ACCOUNT_INVALID")
    digits = str(login)
    return {
        "account_mask": "***" + digits[-2:] if len(digits) > 2 else "***",
        "server": account.server,
        "account_trade_mode": account.trade_mode,
        "currency": account.currency,
        "balance": account.balance,
        "equity": account.equity,
        "margin": account.margin,
        "margin_free": account.margin_free,
        "leverage": account.leverage,
        "leverage_matches_2000": account.leverage == 2000,
        "terminal_trade_allowed": terminal.trade_allowed,
        "account_trade_allowed": account.trade_allowed,
        "account_expert_allowed": account.trade_expert,
    }


def _symbol_report(info: Any) -> dict[str, Any]:
    metadata = {
        field: getattr(info, field)
        for field in (
            "digits",
            "trade_mode",
            "trade_stops_level",
            "trade_freeze_level",
            "filling_mode",
            "trade_calc_mode",
            "point",
            "trade_tick_size",
            "trade_tick_value",
            "trade_contract_size",
            "volume_min",
            "volume_max",
            "volume_step",
            "margin_initial",
            "margin_maintenance",
        )
    }
    integers = (
        "digits",
        "trade_mode",
        "trade_stops_level",
        "trade_freeze_level",
        "filling_mode",
        "trade_calc_mode",
    )
    positive = (
        "point",
        "trade_tick_size",
        "trade_tick_value",
        "trade_contract_size",
        "volume_min",
        "volume_max",
        "volume_step",
    )
    if (
        any(type(metadata[key]) is not int or metadata[key] < 0 for key in integers)
        or metadata["trade_mode"] > 4
        or any(not _finite(metadata[key]) or metadata[key] <= 0 for key in positive)
        or metadata["volume_min"] > metadata["volume_max"]
        or metadata["volume_step"] > metadata["volume_max"]
        or any(
            not _finite(metadata[key]) or metadata[key] < 0
            for key in ("margin_initial", "margin_maintenance")
        )
        or not isinstance(info.currency_margin, str)
        or not info.currency_margin.strip()
    ):
        raise _Unavailable("SYMBOL_METADATA_INVALID")
    return {
        **metadata,
        "currency_margin": info.currency_margin,
        "entry_directions": ENTRY_DIRECTIONS.get(info.trade_mode, []).copy(),
    }


def _tick_report(tick: Any, point: float, now_utc: float) -> dict[str, Any]:
    if (
        tick is None
        or not all(_finite(value) for value in (tick.bid, tick.ask, tick.time))
        or not 0 < tick.bid <= tick.ask
        or not 0 <= now_utc - tick.time <= MAX_TICK_AGE_SECONDS
    ):
        raise _Unavailable("TICK_INVALID_OR_STALE")
    spread_points = (tick.ask - tick.bid) / point
    if not math.isfinite(spread_points):
        raise _Unavailable("TICK_INVALID_OR_STALE")
    return {"time_utc": tick.time, "bid": tick.bid, "ask": tick.ask, "spread_points": spread_points}


def _bar_open_utc(row: Any) -> int:
    timestamp = row["time"]
    if isinstance(timestamp, bool) or not isinstance(timestamp, Integral):
        raise TypeError("HISTORY_PAYLOAD_INVALID")
    return int(timestamp)


def _bar(row: Any, timestamp: int) -> Bar:
    volume = row["tick_volume"]
    prices = [row[key] for key in ("open", "high", "low", "close", "spread")]
    if (
        isinstance(volume, bool)
        or not isinstance(volume, Integral)
        or any(isinstance(value, bool) or not isinstance(value, Real) for value in prices)
    ):
        raise TypeError("HISTORY_PAYLOAD_INVALID")
    open_price, high, low, close, spread = map(float, prices)
    return Bar(timestamp, open_price, high, low, close, int(volume), spread)


def _history(
    mt5: ModuleType,
    symbol: str,
    timeframe: str,
    count: int,
    point: float,
    policy: HistoryPolicy,
    *,
    decision_utc: int | None = None,
) -> tuple[dict[str, Any], list[Bar]]:
    seconds = TIMEFRAME_SECONDS[timeframe]
    rates = mt5.copy_rates_from_pos(symbol, getattr(mt5, f"TIMEFRAME_{timeframe}"), 1, count)
    now_utc = int(time.time())
    report: dict[str, Any] = {"requested_bars": count, "received_bars": 0, "status": "NOT_READY"}
    try:
        if rates is None:
            return {**report, "reason_code": "HISTORY_UNAVAILABLE"}, []
        report["received_bars"] = len(rates)
        if len(rates) < count:
            return {**report, "reason_code": "HISTORY_INSUFFICIENT"}, []
        if len(rates) > count:
            return {**report, "reason_code": "HISTORY_PAYLOAD_INVALID"}, []
        bars = []
        for row in rates:
            timestamp = _bar_open_utc(row)
            if decision_utc is not None and decision_utc < timestamp + seconds <= now_utc:
                continue
            bars.append(_bar(row, timestamp))
    except (KeyError, TypeError, ValueError, IndexError, OverflowError):
        return {**report, "reason_code": "HISTORY_PAYLOAD_INVALID"}, []
    if not bars:
        return {**report, "reason_code": "WARMUP"}, []
    cutoff = now_utc if decision_utc is None else decision_utc
    try:
        validate_closed_bars(bars, now_utc=cutoff, seconds=seconds, policy=policy, point=point)
    except ValueError as exc:
        return {**report, "reason_code": str(exc)}, []

    last_open = bars[-1].time
    close_age = cutoff - (last_open + seconds)
    gaps = history_gaps(bars, seconds=seconds, policy=policy)
    report.update(
        evaluated_bars=len(bars),
        first_bar_open_utc=bars[0].time,
        last_bar_open_utc=last_open,
        last_bar_close_utc=last_open + seconds,
        last_bar_close_age_seconds=close_age,
        gap_timestamps_utc=[gap.next_bar_open_utc for gap in gaps],
        gaps=[asdict(gap) for gap in gaps],
    )
    if close_age >= seconds:
        return {**report, "reason_code": "DATA_STALE"}, []
    if any(gap.kind == "UNKNOWN" for gap in gaps):
        return {**report, "reason_code": "DATA_GAP_UNEXPLAINED"}, []
    return {**report, "status": "READY", "reason_code": "HISTORY_READY"}, bars


def _common_files_status(terminal: Any) -> str:
    location = getattr(terminal, "commondata_path", None)
    if not isinstance(location, str) or not location:
        return "UNAVAILABLE"
    root = Path(location)
    try:
        return "AVAILABLE" if root.is_absolute() and (root / "Files").is_dir() else "UNAVAILABLE"
    except (OSError, ValueError):
        return "UNAVAILABLE"


@contextmanager
def bridge_session(
    symbol: str, policy: HistoryPolicy
) -> Iterator[tuple[Path, str, str, Callable[[], tuple[Bar, float]]]]:
    """Bind a publication to one connected demo account, directory and closed candle."""
    try:
        with _session() as mt5:
            terminal, account = _connected(mt5)
            identity = _identity(account)
            login, server, mode = identity
            if mode != 0:
                raise _Unavailable("BRIDGE_DEMO_REQUIRED")
            if _common_files_status(terminal) != "AVAILABLE":
                raise _Unavailable("COMMON_FILES_UNAVAILABLE")
            location = terminal.commondata_path
            common = Path(location) / "Files"

            def read_bar() -> tuple[Bar, float]:
                info = _select_symbol(mt5, symbol)
                if not _finite(info.point) or info.point <= 0:
                    raise _Unavailable("SYMBOL_METADATA_INVALID")
                report, bars = _history(mt5, symbol, "M15", 1, info.point, policy)
                current, account = _connected(mt5)
                if _identity(account) != identity or current.commondata_path != location:
                    raise _Unavailable("BRIDGE_TERMINAL_CHANGED")
                if not bars:
                    raise _Unavailable(report["reason_code"])
                return bars[-1], float(info.point)

            yield common, str(login), server, read_bar
    except _Unavailable as exc:
        raise ValueError(str(exc)) from exc


def diagnose(symbol: str, *, policy: HistoryPolicy = DEFAULT_HISTORY_POLICY) -> dict[str, Any]:
    report: dict[str, Any] = {
        "symbol": symbol,
        "connection_status": "NOT_READY",
        "quote_status": "NOT_CHECKED",
        "permission_status": "NOT_CHECKED",
        "history_status": "NOT_CHECKED",
        "common_files_status": "NOT_CHECKED",
        "model_status": "NOT_IMPLEMENTED",
    }
    try:
        with _session() as mt5:
            terminal, account = _connected(mt5)
            report["connection_status"] = "CONNECTED"
            identity = _identity(account)
            report.update(_account_report(terminal, account, identity[0]))
            info = _select_symbol(mt5, symbol)
            report["symbol_properties"] = _symbol_report(info)
            allowed = (
                info.trade_mode in ENTRY_DIRECTIONS
                and terminal.trade_allowed
                and account.trade_allowed
                and account.trade_expert
            )
            report["permission_status"] = "ALLOWED" if allowed else "DENIED"
            report["common_files_status"] = _common_files_status(terminal)

            tick = mt5.symbol_info_tick(symbol)
            now = time.time()
            try:
                report["tick"] = _tick_report(tick, info.point, now)
            except _Unavailable:
                report["quote_status"] = "NOT_READY"
                report["spread_points"] = None
            else:
                report["quote_status"] = "READY"
                report["spread_points"] = report["tick"]["spread_points"]

            history = {}
            series = {}
            decision_utc = None
            for timeframe in TIMEFRAME_SECONDS:
                history[timeframe], series[timeframe] = _history(
                    mt5,
                    symbol,
                    timeframe,
                    DOCTOR_HISTORY_BARS,
                    info.point,
                    policy,
                    decision_utc=decision_utc,
                )
                if timeframe == "M15" and series[timeframe]:
                    decision_utc = series[timeframe][-1].time + TIMEFRAME_SECONDS[timeframe]
            report["history"] = history
            history_ready = all(check["status"] == "READY" for check in history.values())
            report["history_status"] = "READY" if history_ready else "NOT_READY"
            _verify_identity(mt5, identity)
            if info.trade_mode not in ENTRY_DIRECTIONS:
                raise _Unavailable("SYMBOL_TRADE_NOT_ALLOWED")
            if not allowed:
                raise _Unavailable("MT5_TRADE_NOT_ALLOWED")
            if report["quote_status"] != "READY":
                raise _Unavailable("TICK_INVALID_OR_STALE")
            if not history_ready or decision_utc is None:
                raise _Unavailable("HISTORY_NOT_READY")
            try:
                snapshot = closed_snapshot(series, decision_utc=decision_utc, policy=policy)
            except ValueError as exc:
                raise _Unavailable(str(exc)) from exc
            report["closed_snapshot"] = {
                "decision_time_utc": decision_utc,
                "bar_open_times_utc": {timeframe: bar.time for timeframe, bar in snapshot.items()},
            }
            if report["common_files_status"] != "AVAILABLE":
                raise _Unavailable("COMMON_FILES_UNAVAILABLE")
    except _Unavailable as exc:
        if str(exc) in ("MT5_ACCOUNT_CHANGED", "MT5_DISCONNECTED", "MT5_ACCOUNT_INVALID"):
            return {**_status("NOT_READY", str(exc)), "symbol": symbol}
        return {**report, **_status("NOT_READY", str(exc))}
    return {**report, **_status("CONNECTED", "DIAGNOSTICS_ONLY")}


def fetch_history(
    symbol: str,
    timeframe: str,
    count: int,
    *,
    policy: HistoryPolicy = DEFAULT_HISTORY_POLICY,
) -> dict[str, Any]:
    if (
        timeframe not in TIMEFRAME_SECONDS
        or type(count) is not int
        or not 1 <= count <= MAX_HISTORY_BARS
    ):
        return _status("ERROR", "HISTORY_REQUEST_INVALID")
    try:
        with _session() as mt5:
            _, account = _connected(mt5)
            identity = _identity(account)
            info = _select_symbol(mt5, symbol)
            if not _finite(info.point) or info.point <= 0:
                raise _Unavailable("SYMBOL_METADATA_INVALID")
            history, bars = _history(mt5, symbol, timeframe, count, info.point, policy)
            _verify_identity(mt5, identity)
            if not bars:
                return {**_status("NOT_READY", history["reason_code"]), "history": history}
            return {
                **_status("READY", "HISTORY_READY"),
                "source": {"provider": "MetaTrader5", "server": identity[1]},
                "symbol": symbol,
                "timeframe": timeframe,
                "point": info.point,
                "history": history,
                "bars": [
                    {**asdict(bar), "spread_price": spread_to_price(bar.spread, info.point)}
                    for bar in bars
                ],
            }
    except _Unavailable as exc:
        return _status("NOT_READY", str(exc))
