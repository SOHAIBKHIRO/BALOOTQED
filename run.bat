@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  python -m venv .venv
  .venv\Scripts\python -m pip install -q -r requirements.txt
)
if not defined OPEN_BROWSER set OPEN_BROWSER=1
.venv\Scripts\python app.py
pause
