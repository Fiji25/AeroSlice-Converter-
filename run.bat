@echo off
cd /d "%~dp0"
if exist dist_verified\AeroSliceConverter_0.3.4\AeroSliceConverter.exe (
  start "" dist_verified\AeroSliceConverter_0.3.4\AeroSliceConverter.exe
) else (
  .venv\Scripts\python.exe main.py
)
