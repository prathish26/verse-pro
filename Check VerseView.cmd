@echo off
title Check VerseView
cd /d "%~dp0"
set PYTHONUTF8=1
set "PY=python\python.exe"
if not exist "%PY%" set "PY=.venv\Scripts\python.exe"
"%PY%" -m scriptureconnect.diagnose %*
pause
