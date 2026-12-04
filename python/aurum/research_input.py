"""Read a local research manifest containing READY history and rules replay."""

import json
from dataclasses import dataclass, fields
from hashlib import sha256
from math import isfinite
from pathlib import Path
from typing import Any

from aurum.contracts import Action, Bar, HistorySeries
from aurum.data_quality import TIMEFRAME_SECONDS

_BAR_KEYS = tuple(field.name for field in fields(Bar))
_COST_KEYS = ("slippage_points_per_side", "commission_round_trip_per_lot", "currency")


@dataclass(frozen=True)
class ResearchInput:
    history: dict[str, HistorySeries]
    as_of_utc: int
    rules: dict[int, Action]
    rules_source: str
    costs: dict[str, Any]
    sha256: str


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("RESEARCH_JSON_DUPLICATE_KEY")
    return values


def research_text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or not value.isprintable():
        raise ValueError("RESEARCH_METADATA_INVALID")
    return value


def parse_history_series(frame: Any, timeframe: str) -> HistorySeries:
    if (frame["status"], frame["timeframe"]) != ("READY", timeframe):
        raise ValueError("RESEARCH_HISTORY_NOT_READY")
    raw_bars = frame["bars"]
    if not isinstance(raw_bars, list) or not raw_bars:
        raise ValueError("RESEARCH_HISTORY_INVALID")
    return HistorySeries(
        research_text(frame["source"]["provider"]),
        research_text(frame["source"]["server"]),
        research_text(frame["symbol"]),
        timeframe,
        frame["point"],
        tuple(Bar(**{key: bar[key] for key in _BAR_KEYS}) for bar in raw_bars),
    )


def _rules(rows: Any) -> dict[int, Action]:
    if not isinstance(rows, list) or not rows:
        raise ValueError("RULES_REPLAY_INVALID")
    decisions = {}
    for row in rows:
        time = row["decision_utc"]
        if type(time) is not int or time in decisions:
            raise ValueError("RULES_REPLAY_INVALID")
        try:
            decisions[time] = Action(row["action"])
        except ValueError as exc:
            raise ValueError("RULES_REPLAY_INVALID") from exc
    return decisions


def _costs(values: Any) -> dict[str, Any]:
    if not isinstance(values, dict) or set(values) != set(_COST_KEYS):
        raise ValueError("RESEARCH_COST_ASSUMPTIONS_INVALID")
    for key in _COST_KEYS[:2]:
        value = values[key]
        if type(value) not in (int, float) or not isfinite(value) or value < 0:
            raise ValueError("RESEARCH_COST_ASSUMPTIONS_INVALID")
    return values | {"currency": research_text(values["currency"]), "spread": "history_points"}


def read_research_json(path: Path) -> tuple[Any, bytes]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ValueError("RESEARCH_INPUT_UNREADABLE") from exc
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object), raw
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("RESEARCH_INPUT_INVALID") from exc


def load_research_document(path: Path) -> tuple[Any, bytes]:
    data, raw = read_research_json(path)
    try:
        if data["schema_version"] != "1.0":
            raise ValueError("RESEARCH_SCHEMA_UNSUPPORTED")
        return data, raw
    except (KeyError, TypeError) as exc:
        raise ValueError("RESEARCH_INPUT_INVALID") from exc


def _history(frames: Any) -> dict[str, HistorySeries]:
    if set(frames) != set(TIMEFRAME_SECONDS):
        raise ValueError("RESEARCH_TIMEFRAMES_INVALID")
    return {
        timeframe: parse_history_series(frames[timeframe], timeframe)
        for timeframe in TIMEFRAME_SECONDS
    }


def load_inference_history(path: Path) -> dict[str, HistorySeries]:
    data, _ = load_research_document(path)
    try:
        return _history(data["history"])
    except (KeyError, TypeError, OverflowError) as exc:
        raise ValueError("RESEARCH_HISTORY_INVALID") from exc


def load_research_input(path: Path) -> ResearchInput:
    data, raw = load_research_document(path)
    try:
        replay = data["rules_replay"]
        history = _history(data["history"])
        primary = history["M15"]
        if (replay["provider"], replay["server"], replay["symbol"]) != (
            primary.provider,
            primary.server,
            primary.symbol,
        ):
            raise ValueError("RULES_REPLAY_SOURCE_MISMATCH")
        return ResearchInput(
            history,
            data["as_of_utc"],
            _rules(replay["actions"]),
            research_text(replay["source"]),
            _costs(data["cost_assumptions"]),
            sha256(raw).hexdigest(),
        )
    except (
        KeyError,
        TypeError,
        OverflowError,
        RecursionError,
    ) as exc:
        raise ValueError("RESEARCH_INPUT_INVALID") from exc
