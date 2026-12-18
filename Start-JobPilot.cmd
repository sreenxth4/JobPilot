@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -B launch.py
) else (
  py -3 -B launch.py
)
if errorlevel 1 pause
