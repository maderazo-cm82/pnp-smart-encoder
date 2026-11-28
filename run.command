#!/bin/bash
# PNP Clearance Smart Encoder - RUN (macOS)
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "[X] Hindi pa naka-install. I-double-click muna ang install.command"
  read -n 1 -s -r -p "Pindutin ang anumang key para isara..."
  exit 1
fi
export PYTHONIOENCODING=utf-8
# Siguraduhing naka-install ang mga bagong kailangan (hal. certifi para sa HTTPS)
if ! .venv/bin/python -c "import sys, certifi, openpyxl, playwright; sys.version_info < (3,10) or __import__('truststore')" 2>/dev/null; then
  echo "Ini-install ang mga kulang na package..."
  .venv/bin/python -m pip install -q -r requirements.txt
fi
.venv/bin/python pnp_encoder.py "$@"
echo
read -n 1 -s -r -p "Tapos. Pindutin ang anumang key para isara..."
