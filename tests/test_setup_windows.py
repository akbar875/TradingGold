"""Windows onboarding rejects unusable Python launchers before creating a venv."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SETUP = Path(__file__).resolve().parents[1] / "scripts" / "setup_windows.ps1"
PWSH = shutil.which("pwsh")
pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or PWSH is None, reason="Windows PowerShell setup contract"
)


@pytest.mark.parametrize(
    ("launcher_exists", "reason"),
    [(False, "SETUP_PYTHON_UNAVAILABLE"), (True, "SETUP_PYTHON_UNSUPPORTED")],
)
def test_setup_rejects_unusable_python_before_venv(tmp_path, launcher_exists, reason):
    scripts = tmp_path / "repo with spaces" / "scripts"
    scripts.mkdir(parents=True)
    setup = shutil.copy2(SETUP, scripts)
    launcher = tmp_path / "python fixture.cmd"
    if launcher_exists:
        launcher.write_text('@echo off\r\nif "%~1"=="-c" exit /b 1\r\necho UNEXPECTED_CALL\r\n')

    result = subprocess.run(
        [PWSH, "-NoProfile", "-File", setup, "-Python", str(launcher)],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )

    assert result.returncode != 0
    assert reason in result.stderr
    assert "UNEXPECTED_CALL" not in result.stdout
    assert "BROKER_NOT_CHECKED" not in result.stdout
    assert not (scripts.parent / ".venv").exists()
