"""Read and export the local, masked Aurum audit journal."""

import argparse
import csv
import json
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from hashlib import sha256
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import IO

FIELDS = (
    "schema_version",
    "timestamp_utc",
    "event_id",
    "component",
    "level",
    "event_type",
    "reason_code",
    "result",
    "account_mask",
    "symbol",
    "config_version",
    "model_version",
    "model_status",
    "signal_id",
    "bar_open_utc",
    "order_id",
    "deal_id",
    "ticket",
    "position_id",
    "retcode",
    "sl_before",
    "sl_after",
    "reason_codes",
    "correlation_id",
    "prediction_ref",
)
OUTCOMES = {
    "decision": {"BUY", "SELL", "WAIT"},
    "entry": {"PENDING", "BLOCKED", "REJECTED", "NO_FILL", "FILLED"},
    "position": {"PENDING", "REJECTED", "CONFIRMED"},
    "alert": {"ACTIVE"},
    "telemetry": {"READY", "OFFLINE"},
    "bridge": {"PUBLISHED", "NOT_READY"},
}
MAX_SEGMENT = 1024 * 1024
SEGMENT = re.compile(r"(?:ea_[0-9A-F]{16}|py_[0-9A-F]{16})_[0-9]{1,7}_[0-9]{1,3}\.csv")
CODE = r"[A-Z][A-Z0-9_]{0,63}"
ID = r"[0-9A-F]{16}"
SIGNAL_ID = rf"AUR1-{ID}"
VERSION = r"[0-9a-f]{64}"
BRIDGE_REASONS = {
    "BRIDGE_PUBLISHED",
    "BRIDGE_IO",
    "BRIDGE_BUSY",
    "BRIDGE_STALE",
    "BRIDGE_BAR_CHANGED",
    "BRIDGE_HISTORY_BAR_MISMATCH",
    "BRIDGE_HISTORY_SOURCE_MISMATCH",
    "MODEL_HISTORY_REQUIRED",
    "MODEL_EXPIRED",
    "MODEL_BAR_STALE",
    "MODEL_DRIFT",
    "MODEL_MISSING",
}


def _parse(record: str, component: str, day: int) -> dict[str, str]:
    parts = record.split(",")
    if len(parts) != len(FIELDS):
        raise ValueError("AUDIT_RECORD_INVALID")
    row = dict(zip(FIELDS, parts, strict=True))
    kind, result = row["event_type"], row["result"]
    timestamp = row["timestamp_utc"]
    if (
        row["schema_version"] != "1"
        or not re.fullmatch(r"[1-9][0-9]{0,11}", timestamp)
        or int(timestamp) // 86400 != day
        or row["component"] != component
        or (kind == "bridge") != (component == "python")
        or result not in OUTCOMES.get(kind, set())
        or row["level"] not in {"INFO", "WARN", "CRITICAL"}
        or not re.fullmatch(CODE, row["reason_code"])
        or not re.fullmatch(r"\*\*\*(?:[0-9]{2})?", row["account_mask"])
        or not re.fullmatch(r"(?:[A-Za-z0-9][A-Za-z0-9_.-]{0,63})?", row["symbol"])
        or not re.fullmatch(r"(?:EA|PY)_[A-Za-z0-9.]{1,24}", row["config_version"])
    ):
        raise ValueError("AUDIT_RECORD_INVALID")
    patterns = {
        "event_id": ID,
        "correlation_id": ID,
        "signal_id": rf"(?:{SIGNAL_ID})?",
        "model_version": rf"(?:{VERSION})?",
        "model_status": rf"(?:{CODE})?",
        "reason_codes": rf"(?:{CODE}(?:\|{CODE}){{0,31}})?",
        "prediction_ref": rf"(?:{ID})?",
    }
    if any(re.fullmatch(pattern, row[field]) is None for field, pattern in patterns.items()):
        raise ValueError("AUDIT_RECORD_INVALID")
    for field in ("bar_open_utc", "order_id", "deal_id", "ticket", "position_id", "retcode"):
        value = row[field]
        if value and (not re.fullmatch(r"[1-9][0-9]{0,19}", value) or int(value) >= 2**64):
            raise ValueError("AUDIT_RECORD_INVALID")
    for field in ("sl_before", "sl_after"):
        value = row[field]
        if value and (
            not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]{1,3})?", value)
            or not isfinite(float(value))
            or float(value) <= 0
        ):
            raise ValueError("AUDIT_RECORD_INVALID")
    bar = row["bar_open_utc"]
    if (
        (bar and (int(bar) % 900 or int(bar) + 900 > int(timestamp)))
        or (kind == "entry" and not row["signal_id"])
        or (kind == "decision" and result != "WAIT" and not row["signal_id"])
        or (kind == "position" and not all(row[f] for f in ("ticket", "position_id", "signal_id")))
        or (result == "FILLED" and not all(row[f] for f in ("deal_id", "order_id")))
        or (row["reason_code"] == "POSITION_STOP_CONFIRMED" and not row["sl_after"])
        or (kind == "bridge" and result == "PUBLISHED" and not (bar and row["model_version"]))
    ):
        raise ValueError("AUDIT_RECORD_INVALID")
    return row


