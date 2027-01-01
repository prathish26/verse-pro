@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
where uv >nul 2>nul || (echo Please install uv first: https://docs.astral.sh/uv/ & pause & exit /b 1)
if not exist .venv uv venv --python 3.12 .venv || goto bad
uv pip install --python .venv -r requirements.txt || goto bad
".venv\Scripts\python.exe" tools\get_bibles.py || goto bad
".venv\Scripts\python.exe" tools\build_bible.py || goto bad
".venv\Scripts\python.exe" -c "from faster_whisper import download_model; download_model('large-v3')" || goto bad
echo.
echo Ready. Start it with start.cmd
pause
exit /b 0
:bad
echo Something went wrong. Read the lines above, then run setup.cmd again.
pause
exit /b 1
