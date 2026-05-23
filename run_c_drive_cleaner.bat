@echo off
setlocal
cd /d "%~dp0"
if exist "dist\CDriveCleaner\CDriveCleaner.exe" (
  start "" "dist\CDriveCleaner\CDriveCleaner.exe"
) else (
  set PYTHONPATH=src
  python -m c_drive_cleaner
)
endlocal