def read_events(directory: Path) -> tuple[list[dict[str, str]], int]:
    """Validate complete records, deduplicate retries, and report incomplete tails."""
    if not directory.is_dir():
        raise ValueError("AUDIT_DIRECTORY_INVALID")
    events: dict[str, dict[str, str]] = {}
    incomplete = 0
    for path in sorted(directory.iterdir()):
        if not SEGMENT.fullmatch(path.name):
            continue
        if path.is_symlink() or not path.is_file():
            raise ValueError("AUDIT_SEGMENT_INVALID")
        with path.open("rb") as handle:
            payload = handle.read(MAX_SEGMENT + 1)
        if len(payload) > MAX_SEGMENT:
            raise ValueError("AUDIT_SEGMENT_TOO_LARGE")
        lines = payload.split(b"\n")
        incomplete += bool(lines.pop())
        producer, _, day, _ = path.stem.split("_")
        for line in lines:
            if len(line) > 2048:
                raise ValueError("AUDIT_RECORD_INVALID")
            event = _parse(line.decode("ascii"), "ea" if producer == "ea" else "python", int(day))
            old = events.get(event["event_id"])
            if old is not None and any(
                event[field] != old[field] for field in FIELDS if field != "timestamp_utc"
            ):
                raise ValueError("AUDIT_EVENT_CONFLICT")
            if old is None or int(event["timestamp_utc"]) < int(old["timestamp_utc"]):
                events[event["event_id"]] = event
    return sorted(
        events.values(), key=lambda row: (int(row["timestamp_utc"]), row["event_id"])
    ), incomplete


@contextmanager
def _atomic_output(path: Path) -> Iterator[IO[str]]:
    temporary: Path | None = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False
        ) as handle:
            temporary = Path(handle.name)
            yield handle.file
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def record_bridge(
    directory: Path,
    *,
    login: str,
    scope: str,
    symbol: str,
    model: str,
    bar: int,
    now: int,
    reason: str,
    published: bool,
) -> None:
    """Persist one masked bridge outcome per scope, bar, model and reason."""
    normalized = reason if reason in BRIDGE_REASONS else "BRIDGE_FAILURE"
    if not re.fullmatch(VERSION, model):
        model = ""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", symbol):
        symbol = ""
    day = now // 86400
    correlation = prediction_reference(scope, bar or day, model)
    event_id = sha256(f"{correlation}|{normalized}|{published}".encode()).hexdigest()[:16].upper()
    fields = dict.fromkeys(FIELDS, "")
    fields.update(
        schema_version="1",
        timestamp_utc=str(now),
        event_id=event_id,
        component="python",
        level="INFO" if published else "WARN",
        event_type="bridge",
        reason_code=normalized,
        result="PUBLISHED" if published else "NOT_READY",
        symbol=symbol,
        config_version="PY_1.0",
        account_mask="***" + (login[-2:] if re.fullmatch(r"[0-9]{3,20}", login) else ""),
        model_version=model,
        bar_open_utc=str(bar) if bar else "",
        correlation_id=correlation,
        prediction_ref=correlation if bar and model else "",
    )
    record = ",".join(fields.values())
    _parse(record, "python", day)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"py_{event_id}_{day}_0.csv"
    if path.exists():
        return
    with _atomic_output(path) as output:
        output.write(record + "\n")


def prediction_reference(scope: str, bar: int, model: str) -> str:
    return sha256(f"{scope}|{bar}|{model}".encode()).hexdigest()[:16].upper()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True, help="Common Files/Aurum/audit")
    parser.add_argument("--output", type=Path, required=True, help="Destination .csv or .jsonl")
    parser.add_argument("--event", choices=OUTCOMES)
    parser.add_argument("--level", choices=("INFO", "WARN", "CRITICAL"))
    parser.add_argument("--signal-id")
    parser.add_argument("--correlation-id")
    parser.add_argument("--prediction-ref")
    parser.add_argument("--since-utc", type=int, default=0, help="Inclusive UTC epoch seconds")
    args = parser.parse_args(argv)
    try:
        if (
            args.output.suffix not in {".csv", ".jsonl"}
            or args.output.resolve().parent == args.directory.resolve()
            or args.since_utc < 0
            or (args.signal_id and not re.fullmatch(SIGNAL_ID, args.signal_id))
            or (args.correlation_id and not re.fullmatch(ID, args.correlation_id))
            or (args.prediction_ref and not re.fullmatch(ID, args.prediction_ref))
        ):
            raise ValueError("AUDIT_EXPORT_INVALID")
        events, incomplete = read_events(args.directory)
        selected = [
            event
            for event in events
            if (args.event is None or args.event == event["event_type"])
            and (args.level is None or args.level == event["level"])
            and (args.signal_id is None or args.signal_id == event["signal_id"])
            and (args.correlation_id is None or args.correlation_id == event["correlation_id"])
            and (args.prediction_ref is None or args.prediction_ref == event["prediction_ref"])
            and int(event["timestamp_utc"]) >= args.since_utc
        ]
        with _atomic_output(args.output) as output:
            if args.output.suffix == ".csv":
                writer = csv.DictWriter(output, FIELDS)
                writer.writeheader()
                writer.writerows(selected)
            else:
                for event in selected:
                    output.write(json.dumps(event, separators=(",", ":")) + "\n")
    except (OSError, ValueError) as exc:
        reason = str(exc)
        if not re.fullmatch(r"AUDIT_[A-Z_]+", reason):
            reason = "AUDIT_IO_OR_ENCODING"
        print(json.dumps({"status": "NOT_READY", "reason_code": reason}))
        return 1
    print(
        json.dumps({"status": "EXPORTED", "events": len(selected), "incomplete_tails": incomplete})
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
