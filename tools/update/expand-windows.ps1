#Requires -Version 7.0
# SPDX-License-Identifier: MIT
# Git Bash does not ship unzip. Use the same ZIP reader for the original
# packages and the sealed ones, including the hidden installation proof.
param(
    [Parameter(Mandatory)][string]$Archive,
    [Parameter(Mandatory)][string]$Destination
)
$ErrorActionPreference = 'Stop'
$zip = [IO.Path]::GetFullPath($Archive, $PWD.Path)
$folder = [IO.Path]::GetFullPath($Destination, $PWD.Path)
if (Test-Path -LiteralPath $folder) { throw "Choose a new directory for Windows extraction: $folder" }
[IO.Compression.ZipFile]::ExtractToDirectory($zip, $folder)
