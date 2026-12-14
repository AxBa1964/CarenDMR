@echo off
rem CarenFM im Box-Simulator: startet gleich im FM-Funknetz (ohne DMR).
rem Zugangsdaten traegt man im Browser ein: http://localhost:8080 -> FM-Funknetz.
cd /d "%~dp0"
start "" "%~dp0CarenDMR-Box-Simulator.exe" --nur-fm --fm-config config\fm_funknetz.local.json
