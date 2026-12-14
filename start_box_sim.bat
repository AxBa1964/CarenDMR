@echo off
rem CarenDMR-Box-Simulator: Box-Bedienung am PC testen (ohne Box-Hardware)
rem Zusatz-Schalter werden durchgereicht, z. B.:
rem   start_box_sim.bat --fm
rem   start_box_sim.bat --fm-config config\fm_funknetz.local.json
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Virtuelle Umgebung .venv nicht gefunden.
    echo Bitte zuerst einrichten: python -m venv .venv
    echo und: .venv\Scripts\python.exe -m pip install -r requirements.txt
    pause
    exit /b 1
)

".venv\Scripts\python.exe" main.py --box-sim %*
if errorlevel 1 (
    echo.
    echo Box-Simulator wurde mit Fehlercode %errorlevel% beendet.
    pause
)
