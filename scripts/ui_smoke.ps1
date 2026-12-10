<#
.SYNOPSIS
  DEV ONLY: build an asInvoker UI-test build and dump the WPF text/screenshots.

.DESCRIPTION
  Requires build/build-src and build/ZeroHook.zh.ps1 from scripts/build_local.ps1.
  Output: build/ui-smoke/ui-dump.txt and build/ui-smoke/tab_*.png
#>
param(
    [string]$Python = "python"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    if (-not (Test-Path "build/build-src/ZeroHook.ps1")) { throw "run scripts/build_local.ps1 first" }
    if (-not (Test-Path "build/ZeroHook.zh.ps1")) { throw "run scripts/build_local.ps1 first" }

    Write-Host "== preparing UI-test script =="
    & $Python "tools/dev/prepare_ui_test.py" "build/ZeroHook.zh.ps1" "build/ZeroHook.zh.test.ps1"
    if ($LASTEXITCODE -ne 0) { throw "prepare_ui_test failed" }

    $src = Join-Path (Get-Location) "build/ui-src"
    if (Test-Path $src) { Remove-Item $src -Recurse -Force }
    Copy-Item "build/build-src" $src -Recurse
    Copy-Item "build/ZeroHook.zh.test.ps1" (Join-Path $src "ZeroHook.ps1") -Force
    $manPath = Join-Path $src "launcher/ZeroHook.manifest"
    $man = Get-Content -LiteralPath $manPath -Raw
    $man = $man -replace 'requireAdministrator', 'asInvoker'
    [System.IO.File]::WriteAllText($manPath, $man, (New-Object System.Text.UTF8Encoding($false)))

    Write-Host "== compiling UI-test exe =="
    $outDir = Join-Path (Get-Location) "build/ui-smoke"
    New-Item -ItemType Directory -Force -Path $outDir | Out-Null
    $exe = Join-Path $outDir "ZeroHook-test.exe"
    $wps = Join-Path $env:WINDIR "System32\WindowsPowerShell\v1.0\powershell.exe"
    & $wps -NoProfile -ExecutionPolicy Bypass -File (Join-Path $src "Build-ZeroHook.ps1") -OutputFile $exe
    if ($LASTEXITCODE -ne 0) { throw "compile failed" }

    Write-Host "== running UI test =="
    $dump = Join-Path $outDir "ui-dump.txt"
    $png = Join-Path $outDir "png"
    New-Item -ItemType Directory -Force -Path $png | Out-Null
    Remove-Item $dump -ErrorAction SilentlyContinue
    $env:ZEROHOOK_UI_TEST = "1"
    $env:ZEROHOOK_UI_DUMP = $dump
    $env:ZEROHOOK_UI_PNG = $png
    $env:ZEROHOOK_UI_DIALOGS = ""
    & $exe
    $deadline = (Get-Date).AddSeconds(90)
    while ((Get-Date) -lt $deadline) {
        if (Test-Path $dump) { break }
        Start-Sleep -Milliseconds 500
    }
    Start-Sleep -Seconds 2
    Get-Process | Where-Object { $_.ProcessName -match 'ZeroHook' } | Stop-Process -Force -ErrorAction SilentlyContinue
    if (-not (Test-Path $dump)) { throw "no UI dump produced" }
    Write-Host "== done =="
    Write-Host "dump: $dump"
    Write-Host "screenshots: $png"
} finally {
    Pop-Location
}
