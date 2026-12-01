"""Compile and exercise the production risk gate with deterministic terminal stubs."""

import shutil
import subprocess
from pathlib import Path

import pytest

from aurum.config import Settings

ROOT = Path(__file__).resolve().parents[1]


def test_account_risk_terminal_contract(tmp_path):
    compiler = shutil.which("g++") or shutil.which("clang++")
    if compiler is None:
        pytest.skip("C++ compiler unavailable for the stubbed MQL5 risk test")

    include = tmp_path / "includes"
    (include / "Aurum").mkdir(parents=True)
    history_name = "AccountRiskHistory.mqh"
    history = (ROOT / "mt5/Include/Aurum" / history_name).read_text(encoding="utf-8")
    # Translate MQL5 dynamic-array declarations only. The reconciliation and file logic
    # use the production source and the fixture supplies the matching terminal APIs.
    for type_name, variable in (
        ("AurumRiskFill", "fills"),
        ("ulong", "ids"),
        ("ulong", "orders"),
        ("AurumRiskPosition", "positions"),
    ):
        declaration = f"{type_name} {variable}[];"
        assert history.count(declaration) == 1
        history = history.replace(declaration, f"std::vector<{type_name}> {variable};")
    (include / "Aurum" / history_name).write_text(history, encoding="utf-8")
    executable = tmp_path / "mql5_account_risk.exe"
    build = subprocess.run(
        [
            compiler,
            "-std=c++17",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-I",
            str(include),
            "-I",
            str(ROOT / "mt5/Include"),
            str(ROOT / "tests/fixtures/mql5_account_risk.cpp"),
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


@pytest.mark.parametrize(
    "overrides",
    [
        {"max_daily_loss_percent": 101},
        {"max_entries_per_day": 2**31},
        {"max_open_positions_per_symbol": 0},
        {"max_consecutive_losses": -1},
        {"loss_cooldown_minutes": True},
        {"loss_cooldown_minutes": 0},
        {"risk_magic": 0},
        {"risk_magic": 2**63},
    ],
)
def test_account_risk_settings_fail_closed(overrides):
    with pytest.raises(ValueError, match="CONFIG_"):
        Settings(**overrides)
