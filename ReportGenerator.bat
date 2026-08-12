@echo off
setlocal
cd /d "%~dp0"
title Autoclave Report Generator

where py >nul 2>&1
if errorlevel 1 (
    echo Python Launcher was not found.
    echo Install Python 3 for Windows and enable the Python Launcher.
    pause
    exit /b 1
)

py -c "import pandas, matplotlib, reportlab, customtkinter; from PIL import Image" >nul 2>&1
if errorlevel 1 (
    echo Installing required Python packages...
    py -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo Dependency installation failed.
        echo Run: py -m pip install -r requirements.txt
        pause
        exit /b 1
    )
)

where pyw >nul 2>&1
if errorlevel 1 (
    py app.py
) else (
    start "" pyw app.py
)
endlocal
