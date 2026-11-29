@echo off
chcp 65001 >nul
title PrimeOne TPL Smart Encoder
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo [X] Hindi pa naka-install. I-double-click muna ang install.bat
  pause
  exit /b 1
)
set PYTHONIOENCODING=utf-8
.venv\Scripts\python.exe -c "import certifi, openpyxl, playwright, truststore" 2>nul || .venv\Scripts\python.exe -m pip install -q -r requirements.txt
.venv\Scripts\python.exe primeone_encoder.py %*
echo.
pause
