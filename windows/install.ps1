# Installs VI Interiors into a Windows build of the game: LarpMoreBetter, VODKA, VIctory Bogdy or another that runs ViceHook or VISE.
#   powershell -ExecutionPolicy Bypass -File install.ps1 "D:\Games\LarpMoreBetter\bin"
# Nothing in the game's own folder is touched. Run it again for another version; -Remove takes everything away.
param([Parameter(Mandatory)][string]$Build, [switch]$Remove, [string]$Zip)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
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

function Remove-Old {
    foreach ($old in (Join-Path $root 'plugins\addon-packs.asi'), (Join-Path $mods 'addon-packs.asi'), (Join-Path $folder 'pack'), (Join-Path $folder 'interiors')) {
        if (Test-Path -LiteralPath $old) { Remove-Item -LiteralPath $old -Recurse -Force }
    }
}
if ($Remove) {
    Remove-Old
    if (Test-Path -LiteralPath $folder) { Remove-Item -LiteralPath $folder -Recurse -Force }
    Write-Host "VI Interiors is gone from $root"
    return
}

$address, $wanted = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'interiors.txt')
$work = Join-Path ([IO.Path]::GetTempPath()) "vi-interiors-$PID"
New-Item -ItemType Directory -Path $work | Out-Null
try {
    if (-not $Zip) {
        $Zip = Join-Path $work 'interiors.zip'
        Write-Host "Fetching the interiors: $address"
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $address -OutFile $Zip -UseBasicParsing
    }
    # Not Get-FileHash: Windows PowerShell does not find it when it was started from PowerShell 7.
    $sha = [Security.Cryptography.SHA256]::Create()
    $file = [IO.File]::OpenRead($Zip)
    try { $found = [BitConverter]::ToString($sha.ComputeHash($file)).Replace('-', '') } finally { $file.Dispose() }
    if ($found -ne $wanted) { throw 'The interiors did not arrive whole, or are of another version.' }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($Zip, (Join-Path $work 'x'))
    $release = (Get-ChildItem -LiteralPath (Join-Path $work 'x') -Directory)[0].FullName
    Remove-Old
    New-Item -ItemType Directory -Path $folder, $place -Force | Out-Null
    Copy-Item -LiteralPath (Join-Path $release 'game\pack') -Destination $folder -Recurse
    Copy-Item -LiteralPath (Join-Path $release 'mods\addon-packs\interiors') -Destination $folder -Recurse
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'addon-packs.asi') -Destination $place
} finally { Remove-Item -LiteralPath $work -Recurse -Force }
$count = (Get-ChildItem -LiteralPath (Join-Path $folder 'interiors') -Filter *.json).Count
Write-Host "$count interiors are in $folder, and the mod in $place"
if (-not $vise -and -not (Test-Path -LiteralPath (Join-Path $mods 'ViceHook.dll'))) {
    Write-Warning "There is no ViceHook.dll in $mods and no VISE in $root. The mod needs one of them: https://github.com/0x000NULL/vicehook"
}
