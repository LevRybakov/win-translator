$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

if (-not (Test-Path ".venv")) {
    python -m venv .venv
}

.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

.\.venv\Scripts\python.exe "scripts\generate_icon.py"

.\.venv\Scripts\pyinstaller.exe `
    --noconfirm `
    --onefile `
    --windowed `
    --name "WinTranslator" `
    --icon "assets\WinTranslator.ico" `
    --paths "src" `
    "src\win_translator\app.py"

Write-Host "Build complete: $ProjectRoot\dist\WinTranslator.exe"
