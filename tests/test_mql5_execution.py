"""Exercise the production execution adapters with simulated terminal state."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def project_entry_flow(tmp_path: Path) -> None:
    sources = {
        "mt5/Include/Aurum/AccountRiskState.mqh": ("AurumAddAccountRiskBlocks",),
        "mt5/Experts/Aurum_Expert_AI_XAUUSD.mq5": (
            "ApplyEntryAI",
            "ReadTradePlan",
            "ReadPositionSize",
            "ExecutionContextMatches",
            "TryDemoEntry",
            "ProcessDemoJournal",
            "RunDemoExecution",
            "CheckDemoTick",
        ),
    }
    functions = []
    for path, names in sources.items():
        source = (ROOT / path).read_text(encoding="utf-8")
        for name in names:
            matches = re.findall(rf"^\w+ {name}\(.*?^  \}}", source, re.M | re.S)
            assert len(matches) == 1, f"Could not project {name} from {path}"
            functions.extend(matches)
    # The selected MQL5 functions are valid C++ with the fixture's terminal adapters.
    (tmp_path / "entry_flow.hpp").write_text("\n\n".join(functions) + "\n", encoding="utf-8")


@pytest.mark.parametrize("fixture", ["mql5_demo_execution", "mql5_entry_flow"])
def test_demo_execution_terminal_contract(tmp_path, fixture):
    compiler = shutil.which("g++") or shutil.which("clang++")
    if compiler is None:
        pytest.skip("C++ compiler unavailable for the stubbed MQL5 execution test")

    # The fixture supplies the CTrade API used by the production include.
    trade = tmp_path / "Trade"
    trade.mkdir()
    (trade / "Trade.mqh").touch()
    if fixture == "mql5_entry_flow":
        project_entry_flow(tmp_path)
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
