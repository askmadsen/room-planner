@echo off
rem Builds dist\RoomPlanner.exe: a single file that runs without Python installed.
rem Needs Python 3 from python.org on THIS computer only, not on the computers you send it to.
cd /d "%~dp0"

if exist ".build-venv\Scripts\python.exe" goto have_venv
echo Setting up build tools - one-time, takes a minute...
py -3 -m venv .build-venv
if not exist ".build-venv\Scripts\python.exe" python -m venv .build-venv
if not exist ".build-venv\Scripts\python.exe" goto no_python
:have_venv

".build-venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".build-venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt pyinstaller
if errorlevel 1 goto fail
echo Building...
".build-venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --log-level WARN packaging\RoomPlanner.spec
if errorlevel 1 goto fail

echo.
echo Done: %CD%\dist\RoomPlanner.exe
echo Send that one file to people. They just double-click it.
pause
exit /b 0

:no_python
echo Python was not found. Install Python 3 from python.org, tick "Add python.exe to PATH", then run this again.
pause
exit /b 1

:fail
echo Build failed, see the messages above.
pause
exit /b 1
