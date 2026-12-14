#!/bin/bash
# Starts the shopping list in a terminal (macOS / Linux desktop). The PIN is asked once and kept only in this process.
cd "$(dirname "$0")/.."
if [ -z "$APP_PIN" ]; then
  if [ -s windows/pin.txt ]; then APP_PIN=$(head -n1 windows/pin.txt | tr -d '\r\n'); else read -rsp "Family PIN or passphrase (4-32 characters; empty = localhost only): " APP_PIN; echo; fi
fi
export APP_PIN
( sleep 1; command -v xdg-open >/dev/null && xdg-open http://localhost:8000 || open http://localhost:8000 ) &
python3 app.py
