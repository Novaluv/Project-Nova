@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto :dependencies
where py >nul 2>nul
if errorlevel 1 goto :use_python
py -3 -c "import sys; assert sys.version_info >= (3,11)" >nul 2>nul
if errorlevel 1 goto :use_python
py -3 -m venv .venv
if errorlevel 1 goto :failed
goto :dependencies
:use_python
python -c "import sys; assert sys.version_info >= (3,11)" >nul 2>nul
if errorlevel 1 goto :failed
python -m venv .venv
if errorlevel 1 goto :failed
:dependencies
".venv\Scripts\python.exe" -m pip install "numpy>=2.3,<3"
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -c "import numpy" >nul 2>nul
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m pip install "youtube-transcript-api>=1.2,<2"
if errorlevel 1 echo Optional YouTube captions could not be installed. Nova can still run.
echo.
echo Project Nova is ready. Open run.cmd to launch the website.
pause
exit /b 0
:failed
echo Setup failed. Check the messages above and your internet connection.
echo Python 3.11 or newer is required. If the environment is broken, rename .venv and retry.
pause
exit /b 1
