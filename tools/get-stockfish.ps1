# Laedt die aktuelle offizielle Stockfish-Version fuer Windows nach .\stockfish\stockfish.exe
# Ab Stockfish 19 gibt es "universal"-Builds (waehlen die CPU-Variante selbst), davor "avx2".
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Set-Location (Split-Path $PSScriptRoot -Parent)

$base = 'https://github.com/official-stockfish/Stockfish/releases/latest/download/'
$ok = $false
foreach ($name in @('stockfish-windows-x86-64-universal.zip', 'stockfish-windows-x86-64-avx2.zip')) {
    try {
        Write-Host "Lade $name ..."
        Invoke-WebRequest ($base + $name) -OutFile sf.zip
        $ok = $true; break
    } catch { Write-Host "  nicht gefunden, naechster Versuch" }
}
if (-not $ok) { throw 'Stockfish-Download fehlgeschlagen' }

if (Test-Path sf_tmp) { Remove-Item sf_tmp -Recurse -Force }
Expand-Archive sf.zip -DestinationPath sf_tmp -Force
if (Test-Path stockfish) { Remove-Item stockfish -Recurse -Force }
New-Item -ItemType Directory stockfish | Out-Null

# Programmdateien + Lizenz uebernehmen, Quellcode weglassen
Get-ChildItem sf_tmp -Recurse -File |
    Where-Object { $_.FullName -notmatch '[\\/](src|scripts|tests)[\\/]' } |
    Where-Object { $_.Extension -in '.exe', '.dll' -or $_.Name -match '^(Copying|COPYING|AUTHORS|README)' } |
    Copy-Item -Destination stockfish -Force

$main = Get-ChildItem stockfish -Filter '*universal*.exe' | Select-Object -First 1
if (-not $main) { $main = Get-ChildItem stockfish -Filter '*.exe' | Sort-Object Length -Descending | Select-Object -First 1 }
if (-not $main) { throw 'Keine stockfish*.exe im Archiv gefunden' }
if ($main.Name -ne 'stockfish.exe') { Rename-Item $main.FullName 'stockfish.exe' }

Remove-Item sf.zip, sf_tmp -Recurse -Force
$v = (Write-Output "uci`nquit" | & .\stockfish\stockfish.exe | Select-String '^id name').ToString()
Write-Host "OK: $v"
