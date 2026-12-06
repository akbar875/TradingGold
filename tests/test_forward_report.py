import hashlib
import json

import pytest

from aurum.forward_report import SCENARIOS, main
from aurum.journal import FIELDS

START = 1_800_000_900
DECISION = "0000000000000001"
NEWS = "0000000000000002"
AI = "0000000000000003"
REJECT = "0000000000000004"
FILL = "0000000000000005"
STOP = "0000000000000006"


@pytest.fixture
def bundle(tmp_path, capsys):
    audit = tmp_path / "audit"
    audit.mkdir()
    segment = audit / f"ea_FFFFFFFFFFFFFFFF_{START // 86400}_0.csv"

    def append_event(event_id, kind, result, reason, **details):
        fields = dict.fromkeys(FIELDS, "")
        fields.update(
            schema_version="1",
            timestamp_utc=str(START),
            event_id=event_id,
            component="ea",
            level="INFO",
            event_type=kind,
            result=result,
            reason_code=reason,
            account_mask="***42",
            symbol="XAUUSDm",
            config_version="EA_1.0",
            correlation_id=event_id,
            bar_open_utc=str(START - 900),
            signal_id="AUR1-FFFFFFFFFFFFFFFF",
        )
        fields.update(details)
        with segment.open("a", encoding="ascii", newline="\n") as handle:
            handle.write(",".join(fields.values()) + "\n")

    append_event(DECISION, "decision", "BUY", "SIGNAL_READY")
    append_event(NEWS, "decision", "WAIT", "NEWS_UNKNOWN")
    append_event(AI, "decision", "WAIT", "BRIDGE_STALE")
    proof = tmp_path / "terminal-redacted.txt"
    proof.write_bytes(b"synthetic fixture\n")
    artifact = {"file": proof.name, "sha256": hashlib.sha256(proof.read_bytes()).hexdigest()}

    def case(event_id, **observed):
        return {
            "status": "PASS",
            "reason": "Synthetic observation",
            "observed": observed,
            "event_ids": [event_id],
            "artifacts": [artifact.copy()],
        }

    data = {
        "schema_version": 1,
        "run_id": "example-demo",
        "commit": "a" * 40,
        "terminal_build": 5000,
        "symbol": "XAUUSDm",
        "account_mask": "***42",
        "account_mode": "DEMO",
        "mode": "SIGNAL_ONLY",
        "start_utc": START,
        "end_utc": START + 900,
        "sessions": ["London"],
        "scenarios": {
            "closed_bar": case(DECISION, intrabar_changes=0),
            "zero_orders": case(DECISION, new_orders=0, new_deals=0),
            "required_news": case(NEWS, new_orders=0),
            "required_ai": case(AI, new_orders=0),
            "gate_violations": case(DECISION, violations=0),
        },
    }

    def check():
        path = tmp_path / "manifest.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        exit_code = main([str(path)])
        return exit_code, json.loads(capsys.readouterr().out)

    return data, check, append_event, segment, proof, case


def test_signal_only_evidence_passes_and_not_run_has_no_success_exit(bundle):
    data, check, _, segment, _, _ = bundle
    assert check()[0] == 0
    data["scenarios"] = {
        key: {"status": "NOT RUN", "reason": "Demo session unavailable"}
        for key in SCENARIOS["SIGNAL_ONLY"]
    }
    segment.unlink()
    code, report = check()
    assert code == 2 and report["status"] == "NOT RUN"


