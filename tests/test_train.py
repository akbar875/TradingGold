import json
from hashlib import sha256

import pytest

from aurum.cli import main

START = 14400 * 100
HISTORY_BARS = 220


def manifest():
    def bar(time, high=100.5, low=99.5):
        return dict(time=time, open=100, high=high, low=low, close=100, tick_volume=20, spread=3)

    def frame(name, bars):
        return {
            "status": "READY",
            "source": {"provider": "synthetic", "server": "fixture"},
            "symbol": "XAUUSD",
            "point": 0.01,
            "timeframe": name,
            "bars": bars,
        }

    return {
        "schema_version": "1.0",
        "as_of_utc": START + 900 * HISTORY_BARS,
        "history": {
            "M15": frame(
                "M15",
                [
                    bar(
                        START + 900 * index,
                        high=103 if index % 12 == 3 else 100.5,
                        low=97 if index % 12 == 9 else 99.5,
                    )
                    for index in range(HISTORY_BARS)
                ],
            ),
            "H1": frame("H1", [bar(START + index * 3600) for index in range(-60, 55)]),
            "H4": frame("H4", [bar(START + index * 14400) for index in range(-60, 14)]),
        },
        "rules_replay": {
            "source": "synthetic fixture",
            "provider": "synthetic",
            "server": "fixture",
            "symbol": "XAUUSD",
            "actions": [
                {
                    "decision_utc": START + (index + 1) * 900,
                    "action": ("BUY", "SELL", "WAIT")[index % 3],
                }
                for index in range(HISTORY_BARS)
            ],
        },
        "cost_assumptions": {
            "slippage_points_per_side": 0,
            "commission_round_trip_per_lot": 0,
            "currency": "USD",
        },
    }


@pytest.fixture
def run_research(tmp_path, capsys, monkeypatch):
    data_path = tmp_path / "dataset.json"
    config = tmp_path / "config.yaml"
    config.write_text("label_horizon_bars: 2\n", encoding="utf-8")

    def forbid_broker(*args, **kwargs):
        pytest.fail("Offline research reached the MT5 adapter")

    monkeypatch.setattr("aurum.cli.diagnose", forbid_broker)
    monkeypatch.setattr("aurum.cli.fetch_history", forbid_broker)

    def run(data, command="train", *options):
        text = data if isinstance(data, str) else json.dumps(data)
        data_path.write_text(text, encoding="utf-8")
        args = [
            command,
            "--dataset",
            str(data_path),
            "--config",
            str(config),
            "--folds",
            "2",
            "--validation-bars",
            "36",
            "--holdout-bars",
            "40",
            "--embargo-bars",
            "1",
            *options,
        ]
        exit_code = main(args)
        return exit_code, json.loads(capsys.readouterr().out)

    return run


def test_oos_replay_uses_features_even_without_future_labels(run_research, tmp_path, capsys):
    dataset = manifest()
    code, result = run_research(dataset, "evaluate", "--include-oos")
    assert code == 0, result
    report = result["report"]
    holdout = report["holdout"]
    replay = holdout["oos_replay"]
    rows = replay["decisions"]
    assert holdout["train_max_horizon_end_utc"] < rows[0]["decision_utc"]
    assert len(replay["model_version"]) == 64
    assert len(rows) == holdout["evaluation_bars"] == 40
    assert len(rows) > holdout["evaluation_rows"]
    assert rows[-1]["decision_utc"] == dataset["as_of_utc"]
    assert rows[-1]["ai_status"] == "VALID"

    # Change future observations while keeping every split boundary fixed.
    dataset["history"]["M15"]["bars"][-1].update(high=104, low=99.5)
    code, changed = run_research(dataset, "evaluate", "--include-oos")
    assert code == 0, changed
    changed_report = changed["report"]
    assert changed_report["folds"] == report["folds"]
    changed_replay = changed_report["holdout"]["oos_replay"]
    assert changed_replay["model_version"] == replay["model_version"]
    assert changed_replay["decisions"][:-1] == rows[:-1]

    report_path = tmp_path / "oos.json"
    output = tmp_path / "replay.csv"
    command = ["export-signals", "--oos", str(report_path), "--output", str(output)]
    report_path.write_text(json.dumps(result), encoding="utf-8")
    assert main(command) == 0
    metadata = json.loads(capsys.readouterr().out)
    first = output.read_bytes()
    assert metadata["sha256"] == sha256(first).hexdigest()
    assert metadata["model_version"] == replay["model_version"]
    assert metadata["rows"] == len(rows)
    assert main(command) == 0
    assert output.read_bytes() == first


