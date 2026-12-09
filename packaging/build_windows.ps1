param(
    [string]$Version = "2.0.0",
    [string]$PythonExe = "python"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $ProjectRoot

try {
    Write-Host "=== 1. Running unit tests ===" -ForegroundColor Cyan
    & $PythonExe -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { throw "Unit tests failed" }

    Write-Host "=== 2. Building standalone EXE with PyInstaller ===" -ForegroundColor Cyan
    & $PythonExe -m PyInstaller --clean --noconfirm packaging\deepseek_balance.spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }

    $PortableZip = Join-Path $ProjectRoot "dist\DeepSeekBalance-Portable-v$Version-win64.zip"
    Write-Host "=== 3. Creating portable ZIP: $PortableZip ===" -ForegroundColor Cyan
    if (Test-Path $PortableZip) { Remove-Item $PortableZip -Force }
    Compress-Archive -Path (Join-Path $ProjectRoot "dist\DeepSeekBalance") -DestinationPath $PortableZip -Force

    $IsccCandidates = @(
        "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        "C:\Program Files\Inno Setup 6\ISCC.exe",
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    )
    $Iscc = $IsccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1

    if ($Iscc) {
        Write-Host "=== 4. Compiling Windows Setup Installer via Inno Setup ===" -ForegroundColor Cyan
        & $Iscc "/DMyAppVersion=$Version" packaging\installer.iss
        if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed" }
    } else {
        Write-Host "=== 4. Inno Setup (ISCC.exe) not installed locally; skipped Setup.exe ===" -ForegroundColor Yellow
    }

    Write-Host "=== Build complete ===" -ForegroundColor Green
    Get-ChildItem (Join-Path $ProjectRoot "dist") | Select-Object Name, Length
}
finally {
    Pop-Location
}