@pytest.mark.parametrize(
    ("failure", "reason"),
    [
        ("empty", "FORWARD_AUDIT_EVENT_MISMATCH"),
        ("tail", "FORWARD_AUDIT_INCOMPLETE"),
        ("malformed_audit", "FORWARD_AUDIT_INVALID"),
        ("window", "FORWARD_AUDIT_EVENT_MISMATCH"),
        ("identity", "FORWARD_AUDIT_EVENT_MISMATCH"),
        ("gate_mismatch", "FORWARD_SCENARIO_EVIDENCE_MISSING"),
        ("nonzero_orders", "FORWARD_CONTRADICTORY_PASS"),
        ("hidden_order", "FORWARD_CONTRADICTORY_PASS"),
        ("missing_artifact", "FORWARD_ARTIFACT_INVALID"),
        ("empty_artifact", "FORWARD_ARTIFACT_EMPTY"),
        ("hash", "FORWARD_ARTIFACT_HASH_MISMATCH"),
        ("escape", "FORWARD_ARTIFACT_INVALID"),
        ("real", "FORWARD_MANIFEST_INVALID"),
        ("missing_scenario", "FORWARD_SCENARIOS_INVALID"),
        ("false_not_run", "FORWARD_SCENARIO_INVALID"),
    ],
)
def test_forward_checker_rejects_false_evidence(bundle, failure, reason):
    data, check, append, segment, proof, _ = bundle
    cases = data["scenarios"]
    if failure in {"empty", "tail", "malformed_audit"}:
        segment.write_bytes(
            {"empty": b"", "tail": b"partial", "malformed_audit": b"bad\n"}[failure]
        )
    elif failure == "window":
        data["start_utc"] += 1
    elif failure == "identity":
        data["account_mask"] = "***99"
    elif failure == "gate_mismatch":
        cases["required_ai"]["event_ids"] = [NEWS]
    elif failure == "nonzero_orders":
        cases["zero_orders"]["observed"]["new_orders"] = 1
    elif failure == "hidden_order":
        append(FILL, "entry", "FILLED", "EXECUTION_FILL_RECONCILED", order_id="10", deal_id="20")
    elif failure == "missing_artifact":
        proof.unlink()
    elif failure == "empty_artifact":
        proof.write_bytes(b"")
    elif failure == "hash":
        proof.write_bytes(b"changed")
    elif failure == "escape":
        cases["closed_bar"]["artifacts"][0]["file"] = "../terminal-redacted.txt"
    elif failure == "real":
        data["account_mode"] = "REAL"
    elif failure == "missing_scenario":
        del cases["closed_bar"]
    else:
        cases["closed_bar"]["status"] = "NOT RUN"
    assert check() == (2, {"status": "INVALID", "reason_code": reason})


def test_report_preserves_observed_failure(bundle):
    data, check, *_ = bundle
    case = data["scenarios"]["zero_orders"]
    case["status"] = "FAIL"
    case["observed"]["new_orders"] = 1
    code, report = check()
    assert code == 1 and report["status"] == "FAIL"


@pytest.mark.parametrize(("side", "expected"), [("BUY", "3"), ("SELL", "-3")])
def test_demo_auto_requires_matching_fill_and_records_signed_slippage(bundle, side, expected):
    data, check, append, _, _, case = bundle
    append(REJECT, "entry", "REJECTED", "EXECUTION_CHECK_REJECTED", retcode="10019")
    append(FILL, "entry", "FILLED", "EXECUTION_FILL_RECONCILED", order_id="10", deal_id="20")
    append(
        STOP,
        "position",
        "CONFIRMED",
        "POSITION_STOP_CONFIRMED",
        ticket="8",
        position_id="8",
        sl_after="1999.0",
    )
    data["mode"] = "DEMO_AUTO"
    data["scenarios"] = {
        key: data["scenarios"][key] for key in ("required_news", "required_ai", "gate_violations")
    }
    data["scenarios"].update(
        reject=case(REJECT, new_deals=0),
        restart=case(FILL, duplicate_orders=0),
        trailing=case(STOP, adverse_stop_moves=0),
        slippage=case(
            FILL,
            order_id="10",
            deal_id="20",
            requested_price="2000.00",
            fill_price="2000.03",
            point="0.01",
            side=side,
            configured_deviation_points=2,
        ),
    )
    code, report = check()
    assert code == 0
    assert report["scenarios"]["slippage"]["observed"]["adverse_slippage_points"] == expected
    data["scenarios"]["slippage"]["observed"]["deal_id"] = "21"
    assert check() == (2, {"status": "INVALID", "reason_code": "FORWARD_FILL_MISMATCH"})
