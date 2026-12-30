@echo off
cd /d "%~dp0\.."
py -3 res\test_hledani.py
if errorlevel 1 python res\test_hledani.py
pause
