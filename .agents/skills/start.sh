#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
for interpreter in python python3; do
    if "$interpreter" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
        exec "$interpreter" -B common/catalog.py
    fi
done
echo 'Install Python 3.10 or later and check PATH.' >&2
exit 1
