"""Validate and publish the bounded CSV contract consumed by the MQL5 reader."""

import csv
import os
import re
import sys
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import sleep
from typing import Any, BinaryIO

from aurum.data_quality import TIMEFRAME_SECONDS
from aurum.model_quality import choose_action, is_number

FIELDS = (
    "schema_version",
    "model_version",
    "account_login",
    "server",
    "symbol",
    "timeframe",
    "bar_open_time_utc",
    "generated_at_utc",
    "expiry_utc",
    "action",
    "p_buy",
    "p_sell",
    "p_wait",
    "quality_status",
    "checksum",
)
HEADER = ",".join(FIELDS).encode() + b"\n"
MAX_BYTES = 4096
BAR_SECONDS = TIMEFRAME_SECONDS["M15"]
HEX = re.compile(r"[0-9a-f]{64}")
EPOCH = re.compile(r"0|[1-9][0-9]{0,11}")
PROBABILITY = re.compile(r"[0-9](?:\.[0-9]{1,17})?(?:e-[0-9]{2,3})?")


@dataclass(frozen=True)
class BridgeContext:
    account_login: str
    server: str
    symbol: str
    bar_open_utc: int
    now_utc: int
    model_version: str
    model_expiry_utc: int
    ttl_seconds: int


def signal_filename(account_login: str, server: str, symbol: str) -> str:
    labels = (account_login, server, symbol)
    if re.fullmatch(r"[0-9]{1,20}", account_login) is None or any(
        not label or re.search(r"[\x00-\x1f\x7f]", label) for label in labels
    ):
        raise ValueError("BRIDGE_CONTEXT_INVALID")
    key = sha256("\n".join(labels).encode("utf-8")).hexdigest()
    return f"Aurum_ml_v1_{key}.csv"


def decode_signal(payload: bytes, context: BridgeContext) -> dict[str, str]:
    signal_filename(context.account_login, context.server, context.symbol)
    if len(payload) > MAX_BYTES:
        raise ValueError("BRIDGE_LENGTH")
    if not payload.startswith(HEADER) or not payload.endswith(b"\n"):
        raise ValueError("BRIDGE_FORMAT")
    record = payload[len(HEADER) : -1]
    if any(byte < 32 or byte == 127 for byte in record):
        raise ValueError("BRIDGE_FORMAT")
    prefix, separator, checksum = record.rpartition(b",")
    try:
        row = next(csv.reader([record.decode("utf-8")], strict=True))
    except (UnicodeError, csv.Error) as exc:
        raise ValueError("BRIDGE_FORMAT") from exc
    if len(row) != len(FIELDS):
        raise ValueError("BRIDGE_FORMAT")
    if not separator or sha256(prefix).hexdigest().encode() != checksum:
        raise ValueError("BRIDGE_CHECKSUM")
    # Round-trip rejects noncanonical CSV quoting and quotes inside unquoted fields.
    if _csv_record(row) != record:
        raise ValueError("BRIDGE_FORMAT")
    fields = dict(zip(FIELDS, row, strict=True))
    if fields["schema_version"] != "1.0":
        raise ValueError("BRIDGE_SCHEMA")
    if row[2:6] != [context.account_login, context.server, context.symbol, "M15"]:
        raise ValueError("BRIDGE_CONTEXT_MISMATCH")
    if HEX.fullmatch(row[1]) is None or row[1] != context.model_version:
        raise ValueError("BRIDGE_MODEL_MISMATCH")
    if row[13] != "VALID":
        raise ValueError("BRIDGE_QUALITY")
    if not all(EPOCH.fullmatch(token) for token in row[6:9]):
        raise ValueError("BRIDGE_TIME_INVALID")
    bar, generated, expiry = map(int, row[6:9])
    now = context.now_utc
    if (
        bar != context.bar_open_utc
        or bar % BAR_SECONDS != 0
        or not bar + BAR_SECONDS <= generated <= now < expiry
        or expiry
        > min(
            bar + BAR_SECONDS + context.ttl_seconds, bar + 2 * BAR_SECONDS, context.model_expiry_utc
        )
    ):
        raise ValueError("BRIDGE_STALE")
    if not all(PROBABILITY.fullmatch(token) for token in row[10:13]):
        raise ValueError("BRIDGE_PROBABILITIES")
    buy, sell, wait = map(float, row[10:13])
    if not (0 <= buy <= 1 and 0 <= sell <= 1 and 0 <= wait <= 1) or (
        abs((buy + sell) + wait - 1.0) > 1e-6
    ):
        raise ValueError("BRIDGE_PROBABILITIES")
    if fields["action"] != choose_action((buy, sell, wait)):
        raise ValueError("BRIDGE_ACTION")
    return fields


def _csv_record(row: list[str]) -> bytes:
    output = StringIO(newline="")
    csv.writer(output, lineterminator="\n").writerow(row)
    return output.getvalue()[:-1].encode("utf-8")


def encode_signal(prediction: Mapping[str, Any], context: BridgeContext) -> bytes:
    if prediction.get("status") != "PREDICTED":
        raise ValueError("BRIDGE_PREDICTION_INVALID")
    probabilities = tuple(prediction.get(field) for field in FIELDS[10:13])
    if not all(is_number(value, 0, 1) for value in probabilities):
        raise ValueError("BRIDGE_PROBABILITIES")
    values = {
        **prediction,
        "schema_version": "1.0",
        "account_login": context.account_login,
        **{
            field: repr(float(value or 0.0))
            for field, value in zip(FIELDS[10:13], probabilities, strict=True)
        },
    }
    if any(type(values.get(name)) is not int for name in FIELDS[6:9]):
        raise ValueError("BRIDGE_TIME_INVALID")
    prefix = _csv_record([str(values.get(field, "")) for field in FIELDS[:-1]])
    payload = HEADER + prefix + b"," + sha256(prefix).hexdigest().encode() + b"\n"
    decode_signal(payload, context)
    return payload


def _try_lock(handle: BinaryIO) -> None:
    if sys.platform == "win32":
        import msvcrt

        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


@contextmanager
def publication(path: Path) -> Iterator[None]:
    """Hide the previous payload until a new payload has been committed successfully."""
    marker = path.with_suffix(".blocked")
    try:
        with path.with_suffix(".lock").open("a+b") as lock:
            try:
                _try_lock(lock)
            except OSError as exc:
                raise ValueError("BRIDGE_BUSY") from exc
            marker.touch()
            yield
            marker.unlink()
    except OSError as exc:
        raise ValueError("BRIDGE_IO") from exc


def replace_signal(path: Path, payload: bytes) -> None:
    temporary = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".aurum-", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        # A Windows reader may hold a handle without delete sharing briefly.
        for attempt in range(4):
            try:
                os.replace(temporary, path)
                break
            except PermissionError:
                if attempt == 3:
                    raise
                sleep(0.025)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
