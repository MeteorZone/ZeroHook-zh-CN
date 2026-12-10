#!/usr/bin/env python3
"""DEV ONLY: turn a translated ZeroHook.ps1 into a UI-test variant.

The variant:
  * skips the administrator relaunch when ZEROHOOK_UI_TEST is set,
  * skips the welcome / post-update / NVIDIA notice dialogs,
  * injects a WPF visual-tree dump + RenderTargetBitmap screenshots for the five tabs.

This depends on ZeroHook internals and can break when upstream changes the launch flow.
It is not used by CI.

Usage: python tools/dev/prepare_ui_test.py <translated.ps1> <out-test.ps1>
"""

import sys, os
BASE=os.path.dirname(os.path.abspath(__file__))
src_path=sys.argv[1] if len(sys.argv)>1 else os.path.join(BASE,"tag","ZeroHook-1.3.9","ZeroHook.ps1")
out_path=sys.argv[2] if len(sys.argv)>2 else os.path.join(BASE,"ZeroHook.test.ps1")
s=open(src_path,encoding="utf-8-sig").read()

def repl_once(old,new,label):
    global s
    n=s.count(old)
    assert n==1, (label,n,old[:80])
    s=s.replace(old,new)

repl_once("if (-not $initEnv.IsAdmin) {",
          "if (-not $initEnv.IsAdmin -and -not $env:ZEROHOOK_UI_TEST) {", "elevation")
repl_once("        if ($ShowWelcome -or ($firstLaunch -and -not $alreadyBlocked)) {",
          "        if (-not $env:ZEROHOOK_UI_TEST -and ($ShowWelcome -or ($firstLaunch -and -not $alreadyBlocked))) {", "welcome")
repl_once("        Show-PostUpdateNotice -FirstLaunch:$firstLaunch -AlreadyBlocked:$alreadyBlocked -HadAutoRun:$launchHadAutoRun",
          "        if (-not $env:ZEROHOOK_UI_TEST) { Show-PostUpdateNotice -FirstLaunch:$firstLaunch -AlreadyBlocked:$alreadyBlocked -HadAutoRun:$launchHadAutoRun }", "postupdate")
repl_once("        Show-NvAppTelemetryNoticeOnce",
          "        if (-not $env:ZEROHOOK_UI_TEST) { Show-NvAppTelemetryNoticeOnce }", "nvnotice")

