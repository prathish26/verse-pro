@echo off
title Verse Pro
cd /d "%~dp0"
set PYTHONUTF8=1
set HF_HUB_OFFLINE=1
".venv\Scripts\python.exe" -m versepro.server
pause
