#Requires -Version 7.0
# SPDX-License-Identifier: MIT
# From an extracted ZIP, or from tools/ in a checkout on the baseline machine.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Scores,
    [Parameter(Mandatory)][string]$Out,
    [string]$Baseline,
    [switch]$CliOnly,
    [string]$Bin = $PSScriptRoot
)
$ErrorActionPreference = 'Stop'
$cli = Join-Path $Bin $(if ($IsWindows) { 'bscore.exe' } else { 'bscore' })
$studio = Join-Path $Bin $(if ($IsWindows) { 'studio.exe' } else { 'studio' })
$files = @(Get-ChildItem -LiteralPath $Scores -File | Where-Object { $_.Extension -in '.mscx','.mscz' } | Sort-Object Name)
if (!$files.Count) { throw "No scores in $Scores" }
if (Test-Path -LiteralPath $Out) { throw "Choose a new results directory. $Out already exists" }
$Out = (New-Item -ItemType Directory -Path $Out).FullName
$failed = [Collections.Generic.List[string]]::new()

function Invoke-ScoreProgram([string]$Program, [string[]]$Arguments) {
    $start = [Diagnostics.ProcessStartInfo]::new($Program)
    $start.UseShellExecute = $false
    foreach ($value in $Arguments) { $start.ArgumentList.Add($value) }
    $process = [Diagnostics.Process]::Start($start)
    try {
        if (!$process.WaitForExit(600000)) { $process.Kill($true); throw "Timeout running $Program" }
        if ($process.ExitCode) { throw "$Program exited with code $($process.ExitCode)" }
    } finally { $process.Dispose() }
}

function Test-ScoreStep([string]$Name, [scriptblock]$Step) {
    try {
        & $Step
        "PASS $Name"
    } catch {
        $failed.Add("$Name - $_")
        "FAIL $Name - $_"
    }
}

function Assert-ScoreHeader([string]$Path, [string]$Hex, [int]$Minimum) {
    $f = [IO.File]::OpenRead($Path)
    try {
        $bytes = [byte[]]::new($Hex.Length / 2)
        if ($f.Length -lt $Minimum -or $f.Read($bytes, 0, $bytes.Length) -ne $bytes.Length -or
            [BitConverter]::ToString($bytes).Replace('-', '') -ne $Hex) { throw "Invalid output $Path" }
    } finally { $f.Dispose() }
}

