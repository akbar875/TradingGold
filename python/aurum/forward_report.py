"""Check a local, read-only demo forward test bundle and emit a JSON report."""

import argparse
import json
import re
from collections.abc import Sequence
from decimal import Decimal, InvalidOperation
from hashlib import file_digest
from pathlib import Path
from typing import Any

from aurum.journal import read_events

COMMON = {"required_news", "required_ai", "gate_violations"}
SCENARIOS = {
    "SIGNAL_ONLY": COMMON | {"closed_bar", "zero_orders"},
    "DEMO_AUTO": COMMON | {"reject", "slippage", "restart", "trailing"},
}
COUNTERS = {
    "closed_bar": ("intrabar_changes",),
    "zero_orders": ("new_orders", "new_deals"),
    "required_news": ("new_orders",),
    "required_ai": ("new_orders",),
    "gate_violations": ("violations",),
    "reject": ("new_deals",),
    "restart": ("duplicate_orders",),
    "trailing": ("adverse_stop_moves",),
}


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("FORWARD_DUPLICATE_KEY")
        result[key] = value
    return result


def matches(value: object, pattern: str) -> bool:
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def safe_child(root: Path, value: object) -> Path:
    if not matches(value, r"[A-Za-z0-9][A-Za-z0-9_.-]{0,100}"):
        raise ValueError("FORWARD_ARTIFACT_INVALID")
    path = root / str(value)
    if path.is_symlink() or path.resolve().parent != root or not path.is_file():
        raise ValueError("FORWARD_ARTIFACT_INVALID")
    return path


def verify_artifact(root: Path, entry: object) -> None:
    if not isinstance(entry, dict) or set(entry) != {"file", "sha256"}:
        raise ValueError("FORWARD_ARTIFACT_INVALID")
    if not matches(entry["sha256"], r"[a-f0-9]{64}"):
        raise ValueError("FORWARD_ARTIFACT_INVALID")
    with safe_child(root, entry["file"]).open("rb") as handle:
        if handle.seek(0, 2) == 0:
            raise ValueError("FORWARD_ARTIFACT_EMPTY")
        handle.seek(0)
        if file_digest(handle, "sha256").hexdigest() != entry["sha256"]:
            raise ValueError("FORWARD_ARTIFACT_HASH_MISMATCH")


def has_expected_event(name: str, events: list[dict[str, str]]) -> bool:
    for event in events:
        kind, outcome = event["event_type"], event["result"]
        reasons = {event["reason_code"], *event["reason_codes"].split("|")}
        if name == "closed_bar" and kind == "decision" and event["bar_open_utc"]:
            return True
        if name in {"zero_orders", "gate_violations"} and kind in {"decision", "telemetry"}:
            if kind == "decision" or outcome == "READY":
                return True
        if (kind, outcome) in {("decision", "WAIT"), ("entry", "BLOCKED")}:
            if name == "required_news" and "NEWS_UNKNOWN" in reasons:
                return True
            if name == "required_ai" and reasons & {"BRIDGE_STALE", "BRIDGE_UNAVAILABLE"}:
                return True
        if name == "reject" and kind == "entry" and outcome == "REJECTED" and event["retcode"]:
            return True
        if name == "slippage" and kind == "entry" and outcome == "FILLED":
            return True
        if name == "restart" and event["reason_code"] in {
            "EXECUTION_FILL_RECONCILED",
            "EXECUTION_NO_FILL_CONFIRMED",
            "EXECUTION_DUPLICATE_SIGNAL",
        }:
            return True
        if name == "trailing" and event["reason_code"] == "POSITION_STOP_CONFIRMED":
            return True
    return False


def check_observation(
    name: str,
    status: str,
    observation: object,
    events: list[dict[str, str]],
) -> dict[str, Any]:
    if not isinstance(observation, dict):
        raise ValueError("FORWARD_OBSERVATION_INVALID")
    if name != "slippage":
        counters = COUNTERS[name]
        if set(observation) != set(counters) or any(
            type(observation[key]) is not int or observation[key] < 0 for key in counters
        ):
            raise ValueError("FORWARD_OBSERVATION_INVALID")
        if status == "PASS" and any(observation[key] for key in counters):
            raise ValueError("FORWARD_CONTRADICTORY_PASS")
        return observation

    identifiers = ("order_id", "deal_id")
    prices = ("requested_price", "fill_price", "point")
    if set(observation) != {*identifiers, *prices, "side", "configured_deviation_points"} or (
        observation["side"] not in ("BUY", "SELL")
        or type(observation["configured_deviation_points"]) is not int
        or observation["configured_deviation_points"] < 0
        or any(not matches(observation[key], r"[0-9]{1,12}(?:\.[0-9]{1,12})?") for key in prices)
        or any(not matches(observation[key], r"[1-9][0-9]{0,19}") for key in identifiers)
    ):
        raise ValueError("FORWARD_OBSERVATION_INVALID")
    if not any(
        event["event_type"] == "entry"
        and event["result"] == "FILLED"
        and all(event[key] == observation[key] for key in identifiers)
        for event in events
    ):
        raise ValueError("FORWARD_FILL_MISMATCH")
    requested, filled, point = (Decimal(observation[key]) for key in prices)
    if min(requested, filled, point) <= 0:
        raise ValueError("FORWARD_OBSERVATION_INVALID")
    direction = 1 if observation["side"] == "BUY" else -1
    return {**observation, "adverse_slippage_points": str(direction * (filled - requested) / point)}


