@echo off
rem Double-click to open Drumless. The first run installs everything it needs.
cd /d "%~dp0"

rem Set up (or update) if never set up, or if requirements.txt changed since.
fc /b requirements.txt .venv\requirements.installed >nul 2>&1
if errorlevel 1 (
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1"
    if errorlevel 1 (
        echo.
        echo Setup failed. Check your internet connection and run Drumless.bat again.
        pause
        exit /b 1
    )
)

start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0drumless_gui.pyw"
