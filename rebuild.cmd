@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt pyinstaller==6.22.3 || goto fail
"%PY%" -c "from comtypes.client import GetModule; GetModule('UIAutomationCore.dll')" || goto fail
"%PY%" tools\runtime_assets.py || goto fail
"%PY%" -m PyInstaller --windowed --onedir --noupx --name Shanji --icon "ui\shanji.ico" --collect-submodules comtypes.gen --add-data "ui;ui" main.py || goto fail
"%PY%" tools\check_bundle.py || goto fail
echo Built dist\Shanji\Shanji.exe
pause
exit /b 0
:fail
pause
exit /b 1
