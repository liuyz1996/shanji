@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  python -m venv .venv || goto fail
)
.venv\Scripts\python.exe -c "from PySide6.QtWebEngineWidgets import QWebEngineView; import PySide6, comtypes; assert PySide6.__version__=='6.12.1'" 2>nul || (
  .venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
)
.venv\Scripts\python.exe main.py %* || goto fail
exit /b 0
:fail
pause
exit /b 1
