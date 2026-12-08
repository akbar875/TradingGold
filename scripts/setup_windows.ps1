param([ValidateNotNullOrEmpty()][string]$Python = "py")
$ErrorActionPreference = "Stop"
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    if (!(Get-Command -Name $Python -CommandType Application -ErrorAction SilentlyContinue)) {
        throw "SETUP_PYTHON_UNAVAILABLE: Pasang Python 3.11+ 64-bit atau sertakan -Python dengan path python.exe."
    }
    & $Python -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) and sys.maxsize > 2**32 else 1)'
    if ($LASTEXITCODE -ne 0) {
        throw "SETUP_PYTHON_UNSUPPORTED: Periksa py -0p atau sertakan -Python dengan path Python 3.11+ 64-bit."
    }
    & $Python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "SETUP_VENV_FAILED: Periksa output venv, interpreter, serta izin folder repo dan TEMP." }
    $venvPython = '.\.venv\Scripts\python.exe'
    & $venvPython -m pip install -e '.[dev,ml,dashboard]'
    if ($LASTEXITCODE -ne 0) { throw "SETUP_DEPENDENCIES_FAILED: Periksa output pip dan akses package index." }
    & $venvPython -m aurum.cli doctor --offline
    if ($LASTEXITCODE -ne 0) { throw "SETUP_OFFLINE_DOCTOR_FAILED: Periksa reason pada output doctor." }
} finally { Pop-Location }
