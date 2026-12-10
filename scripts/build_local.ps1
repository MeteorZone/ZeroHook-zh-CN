<#
.SYNOPSIS
  One-command local build of the Simplified Chinese ZeroHook.exe.

.DESCRIPTION
  Fetches the upstream source for a tag (default: latest), extracts strings, checks translation
  coverage, applies translations, builds the exe with the upstream build script and verifies it.

.EXAMPLE
  pwsh -NoProfile -File scripts/build_local.ps1
  pwsh -NoProfile -File scripts/build_local.ps1 -Tag v1.3.9
#>
param(
    [string]$Tag = "latest",
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    New-Item -ItemType Directory -Force -Path "build", "dist" | Out-Null

    Write-Host "== fetching upstream ($Tag) =="
    $fetchOut = & $Python "tools/fetch_upstream.py" --tag $Tag --out "build/upstream-src" --print-tag 2>&1
    $fetchOut | ForEach-Object { Write-Host $_ }
    $fetchedTag = @($fetchOut | Where-Object { "$_" -match '^v?\d+\.\d+\.\d+' })[-1]
    if (-not $fetchedTag) { throw "could not read fetched tag" }

    Write-Host "== extracting strings =="
    & pwsh -NoProfile -ExecutionPolicy Bypass -File "tools/extract.ps1" -SourcePath "build/upstream-src/ZeroHook.ps1" -OutPath "build/extract.json"
    if ($LASTEXITCODE -ne 0) { throw "extraction failed" }

    Write-Host "== checking translation coverage =="
    & $Python "tools/coverage.py" --extract "build/extract.json" --catalog "translations/zh-CN.json" --allowed "translations/allowed-untranslated.json" --out "build/coverage.json" --strict
    if ($LASTEXITCODE -ne 0) { throw "coverage check failed: translate the missing strings first (see build/coverage.json)" }

    Write-Host "== checking diagnostics/error tab coverage =="
    & $Python "tools/check_regions.py" --source "build/upstream-src/ZeroHook.ps1" --extract "build/extract.json" --catalog "translations/zh-CN.json" --allowed "translations/allowed-untranslated.json" --regions-allowed "translations/regions-allowed.json" --regions "tools/regions.json" --out "build/regions-report.json"
    if ($LASTEXITCODE -ne 0) { throw "diagnostics/error tab coverage failed: translate the new strings or add them to translations/regions-allowed.json" }

    Write-Host "== applying translations =="
    & $Python "tools/apply.py" --source "build/upstream-src/ZeroHook.ps1" --extract "build/extract.json" --catalog "translations/zh-CN.json" --config "config.json" --out "build/ZeroHook.zh.ps1" --report "build/apply-report.json" --strict
    if ($LASTEXITCODE -ne 0) { throw "apply failed" }

    Write-Host "== preparing build tree =="
    & $Python "tools/prepare_source.py" --upstream-dir "build/upstream-src" --translated-script "build/ZeroHook.zh.ps1" --out-dir "build/build-src"

    Write-Host "== compiling ZeroHook.exe =="
    $wps = Join-Path $env:WINDIR "System32\WindowsPowerShell\v1.0\powershell.exe"
    & $wps -NoProfile -ExecutionPolicy Bypass -File "build/build-src/Build-ZeroHook.ps1" -OutputFile (Join-Path (Get-Location) "dist/ZeroHook.exe")
    if ($LASTEXITCODE -ne 0) { throw "compile failed" }

    Write-Host "== verifying binary =="
    & pwsh -NoProfile -ExecutionPolicy Bypass -File "tools/verify_build.ps1" -ScriptPath "build/ZeroHook.zh.ps1" -ExePath "dist/ZeroHook.exe"
    if ($LASTEXITCODE -ne 0) { throw "verification failed" }

    $hash = (Get-FileHash -LiteralPath "dist/ZeroHook.exe" -Algorithm SHA256).Hash.ToLowerInvariant()
    Set-Content -LiteralPath "dist/SHA256SUMS.txt" -Value ("$hash  ZeroHook.exe") -Encoding ascii
    Write-Host "== done =="
    Write-Host "tag:     $fetchedTag"
    Write-Host "exe:     dist/ZeroHook.exe"
    Write-Host "sha256:  $hash"
} finally {
    Pop-Location
}
