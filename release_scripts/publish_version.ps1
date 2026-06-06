param(
    [Parameter(Mandatory = $true)]
    [string]$Version,

    [string]$Message = "",

    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

if ($Version -notmatch '^\d+\.\d+$') {
    throw "版本格式必須是 主版號.次版號，例如 1.1、1.2、2.0。"
}

if ([string]::IsNullOrWhiteSpace($Message)) {
    $Message = "Release version $Version"
}

Set-Content -LiteralPath ".\VERSION" -Value $Version -Encoding UTF8

$config = Get-Content -LiteralPath ".\config.json" -Raw | ConvertFrom-Json
$config.model_version = $Version
$config | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath ".\config.json" -Encoding UTF8

if (-not $SkipBuild) {
    & ".\release_scripts\make_release_zip.ps1"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$tagName = "v$Version"
git add -A

$staged = git diff --cached --name-only
if ($staged) {
    git commit -m $Message
}

git rev-parse -q --verify "refs/tags/$tagName" *> $null
if ($LASTEXITCODE -eq 0) {
    throw "Tag $tagName 已存在。若要重發版本，請先人工確認是否要移動 tag。"
}

git tag -a $tagName -m "Version $Version"
git push origin main
git push origin $tagName

Write-Host ""
Write-Host "已發布：$tagName"
