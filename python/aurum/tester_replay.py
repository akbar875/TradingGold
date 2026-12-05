"""Export one walk-forward window for an offline MT5 Strategy Tester run."""

import re
from pathlib import Path
from typing import Any

from aurum.config import Settings
from aurum.model_quality import check_probabilities, choose_action
from aurum.research_input import read_research_json

MAX_BYTES = 8 * 1024 * 1024
BAR_SECONDS = 900
HEADER = "decision_utc,ai_status,action,p_buy,p_sell,p_wait"


def _timestamp(value: Any) -> int:
    if type(value) is not int or not 0 < value < 10**12 or value % BAR_SECONDS:
        raise ValueError("REPLAY_TIME_INVALID")
    return value


def encode_replay(report_path: Path, fold_name: str, settings: Settings) -> tuple[bytes, str, int]:
    document, _ = read_research_json(report_path)
    try:
        report = document["report"]
        if document["status"] != "EVALUATED" or report["report_schema_version"] != "1.0":
            raise ValueError("REPLAY_REPORT_INVALID")
        symbol = report["symbol"]
        if symbol != settings.symbol or not re.fullmatch(r"[!-~]+", symbol):
            raise ValueError("REPLAY_SYMBOL_MISMATCH")
        if report["parameters"]["random_state"] != settings.random_seed:
            raise ValueError("REPLAY_SEED_MISMATCH")
        matches = [f for f in [*report["folds"], report["holdout"]] if f["name"] == fold_name]
        if len(matches) != 1:
            raise ValueError("REPLAY_FOLD_INVALID")
        (fold,) = matches
        cutoff = _timestamp(fold["train_max_horizon_end_utc"])
        start = _timestamp(fold["evaluation_start_utc"])
        end = _timestamp(fold["evaluation_end_utc"])
        if not cutoff < start <= end <= report["as_of_utc"]:
            raise ValueError("REPLAY_TIME_INVALID")
        proof = fold["oos_replay"]
        version = proof["model_version"]
        if not re.fullmatch(r"[0-9a-f]{64}", version):
            raise ValueError("REPLAY_MODEL_INVALID")
        rows = proof["decisions"]
        if len(rows) != fold["evaluation_bars"] or not rows:
            raise ValueError("REPLAY_COVERAGE_INVALID")
        lines = [f"AURUM_OOS_1,{symbol},{version},{cutoff},{settings.signal_ttl_seconds}", HEADER]
        previous = cutoff
        for row in rows:
            decision = _timestamp(row["decision_utc"])
            if not start <= decision <= end or decision <= previous:
                raise ValueError("REPLAY_TIME_INVALID")
            previous = decision
            status, action, values = row["ai_status"], row["ml"], row["probabilities"]
            if status == "VALID" and isinstance(values, list):
                check_probabilities(values)
                if action != choose_action(values):
                    raise ValueError("REPLAY_ACTION_INVALID")
                tokens = ",".join(format(value, ".17g") for value in values)
            elif (status, action, values) == ("INVALID", "WAIT", []):
                tokens = "-,-,-"
            else:
                raise ValueError("REPLAY_ROW_INVALID")
            lines.append(f"{decision},{status},{action},{tokens}")
        if rows[0]["decision_utc"] != start or previous != end:
            raise ValueError("REPLAY_COVERAGE_INVALID")
    except (KeyError, TypeError) as exc:
        raise ValueError("REPLAY_REPORT_INVALID") from exc
    payload = ("\n".join(lines) + "\n").encode("ascii")
    if len(payload) > MAX_BYTES:
        raise ValueError("REPLAY_LENGTH_INVALID")
    return payload, version, len(rows)