helper = r'''
# ==== UI TEST HARNESS (translation verification only) ====
function Get-ZHWinText {
    param($Win)
    $texts = New-Object System.Collections.Generic.List[string]
    $seen = New-Object 'System.Collections.Generic.HashSet[string]'
    $walk = $null
    $walk = {
        param($node)
        try {
            if ($node -is [System.Windows.FrameworkElement]) {
                $tt = $node.ToolTip
                if ($tt -is [string] -and $tt) { $k = "TT|$tt"; if ($seen.Add($k)) { $texts.Add($k) } }
            }
            if ($node -is [System.Windows.Controls.TextBlock]) {
                $t = $node.Text
                if ($t) { $k = "TB|$t"; if ($seen.Add($k)) { $texts.Add($k) } }
                try { foreach ($inl in $node.Inlines) { if ($inl -is [System.Windows.Documents.Run]) { $it = $inl.Text; if ($it) { $k = "RUN|$it"; if ($seen.Add($k)) { $texts.Add($k) } } } } } catch {}
            }
            if ($node -is [System.Windows.Controls.ContentControl]) {
                $c = $node.Content
                if ($c -is [string] -and $c) { $k = "CC|$c"; if ($seen.Add($k)) { $texts.Add($k) } }
            }
            if ($node -is [System.Windows.Controls.HeaderedContentControl]) {
                $h = $node.Header
                if ($h -is [string] -and $h) { $k = "HC|$h"; if ($seen.Add($k)) { $texts.Add($k) } }
            }
            if ($node -is [System.Windows.Controls.HeaderedItemsControl]) {
                $h = $node.Header
                if ($h -is [string] -and $h) { $k = "HI|$h"; if ($seen.Add($k)) { $texts.Add($k) } }
            }
        } catch {}
        try {
            $n = [System.Windows.Media.VisualTreeHelper]::GetChildrenCount($node)
            for ($i=0; $i -lt $n; $i++) { $ch = [System.Windows.Media.VisualTreeHelper]::GetChild($node,$i); & $walk $ch }
        } catch {}
    }
    & $walk $Win
    return $texts
}

function Save-ZHWindowPng {
    param($Win, [string]$Path)
    try {
        $w = [int][math]::Max(1, $Win.ActualWidth); $h = [int][math]::Max(1, $Win.ActualHeight)
        $bmp = New-Object System.Windows.Media.Imaging.RenderTargetBitmap($w, $h, 96, 96, [System.Windows.Media.PixelFormats]::Pbgra32)
        $bmp.Render($Win)
        $enc = New-Object System.Windows.Media.Imaging.PngBitmapEncoder
        $enc.Frames.Add([System.Windows.Media.Imaging.BitmapFrame]::Create($bmp))
        $fs = [System.IO.File]::Create($Path); try { $enc.Save($fs) } finally { $fs.Close() }
    } catch { }
}


function Wait-Ui {
    param([int]$Ms)
    $frame = New-Object System.Windows.Threading.DispatcherFrame
    $timer = New-Object System.Windows.Threading.DispatcherTimer
    $timer.Interval = [TimeSpan]::FromMilliseconds($Ms)
    $timer.Add_Tick({ $timer.Stop(); $frame.Continue = $false })
    $timer.Start()
    try { [System.Windows.Threading.Dispatcher]::PushFrame($frame) } finally { $timer.Stop() }
}


function Wait-HealthLoaded {
    param($Win)
    $txt = $null
    try { $txt = $Win.FindName("TxtHcSummary") } catch {}
    for ($k = 0; $k -lt 40; $k++) {
        if ($txt -and $txt.Text -and $txt.Text -notmatch 'Checking hardware|正在检查') { return }
        try { Wait-Ui -Ms 500 } catch {}
    }
}

function Invoke-ZHTestDump {
    param($Win, [string]$DumpPath, [string]$PngDir)
    $lines = New-Object System.Collections.Generic.List[string]
    $lines.Add("WINDOW|$($Win.Title)")
    $tabs = $null
    try { $tabs = $Win.FindName("MainTabs") } catch {}
    if ($tabs) {
        $orig = $tabs.SelectedIndex
        for ($i=0; $i -lt $tabs.Items.Count; $i++) {
            $tabs.SelectedIndex = $i
            try { Wait-Ui -Ms 3500 } catch {}
            if ($i -eq 3) { try { Wait-HealthLoaded -Win $Win } catch {} }
            $Win.UpdateLayout()
            try { $Win.Dispatcher.Invoke([System.Action]{}, [System.Windows.Threading.DispatcherPriority]::Render) } catch {}
            $lines.Add("===== TAB $i =====")
            foreach ($t in (Get-ZHWinText $Win)) { $lines.Add($t) }
            if ($PngDir) { Save-ZHWindowPng -Win $Win -Path (Join-Path $PngDir "tab_$i.png") }
            if ($i -eq 3) {
                foreach ($sub in @("BtnDiagTabHealth", "BtnDiagTabDpc", "BtnDiagTabMsi")) {
                    $sb = $null
                    try { $sb = $Win.FindName($sub) } catch {}
                    if (-not $sb) { continue }
                    try { $sb.RaiseEvent((New-Object System.Windows.RoutedEventArgs([System.Windows.Controls.Button]::ClickEvent))) } catch {}
                    try { Wait-Ui -Ms 4500 } catch {}
                    if ($sub -eq "BtnDiagTabHealth") { try { Wait-HealthLoaded -Win $Win } catch {} }
                    $Win.UpdateLayout()
                    $lines.Add("===== SUBTAB $sub =====")
                    foreach ($t in (Get-ZHWinText $Win)) { $lines.Add($t) }
                    if ($PngDir) { Save-ZHWindowPng -Win $Win -Path (Join-Path $PngDir ("sub_" + $sub + ".png")) }
                }
            }
        }
        $tabs.SelectedIndex = $orig
        $Win.UpdateLayout()
    } else {
        foreach ($t in (Get-ZHWinText $Win)) { $lines.Add($t) }
    }
    [System.IO.File]::WriteAllLines($DumpPath, $lines, (New-Object System.Text.UTF8Encoding($false)))
}
'''
inject_point = "[void]$Window.ShowDialog()"
assert s.count(inject_point)==1
s = s.replace(inject_point, helper + r'''
if ($env:ZEROHOOK_UI_TEST) {
    $Script:ZHTestWindow = $Window
    $Script:ZHTestTimer = New-Object System.Windows.Threading.DispatcherTimer
    $Script:ZHTestTimer.Interval = [TimeSpan]::FromMilliseconds(3000)
    $Script:ZHTestTicks = 0
    $Script:ZHTestTimer.Add_Tick({
        $Script:ZHTestTicks++
        if ($Script:ZHTestTicks -lt 6) { return }
        $Script:ZHTestTimer.Stop()
        try {
            $dump = $env:ZEROHOOK_UI_DUMP
            $png = $env:ZEROHOOK_UI_PNG
            if ($png -and -not (Test-Path $png)) { [void][System.IO.Directory]::CreateDirectory($png) }
            Invoke-ZHTestDump -Win $Script:ZHTestWindow -DumpPath $dump -PngDir $png
        } catch {
            try { [System.IO.File]::WriteAllText($env:ZEROHOOK_UI_DUMP, "ERR " + $_.Exception.ToString()) } catch {}
        }
        if ($env:ZEROHOOK_UI_DIALOGS) {
            $baseDump = $env:ZEROHOOK_UI_DUMP
            $pngDir = $env:ZEROHOOK_UI_PNG
            $nl = [string][char]13 + [string][char]10
            foreach ($bn in $env:ZEROHOOK_UI_DIALOGS.Split(',')) {
                $btn = $null
                try { $btn = $Script:ZHTestWindow.FindName($bn) } catch {}
                if (-not $btn) { [System.IO.File]::AppendAllText($baseDump, $nl + "MISSING-BUTTON|$bn", (New-Object System.Text.UTF8Encoding($false))); continue }
                $script:ZHDlgTimer = New-Object System.Windows.Threading.DispatcherTimer
                $script:ZHDlgTimer.Interval = [TimeSpan]::FromMilliseconds(3000)
                $script:ZHDlgName = $bn
                $script:ZHDlgBase = $baseDump
                $script:ZHDlgPng = $pngDir
                $script:ZHDlgMain = $Script:ZHTestWindow
                $script:ZHDlgTimer.Add_Tick({
                    $script:ZHDlgTimer.Stop()
                    try {
                        $outLines = New-Object System.Collections.Generic.List[string]
                        $outLines.Add("DIALOG-BUTTON|$($script:ZHDlgName)")
                        $n = 0
                        foreach ($w in @([System.Windows.Application]::Current.Windows)) {
                            if ($w -eq $script:ZHDlgMain) { continue }
                            $n++
                            $outLines.Add("DIALOG|$($w.Title)")
                            foreach ($t in (Get-ZHWinText $w)) { $outLines.Add($t) }
                            if ($script:ZHDlgPng) { Save-ZHWindowPng -Win $w -Path (Join-Path $script:ZHDlgPng ("dlg_" + $script:ZHDlgName + "_$n.png")) }
                            try { $w.Close() } catch {}
                        }
                        if ($n -eq 0) { $outLines.Add("DIALOG|NONE") }
                        [System.IO.File]::AppendAllLines($script:ZHDlgBase, $outLines, (New-Object System.Text.UTF8Encoding($false)))
                    } catch { }
                })
                $script:ZHDlgTimer.Start()
                try { $btn.RaiseEvent((New-Object System.Windows.RoutedEventArgs([System.Windows.Controls.Button]::ClickEvent))) } catch { }
            }
        }
        try { $Script:ZHTestWindow.Close() } catch {}
    })
    $Script:ZHTestWindow.Add_Loaded({ $Script:ZHTestTimer.Start() })
}
[void]$Window.ShowDialog()''')
open(out_path,"w",encoding="utf-8-sig",newline="").write(s)
print("wrote", out_path, len(s))