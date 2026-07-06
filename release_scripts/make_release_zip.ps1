$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

$version = (Get-Content -LiteralPath ".\VERSION" -Raw).Trim()
if ($version -notmatch '^\d+\.\d+$') {
    throw "VERSION 格式必須是 主版號.次版號，例如 1.1、1.2、2.0。"
}
$appName = "樣品盤檢測系統_$version"

& ".\release_scripts\build_exe.ps1"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$distDir = ".\packaged_app\$appName"
if (Test-Path $distDir) {
    Get-ChildItem -LiteralPath $distDir -File -Filter "使用說明_樣品盤檢測系統_*.*" | Remove-Item -Force
    foreach ($generatedDir in @("logs", "records", ".matplotlib", ".ultralytics")) {
        $generatedPath = Join-Path $distDir $generatedDir
        if (Test-Path $generatedPath) {
            Remove-Item -LiteralPath $generatedPath -Recurse -Force
        }
    }
}

if (-not (Test-Path ".\customer_release")) {
    New-Item -ItemType Directory -Path ".\customer_release" | Out-Null
}

$zipPath = ".\customer_release\$appName.zip"
if (Test-Path $zipPath) {
    Remove-Item -LiteralPath $zipPath -Force
}

tar -a -cf $zipPath -C ".\packaged_app" $appName

Write-Host ""
Write-Host "客戶交付檔：customer_release\$appName.zip"
