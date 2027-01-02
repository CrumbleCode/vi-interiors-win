# Installs VI Interiors into a Windows build of the game: LarpMoreBetter, VODKA, VIctory Bogdy, Suspect Native or another that runs ViceHook or VISE.
# Double-click install.cmd, which starts this and asks for the folder of the build. Or by hand:
#   powershell -ExecutionPolicy Bypass -File install.ps1 "D:\Games\LarpMoreBetter"
# Nothing in the game's own folder is touched. Run it again for another version; -Remove takes everything away.
param([string]$Build, [switch]$Remove)
$ErrorActionPreference = 'Stop'
if (-not $Build) { $Build = Read-Host 'The folder of your build, the one with larp.exe, vodka.exe, victory-amd.exe or suspect-native.exe (you can drag it into this window)' }
$Build = $Build.Trim().Trim('"')
if (-not $Build) { throw 'No folder was given.' }
$Build = (Resolve-Path -LiteralPath $Build).Path
foreach ($inside in 'bin', '.') {
    $root = Join-Path $Build $inside
    if (Get-ChildItem -LiteralPath $root -Filter *.exe -ErrorAction SilentlyContinue | Where-Object Name -match '^(larp|vodka|victory|clancy|darner|suspect|tequila|cnf)') { break }
    $root = $null
}
if (-not $root) { throw "There is no larp.exe, vodka.exe, victory-amd.exe or suspect-native.exe in $Build. Give the folder that has it." }
$root = (Resolve-Path -LiteralPath $root).Path
$mods = Join-Path $root 'mods'
# Suspect Native can have its folder for mods in home\.
if (-not (Test-Path -LiteralPath $mods) -and (Test-Path -LiteralPath (Join-Path $root 'home\mods'))) { $mods = Join-Path $root 'home\mods' }
$folder = Join-Path $mods 'addon-packs'
# VISE loads what is in plugins\, ViceHook what is beside it in mods\.
$vise = Test-Path -LiteralPath (Join-Path $root 'vise_core.dll')
# cnf needs cnf-loader, which looks in mods\: VISE is too late there.
$cnf = Test-Path -LiteralPath (Join-Path $root 'cnf.exe')
$place = if ($vise -and -not $cnf) { Join-Path $root 'plugins' } else { $mods }
if (Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith("$root\", 'OrdinalIgnoreCase') }) { throw 'Close the game first.' }

$old = @(foreach ($name in 'addon-packs.asi', 'addon-packs-early.dll') { (Join-Path $root "plugins\$name"), (Join-Path $mods $name) })
if ($Remove) { $old += $folder }
else {
    # Homes that were added by themselves stay: each such pack has a list of its files.
    $recipes = Join-Path $folder 'recipes'
    $lists = @(Get-ChildItem -LiteralPath $recipes -Filter *.pack -ErrorAction SilentlyContinue)
    $keep = @($lists.Name) + @($lists | ForEach-Object { Get-Content -LiteralPath $_.FullName })
    $old += @(Get-ChildItem -LiteralPath $recipes -File -ErrorAction SilentlyContinue | Where-Object Name -notin $keep | ForEach-Object FullName)
}
foreach ($path in $old) { if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Recurse -Force } }
if ($Remove) {
    Write-Host "VI Interiors is gone from $root"
    return
}
New-Item -ItemType Directory -Path (Join-Path $folder 'recipes'), $place -Force | Out-Null
Copy-Item -Path (Join-Path $PSScriptRoot 'addon-packs\recipes\*') -Destination (Join-Path $folder 'recipes')
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'addon-packs.asi') -Destination $place
# Without VISE the build itself loads the mod through this, in time: ViceHook can be too late with it.
if (-not $vise -and -not $cnf) { Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'addon-packs-early.dll') -Destination $place }
$count = (Get-ChildItem -LiteralPath (Join-Path $folder 'recipes') -Filter *.recipe).Count
Write-Host "$count interiors are in $folder, and the mod in $place"
Write-Host 'Start the game once: the mod then makes the interiors from the files of your game. They are there from the next start on.'
if ($cnf -and -not (Test-Path -LiteralPath (Join-Path $root 'avrt.dll'))) {
    Write-Warning "With cnf the mod also needs cnf-loader, or it stays off: https://github.com/scarlettdoppler/cnf-loader"
}
if (-not $vise -and -not (Test-Path -LiteralPath (Join-Path $mods 'ViceHook.dll'))) {
    Write-Warning "There is no ViceHook.dll in $mods and no VISE in $root. The mod needs one of them: https://github.com/0x000NULL/vicehook"
}
