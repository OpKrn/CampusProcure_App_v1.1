@echo off
REM CampusProcure - standalone desktop app on Windows
cd /d "%~dp0"

if not exist ".venv" (
  echo Creating virtual environment...
  python -m venv .venv
)

call .venv\Scripts\activate.bat
echo Installing dependencies...
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

echo.
echo   Starting CampusProcure desktop app...
echo   Data is stored in %%LOCALAPPDATA%%\CampusProcure
echo   Sign in with officer@campusprocure.demo / Officer@123
echo.
python desktop.py
if errorlevel 1 pause
