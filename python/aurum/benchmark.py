"""Compare frozen out-of-sample replay windows with the offline backtest engine."""

import json
import re
from collections import Counter
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
from random import Random
from typing import Any

from aurum.backtest import STRATEGIES, run_backtest
from aurum.backtest_input import BAR_SECONDS, Replay, load_replay, verify_oos_replay
from aurum.config import Settings
from aurum.contracts import Action
from aurum.costs import number
from aurum.research_input import (
    load_research_document,
    load_research_input,
    read_research_json,
    research_text,
)

REGIMES = {"HIGH_VOLATILITY_UNSAFE", "TREND_UP", "TREND_DOWN", "RANGE", "REGIME_UNCLASSIFIED"}
LIMITATIONS = (
    "M15 OHLC simulation with estimated costs and forced liquidation at each fold boundary.",
    "Plans, market context and news are supplied by the caller. Hashes freeze the inputs, "
    "and timestamp checks do not establish how the inputs were generated.",
    "ML-only is diagnostic and can trade only when a directional plan is available. "
    "Backtests use offline OOS predictions, independent of production model gates.",
    "Trade block bootstrap uses historical net cash P/L with fixed realized sizing. "
    "It omits intratrade drawdown and does not forecast future risk.",
)


@dataclass(frozen=True)
class Scenario:
    name: str
    extra_spread_points: int = 0
    extra_slippage_points: float = 0
    setup_variant: str | None = None
    regime: str | None = None
    session: str | None = None


def _fields(raw: Any, *names: str) -> None:
    if not isinstance(raw, dict) or set(raw) != set(names):
        raise ValueError("BENCHMARK_FIELDS_INVALID")


def _label(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value):
        raise ValueError("BENCHMARK_LABEL_INVALID")
    return value


