# Baut den Box-Simulator als eigenes Windows-ZIP (ohne Python), z. B. für
# FM-Prüfer wie das FM-Funknetz. Grundlage ist derselbe Box-Code wie auf dem Pi.
#
# Aufruf aus dem Projektordner:
#   .\packaging\build_box_sim.ps1
#
# Ergebnis: release\CarenDMR-Box-Simulator-<Version>.zip (+ SHA-256 in der Ausgabe).
# Enthält keine MD380-Firmware und keine Zugangsdaten (*.local.json).

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Virtuelle Umgebung .venv nicht gefunden. Bitte zuerst einrichten (siehe docs\kern\ENTWICKLUNG.md)."
}
& $python -m PyInstaller --version *> $null
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller fehlt. Einmalig installieren mit: .\.venv\Scripts\python.exe -m pip install pyinstaller"
}

$version = (& $python -c "from carendmr.version import __version__; print(__version__)").Trim()
Write-Host "CarenDMR-Version: $version"

# --- Prüfung: keine Firmware im Build (wie build_release.ps1) --------------
$bridge = Join-Path $root "native\carendmr_md380_bridge.dll"
if (Test-Path $bridge) {
    $bridgeText = [System.Text.Encoding]::ASCII.GetString([System.IO.File]::ReadAllBytes($bridge))
    if (-not $bridgeText.Contains("carendmr_md380_init_files")) {
        throw "Die Bridge enthält noch die MD380-Firmware (alte Bauart). Für den Simulator-Build zuerst die neue Bridge bauen."
    }
} else {
    Write-Warning "native\carendmr_md380_bridge.dll fehlt – der Simulator läuft dann nur im FM-Netz."
}

# --- Laufzeit-DLLs aus MSYS2 (Bridge) und Opus (FM-Ton) --------------------
$msysBin = "C:\msys64\ucrt64\bin"
foreach ($name in @("libstdc++-6.dll", "libgcc_s_seh-1.dll", "libwinpthread-1.dll", "libopus-0.dll")) {
    $source = Join-Path $msysBin $name
    $target = Join-Path $root "native\$name"
    if (Test-Path $source) {
        Copy-Item $source $target -Force
        Write-Host "Aus MSYS2 übernommen: $name"
    } elseif (-not (Test-Path $target)) {
        throw "$name fehlt (weder in $msysBin noch in native\). Opus: pacman -S mingw-w64-ucrt-x86_64-opus"
    }
}

# --- Exe bauen ------------------------------------------------------------
$dist = Join-Path $root "release\dist"
$work = Join-Path $root "release\build-box-sim"
& $python -m PyInstaller --noconfirm --clean --distpath $dist --workpath $work (Join-Path $root "packaging\BoxSimulator.spec")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller ist fehlgeschlagen." }

$app = Join-Path $dist "CarenDMR-Box-Simulator"
if (-not (Test-Path (Join-Path $app "CarenDMR-Box-Simulator.exe"))) { throw "CarenDMR-Box-Simulator.exe wurde nicht erzeugt." }

$objdump = Join-Path $msysBin "objdump.exe"
& $python (Join-Path $root "packaging\check_dependencies.py") $app $objdump
if ($LASTEXITCODE -ne 0) { throw "Abhängigkeitsprüfung fehlgeschlagen (siehe Liste oben)." }

# Sicherheitsnetz: keine Zugangsdaten und keine Firmware im Paket.
$bad = Get-ChildItem $app -Recurse -File | Where-Object {
    $_.Name -like "*.local.json" -or $_.Name -like "*.bin" -or $_.Name -like "*core.img" -or $_.Name -eq "codec_manifest.json"
}
if ($bad) { throw "Unzulässige Dateien im Paket: $($bad.FullName -join ', ')" }

# --- Start-Datei und Anleitung dazulegen ----------------------------------
Copy-Item (Join-Path $root "packaging\box_sim\CarenFM-Simulator starten.bat") $app -Force
$guide = Join-Path $root "docs\box\software\CarenFM-Simulator_Anleitung.pdf"
if (-not (Test-Path $guide)) { throw "docs\box\software\CarenFM-Simulator_Anleitung.pdf fehlt (python packaging\make_carenfm_anleitung.py)." }
Copy-Item $guide (Join-Path $app "CarenFM-Anleitung.pdf") -Force

$sizeMb = [math]::Round((Get-ChildItem $app -Recurse -File | Measure-Object Length -Sum).Sum / 1MB)
Write-Host "Größe des Programmordners: $sizeMb MB"

# --- ZIP ------------------------------------------------------------------
$zip = Join-Path $root "release\CarenDMR-Box-Simulator-$version.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path $app -DestinationPath $zip
Write-Host "ZIP gebaut: $zip"

$sha = [System.Security.Cryptography.SHA256]::Create()
$stream = [System.IO.File]::OpenRead($zip)
try {
    $hash = ([System.BitConverter]::ToString($sha.ComputeHash($stream))).Replace("-", "")
} finally {
    $stream.Dispose()
    $sha.Dispose()
}
Write-Host "SHA-256: $hash"
explorer.exe (Split-Path $zip)
