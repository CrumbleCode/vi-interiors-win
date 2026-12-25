# Installs VI Interiors into a Windows build of the game: LarpMoreBetter, VODKA, VIctory Bogdy or another that runs ViceHook or VISE.
#   powershell -ExecutionPolicy Bypass -File install.ps1 "D:\Games\LarpMoreBetter\bin"
# Nothing in the game's own folder is touched. Run it again for another version; -Remove takes everything away.
param([Parameter(Mandatory)][string]$Build, [switch]$Remove)
$ErrorActionPreference = 'Stop'
$Build = (Resolve-Path -LiteralPath $Build).Path
foreach ($inside in 'bin', '.') {
    $root = Join-Path $Build $inside
    if (Get-ChildItem -LiteralPath $root -Filter *.exe -ErrorAction SilentlyContinue | Where-Object Name -match '^(larp|vodka|victory|clancy|darner)') { break }
    $root = $null
}
if (-not $root) { throw "There is no larp.exe, vodka.exe or victory-amd.exe in $Build. Give the folder that has it." }
$root = (Resolve-Path -LiteralPath $root).Path
$mods = Join-Path $root 'mods'
$folder = Join-Path $mods 'addon-packs'
# VISE loads what is in plugins\, ViceHook what is beside it in mods\.
$vise = Test-Path -LiteralPath (Join-Path $root 'vise_core.dll')
$place = if ($vise) { Join-Path $root 'plugins' } else { $mods }
if (Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith("$root\", 'OrdinalIgnoreCase') }) { throw 'Close the game first.' }

$old = (Join-Path $root 'plugins\addon-packs.asi'), (Join-Path $mods 'addon-packs.asi'), (Join-Path $folder 'recipes')
if ($Remove) { $old += $folder }
foreach ($path in $old) { if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Recurse -Force } }
if ($Remove) {
    Write-Host "VI Interiors is gone from $root"
    return
}
New-Item -ItemType Directory -Path $folder, $place -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'addon-packs\recipes') -Destination $folder -Recurse
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'addon-packs.asi') -Destination $place
$count = (Get-ChildItem -LiteralPath (Join-Path $folder 'recipes') -Filter *.recipe).Count
Write-Host "$count interiors are in $folder, and the mod in $place"
Write-Host 'Start the game once: the mod then makes the interiors from the files of your game. They are there from the next start on.'
if (-not $vise -and -not (Test-Path -LiteralPath (Join-Path $mods 'ViceHook.dll'))) {
    Write-Warning "There is no ViceHook.dll in $mods and no VISE in $root. The mod needs one of them: https://github.com/0x000NULL/vicehook"
}