def _integer(value: Any, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("BENCHMARK_RANGE_INVALID")
    return value


def _scenarios(raw: Any, sessions: set[str]) -> list[Scenario]:
    if not isinstance(raw, list) or not raw or len(raw) > 32:
        raise ValueError("BENCHMARK_SCENARIOS_INVALID")
    scenarios = [Scenario("baseline")]
    for item in raw:
        _fields(
            item,
            "name",
            "extra_spread_points",
            "extra_slippage_points",
            "setup_variant",
            "regime",
            "session",
        )
        scenario = Scenario(
            _label(item["name"]),
            _integer(item["extra_spread_points"], 0, 10**6),
            number(item["extra_slippage_points"]),
            _label(item["setup_variant"]) if item["setup_variant"] is not None else None,
            _label(item["regime"]) if item["regime"] is not None else None,
            _label(item["session"]) if item["session"] is not None else None,
        )
        if (
            scenario.name in {other.name for other in scenarios}
            or not 0 <= scenario.extra_slippage_points <= 10**6
            or scenario.regime is not None
            and scenario.regime not in REGIMES
            or scenario.session is not None
            and scenario.session not in sessions
            or scenario == Scenario(scenario.name)
        ):
            raise ValueError("BENCHMARK_SCENARIOS_INVALID")
        scenarios.append(scenario)
    if not any(scenario.extra_spread_points for scenario in scenarios):
        raise ValueError("BENCHMARK_SPREAD_STRESS_REQUIRED")
    return scenarios


def _context(raw: Any, replay: Replay, sessions: set[str]) -> dict[int, dict[str, str]]:
    if not isinstance(raw, list) or len(raw) != len(replay.decisions):
        raise ValueError("BENCHMARK_CONTEXT_COVERAGE_INVALID")
    context = {}
    for item, decision in zip(raw, replay.decisions, strict=True):
        _fields(item, "decision_utc", "as_of_utc", "regime", "session")
        if type(item["decision_utc"]) is not int or item["decision_utc"] != decision.decision_utc:
            raise ValueError("BENCHMARK_CONTEXT_COVERAGE_INVALID")
        _integer(item["as_of_utc"], 1, decision.decision_utc)
        regime, session = _label(item["regime"]), _label(item["session"])
        if regime not in REGIMES or session not in sessions:
            raise ValueError("BENCHMARK_CONTEXT_LABEL_INVALID")
        context[decision.decision_utc] = {"regime": regime, "session": session}
    return context


def _trade_metrics(trades: list[dict[str, Any]]) -> dict[str, Any]:
    cash = [trade["net_pl"] for trade in trades]
    gains = sum(max(0, value) for value in cash)
    losses = sum(max(0, -value) for value in cash)
    return {
        "status": "MEASURED" if cash else "NO_TRADES",
        "trade_count": len(cash),
        "net_pl": sum(cash),
        "profit_factor": gains / losses if losses else None,
        "expectancy_r": sum(trade["r_multiple"] for trade in trades) / len(cash) if cash else None,
    }


def _rolling(equity: list[dict[str, Any]], width: int, step: int) -> list[dict[str, Any]]:
    output = []
    for start in range(0, len(equity) - width, step):
        window = equity[start : start + width + 1]
        initial = peak = window[0]["equity"]
        max_drawdown = 0.0
        for point in window[1:]:
            peak = max(peak, point["equity"])
            max_drawdown = max(max_drawdown, peak - point["equity"])
        output.append(
            {
                "start_utc": window[0]["time_utc"],
                "end_utc": window[-1]["time_utc"],
                "net_equity_change": window[-1]["equity"] - initial,
                "max_drawdown": max_drawdown,
            }
        )
    return output


def _bootstrap(
    trades: list[dict[str, Any]], iterations: int, block: int, seed: int
) -> dict[str, Any]:
    cash = [trade["net_pl"] for trade in trades]
    count = len(cash)
    if count < 2 * block:
        return {"status": "INSUFFICIENT_TRADES", "trade_count": count}
    rng = Random(seed)
    profits, drawdowns = [], []
    for _ in range(iterations):
        balance = peak = drawdown = 0.0
        for offset in range(0, count, block):
            start = rng.randrange(count - block + 1)
            for value in cash[start : start + min(block, count - offset)]:
                balance += value
                peak = max(peak, balance)
                drawdown = max(drawdown, peak - balance)
        profits.append(balance)
        drawdowns.append(drawdown)
    profits.sort()
    drawdowns.sort()
    indices = [(iterations - 1) * percent // 100 for percent in (5, 50, 95)]
    return {
        "status": "MEASURED",
        "trade_count": count,
        "net_pl": dict(zip(("p05", "p50", "p95"), (profits[i] for i in indices), strict=True)),
        "closed_trade_drawdown": dict(
            zip(("p05", "p50", "p95"), (drawdowns[i] for i in indices), strict=True)
        ),
        "negative_path_fraction": sum(value < 0 for value in profits) / iterations,
    }


def _arm_report(
    run: dict[str, Any],
    context: dict[int, dict[str, str]],
    sessions: set[str],
    rolling: tuple[int, int],
    bootstrap: tuple[int, int, int] | None,
) -> dict[str, Any]:
    trades = run["trades"]
    slices = {}
    for dimension, labels in (("regime", REGIMES), ("session", sessions)):
        grouped: dict[str, list[dict[str, Any]]] = {label: [] for label in sorted(labels)}
        opportunities = Counter(row[dimension] for row in context.values())
        for trade in trades:
            grouped[context[trade["decision_utc"]][dimension]].append(trade)
        slices[dimension] = {
            label: _trade_metrics(rows) | {"decision_bars": opportunities[label]}
            for label, rows in grouped.items()
        }
    windows = _rolling(run["equity"], *rolling)
    return {
        "metrics": run["metrics"],
        "reason_counts": dict(Counter(row["reason_code"] for row in run["decisions"])),
        "by_regime": slices["regime"],
        "by_session": slices["session"],
        "rolling": {"status": "MEASURED" if windows else "INSUFFICIENT_BARS", "windows": windows},
        "bootstrap": _bootstrap(trades, *bootstrap) if bootstrap is not None else None,
    }


def _scenario_report(
    replay: Replay,
    settings: Settings,
    scenario: Scenario,
    context: dict[int, dict[str, str]],
    sessions: set[str],
    rolling: tuple[int, int],
    bootstrap: tuple[int, int, int],
) -> dict[str, Any]:
    entry_times = None
    if scenario.regime is not None or scenario.session is not None:
        entry_times = {
            timestamp
            for timestamp, row in context.items()
            if (scenario.regime is None or scenario.regime == row["regime"])
            and (scenario.session is None or scenario.session == row["session"])
        }
    costs = replace(
        replay.costs,
        slippage_points_per_side=replay.costs.slippage_points_per_side
        + scenario.extra_slippage_points,
    )
    report = run_backtest(
        replace(replay, costs=costs),
        settings,
        extra_spread_points=scenario.extra_spread_points,
        entry_times=entry_times,
    )
    arms = {
        name: _arm_report(
            report["strategies"][name],
            context,
            sessions,
            rolling,
            bootstrap if scenario.name == "baseline" and name != "wait" else None,
        )
        for name in STRATEGIES
    }
    combined, rules = (arms[arm]["metrics"] for arm in ("rules_plus_ml", "rules_only"))
    return {
        "strategy_version": replay.strategy_version,
        "eligible_decision_bars": len(context) if entry_times is None else len(entry_times),
        "coverage": {
            "ai_valid_bars": sum(row.ai_status == "VALID" for row in replay.decisions),
            "ml_directional_bars": sum(row.ml != "WAIT" for row in replay.decisions),
            "ml_directional_plan_bars": sum(row.ml in row.plans for row in replay.decisions),
        },
        "strategies": arms,
        "combined_minus_rules_only": {
            key: combined[key] - rules[key]
            if combined[key] is not None and rules[key] is not None
            else None
            for key in (
                "net_pl",
                "max_drawdown",
                "expectancy_r",
                "trade_count",
                "exposure_bar_fraction",
            )
        },
    }


class Inputs:
    """Resolve manifest-relative files and verify the exact bytes consumed."""

    def __init__(self, manifest: Path) -> None:
        self.root = manifest.parent
        self.paths = {manifest.resolve()}

    def resolve(self, raw: Any) -> tuple[Path, str]:
        _fields(raw, "path", "sha256")
        path = (self.root / research_text(raw["path"])).resolve()
        expected = raw["sha256"]
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError("BENCHMARK_HASH_INVALID")
        self.paths.add(path)
        return path, expected

    def replay(self, raw: Any, settings: Settings) -> tuple[Replay, str]:
        path, expected = self.resolve(raw)
        replay, payload = load_replay(path, settings)
        _check_hash(expected, sha256(payload).hexdigest())
        return replay, expected


def _check_hash(expected: str, actual: str) -> None:
    if actual != expected:
        raise ValueError("BENCHMARK_INPUT_HASH_MISMATCH")


def _setup_variant(baseline: Replay, variant: Replay) -> None:
    if (
        variant.strategy_version == baseline.strategy_version
        or replace(
            variant,
            decisions=baseline.decisions,
            settings_source=baseline.settings_source,
            strategy_version=baseline.strategy_version,
        )
        != baseline
        or len(variant.decisions) != len(baseline.decisions)
        or any(
            replace(candidate, rules=original.rules, plans=original.plans) != original
            for candidate, original in zip(variant.decisions, baseline.decisions, strict=True)
        )
    ):
        raise ValueError("BENCHMARK_SETUP_VARIANT_MISMATCH")


def _folds(receipt: Any, manifest_folds: Any) -> list[dict[str, Any]]:
    _fields(manifest_folds, "walk_forward", "holdout")
    validation = receipt["folds"]
    holdout = receipt["holdout"]
    if (
        not isinstance(validation, list)
        or not validation
        or holdout["name"] != "holdout"
        or any(fold["name"] != f"fold_{index}" for index, fold in enumerate(validation, 1))
        or not isinstance(manifest_folds["walk_forward"], list)
        or len(manifest_folds["walk_forward"]) != len(validation)
    ):
        raise ValueError("BENCHMARK_FOLDS_INVALID")
    folds: list[dict[str, Any]] = [*validation, holdout]
    for fold in folds:
        _integer(fold["evaluation_start_utc"], 1, 10**12)
        _integer(fold["evaluation_end_utc"], fold["evaluation_start_utc"] + BAR_SECONDS, 10**12)
    if any(a["evaluation_end_utc"] >= b["evaluation_start_utc"] for a, b in pairwise(folds)):
        raise ValueError("BENCHMARK_FOLDS_OVERLAP")
    return folds


def run_benchmark(
    manifest: Path, settings: Settings, output: Path | None, config: Path
) -> dict[str, Any]:
    try:
        return _run_benchmark(manifest, settings, output, config)
    except (AttributeError, KeyError, TypeError, RecursionError) as exc:
        raise ValueError("BENCHMARK_INPUT_INVALID") from exc


def _run_benchmark(
    manifest: Path, settings: Settings, output: Path | None, config: Path
) -> dict[str, Any]:
    raw, payload = load_research_document(manifest)
    _fields(
        raw,
        "schema_version",
        "kind",
        "research_dataset",
        "oos_receipt",
        "context_source",
        "session_definitions",
        "scenarios",
        "rolling",
        "bootstrap",
        "windows",
    )
    if raw["kind"] != "aurum-benchmark":
        raise ValueError("BENCHMARK_KIND_INVALID")
    inputs = Inputs(manifest)
    research_path, research_sha = inputs.resolve(raw["research_dataset"])
    receipt_path, receipt_sha = inputs.resolve(raw["oos_receipt"])
    research = load_research_input(research_path)
    _check_hash(research_sha, research.sha256)
    receipt, receipt_payload = read_research_json(receipt_path)
    _check_hash(receipt_sha, sha256(receipt_payload).hexdigest())
    settings_sha = sha256(
        json.dumps(settings.to_dict(), sort_keys=True).encode("utf-8")
    ).hexdigest()
    if (
        receipt["dataset_sha256"] != research_sha
        or receipt["settings_sha256"] != settings_sha
        or receipt["report"]["as_of_utc"] != research.as_of_utc
        or receipt["rules_replay_source"] != research.rules_source
    ):
        raise ValueError("BENCHMARK_RECEIPT_PROVENANCE_MISMATCH")
    source = research_text(raw["context_source"])
    sessions = {
        _label(key): research_text(value) for key, value in raw["session_definitions"].items()
    }
    if not 1 <= len(sessions) <= 32:
        raise ValueError("BENCHMARK_SESSIONS_INVALID")
    scenarios = _scenarios(raw["scenarios"], set(sessions))
    variant_names = {scenario.setup_variant for scenario in scenarios if scenario.setup_variant}
    _fields(raw["rolling"], "bars", "step")
    rolling = (
        _integer(raw["rolling"]["bars"], 1, 10_000),
        _integer(raw["rolling"]["step"], 1, 10_000),
    )
    _fields(raw["bootstrap"], "iterations", "block_trades", "seed")
    bootstrap = (
        _integer(raw["bootstrap"]["iterations"], 100, 10_000),
        _integer(raw["bootstrap"]["block_trades"], 2, 1000),
        _integer(raw["bootstrap"]["seed"], 0, 2**32 - 1),
    )
    folds = _folds(receipt["report"], raw["windows"])
    windows = [*raw["windows"]["walk_forward"], raw["windows"]["holdout"]]
    history = research.history["M15"]
    bar_by_time = {bar.time: bar for bar in history.bars}
    if len(bar_by_time) != len(history.bars):
        raise ValueError("BENCHMARK_RESEARCH_HISTORY_INVALID")
    results = []
    for fold, window in zip(folds, windows, strict=True):
        _fields(window, "replay", "context", "setup_variants")
        replay, replay_sha = inputs.replay(window["replay"], settings)
        if (replay.fold, replay.start_utc, replay.end_utc) != (
            fold["name"],
            fold["evaluation_start_utc"],
            fold["evaluation_end_utc"],
        ):
            raise ValueError("BENCHMARK_WINDOW_MISMATCH")
        research_times = [
            bar.time + BAR_SECONDS
            for bar in history.bars
            if replay.start_utc <= bar.time + BAR_SECONDS <= replay.end_utc
        ]
        expected_times = [row.decision_utc for row in replay.decisions] + [replay.end_utc]
        if (
            research_times != expected_times
            or replace(replay.history, bars=history.bars) != history
            or any(bar != bar_by_time.get(bar.time) for bar in replay.history.bars)
        ):
            raise ValueError("BENCHMARK_HISTORY_MISMATCH")
        if any(research.rules.get(row.decision_utc) != row.rules for row in replay.decisions):
            raise ValueError("BENCHMARK_RULES_MISMATCH")
        predictions = fold["oos_replay"]["decisions"]
        if (
            [row["decision_utc"] for row in predictions] != expected_times
            or fold["evaluation_bars"] != len(expected_times)
            or not any(row.ai_status == "VALID" for row in replay.decisions)
            or predictions[-1]["ai_status"] not in ("VALID", "INVALID")
            or predictions[-1]["ml"] not in tuple(Action)
            or predictions[-1]["ai_status"] == "INVALID"
            and predictions[-1]["ml"] != Action.WAIT
        ):
            raise ValueError("BENCHMARK_OOS_COVERAGE_INVALID")
        _check_hash(receipt_sha, verify_oos_replay(receipt_path, replay))
        context = _context(window["context"], replay, set(sessions))
        if (
            not isinstance(window["setup_variants"], dict)
            or set(window["setup_variants"]) != variant_names
        ):
            raise ValueError("BENCHMARK_SETUP_VARIANTS_INVALID")
        variants = {}
        for name, reference in window["setup_variants"].items():
            variant, variant_sha = inputs.replay(reference, settings)
            _setup_variant(replay, variant)
            variants[name] = (variant, variant_sha)
        if len(replay.decisions) * bootstrap[0] > 20_000_000:
            raise ValueError("BENCHMARK_BOOTSTRAP_BUDGET_EXCEEDED")
        results.append(
            {
                "fold": replay.fold,
                "start_utc": replay.start_utc,
                "end_utc_exclusive_for_entry": replay.end_utc,
                "eligible_decision_bars": len(replay.decisions),
                "model_version": replay.model_version,
                "train_max_horizon_end_utc": replay.train_max_horizon_end_utc,
                "research_replay_sha256": replay_sha,
                "setup_variant_sha256": {name: value[1] for name, value in variants.items()},
                "broker": asdict(replay.broker),
                "baseline_costs": asdict(replay.costs),
                "initial_equity": replay.initial_equity,
                "scenarios": {
                    scenario.name: _scenario_report(
                        variants[scenario.setup_variant][0] if scenario.setup_variant else replay,
                        settings,
                        scenario,
                        context,
                        set(sessions),
                        rolling,
                        bootstrap,
                    )
                    for scenario in scenarios
                },
            }
        )
    if output is not None and output.resolve() in inputs.paths | {config.resolve()}:
        raise ValueError("BENCHMARK_OUTPUT_IS_INPUT")
    return {
        "report_schema_version": "1.0",
        "manifest_sha256": sha256(payload).hexdigest(),
        "research_dataset_sha256": research_sha,
        "oos_receipt_sha256": receipt_sha,
        "settings_sha256": settings_sha,
        "symbol": settings.symbol,
        "require_ai": settings.require_ai,
        "require_news_filter": settings.require_news_filter,
        "context_source": source,
        "session_definitions": sessions,
        "scenario_definitions": [asdict(scenario) for scenario in scenarios],
        "rolling": raw["rolling"],
        "bootstrap": raw["bootstrap"],
        "walk_forward": results[:-1],
        "holdout": results[-1],
        "limitations": LIMITATIONS,
    }
