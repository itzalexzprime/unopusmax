#!/bin/sh
# Launcher: finds a working Python, then runs uom.py with the given arguments.
dir=$(dirname "$0")
for py in python3 python py; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -c "import sys" >/dev/null 2>&1; then
    exec "$py" "$dir/uom.py" "$@"
  fi
done
echo "UnOpusMAX needs Python 3.8+ on PATH." >&2
exit 1
