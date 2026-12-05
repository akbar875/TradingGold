import copy
import json
from hashlib import sha256
from pathlib import Path

import pytest
from test_backtest import manifest as backtest_manifest
from test_train import manifest as research_manifest

from aurum.cli import main
from aurum.config import load_config


def write(path, data):
    payload = json.dumps(data).encode()
    path.write_bytes(payload)
    return {"path": path.name, "sha256": sha256(payload).hexdigest()}


@pytest.fixture
def case(tmp_path, capsys, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("benchmark must not contact MT5")

    for name in ("diagnose", "fetch_history", "bridge_session"):
        monkeypatch.setattr(f"aurum.cli.{name}", forbidden)
    config_path = "config/default.yaml"
    settings = load_config(Path(config_path))
    research = research_manifest()
    research["history"]["M15"] = copy.deepcopy(backtest_manifest()["history"])
    research["history"]["M15"]["bars"] = []
    research["rules_replay"] = {
        "provider": "fixture",
        "server": "synthetic",
        "symbol": "XAUUSD",
        "source": "fixture rules",
        "actions": [],
    }
    folds, windows = [], []
    for index, name in enumerate(("fold_1", "holdout")):
        data = backtest_manifest()
        bars = data["history"]["bars"]
        replay = data["replay"]
        bars += copy.deepcopy(bars[1:])
        replay["decisions"] += copy.deepcopy(replay["decisions"])
        shift = index * 4500
        first_open = bars[0]["time"] + shift
        for i, bar in enumerate(bars):
            bar["time"] = first_open + i * 900
        replay["fold"] = name
        replay["start_utc"] += shift
        replay["end_utc"] += shift + 1800
        replay["model"]["train_max_horizon_end_utc"] += shift
        rows = replay["decisions"]
        for i, row in enumerate(rows):
            decision = replay["start_utc"] + i * 900
            row.update(decision_utc=decision, available_utc=decision, expiry_utc=decision + 900)
        if index == 1:
            rows[0]["ml"] = "WAIT"
        research["history"]["M15"]["bars"].extend(bars)
        research["rules_replay"]["actions"].extend(
            {"decision_utc": row["decision_utc"], "action": row["rules"]} for row in rows
        )
        folds.append(
            {
                "name": name,
                "evaluation_start_utc": replay["start_utc"],
                "evaluation_end_utc": replay["end_utc"],
                "evaluation_bars": len(rows) + 1,
                "train_max_horizon_end_utc": replay["model"]["train_max_horizon_end_utc"],
                "oos_replay": {
                    "model_version": replay["model"]["version"],
                    "decisions": [
                        {
                            "decision_utc": row["decision_utc"],
                            "ml": row["ml"],
                            "ai_status": row["ai_status"],
                        }
                        for row in rows
                    ]
                    + [{"decision_utc": replay["end_utc"], "ml": "WAIT", "ai_status": "INVALID"}],
                },
            }
        )
        variant = copy.deepcopy(data)
        variant["replay"]["strategy_version"] = "fixture-setup-variant"
        variant["replay"]["decisions"][0]["plans"]["BUY"]["zone_high"] = 100.1
        windows.append(
            {
                "replay": write(tmp_path / f"{name}.json", data),
                "context": [
                    {
                        "decision_utc": row["decision_utc"],
                        "as_of_utc": row["decision_utc"],
                        "regime": "TREND_UP" if i % 2 == 0 else "RANGE",
                        "session": "ASIA" if i % 2 == 0 else "LONDON",
                    }
                    for i, row in enumerate(rows)
                ],
                "setup_variants": {"setup-v2": write(tmp_path / f"{name}-variant.json", variant)},
            }
        )
    research["as_of_utc"] = folds[-1]["evaluation_end_utc"]
    research_ref = write(tmp_path / "research.json", research)
    receipt = {
        "status": "EVALUATED",
        "dataset_sha256": research_ref["sha256"],
        "rules_replay_source": research["rules_replay"]["source"],
        "settings_sha256": sha256(
            json.dumps(settings.to_dict(), sort_keys=True).encode()
        ).hexdigest(),
        "report": {
            "report_schema_version": "1.0",
            "provider": "fixture",
            "server": "synthetic",
            "symbol": "XAUUSD",
            "point": 0.1,
            "parameters": {"random_state": 42},
            "as_of_utc": research["as_of_utc"],
            "folds": folds[:-1],
            "holdout": folds[-1],
        },
    }
    scenario = {
        "name": "spread",
        "extra_spread_points": 8,
        "extra_slippage_points": 0,
        "setup_variant": None,
        "regime": None,
        "session": None,
    }
    dataset = {
        "schema_version": "1.0",
        "kind": "aurum-benchmark",
        "research_dataset": research_ref,
        "oos_receipt": write(tmp_path / "oos.json", receipt),
        "context_source": "synthetic closed-bar fixture",
        "session_definitions": {"ASIA": "Fixture Asia UTC", "LONDON": "Fixture London UTC"},
        "scenarios": [
            scenario,
            scenario | {"name": "slip", "extra_spread_points": 0, "extra_slippage_points": 9},
            scenario | {"name": "setup", "extra_spread_points": 0, "setup_variant": "setup-v2"},
            scenario | {"name": "session", "extra_spread_points": 0, "session": "LONDON"},
        ],
        "rolling": {"bars": 2, "step": 1},
        "bootstrap": {"iterations": 200, "block_trades": 2, "seed": 11},
        "windows": {"walk_forward": windows[:-1], "holdout": windows[-1]},
    }

    def run(output="report.json"):
        path = tmp_path / "benchmark.json"
        write(path, dataset)
        code = main(
            [
                "benchmark",
                "--dataset",
                str(path),
                "--config",
                config_path,
                "--output",
                str(tmp_path / output),
            ]
        )
        return code, json.loads(capsys.readouterr().out)

    return dataset, run


def test_benchmark_ablations_stress_slices_and_bootstrap_are_deterministic(case, tmp_path):
    dataset, run = case
    code, result = run()
    assert code == 0, result
    assert result["status"] == "BENCHMARKED"
    assert (result["action"], result["execution_available"]) == ("WAIT", False)
    assert json.loads((tmp_path / "report.json").read_text()) == result
    assert run() == (code, result)
    report = result["report"]
    assert [fold["fold"] for fold in report["walk_forward"]] == ["fold_1"]
    assert report["holdout"]["fold"] == "holdout"
    fold = report["walk_forward"][0]["scenarios"]
    baseline = fold["baseline"]["strategies"]["rules_only"]
    assert baseline["metrics"]["trade_count"] == 4
    assert baseline["metrics"]["net_pl"] == pytest.approx(0.4)
    assert baseline["by_session"]["LONDON"]["trade_count"] == 2
    assert baseline["by_regime"]["TREND_DOWN"]["status"] == "NO_TRADES"
    assert baseline["by_regime"]["TREND_UP"]["net_pl"] == pytest.approx(-3)
    assert len(baseline["rolling"]["windows"]) == 3
    assert baseline["rolling"]["windows"][0]["net_equity_change"] == pytest.approx(0.2)
    assert baseline["bootstrap"]["status"] == "MEASURED"
    assert baseline["bootstrap"]["net_pl"] == pytest.approx({"p05": 0.4, "p50": 0.4, "p95": 0.4})
    assert fold["baseline"]["strategies"]["wait"]["bootstrap"] is None
    assert fold["spread"]["strategies"]["rules_only"]["metrics"]["trade_count"] < 4
    assert fold["slip"]["strategies"]["rules_only"]["metrics"]["trade_count"] < 4
    assert fold["setup"]["strategy_version"] == "fixture-setup-variant"
    assert fold["setup"]["strategies"]["rules_only"]["metrics"]["trade_count"] == 3
    assert fold["session"]["eligible_decision_bars"] == 2
    assert (
        fold["session"]["strategies"]["rules_only"]["reason_counts"]["BENCHMARK_ENTRY_FILTERED"]
        == 2
    )
    final = report["holdout"]["scenarios"]["baseline"]
    assert final["combined_minus_rules_only"]["trade_count"] == -1
    assert final["combined_minus_rules_only"]["net_pl"] == pytest.approx(1.5)
    assert final["strategies"]["rules_plus_ml"]["bootstrap"]["status"] == "INSUFFICIENT_TRADES"
    dataset["rolling"]["bars"] = 10
    assert (
        run()[1]["report"]["walk_forward"][0]["scenarios"]["baseline"]["strategies"]["ml_only"][
            "rolling"
        ]["status"]
        == "INSUFFICIENT_BARS"
    )


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ("hash", "BENCHMARK_INPUT_HASH_MISMATCH"),
        ("ohlc", "BENCHMARK_HISTORY_MISMATCH"),
        ("rules", "BENCHMARK_RULES_MISMATCH"),
        ("ml", "BACKTEST_OOS_DECISION_MISMATCH"),
        ("future_context", "BENCHMARK_RANGE_INVALID"),
        ("variant", "BENCHMARK_SETUP_VARIANT_MISMATCH"),
        ("empty_folds", "BENCHMARK_FOLDS_INVALID"),
        ("output_alias", "BENCHMARK_OUTPUT_IS_INPUT"),
    ],
)
def test_benchmark_rejects_invalid_inputs_without_a_success_report(case, tmp_path, change, reason):
    dataset, run = case
    window = dataset["windows"]["walk_forward"][0]
    output = "report.json"
    if change == "future_context":
        window["context"][0]["as_of_utc"] += 1
    elif change == "empty_folds":
        dataset["windows"]["walk_forward"] = []
    elif change == "output_alias":
        output = dataset["oos_receipt"]["path"]
    else:
        key = "setup-v2" if change == "variant" else "replay"
        files = window["setup_variants"] if change == "variant" else window
        path = tmp_path / files[key]["path"]
        replay = json.loads(path.read_text())
        if change in ("ohlc", "hash"):
            replay["history"]["bars"][1]["low"] = 99.5
        elif change == "rules":
            replay["replay"]["decisions"][0]["rules"] = "WAIT"
        else:
            replay["replay"]["decisions"][0]["ml"] = "WAIT"
        reference = write(path, replay)
        if change != "hash":
            files[key] = reference
    previous = (tmp_path / output).read_bytes() if (tmp_path / output).exists() else None
    code, result = run(output)
    assert code == 1
    assert (result["status"], result["reason_code"]) == ("NOT_READY", reason)
    assert (result["action"], result["execution_available"]) == ("WAIT", False)
    if previous is None:
        assert not (tmp_path / output).exists()
    else:
        assert (tmp_path / output).read_bytes() == previous


