$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

& ".\release_scripts\build_exe.ps1"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if (-not (Test-Path ".\customer_release")) {
    New-Item -ItemType Directory -Path ".\customer_release" | Out-Null
}

$zipPath = ".\customer_release\樣品盤檢測系統_1.0.zip"
if (Test-Path $zipPath) {
    Remove-Item -LiteralPath $zipPath -Force
}

tar -a -cf $zipPath -C ".\packaged_app" "樣品盤檢測系統_1.0"

Write-Host ""
Write-Host "客戶交付檔：customer_release\樣品盤檢測系統_1.0.zip"
