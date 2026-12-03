import json
from hashlib import sha256

import pytest
from test_train import manifest

from aurum.cli import main
from aurum.config import Settings
from aurum.features import FEATURE_COLUMNS
from aurum.model_quality import CLASSES, calibrate
from aurum.model_registry import (
    canonical,
    export_forest,
    feature_hash,
    forest_probabilities,
    publish_model,
    training_config_hash,
)


@pytest.fixture
def inference(tmp_path, monkeypatch, capsys):
    dataset = manifest()
    now = dataset["as_of_utc"]
    history = tmp_path / "history.json"
    config = tmp_path / "config.yaml"
    config.write_text("require_ai: true\n", encoding="utf-8")
    models = tmp_path / "models"
    monkeypatch.setattr("aurum.cli.time", lambda: now)
    artifact = {
        "artifact_schema": "1.0",
        "feature_schema_sha256": feature_hash(),
        "class_order": list(CLASSES),
        "source": ["synthetic", "fixture", "XAUUSD", "M15", 0.01],
        "dataset_sha256": "0" * 64,
        "settings_sha256": "1" * 64,
        "training_config_sha256": training_config_hash(Settings()),
        "train_start_utc": now - 10_000,
        "train_end_utc": now - 5000,
        "data_end_utc": now - 900,
        "generated_utc": now - 1,
        "expires_utc": now + 10,
        "drift_reference": [[0, 1e6] for _ in FEATURE_COLUMNS],
        "forest": [[[0.6, 0.3, 0.1]]],
        "temperature": 0.75,
        "metrics": {
            "support": {action: 5 for action in CLASSES},
            "calibration_support": {action: 5 for action in CLASSES},
            "balanced_accuracy": 0.7,
            "data_coverage": 0.8,
            "prior_brier": 0.67,
            "raw_brier": 0.4,
            "calibrated_brier": 0.39,
        },
    }

    def run(version=None, with_history=True):
        args = ["predict", "--registry", str(models), "--config", str(config), "--once"]
        if with_history:
            history.write_text(json.dumps(dataset), encoding="utf-8")
            args += ["--history", str(history)]
        if version is not None:
            args += ["--model-version", version]
        code = main(args)
        return code, json.loads(capsys.readouterr().out)

    return run, dataset, models, artifact


def test_explicit_versions_can_be_reselected(inference):
    run, data, models, artifact = inference
    version = publish_model(models, artifact)
    assert publish_model(models, artifact) == version
    replacement = publish_model(models, artifact | {"forest": [[[0.1, 0.8, 0.1]]]})
    code, prediction = run(version)
    assert code == 0, prediction
    assert prediction["quality_status"] == "VALID"
    assert prediction["execution_available"] is False
    assert prediction["action"] == "BUY"
    assert prediction["model_version"] == version
    assert prediction["bar_open_time_utc"] == data["as_of_utc"] - 900
    assert prediction["expiry_utc"] == artifact["expires_utc"]
    probabilities = [prediction[f"p_{action.lower()}"] for action in CLASSES]
    assert probabilities == pytest.approx(calibrate([0.6, 0.3, 0.1], 0.75))
    assert sum(probabilities) == pytest.approx(1)
    assert run(replacement)[1]["action"] == "SELL"
    assert run(version) == (code, prediction)


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("no_history", "MODEL_HISTORY_REQUIRED"),
        ("missing", "MODEL_MISSING"),
        ("bad_version", "MODEL_VERSION_INVALID"),
        ("corrupt", "MODEL_INTEGRITY_INVALID"),
        ("feature_schema", "MODEL_FEATURE_SCHEMA_MISMATCH"),
        ("schema", "MODEL_SCHEMA_UNSUPPORTED"),
        ("metadata", "MODEL_METADATA_INVALID"),
        ("tree", "MODEL_TREE_INVALID"),
        ("probability", "MODEL_PROBABILITIES_INVALID"),
        ("old", "MODEL_EXPIRED"),
        ("future", "MODEL_GENERATED_IN_FUTURE"),
        ("config", "MODEL_TRAINING_CONFIG_MISMATCH"),
        ("source", "MODEL_SOURCE_MISMATCH"),
        ("quality", "MODEL_QUALITY_REJECTED"),
        ("metrics", "MODEL_METRICS_INVALID"),
        ("stale", "MODEL_BAR_STALE"),
        ("invalid_feature", "MODEL_FEATURES_UNAVAILABLE"),
        ("drift", "MODEL_DRIFT_DETECTED"),
        ("drift_history", "MODEL_DRIFT_HISTORY_INSUFFICIENT"),
    ],
)
def test_fail_closed_paths_never_emit_confidence(inference, case, reason):
    run, data, models, artifact = inference
    now = data["as_of_utc"]
    if case == "feature_schema":
        artifact["feature_schema_sha256"] = "c" * 64
    elif case == "schema":
        artifact["artifact_schema"] = "9.0"
    elif case == "metadata":
        del artifact["dataset_sha256"]
    elif case == "tree":
        artifact["forest"] = [[[0, 1, 0, 0]]]
    elif case == "probability":
        artifact["forest"] = [[[1, 1, 1]]]
    elif case == "old":
        artifact.update(generated_utc=now - 2, expires_utc=now)
    elif case == "future":
        artifact["generated_utc"] = now + 1
    elif case == "config":
        artifact["training_config_sha256"] = "c" * 64
    elif case == "source":
        artifact["source"][1] = "other"
    elif case == "quality":
        artifact["metrics"]["calibrated_brier"] = 0.7
    elif case == "metrics":
        artifact["metrics"] = []
    elif case == "stale":
        data["history"]["M15"]["bars"].pop()
    elif case == "invalid_feature":
        data["history"]["M15"]["bars"][-1]["spread"] = 0
    elif case == "drift":
        artifact["drift_reference"] = [[200, 0] for _ in FEATURE_COLUMNS]
    elif case == "drift_history":
        data["history"]["M15"]["bars"][-2]["spread"] = 0

    payload = canonical(artifact)
    version = sha256(payload).hexdigest()
    models.mkdir()
    if case != "missing":
        (models / f"{version}.json").write_bytes(b"damaged" if case == "corrupt" else payload)
    if case == "bad_version":
        version = "../untrusted.joblib"
    code, result = run(version, with_history=case != "no_history")
    assert code == 1, result
    assert result["status"] == "NOT_READY"
    assert result["action"] == "WAIT"
    assert result["require_ai"] is True
    assert result["reason_code"].startswith(reason)
    assert not {"p_buy", "p_sell", "p_wait"}.intersection(result)


def test_json_forest_preserves_probability_column_order():
    from sklearn.ensemble import RandomForestClassifier

    values = [(float(index),) for index in range(9)]
    targets = ["WAIT"] * 3 + ["SELL"] * 3 + ["BUY"] * 3
    fitted = RandomForestClassifier(n_estimators=5, random_state=42).fit(values, targets)
    forest = export_forest(fitted)
    for value in values:
        reference = fitted.predict_proba([value])[0]
        expected = [reference[list(fitted.classes_).index(action)] for action in CLASSES]
        assert forest_probabilities(forest, value) == pytest.approx(expected)
