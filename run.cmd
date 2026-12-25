@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Please run setup.cmd first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import numpy" >nul 2>nul
if errorlevel 1 (
  echo NumPy is missing or Python cannot start. Open setup.cmd to repair the environment.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" server.py
if errorlevel 1 pause
