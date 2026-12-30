@echo off
rem Starts Room Planner. The first run creates a local Python environment (.venv)
rem and installs PySide6 into it; later runs start straight away.
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto start
echo First run: setting up Python environment - one-time, about a minute...
py -3 -m venv .venv
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto no_python
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt
if errorlevel 1 goto fail
:start
".venv\Scripts\python.exe" src\room_planner.py %*
exit /b 0

:no_python
echo Python was not found. Install Python 3 from python.org, tick "Add python.exe to PATH", then run this again.
pause
exit /b 1

:fail
echo Setup failed, see the messages above.
pause
exit /b 1
