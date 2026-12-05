import json

import pytest

from aurum.cli import main


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"probabilities": [1, 1, 0]}, "MODEL_PROBABILITIES_INVALID"),
        ({"probabilities": [0.5, 0.5, 0]}, "REPLAY_ACTION_INVALID"),
        ({"decision_utc": 900}, "REPLAY_TIME_INVALID"),
        ({"ai_status": "INVALID"}, "REPLAY_ROW_INVALID"),
    ],
)
def test_bad_replay_does_not_replace_artifact(tmp_path, capsys, change, reason):
    source = tmp_path / "oos.json"
    output = tmp_path / "replay.csv"
    output.write_bytes(b"previous export")
    source.write_text(
        json.dumps(
            {
                "status": "EVALUATED",
                "report": {
                    "report_schema_version": "1.0",
                    "symbol": "XAUUSD",
                    "parameters": {"random_state": 42},
                    "as_of_utc": 1800,
                    "folds": [],
                    "holdout": {
                        "name": "holdout",
                        "train_max_horizon_end_utc": 900,
                        "evaluation_start_utc": 1800,
                        "evaluation_end_utc": 1800,
                        "evaluation_bars": 1,
                        "oos_replay": {
                            "model_version": "a" * 64,
                            "decisions": [
                                {
                                    "decision_utc": 1800,
                                    "ai_status": "VALID",
                                    "ml": "BUY",
                                    "probabilities": [1, 0, 0],
                                }
                                | change
                            ],
                        },
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    assert main(["export-signals", "--oos", str(source), "--output", str(output)]) == 1
    result = json.loads(capsys.readouterr().out)
    assert (result["reason_code"], result["action"], result["execution_available"]) == (
        reason,
        "WAIT",
        False,
    )
    assert output.read_bytes() == b"previous export"
