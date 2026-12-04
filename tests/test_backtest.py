import copy
import json
from hashlib import sha256

import pytest

from aurum.cli import main

BASE = 900_000
START = BASE + 900


def manifest():
    def candle(index, low, high, close=100):
        return {
            "time": BASE + 900 * index,
            "open": 100,
            "low": low,
            "high": high,
            "close": close,
            "tick_volume": 8,
            "spread": 2,
        }

    def row(index, action, plans):
        time = START + 900 * index
        return {
            "decision_utc": time,
            "available_utc": time,
            "expiry_utc": time + 900,
            "rules": action,
            "ml": action,
            "news_status": "CLEAR",
            "ai_status": "VALID",
            "plans": plans,
        }

    buy = {"zone_low": 99.5, "zone_high": 100.6, "stop": 99, "target": 102, "lots": 0.01}
    sell = {"zone_low": 99.5, "zone_high": 100.6, "stop": 101, "target": 98, "lots": 0.01}
    return {
        "kind": "aurum-backtest",
        "schema_version": "1.0",
        "timezone": "UTC",
        "initial_equity": 1000,
        "history": {
            "status": "READY",
            "source": {"provider": "fixture", "server": "synthetic"},
            "symbol": "XAUUSD",
            "timeframe": "M15",
            "point": 0.1,
            "bars": [candle(0, 98, 103), candle(1, 98, 103), candle(2, 97.7, 100.2)],
        },
        "replay": {
            "source": "fixture plans",
            "provider": "fixture",
            "server": "synthetic",
            "symbol": "XAUUSD",
            "strategy_version": "fixture-v1",
            "fold": "holdout",
            "start_utc": START,
            "end_utc": START + 1800,
            "model": {"version": "fixture-rf", "seed": 42, "train_max_horizon_end_utc": START - 1},
            "decisions": [row(0, "BUY", {"BUY": buy}), row(1, "SELL", {"SELL": sell})],
        },
        "broker": {
            "source": "fixture settings",
            "currency": "USD",
            "tick_size": 0.1,
            "contract_size": 100,
            "stops_points": 2,
            "freeze_points": 0,
            "min_lot": 0.01,
            "max_lot": 0.05,
            "lot_step": 0.01,
            "leverage": 2000,
            "margin_rate": 1,
        },
        "costs": {
            "spread_points": 2,
            "slippage_points_per_side": 1,
            "commission_round_trip_per_lot": 10,
            "swap_events": [],
        },
    }


