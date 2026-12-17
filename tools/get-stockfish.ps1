# Downloads the latest official Stockfish release for Windows into .\stockfish\stockfish.exe
# Starting with Stockfish 19, "universal" builds auto-select the best CPU instruction set; older releases use "avx2".
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Set-Location (Split-Path $PSScriptRoot -Parent)

$base = 'https://github.com/official-stockfish/Stockfish/releases/latest/download/'
$ok = $false
foreach ($name in @('stockfish-windows-x86-64-universal.zip', 'stockfish-windows-x86-64-avx2.zip')) {
    try {
        Write-Host "Downloading $name ..."
        Invoke-WebRequest ($base + $name) -OutFile sf.zip
        $ok = $true; break
    } catch { Write-Host "  not found, trying next" }
}
if (-not $ok) { throw 'Stockfish download failed' }

if (Test-Path sf_tmp) { Remove-Item sf_tmp -Recurse -Force }
Expand-Archive sf.zip -DestinationPath sf_tmp -Force
if (Test-Path stockfish) { Remove-Item stockfish -Recurse -Force }
New-Item -ItemType Directory stockfish | Out-Null

# Keep program binaries and license files, omit source code
Get-ChildItem sf_tmp -Recurse -File |
    Where-Object { $_.FullName -notmatch '[\\/](src|scripts|tests)[\\/]' } |
    Where-Object { $_.Extension -in '.exe', '.dll' -or $_.Name -match '^(Copying|COPYING|AUTHORS|README)' } |
    Copy-Item -Destination stockfish -Force

$main = Get-ChildItem stockfish -Filter '*universal*.exe' | Select-Object -First 1
if (-not $main) { $main = Get-ChildItem stockfish -Filter '*.exe' | Sort-Object Length -Descending | Select-Object -First 1 }
if (-not $main) { throw 'No stockfish*.exe found in archive' }
if ($main.Name -ne 'stockfish.exe') { Rename-Item $main.FullName 'stockfish.exe' }

Remove-Item sf.zip, sf_tmp -Recurse -Force
$v = (Write-Output "uci`nquit" | & .\stockfish\stockfish.exe | Select-String '^id name').ToString()
Write-Host "OK: $v"
