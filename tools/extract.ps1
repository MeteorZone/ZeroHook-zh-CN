
<#
.SYNOPSIS
  Extracts every string literal and XAML block from an upstream ZeroHook.ps1.
  Output: one JSON file consumed by tools/apply.py and tools/coverage.py.

.DESCRIPTION
  Reads the upstream script with the PowerShell parser, records each StringConstantExpressionAst /
  ExpandableStringExpressionAst with its source offsets and enough context for classification,
  and records the XAML here-strings (value + offsets) so Python can translate them.

  Run with PowerShell 7 (pwsh) or Windows PowerShell 5.1.

.EXAMPLE
  pwsh -NoProfile -File tools/extract.ps1 -SourcePath build/upstream/ZeroHook.ps1 -OutPath build/extract.json
#>
param(
    [Parameter(Mandatory = $true)][string]$SourcePath,
    [Parameter(Mandatory = $true)][string]$OutPath
)

$ErrorActionPreference = "Stop"
$SourcePath = (Resolve-Path -LiteralPath $SourcePath).Path
$OutDir = Split-Path -Parent $OutPath
if ($OutDir -and -not (Test-Path -LiteralPath $OutDir)) { New-Item -ItemType Directory -Path $OutDir -Force | Out-Null }

$src = [System.IO.File]::ReadAllText($SourcePath)
$sha = (Get-FileHash -LiteralPath $SourcePath -Algorithm SHA256).Hash.ToLowerInvariant()
$lines = $src -split "\r?\n"

$tokens = $null; $errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile($SourcePath, [ref]$tokens, [ref]$errors)
if ($errors -and $errors.Count -gt 0) {
    Write-Error ("Upstream script does not parse: " + ($errors[0].Message))
    exit 1
}

$all = $ast.FindAll({ param($a)
    $a -is [System.Management.Automation.Language.StringConstantExpressionAst] -or
    $a -is [System.Management.Automation.Language.ExpandableStringExpressionAst] }, $true)

$out = New-Object System.Collections.Generic.List[object]
$xamlBlocks = New-Object System.Collections.Generic.List[object]

