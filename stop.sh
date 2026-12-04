#!/bin/sh
set -eu
cd "$(dirname "$0")"

if [ -f crypto-indicator.pid ]; then
    kill "$(cat crypto-indicator.pid)" 2>/dev/null || true
    rm -f crypto-indicator.pid
    echo "crypto-indicator stopped"
else
    echo "crypto-indicator is not running (no crypto-indicator.pid)" >&2
    exit 1
fi
