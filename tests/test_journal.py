import csv
import json

import pytest

from aurum.journal import FIELDS, MAX_SEGMENT, main, read_events, record_bridge

NOW = 1805
SIGNAL = "AUR1-0123456789ABCDEF"
VERSION = "a" * 64


def segment(directory, number=0):
    return directory / f"ea_AAAAAAAAAAAAAAAA_0_{number}.csv"


def event(event_id=1, **changes):
    row = dict.fromkeys(FIELDS, "")
    row.update(
        schema_version="1",
        timestamp_utc=str(NOW),
        event_id=f"{event_id:016X}",
        correlation_id="BBBBBBBBBBBBBBBB",
        component="ea",
        level="WARN",
        event_type="decision",
        reason_code="BRIDGE_STALE",
        result="WAIT",
        account_mask="***32",
        symbol="XAUUSD.m",
        config_version="EA_3.00",
        model_version=VERSION,
        model_status="BRIDGE_STALE",
        bar_open_utc="900",
    )
    row.update(changes)
    return ",".join(row.values()) + "\n"


def test_export_correlates_outcomes_and_recovers_partial_tail(tmp_path, capsys):
    journal = tmp_path / "audit"
    journal.mkdir()
    wait = event()
    fill = event(
        2,
        event_type="entry",
        result="FILLED",
        reason_code="EXECUTION_FILL_RECONCILED",
        signal_id=SIGNAL,
        order_id="18",
        deal_id="20",
        position_id="21",
    )
    stop = event(
        3,
        event_type="position",
        result="CONFIRMED",
        reason_code="POSITION_STOP_CONFIRMED",
        signal_id=SIGNAL,
        order_id="18",
        position_id="21",
        ticket="43",
        sl_after="2400.25",
    )
    segment(journal).write_bytes((wait + fill + "partial").encode())
    segment(journal, 1).write_bytes((fill + stop).encode())
    (journal / "unrelated.csv").write_text("private text", encoding="utf-8")

    output = tmp_path / "audit.jsonl"
    args = ["--directory", str(journal), "--output", str(output)]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == {
        "status": "EXPORTED",
        "events": 3,
        "incomplete_tails": 1,
    }
    rows = [json.loads(line) for line in output.read_text().splitlines()]
    assert [row["result"] for row in rows] == ["WAIT", "FILLED", "CONFIRMED"]
    assert rows[1]["signal_id"] == rows[2]["signal_id"] == SIGNAL
    assert main([*args, "--signal-id", SIGNAL, "--event", "position"]) == 0
    assert json.loads(output.read_text())["ticket"] == "43"

    output_csv = tmp_path / "audit.csv"
    assert main(["--directory", str(journal), "--output", str(output_csv)]) == 0
    with output_csv.open(newline="") as handle:
        assert list(csv.DictReader(handle)) == rows


@pytest.mark.parametrize(
    "invalid",
    [
        {"account_mask": "98765432"},
        {"symbol": "=HYPERLINK"},
        {"bar_open_utc": "1800"},
        {"event_type": "entry", "result": "FILLED", "signal_id": SIGNAL},
        {"reason_code": "PRIVATE,SENTINEL"},
        {"event_type": "position", "result": "CONFIRMED", "sl_after": "inf"},
        {"schema_version": "2"},
        {"timestamp_utc": "88205"},
    ],
)
def test_bad_record_does_not_replace_previous_export(tmp_path, capsys, invalid):
    journal = tmp_path / "audit"
    journal.mkdir()
    segment(journal).write_bytes(event(**invalid).encode())
    output = tmp_path / "audit.jsonl"
    output.write_bytes(b"previous\n")
    assert main(["--directory", str(journal), "--output", str(output)]) == 1
    assert output.read_bytes() == b"previous\n"
    assert json.loads(capsys.readouterr().out)["reason_code"] == "AUDIT_RECORD_INVALID"


def test_conflicting_duplicate_and_oversize_fail_closed(tmp_path):
    segment(tmp_path).write_bytes(event().encode())
    segment(tmp_path, 1).write_bytes(event(reason_code="NEWS_UNKNOWN").encode())
    with pytest.raises(ValueError, match="AUDIT_EVENT_CONFLICT"):
        read_events(tmp_path)
    segment(tmp_path).write_bytes(b"x" * (MAX_SEGMENT + 1))
    with pytest.raises(ValueError, match="AUDIT_SEGMENT_TOO_LARGE"):
        read_events(tmp_path)


def test_bridge_log_is_idempotent_and_does_not_store_raw_error(tmp_path):
    values = dict(
        login="98765432",
        scope="private-scope",
        symbol="XAUUSD",
        model=VERSION,
        bar=900,
        reason="PRIVATE_TOKEN_98765432",
        published=False,
    )
    record_bridge(tmp_path, now=NOW, **values)
    record_bridge(tmp_path, now=NOW + 1, **values)
    events, incomplete = read_events(tmp_path)
    assert len(events) == 1 and incomplete == 0
    assert events[0]["reason_code"] == "BRIDGE_FAILURE"
    assert events[0]["prediction_ref"] == events[0]["correlation_id"]
    assert events[0]["account_mask"] == "***32"
    path = next(tmp_path.iterdir())
    assert "98765432" not in path.name + path.read_text()
    assert "PRIVATE_TOKEN" not in path.read_text()