foreach ($s in $all) {
    $isXamlBlock = ($s.Value -match '(?s)<Window|<UserControl')
    if ($isXamlBlock) {
        $xamlBlocks.Add([PSCustomObject]@{
            line = $s.Extent.StartLineNumber
            so   = $s.Extent.StartOffset
            eo   = $s.Extent.EndOffset
            raw  = $s.Extent.Text
            value = $s.Value
        })
        continue
    }

    $typ = if ($s -is [System.Management.Automation.Language.ExpandableStringExpressionAst]) { "expandable" } else { "string" }

    $anc = @()
    $p = $s.Parent
    $depth = 0
    $assignLeft = ""; $assignVar = ""; $rootVar = ""
    $cmdname = ""; $param = ""; $argIndex = -1; $argCount = -1
    $hashkey = ""; $hashRole = ""; $hashDone = $false
    $switchRole = ""; $memberRole = ""; $binRole = ""
    $nearestCmd = $null
    while ($p -and $depth -lt 30) {
        $t = $p.GetType().Name
        $extra = ""
        if ($t -eq "BinaryExpressionAst") {
            $extra = $p.Operator.ToString()
            if (-not $binRole) {
                if ($p.Left.Extent.StartOffset -eq $s.Extent.StartOffset) { $binRole = "left" }
                elseif ($p.Right.Extent.StartOffset -eq $s.Extent.StartOffset) { $binRole = "right" }
            }
        }
        elseif ($t -eq "UnaryExpressionAst") { $extra = $p.TokenKind.ToString() }
        elseif ($t -eq "SwitchClauseAst") {
            if ($p.Condition -and $p.Condition.Count -eq 1 -and $p.Condition[0].Extent.StartOffset -eq $s.Extent.StartOffset) { $switchRole = "case" }
            elseif (-not $switchRole) { $switchRole = "body" }
        }
        elseif ($t -eq "MemberExpressionAst") {
            if ($p.Member.Extent.StartOffset -eq $s.Extent.StartOffset) { $memberRole = "memberName" } else { $memberRole = "target" }
        }
        elseif ($t -eq "InvokeMemberExpressionAst") {
            if ($p.Member.Extent.StartOffset -eq $s.Extent.StartOffset) { $memberRole = "memberName" }
        }
        $anc += [PSCustomObject]@{ t = $t; op = $extra }
        if ($t -eq "CommandAst" -and -not $nearestCmd) { $nearestCmd = $p }
        if ($t -eq "AssignmentStatementAst") {
            if (-not $assignLeft) {
                $assignLeft = $p.Left.Extent.Text
                if ($p.Left -is [System.Management.Automation.Language.VariableExpressionAst]) { $assignVar = $p.Left.VariablePath.UserPath }
            }
            if ($p.Left -is [System.Management.Automation.Language.VariableExpressionAst]) { $rootVar = $p.Left.VariablePath.UserPath }
        }
        if ($t -eq "HashtableAst" -and -not $hashDone) {
            foreach ($kv in $p.KeyValuePairs) {
                if ($kv.Item1.Extent.StartOffset -eq $s.Extent.StartOffset) { $hashRole = "key"; $hashkey = ""; $hashDone = $true; break }
                if ($kv.Item2.Extent.StartOffset -le $s.Extent.StartOffset -and $kv.Item2.Extent.EndOffset -ge $s.Extent.EndOffset) {
                    $hashRole = "value"; $hashkey = $kv.Item1.Extent.Text.Trim([char]39, [char]34); $hashDone = $true; break
                }
            }
        }
        $p = $p.Parent; $depth++
    }

    if ($nearestCmd) {
        $els = $nearestCmd.CommandElements
        for ($i = 0; $i -lt $els.Count; $i++) {
            if ($els[$i].Extent.StartOffset -eq $s.Extent.StartOffset) {
                $argIndex = $i; $argCount = $els.Count
                if ($i -gt 0 -and $els[$i - 1] -is [System.Management.Automation.Language.CommandParameterAst]) { $param = $els[$i - 1].ParameterName }
                break
            }
        }
        $cmdname = $els[0].Extent.Text
    }

    $srcLine = ""
    $ln = $s.Extent.StartLineNumber
    if ($ln -ge 1 -and $ln -le $lines.Count) { $srcLine = $lines[$ln - 1].Trim() }
    if ($srcLine.Length -gt 400) { $srcLine = $srcLine.Substring(0, 400) }

    $nested = @()
    if ($s -is [System.Management.Automation.Language.ExpandableStringExpressionAst]) {
        foreach ($ne in $s.NestedExpressions) {
            $nested += [PSCustomObject]@{ s = $ne.Extent.StartOffset; e = $ne.Extent.EndOffset; txt = $ne.Extent.Text }
        }
    }

    $out.Add([PSCustomObject]@{
        so = $s.Extent.StartOffset; eo = $s.Extent.EndOffset
        line = $s.Extent.StartLineNumber; col = $s.Extent.StartColumnNumber
        typ = $typ; value = $s.Value; raw = $s.Extent.Text
        anc = $anc; cmdname = $cmdname; param = $param; argIndex = $argIndex; argCount = $argCount
        assignLeft = $assignLeft; assignVar = $assignVar; rootVar = $rootVar
        hashkey = $hashkey; hashRole = $hashRole
        switchRole = $switchRole; memberRole = $memberRole; binRole = $binRole
        srcLine = $srcLine; nested = $nested
    })
}

$payload = [PSCustomObject]@{
    sourcePath = $SourcePath
    sourceSha256 = $sha
    extractedAt = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    strings = $out
    xaml = $xamlBlocks
}
$json = $payload | ConvertTo-Json -Depth 8 -Compress
[System.IO.File]::WriteAllText($OutPath, $json, (New-Object System.Text.UTF8Encoding($false)))
Write-Output "extract: $($out.Count) strings, $($xamlBlocks.Count) XAML blocks -> $OutPath"