$draw = "$Out/drawdata"
Test-ScoreStep 'DrawData corpus' {
    $stage = (New-Item -ItemType Directory -Path "$Out/input").FullName
    foreach ($file in $files) {
        # Preserve both extensions in the result key, matching test-linux.sh.
        [IO.File]::Copy($file.FullName, "$stage/$($file.Name)$($file.Extension)")
    }
    Invoke-ScoreProgram $cli @('-F','-t','--diagnostic-gen-drawdata',$stage,'--diagnostic-output',$draw)
    $mismatches = foreach ($file in $files) {
        $key = "$($file.Name).json"
        if (![IO.File]::Exists("$draw/$key") -or !(Get-Item -LiteralPath "$draw/$key").Length) { "missing $key" }
        elseif ($Baseline) {
            if (![IO.File]::Exists("$Baseline/$key")) { "no baseline $key" }
            elseif ((Get-FileHash -LiteralPath "$draw/$key").Hash -ne (Get-FileHash -LiteralPath "$Baseline/$key").Hash) { "diff $key" }
        }
    }
    if ($Baseline) {
        if (@(Get-ChildItem -LiteralPath $Baseline -File -Filter '*.json').Count -ne $files.Count) { throw 'Baseline count mismatch' }
    } else { 'No baseline supplied. Only coverage checked.' }
    if ($mismatches) {
        $mismatches | Set-Content -LiteralPath "$Out/differences.txt"
        throw "$(@($mismatches).Count) missing or different drawings. See differences.txt"
    }
    "Checked $($files.Count) scores"
}
$sample = $files[0].FullName
$copy = "$Out/Étude 1.mscz"
Test-ScoreStep 'Replace and reopen a private copy' {
    # The old handle must keep seeing the old bytes. Permit NTFS rename while it is open.
    $sentinel = 'previous contents'
    [IO.File]::WriteAllText($copy, $sentinel)
    $handle = [IO.File]::Open($copy, 'Open', 'Read', [IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete)
    $reader = [IO.StreamReader]::new($handle)
    try {
        Invoke-ScoreProgram $cli @('-F','-t','-o',$copy,$sample)
        if ($reader.ReadToEnd() -cne $sentinel) { throw 'Old contents changed through open handle' }
    } finally { $reader.Dispose() }
    Assert-ScoreHeader $copy '504B0304' 32
    Invoke-ScoreProgram $cli @('-F','-t','-o',"$Out/page.pdf",$copy)
    Assert-ScoreHeader "$Out/page.pdf" '255044462D' 64
}
if ($IsWindows) {
    foreach ($case in @('tabfont-1', 'tabfont-4')) {
        $score = Join-Path $Scores "$case.mscz"
        if (!(Test-Path -LiteralPath $score)) { continue }
        Test-ScoreStep "Tablature PDF $case" {
            Invoke-ScoreProgram $cli @('-F','-t','-o',"$Out/$case.pdf",$score)
            Assert-ScoreHeader "$Out/$case.pdf" '255044462D' 64
        }
    }
    # Blood cannot create Windows links yet. Exercise the packaged program
    # with a real NTFS link when the current account can create one.
    $target = "$Out/link-target.mscz"
    $link = "$Out/linked.mscz"
    [IO.File]::WriteAllText($target, 'previous contents')
    try {
        $null = [IO.File]::CreateSymbolicLink($link, 'link-target.mscz')
    } catch [IO.IOException], [UnauthorizedAccessException] {
        "SKIP Symbolic link creation unavailable - $_"
    }
    if ([IO.File]::Exists($link)) {
        Test-ScoreStep 'Replace and reopen through a symbolic link' {
            Invoke-ScoreProgram $cli @('-F','-t','-o',$link,$sample)
            if ([IO.FileInfo]::new($link).LinkTarget -cne 'link-target.mscz') { throw 'Symbolic link changed' }
            Assert-ScoreHeader $target '504B0304' 32
            Invoke-ScoreProgram $cli @('-F','-t','-o',"$Out/linked.pdf",$link)
            Assert-ScoreHeader "$Out/linked.pdf" '255044462D' 64
        }
    }
    Test-ScoreStep 'Long Unicode path with mixed separators' {
        $deep = $Out
        while ($deep.Length -lt 270) { $deep = Join-Path $deep 'long path to a score' }
        $null = [IO.Directory]::CreateDirectory($deep)
        $dest = "$deep/Étude.mscz"
        Invoke-ScoreProgram $cli @('-F','-t','-o',$dest,$sample)
        Assert-ScoreHeader $dest '504B0304' 32
        Invoke-ScoreProgram $cli @('-F','-t','-o',"$Out/long.pdf",$dest.Replace('/', '\'))
        Assert-ScoreHeader "$Out/long.pdf" '255044462D' 64
    }
    Test-ScoreStep 'Read-only score survives refusal' {
        $locked = "$Out/Read Only.mscz"
        [IO.File]::Copy($sample, $locked)
        $before = (Get-FileHash -LiteralPath $locked).Hash
        [IO.File]::SetAttributes($locked, 'ReadOnly')
        try {
            & $cli -F -t -o $locked $sample
            if (!$LASTEXITCODE -or $before -ne (Get-FileHash -LiteralPath $locked).Hash) { throw 'Expected refusal with original bytes intact' }
        } finally { [IO.File]::SetAttributes($locked, 'Normal') }
    }
}
Test-ScoreStep 'WAV' {
    Invoke-ScoreProgram $cli @('-F','-t','-o',"$Out/sound.wav",$sample)
    Assert-ScoreHeader "$Out/sound.wav" '52494646' 45
}
if (!$CliOnly) {
    Test-ScoreStep 'Studio dry selection' {
        Invoke-ScoreProgram $studio @('--dry','--do','notation-select-all,action://notation/cancel',$sample)
    }
    Start-Sleep -Seconds 2
    Test-ScoreStep 'Studio screenshot' {
        Invoke-ScoreProgram $studio @('--shot',"$Out/window.png",$sample)
        Assert-ScoreHeader "$Out/window.png" '89504E470D0A1A0A' 64
    }
}
"Results in $Out"
if ($failed.Count) { throw ($failed -join [Environment]::NewLine) }
