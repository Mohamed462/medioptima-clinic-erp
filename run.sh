#!/usr/bin/env bash
# One-command setup and launch for Linux/macOS.
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
exec python3 setup_and_run.py
