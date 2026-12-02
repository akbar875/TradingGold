import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def project_market_safety_adapter(tmp_path: Path) -> None:
    terminal_adapter = ROOT / "mt5/Include/Aurum/MarketSafetyTerminal.mqh"
    source = terminal_adapter.read_text()
    # Translate MQL5 dynamic arrays to the vector type used by the terminal stub.
    for item, name in (
        ("datetime", "m_events"),
        ("MqlCalendarValue", "values"),
        ("MqlCalendarEvent", "catalog"),
    ):
        source, matches = re.subn(
            rf"\b{item}\s+{name}\[\];", f"std::vector<{item}> {name};", source
        )
        assert matches == 1
    projected = tmp_path / "Aurum" / terminal_adapter.name
    projected.parent.mkdir()
    projected.write_text(source)


@pytest.mark.parametrize("fixture", ["mql5_indicators", "mql5_market_safety"])
def test_mql5_contract_with_stubbed_terminal(tmp_path, fixture):
    compiler = shutil.which("g++") or shutil.which("clang++")
    if compiler is None:
        pytest.skip("C++ compiler unavailable for the stubbed MQL5 contract test")
    if fixture == "mql5_market_safety":
        project_market_safety_adapter(tmp_path)
    executable = tmp_path / f"{fixture}.exe"
    build = subprocess.run(
        [
            compiler,
            "-std=c++17",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-I",
            str(tmp_path),
            "-I",
            str(ROOT / "mt5/Include"),
            str(ROOT / "tests/fixtures" / f"{fixture}.cpp"),
            "-o",
            str(executable),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert build.returncode == 0, build.stdout + build.stderr
    result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=10)
    assert result.returncode == 0, result.stdout + result.stderr
