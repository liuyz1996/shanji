@echo off
setlocal
cd /d "%~dp0"
set "LOCALAPPDATA=%TEMP%\ShanjiQA-%RANDOM%-%RANDOM%"
call run.cmd --smoke
if errorlevel 1 exit /b 1
call run.cmd --smoke --media
if errorlevel 1 exit /b 1
call run.cmd --smoke --collection
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m unittest discover -s tests -v
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m unittest qa.risk qa.surface -v
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m unittest discover -s qa -p "test_*.py" -v
set "result=%errorlevel%"
pause
exit /b %result%
