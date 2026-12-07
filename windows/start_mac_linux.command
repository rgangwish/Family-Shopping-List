#!/bin/bash
cd "$(dirname "$0")/.."
export APP_PIN=355049
( sleep 1; command -v xdg-open >/dev/null && xdg-open http://localhost:8000 || open http://localhost:8000 ) &
python3 app.py
