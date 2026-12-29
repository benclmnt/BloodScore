#Requires -Version 7.0
# SPDX-License-Identifier: MIT
# Opt in after extracting to a permanent location. Only advertise Open With.
[CmdletBinding()]
param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$exe = Join-Path $PSScriptRoot 'studio.exe'
$classes = 'HKCU:\Software\Classes'
$id = 'BloodScore.Studio.Score'
$command = '"{0}" "%1"' -f $exe
$key = "$classes\$id\shell\open\command"
if (Test-Path -LiteralPath $key) {
    $old = (Get-Item -LiteralPath $key).GetValue('')
    if ($old -ne $command) { throw 'Another installation owns these associations. Remove them from that installation first.' }
} elseif ($Remove) { return }
if (!$Remove) {
    if (!(Test-Path -LiteralPath $exe -PathType Leaf)) { throw "Missing $exe" }
    $null = New-Item -Path $key -Force
    Set-Item -LiteralPath "$classes\$id" -Value 'BloodScore score'
    Set-Item -LiteralPath $key -Value $command
}
foreach ($extension in 'mscz','mscx','musicxml') {
    $list = "$classes\.$extension\OpenWithProgids"
    if ($Remove) {
        if ((Test-Path -LiteralPath $list) -and (Get-Item -LiteralPath $list).GetValueNames().Contains($id)) {
            Remove-ItemProperty -LiteralPath $list -Name $id
        }
    } else {
        if (!(Test-Path -LiteralPath $list)) { $null = New-Item -Path $list -Force }
        $null = New-ItemProperty -LiteralPath $list -Name $id -Value ([byte[]]@()) -PropertyType None -Force
    }
}
if ($Remove) { Remove-Item -LiteralPath "$classes\$id" -Recurse }