def test_training_report_and_holdout_are_reproducible_and_purged(run_research):
    dataset = manifest()
    exit_code, result = run_research(dataset)
    assert exit_code == 0, result
    assert (result["status"], result["action"], result["execution_available"]) == (
        "EVALUATED",
        "WAIT",
        False,
    )
    assert result["dataset_sha256"] == sha256(json.dumps(dataset).encode()).hexdigest()
    assert run_research(dataset, "evaluate") == (0, result)
    report = result["report"]
    assert report["parameters"]["random_state"] == 42
    assert report["class_order"] == ["BUY", "SELL", "WAIT"]
    assert report["eligible_labeled_rows"] == 155
    assert report["label_balance"]["WAIT"] > 0
    for split in [*report["folds"], report["holdout"]]:
        assert split["train_purged_rows"] == 1
        assert split["train_max_horizon_end_utc"] < split["evaluation_start_utc"]
        assert split["data_coverage"] == split["evaluation_rows"] / split["evaluation_bars"]
        assert split["evaluation_boundary_rows"] == (0 if split["name"] == "holdout" else 2)
        assert set(split["comparisons"]) == {"rules_only", "ml_only", "rules_plus_ml", "wait"}
        for comparison in split["comparisons"].values():
            assert sum(map(sum, comparison["confusion_matrix"])) == split["evaluation_rows"]
        assert split["comparisons"]["wait"]["directional_coverage"] == 0
        assert 0 <= split["comparisons"]["ml_only"]["multiclass_brier"] <= 2

    # Mutate only holdout observations and replay. Development cannot see those labels.
    for bar in dataset["history"]["M15"]["bars"][180:]:
        bar["high"], bar["low"] = 200 - bar["low"], 200 - bar["high"]
    for row in dataset["rules_replay"]["actions"][180:]:
        row["action"] = "WAIT"
    exit_code, mutated = run_research(dataset)
    assert exit_code == 0, mutated
    new_report = mutated["report"]
    assert new_report["parameters"] == report["parameters"]
    assert new_report["folds"] == report["folds"]
    assert new_report["holdout"]["train_label_balance"] == report["holdout"]["train_label_balance"]
    assert new_report["holdout"]["comparisons"] != report["holdout"]["comparisons"]


def test_register_retrain_and_predict_with_real_fitted_forest(tmp_path, capsys, monkeypatch):
    dataset = manifest()
    path = tmp_path / "dataset.json"
    config = tmp_path / "settings.yaml"
    directory = tmp_path / "models"
    now = dataset["as_of_utc"]
    monkeypatch.setattr("aurum.cli.time", lambda: now)
    path.write_text(json.dumps(dataset), encoding="utf-8")
    config.write_text("label_horizon_bars: 2\n", encoding="utf-8")
    arguments = [
        "--registry",
        str(directory),
        "--config",
        str(config),
    ]
    train = [
        "train",
        "--register",
        "--dataset",
        str(path),
        "--folds",
        "2",
        "--validation-bars",
        "36",
        "--holdout-bars",
        "40",
        "--embargo-bars",
        "1",
        *arguments,
    ]
    code = main(train)
    registered = json.loads(capsys.readouterr().out)
    assert code == 0, registered
    assert registered["status"] == "REGISTERED"
    version = registered["model_version"]
    artifact = json.loads((directory / f"{version}.json").read_text(encoding="utf-8"))
    assert sha256((directory / f"{version}.json").read_bytes()).hexdigest() == version
    assert artifact["dataset_sha256"] == sha256(path.read_bytes()).hexdigest()
    holdout = artifact["training_report"]["holdout"]
    assert artifact["train_end_utc"] < holdout["evaluation_start_utc"]

    code = main(["predict", "--history", str(path), "--model-version", version, *arguments])
    predicted = json.loads(capsys.readouterr().out)
    assert code == 0, predicted
    assert predicted["quality_status"] == "VALID"

    # The holdout can change quality evidence, but cannot fit the calibrator.
    for bar in dataset["history"]["M15"]["bars"][180:]:
        bar["high"], bar["low"] = 200 - bar["low"], 200 - bar["high"]
    path.write_text(json.dumps(dataset), encoding="utf-8")
    main(train)
    changed = json.loads(capsys.readouterr().out)
    a, b = registered["calibration"], changed["calibration"]
    assert a["temperature"] == b["temperature"]
    assert a["metrics"]["calibration_brier"] == b["metrics"]["calibration_brier"]
    assert a["metrics"]["calibrated_brier"] != b["metrics"]["calibrated_brier"]
    assert (directory / f"{version}.json").is_file()

    config.write_text("label_horizon_bars: 2\nmodel_min_balanced_accuracy: 1.0\n", encoding="utf-8")
    versions = set(directory.iterdir())
    assert main(train) == 1
    rejected = json.loads(capsys.readouterr().out)
    assert rejected["reason_code"] == "MODEL_QUALITY_REJECTED"
    assert "model_version" not in rejected
    assert set(directory.iterdir()) == versions


@pytest.mark.parametrize(
    "failure", ["missing_rules", "single_class", "wrong_source", "wrong_replay", "duplicate"]
)
def test_invalid_inputs_have_no_metrics_or_success(run_research, failure):
    dataset = manifest()
    if failure == "missing_rules":
        del dataset["rules_replay"]["actions"][110]
        reason = "RULES_REPLAY_INCOMPLETE"
    elif failure == "single_class":
        for bar in dataset["history"]["M15"]["bars"][:108]:
            bar["high"], bar["low"] = 100.5, 99.5
        reason = "TRAIN_CLASSES_INSUFFICIENT"
    elif failure == "wrong_source":
        dataset["history"]["H1"]["source"]["server"] = "other"
        reason = "FEATURE_SOURCE_MISMATCH"
    elif failure == "wrong_replay":
        dataset["rules_replay"]["server"] = "other"
        reason = "RULES_REPLAY_SOURCE_MISMATCH"
    else:
        dataset = '{"schema_version":"1.0","schema_version":"2.0"}'
        reason = "RESEARCH_JSON_DUPLICATE_KEY"
    exit_code, result = run_research(dataset)
    assert exit_code == 1
    assert result["status"] == "NOT_READY"
    assert result["reason_code"].startswith(reason)
    assert "report" not in result
    assert result["action"] == "WAIT" and result["execution_available"] is False
