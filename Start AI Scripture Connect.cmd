@echo off
title AI Scripture Connect
cd /d "%~dp0"
set PYTHONUTF8=1
set HF_HUB_OFFLINE=1
set "PY=python\python.exe"
if not exist "%PY%" set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" echo The folder is not complete. Unpack the whole ZIP file first, then start again. & pause & exit /b 1
"%PY%" -m scriptureconnect.server
echo.
echo AI Scripture Connect has stopped.
pause
