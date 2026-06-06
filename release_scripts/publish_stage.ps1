param(
    [Parameter(Mandatory = $true)]
    [string]$Message
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

$changes = git status --porcelain
if (-not $changes) {
    Write-Host "沒有可上傳的變更。"
    exit 0
}

git add -A

$staged = git diff --cached --name-only
if (-not $staged) {
    Write-Host "沒有可提交的變更。"
    exit 0
}

git commit -m $Message
git push origin main

Write-Host ""
Write-Host "階段成果已上傳到 GitHub main。"
