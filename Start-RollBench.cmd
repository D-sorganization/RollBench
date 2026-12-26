@echo off
setlocal
cd /d "%~dp0"
title RollBench - keep this window open during use
if exist ".venv\Scripts\python.exe" goto deps
py -3.12 -c "import sys" >nul 2>&1
if not errorlevel 1 (
  py -3.12 -m venv .venv
  goto check
)
py -3.11 -c "import sys" >nul 2>&1
if not errorlevel 1 (
  py -3.11 -m venv .venv
  goto check
)
python -c "import sys; assert sys.version_info[:2] in ((3,11),(3,12))" >nul 2>&1
if errorlevel 1 (
  echo Install 64-bit Python 3.12 with the Python launcher from python.org
  echo Then run this file again. You do not need administrator access.
  goto fail
)
python -m venv .venv
:check
if not exist ".venv\Scripts\python.exe" goto fail
:deps
".venv\Scripts\python.exe" -c "import cv2,numpy; assert cv2.__version__=='4.11.0' and numpy.__version__=='2.2.6'" >nul 2>&1
if not errorlevel 1 goto run
echo Installing OpenCV and NumPy in the local .venv folder ...
".venv\Scripts\python.exe" -m pip install --only-binary=:all: --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto fail
:run
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo.
echo RollBench could not start. See the message above. Extract the ZIP before running.
pause
exit /b 1
