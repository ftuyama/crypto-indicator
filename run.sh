#!/bin/sh
set -eu
cd "$(dirname "$0")"

PYTHON=python3
if [ -x .venv/bin/python ]; then
    PYTHON=.venv/bin/python
fi

nohup "$PYTHON" start.py "$@" >nohup.out 2>&1 &
echo $! >crypto-indicator.pid
echo "crypto-indicator started (pid $(cat crypto-indicator.pid))"