@pytest.fixture
def run(tmp_path, capsys, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("backtest must not contact MT5")

    monkeypatch.setattr("aurum.cli.diagnose", forbidden)
    monkeypatch.setattr("aurum.cli.fetch_history", forbidden)
    monkeypatch.setattr("aurum.cli.bridge_session", forbidden)

    def execute(dataset, *options):
        path = tmp_path / "dataset.json"
        path.write_text(json.dumps(dataset), encoding="utf-8")
        code = main(["backtest", "--dataset", str(path), *options])
        output = capsys.readouterr().out
        return code, json.loads(output), path

    return execute


def test_costs_stop_first_sell_and_metrics_are_reconciled(run, tmp_path):
    output = tmp_path / "report.json"
    code, result, source = run(manifest(), "--output", str(output))
    assert code == 0
    assert result["status"] == "BACKTESTED"
    assert (result["action"], result["execution_available"]) == ("WAIT", False)
    assert json.loads(output.read_text(encoding="utf-8")) == result
    assert result["dataset_sha256"] == sha256(source.read_bytes()).hexdigest()
    assert run(manifest())[1] == result
    strategies = result["report"]["strategies"]
    arm = strategies["rules_plus_ml"]
    buy, sell = arm["trades"]
    assert buy["entry_utc"] == START
    assert buy["exit_observed_utc"] == START + 900
    assert buy["reason_code"] == "AMBIGUOUS_STOP_FIRST"
    assert buy["entry"] == pytest.approx(100.3)
    assert buy["exit"] == pytest.approx(98.9)
    assert buy["spread_cost"] == pytest.approx(0.2)
    assert buy["slippage_cost"] == pytest.approx(0.2)
    assert buy["commission"] == pytest.approx(0.1)
    assert buy["net_pl"] == pytest.approx(-1.5)
    assert buy["r_multiple"] == pytest.approx(-1)
    assert sell["reason_code"] == "TARGET"
    assert sell["exit"] == pytest.approx(98.1)
    assert sell["net_pl"] == pytest.approx(1.7)
    metrics = arm["metrics"]
    assert metrics["net_pl"] == pytest.approx(0.2)
    assert metrics["max_drawdown"] == pytest.approx(1.5)
    assert metrics["profit_factor"] == pytest.approx(1.7 / 1.5)
    assert metrics["expectancy_r"] == pytest.approx((buy["r_multiple"] + sell["r_multiple"]) / 2)
    assert metrics["exposure_bar_fraction"] == 1
    assert strategies["wait"]["metrics"]["profit_factor"] is None
    assert strategies["wait"]["trades"] == []


def test_open_fill_does_not_use_current_spread_or_future_candles(run):
    dataset = manifest()
    dataset["costs"]["spread_points"] = None
    initial = run(dataset)[1]["report"]["strategies"]["rules_only"]
    changed = copy.deepcopy(dataset)
    changed["history"]["bars"][1]["spread"] = 5
    changed["history"]["bars"][2]["open"] = 99.9
    other = run(changed)[1]["report"]["strategies"]["rules_only"]
    assert initial["trades"][0] == other["trades"][0]
    assert initial["decisions"][0] == other["decisions"][0]


def test_oos_receipt_must_match_every_replayed_decision(run, tmp_path):
    dataset = manifest()
    report = {
        "status": "EVALUATED",
        "report": {
            "report_schema_version": "1.0",
            "provider": "fixture",
            "server": "synthetic",
            "symbol": "XAUUSD",
            "point": 0.1,
            "parameters": {"random_state": 42},
            "folds": [],
            "holdout": {
                "name": "holdout",
                "evaluation_start_utc": START,
                "evaluation_end_utc": START + 1800,
                "train_max_horizon_end_utc": START - 1,
                "oos_replay": {
                    "model_version": "fixture-rf",
                    "decisions": dataset["replay"]["decisions"],
                },
            },
        },
    }
    path = tmp_path / "evaluation.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    code, result, _ = run(dataset, "--oos", str(path))
    assert code == 0, result
    assert result["oos_report_sha256"] == sha256(path.read_bytes()).hexdigest()
    dataset["replay"]["decisions"][0]["ml"] = "WAIT"
    code, result, _ = run(dataset, "--oos", str(path))
    assert code == 1
    assert result["reason_code"] == "BACKTEST_OOS_DECISION_MISMATCH"


def test_swap_realized_at_scheduled_gap_before_stop_fill(run, tmp_path):
    dataset = manifest()
    previous_close = START + 900
    reopening = previous_close + 900
    bars = dataset["history"]["bars"]
    bars[1].update(low=99.4, high=101)
    bars[2].update(time=reopening, open=98, high=98.5, low=97.7, close=98)
    dataset["replay"]["end_utc"] = reopening + 900
    dataset["costs"]["swap_events"] = [
        {"time_utc": START, "buy_per_lot": -90, "sell_per_lot": 0},
        {"time_utc": previous_close, "buy_per_lot": -40, "sell_per_lot": 0},
        {"time_utc": reopening, "buy_per_lot": -10, "sell_per_lot": 0},
    ]
    config = tmp_path / "closure.yaml"
    config.write_text(
        f"history_session_closures_utc: [[{previous_close}, {reopening}]]\n", encoding="utf-8"
    )
    code, result, _ = run(dataset, "--config", str(config))
    assert code == 0, result
    arm = result["report"]["strategies"]["rules_only"]
    (trade,) = arm["trades"]
    assert trade["reason_code"] == "STOP_GAP"
    assert trade["exit_observed_utc"] == reopening
    assert trade["exit"] == pytest.approx(97.9)
    assert trade["swap"] == pytest.approx(-0.5)
    assert trade["net_pl"] == pytest.approx(-3)
    assert arm["decisions"][1]["reason_code"] == "POSITION_OPEN"
    assert arm["equity"][1]["equity"] == pytest.approx(999.5)


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("available_utc", START + 1, "NO_OPEN_QUOTE_AFTER_SIGNAL"),
        ("news_status", "UNKNOWN", "NEWS_UNKNOWN"),
        ("news_status", "BLOCKED", "NEWS_BLOCKED"),
        ("plans", {}, "PLAN_UNAVAILABLE"),
    ],
)
def test_entry_rejections_are_journaled(run, field, value, reason):
    dataset = manifest()
    dataset["replay"]["decisions"][0][field] = value
    code, result, _ = run(dataset)
    assert code == 0
    arm = result["report"]["strategies"]["rules_only"]
    assert arm["decisions"][0]["reason_code"] == reason
    assert all(trade["decision_utc"] != START for trade in arm["trades"])


