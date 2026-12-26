@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First run Start-RollBench.cmd once, then stop its camera.
  pause
  exit /b 1
)
set /p CAMERA=USB camera index [0]: 
if not defined CAMERA set "CAMERA=0"
echo Close all other camera clients. Move a ball while each preset runs.
".venv\Scripts\python.exe" check_camera.py --index "%CAMERA%" --mode 720p200
".venv\Scripts\python.exe" check_camera.py --index "%CAMERA%" --mode 1200p120
pause
