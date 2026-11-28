$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

& "$ProjectRoot\build_exe.ps1"

$IsccCandidates = @(
    "${env:LOCALAPPDATA}\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles}\Inno Setup 6\ISCC.exe"
)

$Iscc = $IsccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) {
    $Cmd = Get-Command iscc -ErrorAction SilentlyContinue
    if ($Cmd) { $Iscc = $Cmd.Source }
}

if (-not $Iscc) {
    throw "Inno Setup 6 (ISCC.exe) not found. Install it with: winget install JRSoftware.InnoSetup"
}

$InitContent = Get-Content "$ProjectRoot\src\win_translator\__init__.py" -Raw
if ($InitContent -match '__version__\s*=\s*"([^"]+)"') {
    $AppVersion = $Matches[1]
} else {
    $AppVersion = "1.0.0"
}

& $Iscc "/DMyAppVersion=$AppVersion" "$ProjectRoot\installer\WinTranslator.iss"
Remove-Item -Recurse -Force "$ProjectRoot\dist\WinTranslator" -ErrorAction SilentlyContinue
Write-Host "Installer build complete: $ProjectRoot\dist\WinTranslatorSetup.exe"
