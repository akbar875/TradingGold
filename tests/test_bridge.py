import csv
import io
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from threading import Event

import pytest

from aurum.bridge import (
    FIELDS,
    HEADER,
    BridgeContext,
    decode_signal,
    encode_signal,
    publication,
    replace_signal,
    signal_filename,
)

ROOT = Path(__file__).resolve().parents[1]
CONTEXT = BridgeContext("98765432", 'Broker, "Démo"', "XAUUSDm", 900, 1810, "a" * 64, 1920, 120)
PREDICTION = {
    "status": "PREDICTED",
    "model_version": CONTEXT.model_version,
    "server": CONTEXT.server,
    "symbol": CONTEXT.symbol,
    "timeframe": "M15",
    "bar_open_time_utc": 900,
    "generated_at_utc": 1805,
    "expiry_utc": 1920,
    "action": "BUY",
    "p_buy": 0.9999995,
    "p_sell": 5e-7,
    "p_wait": -0.0,
    "quality_status": "VALID",
}
CASES = {
    "golden": "BRIDGE_VALID",
    "stale": "BRIDGE_STALE",
    "account": "BRIDGE_CONTEXT_MISMATCH",
    "server": "BRIDGE_CONTEXT_MISMATCH",
    "symbol": "BRIDGE_CONTEXT_MISMATCH",
    "timeframe": "BRIDGE_CONTEXT_MISMATCH",
    "partial": "BRIDGE_FORMAT",
    "checksum": "BRIDGE_CHECKSUM",
    "version": "BRIDGE_SCHEMA",
    "model": "BRIDGE_MODEL_MISMATCH",
    "model_expired": "BRIDGE_STALE",
    "wrong_bar": "BRIDGE_STALE",
    "future": "BRIDGE_STALE",
    "too_long": "BRIDGE_STALE",
    "quality": "BRIDGE_QUALITY",
    "early": "BRIDGE_STALE",
    "action": "BRIDGE_ACTION",
    "nonfinite": "BRIDGE_PROBABILITIES",
    "unnormalized": "BRIDGE_PROBABILITIES",
    "extra": "BRIDGE_FORMAT",
    "oversize": "BRIDGE_LENGTH",
    "controls": "BRIDGE_FORMAT",
}


def change_wire(payload, field, value):
    fields = next(csv.reader([payload[len(HEADER) : -1].decode()]))[:-1]
    fields[FIELDS.index(field)] = value
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerow(fields)
    body = out.getvalue()[:-1].encode()
    return HEADER + body + b"," + sha256(body).hexdigest().encode() + b"\n"


def wire_case(case):
    golden = encode_signal(PREDICTION, CONTEXT)
    mutations = {
        "account": ("account_login", "98765433"),
        "server": ("server", "OtherServer"),
        "symbol": ("symbol", "XAUUSD"),
        "timeframe": ("timeframe", "H1"),
        "version": ("schema_version", "2.0"),
        "model": ("model_version", "b" * 64),
        "future": ("generated_at_utc", "1811"),
        "early": ("generated_at_utc", "1799"),
        "quality": ("quality_status", "DEGRADED"),
        "action": ("action", "SELL"),
        "nonfinite": ("p_buy", "NaN"),
        "unnormalized": ("p_buy", "0.9"),
        "controls": ("server", "Broker\tDemo"),
    }
    if case in mutations:
        return change_wire(golden, *mutations[case]), CONTEXT
    if case == "stale":
        return golden, replace(CONTEXT, now_utc=1920)
    if case == "model_expired":
        return golden, replace(CONTEXT, model_expiry_utc=1810)
    if case == "too_long":
        return change_wire(golden, "expiry_utc", "1921"), replace(CONTEXT, model_expiry_utc=2200)
    if case == "wrong_bar":
        return golden, replace(CONTEXT, bar_open_utc=1800)
    return {
        "golden": golden,
        "partial": golden[:-1],
        "checksum": golden.replace(b"0.9999995", b"0.9999996"),
        "extra": golden[:-1] + b",extra\n",
        "oversize": golden + b" " * 4096,
    }[case], CONTEXT


@pytest.mark.parametrize("case", CASES)
def test_python_bridge_validation(case):
    wire, context = wire_case(case)
    if case == "golden":
        assert b'"Broker, ""D\xc3\xa9mo"""' in wire
        assert b",5e-07,0.0," in wire
        assert decode_signal(wire, context)["action"] == "BUY"
    else:
        with pytest.raises(ValueError, match=CASES[case]):
            decode_signal(wire, context)


