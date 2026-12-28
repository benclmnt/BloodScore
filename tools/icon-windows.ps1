#Requires -Version 7.0
# SPDX-License-Identifier: MIT
param([Parameter(Mandatory)][string]$Exe)
$ErrorActionPreference = 'Stop'

Add-Type -Namespace BloodScore -Name Resources -MemberDefinition @'
[DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
public static extern IntPtr BeginUpdateResource(string path, bool deleteExisting);
[DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
public static extern bool UpdateResource(IntPtr update, IntPtr type, IntPtr id, ushort language, byte[] data, uint size);
[DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
public static extern bool EndUpdateResource(IntPtr update, bool discard);
'@

# Windows stores each PNG as RT_ICON and indexes them by ID in RT_GROUP_ICON.
$sizes = 16,32,64,128,256
$group = [IO.BinaryWriter]::new([IO.MemoryStream]::new())
$group.Write([uint16]0)
$group.Write([uint16]1)
$group.Write([uint16]$sizes.Count)
$update = [BloodScore.Resources]::BeginUpdateResource($Exe, $false)
if (!$update) { throw [ComponentModel.Win32Exception]::new() }
$discard = $true
try {
    $id = 0
    foreach ($size in $sizes) {
        $id++
        $png = [IO.File]::ReadAllBytes("$PSScriptRoot/../design/logo/downbeat/icon-$size.png")
        if (![BloodScore.Resources]::UpdateResource($update, 3, $id, 0, $png, $png.Length)) {
            throw [ComponentModel.Win32Exception]::new()
        }
        $group.Write([byte]($size % 256)) # 0 denotes 256 pixels
        $group.Write([byte]($size % 256))
        $group.Write([uint16]0) # color count and reserved byte
        $group.Write([uint16]1) # planes
        $group.Write([uint16]32) # bits per pixel
        $group.Write([uint32]$png.Length)
        $group.Write([uint16]$id)
    }
    $bytes = $group.BaseStream.ToArray()
    if (![BloodScore.Resources]::UpdateResource($update, 14, 1, 0, $bytes, $bytes.Length)) {
        throw [ComponentModel.Win32Exception]::new()
    }
    $discard = $false
} finally {
    $group.Dispose()
    if (![BloodScore.Resources]::EndUpdateResource($update, $discard)) {
        throw [ComponentModel.Win32Exception]::new()
    }
}
