#Requires -Version 7.0
# SPDX-License-Identifier: MIT
# Run in an x64 Developer PowerShell with Blood, clang, lld-link and mt.exe.
[CmdletBinding()]
param(
    [string]$Reference = $env:REFERENCE,
    [string]$Out = "$PSScriptRoot/../out/BloodScore-windows-x64.zip",
    [switch]$CliOnly
)
$ErrorActionPreference = 'Stop'
if (!$IsWindows) { throw 'Run this build in an x64 Windows Developer PowerShell.' }
$root = Split-Path $PSScriptRoot
if (!$Reference) { $Reference = "$root/reference" }
$sound = (Resolve-Path -LiteralPath "$Reference/src/share/sound").Path
$zip = [IO.Path]::GetFullPath($Out, $PWD.Path)
if (![string]::Equals([IO.Path]::GetExtension($zip), '.zip', 'OrdinalIgnoreCase') -or (Test-Path -LiteralPath $zip)) {
    throw "Choose a new .zip path for the build. Refusing to replace $zip"
}
$work = Join-Path (Split-Path $zip) ([guid]::NewGuid().ToString())
$bin = "$work/BloodScore"
Push-Location $root
try {
    $null = New-Item -ItemType Directory -Path "$bin/sound" -Force
    & blood build bscore.main --target x86_64-pc-windows-msvc -o "$bin/bscore.exe"
    if ($LASTEXITCODE) { throw 'CLI build failed' }
    if (!$CliOnly) {
        & blood build studio.main --target x86_64-pc-windows-msvc -o "$bin/studio.exe"
        if ($LASTEXITCODE) { throw 'Studio build failed' }
        & mt.exe -nologo -manifest app/studio/win/studio.manifest "-outputresource:$bin/studio.exe;#1"
        if ($LASTEXITCODE) { throw 'Could not embed the common controls and DPI manifest' }
        & "$PSScriptRoot/icon-windows.ps1" "$bin/studio.exe"
        Copy-Item -LiteralPath app/studio/assets -Destination $bin -Recurse
        Copy-Item -LiteralPath tools/register-windows.ps1 -Destination $bin
    }
    Copy-Item -LiteralPath pkg/draw/fonts -Destination $bin -Recurse
    Copy-Item -LiteralPath LICENSE, LICENSE-MIT, NOTICE, pkg/synth/OPUS-LICENSE, tools/test-windows.ps1 -Destination $bin
    Copy-Item -LiteralPath "$sound/MS Basic.sf3", "$sound/MS Basic_License.md" -Destination "$bin/sound"
    & "$bin/bscore.exe" --version
    if ($LASTEXITCODE) { throw 'Packaged CLI did not start' }
    [IO.Compression.ZipFile]::CreateFromDirectory($bin, "$work/app.zip", 'Optimal', $true)
    [IO.File]::Move("$work/app.zip", $zip)
    Write-Output $zip
} finally {
    Pop-Location
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
}
