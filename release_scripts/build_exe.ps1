$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

$version = (Get-Content -LiteralPath ".\VERSION" -Raw).Trim()
if ($version -notmatch '^\d+\.\d+$') {
    throw "VERSION 格式必須是 主版號.次版號，例如 1.1、1.2、2.0。"
}
$appName = "樣品盤檢測系統_$version"
$env:YOLO_CONFIG_DIR = Join-Path $root.Path ".ultralytics"
$env:MPLCONFIGDIR = Join-Path $root.Path ".matplotlib"
New-Item -ItemType Directory -Path $env:YOLO_CONFIG_DIR -Force | Out-Null
New-Item -ItemType Directory -Path $env:MPLCONFIGDIR -Force | Out-Null

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    py -3 -m venv .venv
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$depsOk = $false
& ".\.venv\Scripts\python.exe" -c "import flask, numpy, cv2, PIL, ultralytics, torch, PyInstaller"
if ($LASTEXITCODE -eq 0) {
    $depsOk = $true
}

if (-not $depsOk) {
    & ".\.venv\Scripts\python.exe" -m pip install -r requirements-build.txt
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& ".\.venv\Scripts\python.exe" -m PyInstaller --noconfirm --distpath "packaged_app" --workpath "packaging_work" "release_packaging\樣品盤檢測系統.spec"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$distDir = ".\packaged_app\$appName"
if (Test-Path $distDir) {
    Copy-Item -LiteralPath ".\project_documents\使用說明_樣品盤檢測系統.md" -Destination "$distDir\使用說明_樣品盤檢測系統_$version.md" -Force
    Copy-Item -LiteralPath ".\project_documents\使用說明_樣品盤檢測系統.txt" -Destination "$distDir\使用說明_樣品盤檢測系統_$version.txt" -Force
}

Write-Host ""
Write-Host "打包完成：packaged_app\$appName\$appName.exe"
