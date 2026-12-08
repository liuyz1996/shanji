@echo off
cd /d "%~dp0"
call run.cmd --smoke
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m unittest discover -s tests -v
set "result=%errorlevel%"
pause
exit /b %result%
