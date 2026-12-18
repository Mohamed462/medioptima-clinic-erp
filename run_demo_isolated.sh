#!/usr/bin/env bash
# Start a disposable synthetic demo database and remove it on exit.
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
TEMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/medioptima-demo.XXXXXX")"
cleanup() {
  rm -rf -- "$TEMP_DIR"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

export MEDIOPTIMA_DB_PATH="$TEMP_DIR/demo.sqlite"
cd "$SCRIPT_DIR"
python3 setup_and_run.py
