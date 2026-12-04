#!/bin/bash
# PNP Clearance Smart Encoder - INSTALL (macOS)
cd "$(dirname "$0")"
echo "============================================"
echo "  PNP Clearance Smart Encoder - INSTALL (Mac)"
echo "============================================"

PY=""
for c in python3.13 python3.12 python3.11 python3; do
  if command -v "$c" >/dev/null 2>&1; then PY="$(command -v "$c")"; break; fi
done
if [ -z "$PY" ] || ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)' 2>/dev/null; then
  echo
  echo "[X] Walang Python 3.9+ sa Mac na ito."
  echo "    I-download ang macOS installer sa https://www.python.org/downloads/macos/"
  echo "    Pagkatapos, patakbuhin ulit ang install.command"
  read -n 1 -s -r -p "Pindutin ang anumang key para isara..."
  exit 1
fi
if ! "$PY" -c 'import tkinter' 2>/dev/null; then
  echo "[!] Walang tkinter ang Python na ito (kailangan para sa pagpili ng file)."
  echo "    Mas mainam ang installer mula sa python.org. Itutuloy pa rin ang install."
fi
echo "Gagamitin: $PY"

echo "[1/3] Gumagawa ng sariling environment (.venv)..."
"$PY" -m venv .venv || { echo "[X] Hindi makagawa ng .venv"; read -n 1 -s -r; exit 1; }
source .venv/bin/activate
echo "[2/3] Ini-install ang Playwright at openpyxl..."
python -m pip install --upgrade pip >/dev/null
python -m pip install -r requirements.txt || { echo "[X] May error sa pip install"; read -n 1 -s -r; exit 1; }
if [ -d "/Applications/Google Chrome.app" ] || [ -d "$HOME/Applications/Google Chrome.app" ]; then
  echo "[3/3] May Google Chrome na. Ito ang gagamitin (hindi na kailangan ng Chromium)."
else
  echo "[3/3] Walang Google Chrome. Sinusubukang i-download ang Chromium ng Playwright..."
  if ! python -m playwright install chromium; then
    echo
    echo "[X] Hindi suportado ang Chromium ng Playwright sa macOS na ito."
    echo "    I-install ang Google Chrome: https://www.google.com/chrome/"
    echo "    Pagkatapos, puwede nang patakbuhin ang run.command."
    read -n 1 -s -r -p "Pindutin ang anumang key para isara..."
    exit 1
  fi
fi
echo 'Gumagawa ng "Smart Encoder" sa Desktop (may icon)...'
python -c "import pathlib, pnp_encoder; pnp_encoder.ensure_launcher(pathlib.Path('.').resolve())"
echo
echo "[OK] Tapos ang install. I-double-click ang \"Smart Encoder\" sa Desktop (o ang run.command) para magsimula."
read -n 1 -s -r -p "Pindutin ang anumang key para isara..."
