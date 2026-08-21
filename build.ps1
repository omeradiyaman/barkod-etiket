# BarkodEtiket.exe olusturur (tek dosya, kurulum gerektirmez).
# Kullanim:  powershell -ExecutionPolicy Bypass -File build.ps1

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

$python = "python"
if ($env:PYTHON) { $python = $env:PYTHON }

& $python -m pip install --upgrade pip
& $python -m pip install -r requirements.txt
& $python -m PyInstaller --noconfirm --clean BarkodEtiket.spec

Write-Host ""
Write-Host "Hazir: $PSScriptRoot\dist\BarkodEtiket.exe"