def check_bundle(manifest: Path) -> dict[str, Any]:
    root = manifest.parent.resolve()
    with manifest.open(encoding="utf-8") as handle:
        data = json.load(handle, object_pairs_hook=unique_object)
    if not isinstance(data, dict) or set(data) != {
        "schema_version",
        "run_id",
        "commit",
        "terminal_build",
        "symbol",
        "account_mask",
        "account_mode",
        "mode",
        "start_utc",
        "end_utc",
        "sessions",
        "scenarios",
    }:
        raise ValueError("FORWARD_MANIFEST_INVALID")
    mode, start, end = data["mode"], data["start_utc"], data["end_utc"]
    if (
        type(data["schema_version"]) is not int
        or data["schema_version"] != 1
        or not matches(data["run_id"], r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
        or not matches(data["commit"], r"[a-f0-9]{40}")
        or type(data["terminal_build"]) is not int
        or data["terminal_build"] <= 0
        or not matches(data["symbol"], r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
        or not matches(data["account_mask"], r"\*{3}(?:[0-9]{2})?")
        or data["account_mode"] != "DEMO"
        or mode not in tuple(SCENARIOS)
        or type(start) is not int
        or type(end) is not int
        or not 0 < start < end <= 999999999999
        or not isinstance(data["sessions"], list)
        or not data["sessions"]
        or any(
            not matches(session, r"[A-Za-z0-9][A-Za-z0-9 _-]{0,59}") for session in data["sessions"]
        )
    ):
        raise ValueError("FORWARD_MANIFEST_INVALID")
    cases = data["scenarios"]
    if not isinstance(cases, dict) or set(cases) != SCENARIOS[mode]:
        raise ValueError("FORWARD_SCENARIOS_INVALID")

    audit: dict[str, dict[str, str]] = {}
    if any(
        isinstance(case, dict) and case.get("status") in ("PASS", "FAIL") for case in cases.values()
    ):
        audit_path = root / "audit"
        if audit_path.is_symlink() or audit_path.resolve().parent != root:
            raise ValueError("FORWARD_AUDIT_INVALID")
        try:
            rows, incomplete = read_events(audit_path)
        except (OSError, ValueError) as exc:
            raise ValueError("FORWARD_AUDIT_INVALID") from exc
        if incomplete:
            raise ValueError("FORWARD_AUDIT_INCOMPLETE")
        audit = {
            row["event_id"]: row
            for row in rows
            if row["component"] == "ea"
            and row["symbol"] == data["symbol"]
            and row["account_mask"] == data["account_mask"]
            and start <= int(row["timestamp_utc"]) < end
        }

    checked: dict[str, dict[str, Any]] = {}
    for name, case in cases.items():
        if (
            not isinstance(case, dict)
            or not isinstance(case.get("reason"), str)
            or not case["reason"].strip()
        ):
            raise ValueError("FORWARD_SCENARIO_INVALID")
        status = case.get("status")
        if status == "NOT RUN" and set(case) == {"status", "reason"}:
            checked[name] = case
            continue
        if status not in ("PASS", "FAIL") or set(case) != {
            "status",
            "reason",
            "artifacts",
            "event_ids",
            "observed",
        }:
            raise ValueError("FORWARD_SCENARIO_INVALID")
        artifacts, event_ids = case["artifacts"], case["event_ids"]
        if not isinstance(artifacts, list) or not artifacts:
            raise ValueError("FORWARD_ARTIFACT_INVALID")
        for entry in artifacts:
            verify_artifact(root, entry)
            if entry["file"].casefold() == manifest.name.casefold():
                raise ValueError("FORWARD_ARTIFACT_INVALID")
        if (
            not isinstance(event_ids, list)
            or not event_ids
            or any(
                not matches(event_id, r"[A-F0-9]{16}") or event_id not in audit
                for event_id in event_ids
            )
            or len(set(event_ids)) != len(event_ids)
        ):
            raise ValueError("FORWARD_AUDIT_EVENT_MISMATCH")
        events = [audit[event_id] for event_id in event_ids]
        if status == "PASS" and not has_expected_event(name, events):
            raise ValueError("FORWARD_SCENARIO_EVIDENCE_MISSING")
        if (
            name == "zero_orders"
            and status == "PASS"
            and any(
                event["event_type"] == "entry"
                and (
                    event["order_id"]
                    or event["deal_id"]
                    or event["reason_code"] == "EXECUTION_BROKER_RESPONSE"
                )
                for event in audit.values()
            )
        ):
            raise ValueError("FORWARD_CONTRADICTORY_PASS")
        observed = check_observation(name, status, case["observed"], events)
        checked[name] = {**case, "observed": observed}

    statuses = {case["status"] for case in checked.values()}
    overall = "FAIL" if "FAIL" in statuses else "NOT RUN" if "NOT RUN" in statuses else "PASS"
    return {**data, "scenarios": checked, "status": overall}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args(argv)
    try:
        report = check_bundle(args.manifest)
    except (OSError, ValueError, InvalidOperation) as exc:
        code = str(exc)
        if not re.fullmatch(r"FORWARD_[A-Z_]+", code):
            code = "FORWARD_INPUT_UNREADABLE"
        print(json.dumps({"status": "INVALID", "reason_code": code}))
        return 2
    print(json.dumps(report, indent=2, allow_nan=False))
    return {"PASS": 0, "FAIL": 1, "NOT RUN": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
