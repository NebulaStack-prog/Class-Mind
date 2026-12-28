@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" lab.py
) else (
  py -3.12 -c "import sys" >nul 2>&1
  if errorlevel 1 (python lab.py) else (py -3.12 lab.py)
)
if errorlevel 1 pause
