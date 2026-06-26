@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start_all.ps1" -OpenBrowser
if errorlevel 1 (
    echo.
    echo GameAssetsTools failed to start. Check "%~dp0logs\launcher.log".
    pause
)
