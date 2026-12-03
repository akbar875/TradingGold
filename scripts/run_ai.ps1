param(
    [Parameter(Mandatory)][string]$History,
    [Parameter(Mandatory)][string]$ModelVersion,
    [string]$Symbol = "XAUUSD",
    [string]$Registry = "models",
    [string]$Python = ".\.venv\Scripts\python.exe"
)
$ErrorActionPreference = "Stop"
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    & $Python -m aurum.cli run --once --symbol $Symbol --history $History `
        --model-version $ModelVersion --registry $Registry
    if ($LASTEXITCODE -ne 0) { throw "Publikasi bridge gagal. Lihat reason_code pada keluaran CLI." }
} finally { Pop-Location }