def test_required_invalid_ai_blocks_even_rules_baseline(run, tmp_path):
    dataset = manifest()
    dataset["replay"]["decisions"][0].update(ai_status="INVALID", ml="WAIT")
    config = tmp_path / "required.yaml"
    config.write_text("require_ai: true\n", encoding="utf-8")
    code, result, _ = run(dataset, "--config", str(config))
    assert code == 0
    arm = result["report"]["strategies"]["rules_only"]
    assert arm["decisions"][0]["reason_code"] == "AI_INVALID"


@pytest.mark.parametrize(
    ("area", "field", "value", "reason"),
    [
        ("broker", "lot_step", 0.02, "BROKER_VOLUME_INVALID"),
        ("broker", "stops_points", 11, "BROKER_STOP_INVALID"),
        ("broker", "freeze_points", 10, "BROKER_STOP_INVALID"),
        ("broker", "margin_rate", 100_000, "MARGIN_INSUFFICIENT"),
        ("broker", "leverage", 100, "BROKER_LEVERAGE_INVALID"),
        ("costs", "commission_round_trip_per_lot", 400, "RISK_BUDGET_EXCEEDED"),
    ],
)
def test_broker_checks_use_fill_and_cash_assumptions(run, area, field, value, reason):
    dataset = manifest()
    if field == "lot_step":
        dataset["replay"]["decisions"][0]["plans"]["BUY"]["lots"] = 0.02
    dataset[area][field] = value
    code, result, _ = run(dataset)
    assert code == 0
    assert result["report"]["strategies"]["rules_only"]["decisions"][0]["reason_code"] == reason


@pytest.mark.parametrize("failure", ["oos", "coverage", "spread", "gap", "source", "lookahead"])
def test_invalid_replay_produces_no_report(run, tmp_path, failure):
    dataset = manifest()
    replay = dataset["replay"]
    bars = dataset["history"]["bars"]
    if failure == "oos":
        replay["model"]["train_max_horizon_end_utc"] = START
    elif failure == "coverage":
        replay["decisions"].pop()
    elif failure == "spread":
        bars[0]["spread"] = 0
        dataset["costs"]["spread_points"] = None
    elif failure == "gap":
        bars.pop(1)
    elif failure == "source":
        replay["symbol"] = "OTHER"
    else:
        replay["decisions"][0]["available_utc"] = START - 1
    output = tmp_path / "report.json"
    code, result, _ = run(dataset, "--output", str(output))
    assert code == 1
    assert result["status"] == "NOT_READY"
    assert "report" not in result
    assert not output.exists()
