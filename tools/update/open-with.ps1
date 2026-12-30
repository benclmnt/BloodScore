#Requires -Version 7.0
# SPDX-License-Identifier: MIT
# Only the disposable Windows runner registers a temporary location.
param([string]$Folder, [ValidateSet('before','upgraded','restored')][string]$Step)
$ErrorActionPreference = 'Stop'
if (!$IsWindows -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') { throw 'Requires a disposable hosted Windows runner' }
$classes = 'HKCU:\Software\Classes'
$id = 'BloodScore.Studio.Score'
$root = (Get-Item -LiteralPath $Folder).FullName
$register = Join-Path $root 'register-windows.ps1'
if ($Step -eq 'before') {
    if (Test-Path -LiteralPath "$classes\$id") { throw 'This profile already has a BloodScore association' }
    & $register
}
$command = (Get-Item -LiteralPath "$classes\$id\shell\open\command").GetValue('')
if ($command -ne ('"{0}\studio.exe" "%1"' -f $root)) { throw "Open With points elsewhere after $Step" }
foreach ($extension in 'mscz','mscx','musicxml') {
    $list = Get-Item -LiteralPath "$classes\.$extension\OpenWithProgids"
    if ($list.GetValueKind($id) -ne 'None') { throw "Open With lost .$extension after $Step" }
}
if ($Step -eq 'restored') {
    & $register -Remove
    if (Test-Path -LiteralPath "$classes\$id") { throw 'Registration remained after removal' }
}
