@echo off
chcp 65001 >nul
title PNP Encoder - Install
cd /d "%~dp0"
echo ============================================
echo   PNP Clearance Smart Encoder - INSTALL
echo ============================================
call find_python.bat
if not defined PY (
  echo.
  echo [X] Walang Python sa PC na ito.
  echo     1. I-download: https://www.python.org/downloads/windows/
  echo     2. Sa installer, I-CHECK ang "Add python.exe to PATH"
  echo     3. Patakbuhin ulit ang install.bat
  pause
  exit /b 1
)
echo Gagamitin: %PY%
%PY% --version
echo [1/3] Gumagawa ng sariling environment (.venv)...
%PY% -m venv .venv
if errorlevel 1 ( echo [X] Hindi makagawa ng .venv & pause & exit /b 1 )
echo [2/3] Ini-install ang Playwright at openpyxl...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 ( echo [X] May error sa pip install. & pause & exit /b 1 )
echo [3/3] Dina-download ang Chromium browser para sa Playwright...
.venv\Scripts\python.exe -m playwright install chromium
if errorlevel 1 ( echo [!] Hindi na-download ang Chromium. Gagamitin ang Google Chrome o Edge kung meron. )
echo Gumagawa ng "Smart Encoder" sa Desktop (may icon)...
.venv\Scripts\python.exe -c "import pathlib, pnp_encoder; pnp_encoder.ensure_launcher(pathlib.Path('.').resolve())"
echo.
echo [OK] Tapos ang install. I-double-click ang "Smart Encoder" sa Desktop (o ang run.bat) para magsimula.
pause
