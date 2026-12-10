<#
.SYNOPSIS
  Validates a built ZeroHook.exe against the translated script it was built from.

.DESCRIPTION
  Checks that the script parses, that the version baked into the exe matches $AppVersion,
  and that the embedded MainScript resource is byte-for-byte the translated script.
  Exit code 1 on any mismatch.
#>
param(
    [Parameter(Mandatory = $true)][string]$ScriptPath,
    [Parameter(Mandatory = $true)][string]$ExePath
)
$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $ScriptPath -PathType Leaf)) { throw "missing script: $ScriptPath" }
if (-not (Test-Path -LiteralPath $ExePath -PathType Leaf)) { throw "missing exe: $ExePath" }

$tokens = $null; $errors = $null
[void][System.Management.Automation.Language.Parser]::ParseFile((Resolve-Path -LiteralPath $ScriptPath).Path, [ref]$tokens, [ref]$errors)
if ($errors -and $errors.Count -gt 0) {
    throw "translated script has $($errors.Count) parse error(s), first: $($errors[0].Message)"
}
Write-Output "parse: OK"

$src = [System.IO.File]::ReadAllText((Resolve-Path -LiteralPath $ScriptPath).Path, (New-Object System.Text.UTF8Encoding($false)))
if (-not ($src -match '(?m)^\$AppVersion\s*=\s*"([^"]+)"')) { throw "no AppVersion in script" }
$appVersion = $Matches[1]

$asm = [System.Reflection.Assembly]::LoadFile((Resolve-Path -LiteralPath $ExePath).Path)
$names = @($asm.GetManifestResourceNames())
$resName = $names | Where-Object { $_ -like '*ZeroHook.Properties.Resources.resources' } | Select-Object -First 1
if (-not $resName) { throw "no embedded resources in exe (names: $($names -join ', '))" }
$stream = $asm.GetManifestResourceStream($resName)
$reader = New-Object System.Resources.ResourceReader($stream)
$embedded = $null
foreach ($entry in $reader) {
    if ($entry.Key -eq 'MainScript') { $embedded = [string]$entry.Value; break }
}
$reader.Close(); $stream.Close()
if ($null -eq $embedded) { throw "MainScript resource not found" }
if ($embedded -ne $src) { throw "embedded script differs from build/ZeroHook.zh.ps1" }
Write-Output "embedded script: OK"

$vi = (Get-Item -LiteralPath $ExePath).VersionInfo
if ("$($vi.ProductVersion)" -notmatch [regex]::Escape($appVersion)) {
    throw "exe ProductVersion $($vi.ProductVersion) does not match script $appVersion"
}
Write-Output "version: OK ($appVersion)"
Write-Output "verify: OK"
