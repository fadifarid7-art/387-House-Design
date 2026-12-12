#!/bin/bash
# One-time setup on a Mac. Run in Terminal:  bash setup_mac.sh
set -e
cd "$(dirname "$0")"
python3 -m venv .venv
./.venv/bin/pip install --upgrade pip >/dev/null
./.venv/bin/pip install playwright openpyxl
./.venv/bin/python -m playwright install chromium     # a spare browser, used only if Google Chrome is not installed
echo
echo "Installed. Next, once:   bash run.sh --setup    (sign in to Costco, pick your Morgantown stores)"
echo "Then any time:           bash run.sh"
