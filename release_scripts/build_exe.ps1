$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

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

& ".\.venv\Scripts\python.exe" -m PyInstaller --noconfirm --distpath "packaged_app" --workpath "packaging_work" "release_packaging\樣品盤檢測系統_1.0.spec"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$distDir = ".\packaged_app\樣品盤檢測系統_1.0"
if (Test-Path $distDir) {
    Copy-Item -LiteralPath ".\project_documents\使用說明_樣品盤檢測系統_1.0.md" -Destination "$distDir\使用說明_樣品盤檢測系統_1.0.md" -Force
    Copy-Item -LiteralPath ".\project_documents\使用說明_樣品盤檢測系統_1.0.txt" -Destination "$distDir\使用說明_樣品盤檢測系統_1.0.txt" -Force
}

Write-Host ""
Write-Host "打包完成：packaged_app\樣品盤檢測系統_1.0\樣品盤檢測系統_1.0.exe"
