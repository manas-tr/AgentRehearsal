param([switch]$WithTests)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment.' }
}
& .\.venv\Scripts\python.exe setup_check.py
if ($LASTEXITCODE -ne 0) { throw 'Interpreter check failed.' }
if ($WithTests) {
    & .\.venv\Scripts\python.exe -m pip install -r requirements-test.txt
    if ($LASTEXITCODE -ne 0) { throw 'Test dependency installation failed.' }
}