def test_benchmark_consumes_an_actual_walk_forward_evaluation(case, tmp_path, capsys):
    dataset, _ = case
    config = tmp_path / "benchmark-config.yaml"
    config.write_text("label_horizon_bars: 2\n", encoding="utf-8")
    research = research_manifest()
    research_path = tmp_path / "actual-research.json"
    dataset["research_dataset"] = write(research_path, research)
    assert (
        main(
            [
                "evaluate",
                "--dataset",
                str(research_path),
                "--config",
                str(config),
                "--include-oos",
                "--folds",
                "2",
                "--validation-bars",
                "36",
                "--holdout-bars",
                "40",
                "--embargo-bars",
                "1",
            ]
        )
        == 0
    )
    receipt = json.loads(capsys.readouterr().out)
    dataset["oos_receipt"] = write(tmp_path / "actual-receipt.json", receipt)
    dataset["scenarios"] = dataset["scenarios"][:1]
    rules = {row["decision_utc"]: row["action"] for row in research["rules_replay"]["actions"]}
    results = []
    for fold in [*receipt["report"]["folds"], receipt["report"]["holdout"]]:
        start, end = fold["evaluation_start_utc"], fold["evaluation_end_utc"]
        data = backtest_manifest()
        history = research["history"]["M15"]
        data["history"] = history | {
            "bars": [bar for bar in history["bars"] if start <= bar["time"] + 900 <= end]
        }
        rows = fold["oos_replay"]["decisions"][:-1]
        data["broker"]["tick_size"] = 0.01
        data["replay"].update(
            provider=history["source"]["provider"],
            server=history["source"]["server"],
            fold=fold["name"],
            start_utc=start,
            end_utc=end,
            model={
                "version": fold["oos_replay"]["model_version"],
                "seed": 42,
                "train_max_horizon_end_utc": fold["train_max_horizon_end_utc"],
            },
            decisions=[
                {
                    "decision_utc": row["decision_utc"],
                    "available_utc": row["decision_utc"],
                    "expiry_utc": row["decision_utc"] + 900,
                    "rules": rules[row["decision_utc"]],
                    "ml": row["ml"],
                    "ai_status": row["ai_status"],
                    "news_status": "CLEAR",
                    "plans": {},
                }
                for row in rows
            ],
        )
        results.append(
            {
                "replay": write(tmp_path / f"actual-{fold['name']}.json", data),
                "setup_variants": {},
                "context": [
                    {
                        "decision_utc": row["decision_utc"],
                        "as_of_utc": row["decision_utc"],
                        "regime": "RANGE",
                        "session": "ASIA",
                    }
                    for row in rows
                ],
            }
        )
    dataset["windows"] = {"walk_forward": results[:-1], "holdout": results[-1]}
    path = tmp_path / "actual-benchmark.json"
    write(path, dataset)
    code = main(["benchmark", "--dataset", str(path), "--config", str(config)])
    result = json.loads(capsys.readouterr().out)
    assert code == 0, result
    assert len(result["report"]["walk_forward"]) == 2
    assert result["report"]["holdout"]["eligible_decision_bars"] == 39
    assert (
        result["report"]["holdout"]["scenarios"]["baseline"]["strategies"]["rules_only"][
            "reason_counts"
        ]["PLAN_UNAVAILABLE"]
        > 0
    )


def test_benchmark_invalid_config_fails_closed(tmp_path, capsys):
    config = tmp_path / "invalid.yaml"
    config.write_text("auto_trade: true\n", encoding="utf-8")
    output = tmp_path / "report.json"
    code = main(
        [
            "benchmark",
            "--dataset",
            str(tmp_path / "benchmark.json"),
            "--config",
            str(config),
            "--output",
            str(output),
        ]
    )
    assert code == 1
    assert json.loads(capsys.readouterr().out) == {
        "mode": "SIGNAL_ONLY",
        "status": "NOT_READY",
        "action": "WAIT",
        "execution_available": False,
        "reason_code": "BENCHMARK_CONFIG_INVALID",
    }
    assert not output.exists()
