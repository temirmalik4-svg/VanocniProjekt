@echo off
cd /d "%~dp0\.."
py -3 bin\spustit.py
if errorlevel 1 python bin\spustit.py
pause