@pytest.fixture(scope="module")
def mql5_parser(tmp_path_factory):
    compiler = shutil.which("g++") or shutil.which("clang++")
    if compiler is None:
        pytest.skip("C++ compiler unavailable for the stubbed MQL5 bridge")
    build = tmp_path_factory.mktemp("bridge")
    source = (ROOT / "mt5/Include/Aurum/SignalBridge.mqh").read_text(encoding="utf-8")
    for old, new in {
        "uchar bytes[],key[],digest[];": "std::vector<uchar> bytes,key,digest;",
        "uchar bytes[];": "std::vector<uchar> bytes;",
        "uchar encoded[];": "std::vector<uchar> encoded;",
        "string &fields[]": "string fields[]",
    }.items():
        assert old in source
        source = source.replace(old, new)
    (build / "SignalBridge.mqh").write_text(source, encoding="utf-8")
    executable = build / "bridge.exe"
    run = subprocess.run(
        [
            compiler,
            "-std=c++17",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-I",
            str(build),
            str(ROOT / "tests/fixtures/mql5_bridge.cpp"),
            "-o",
            str(executable),
            "-lbcrypt" if sys.platform == "win32" else "-lcrypto",
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert run.returncode == 0, run.stdout + run.stderr
    return executable


@pytest.mark.parametrize("case", [*CASES, "blocked", "missing"])
def test_mql5_bridge_reads_python_wire(mql5_parser, tmp_path, case):
    path = tmp_path / signal_filename(CONTEXT.account_login, CONTEXT.server, CONTEXT.symbol)
    context = CONTEXT
    if case != "missing":
        wire, context = wire_case("golden" if case == "blocked" else case)
        path.write_bytes(wire)
    if case == "blocked":
        path.with_suffix(".blocked").touch()
    expected = {"blocked": "BRIDGE_BLOCKED", "missing": "BRIDGE_UNAVAILABLE"}.get(
        case, CASES.get(case)
    )
    run = subprocess.run(
        [
            str(mql5_parser),
            str(context.bar_open_utc),
            str(context.now_utc),
            str(context.model_expiry_utc),
            expected,
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert run.returncode == 0, run.stdout + run.stderr


def test_publication_blocks_previous_payload_on_failure_and_recovers(tmp_path, monkeypatch):
    path = tmp_path / "bridge.csv"
    wire = encode_signal(PREDICTION, CONTEXT)
    path.write_bytes(wire)
    marker = path.with_suffix(".blocked")

    def failed_replace(*_args):
        raise PermissionError

    with monkeypatch.context() as patch:
        patch.setattr("aurum.bridge.os.replace", failed_replace)
        with pytest.raises(ValueError, match="BRIDGE_IO"), publication(path):
            assert marker.exists()
            replace_signal(path, wire)
    assert marker.exists()
    assert path.read_bytes() == wire
    assert not list(tmp_path.glob(".aurum-*"))
    with publication(path):
        replace_signal(path, wire)
    assert not marker.exists()
    assert path.read_bytes() == wire


def test_concurrent_publication_serializes_writers_and_reader_sees_complete_bytes(tmp_path):
    path = tmp_path / "bridge.csv"
    first = encode_signal(PREDICTION, CONTEXT)
    second = encode_signal({**PREDICTION, "generated_at_utc": 1806}, CONTEXT)
    path.write_bytes(first)
    ready, proceed = Event(), Event()

    def publish():
        with publication(path):
            ready.set()
            assert proceed.wait(5)
            replace_signal(path, second)

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(publish)
        try:
            assert ready.wait(5)
            assert path.with_suffix(".blocked").exists()
            with pytest.raises(ValueError, match="BRIDGE_BUSY"), publication(path):
                pytest.fail("A second publisher reached the transaction")
            assert path.read_bytes() == first
        finally:
            proceed.set()
        future.result(5)
    assert path.read_bytes() == second
    assert not path.with_suffix(".blocked").exists()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows file sharing contract")
def test_windows_reader_handle_blocks_replace_without_exposing_a_partial_file(tmp_path):
    import ctypes
    from ctypes import wintypes

    path = tmp_path / "bridge.csv"
    first = encode_signal(PREDICTION, CONTEXT)
    second = encode_signal({**PREDICTION, "generated_at_utc": 1806}, CONTEXT)
    path.write_bytes(first)
    create = ctypes.WinDLL("kernel32", use_last_error=True).CreateFileW
    create.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    ]
    create.restype = wintypes.HANDLE
    close = ctypes.WinDLL("kernel32", use_last_error=True).CloseHandle
    close.argtypes = [wintypes.HANDLE]
    close.restype = wintypes.BOOL
    # GENERIC_READ, FILE_SHARE_READ (no delete sharing), OPEN_EXISTING.
    handle = create(str(path), 0x80000000, 1, None, 3, 0x80, None)
    assert handle not in (None, ctypes.c_void_p(-1).value)
    try:
        with pytest.raises(ValueError, match="BRIDGE_IO"), publication(path):
            replace_signal(path, second)
        assert path.with_suffix(".blocked").exists()
        assert path.read_bytes() == first
    finally:
        assert close(handle)
    with publication(path):
        replace_signal(path, second)
    assert path.read_bytes() == second
    assert not path.with_suffix(".blocked").exists()
