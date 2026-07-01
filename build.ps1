# Docker Socket Forward - Build EXE script
# Usage: powershell -ExecutionPolicy Bypass -File build.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Docker Socket Forward - Build EXE" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 1. Ensure PyInstaller is available
Write-Host "[1/3] Checking PyInstaller ..." -ForegroundColor Yellow
$pyi = Get-Command pyinstaller -ErrorAction SilentlyContinue
if (-not $pyi) {
    Write-Host "      Installing PyInstaller ..." -ForegroundColor Gray
    pip install pyinstaller
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller install failed" }
}
Write-Host "      OK" -ForegroundColor Green

# 2. Clean old build artifacts
Write-Host "[2/3] Cleaning old builds ..." -ForegroundColor Yellow
if (Test-Path build) { Remove-Item -Recurse -Force build }
if (Test-Path dist)  { Remove-Item -Recurse -Force dist }
Write-Host "      Cleaned build/ and dist/" -ForegroundColor Green

# 3. Run PyInstaller
Write-Host "[3/3] Building EXE ..." -ForegroundColor Yellow
pyinstaller --clean docker_forward.spec

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "BUILD FAILED!" -ForegroundColor Red
    exit 1
}

# 4. Show results
$exe = Get-Item "dist\DockerSocketForward.exe"
$sizeMB = "{0:N1} MB" -f ($exe.Length / 1MB)

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  BUILD SUCCESS" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  File: $($exe.FullName)" -ForegroundColor White
Write-Host "  Size: $sizeMB" -ForegroundColor White
Write-Host ""
