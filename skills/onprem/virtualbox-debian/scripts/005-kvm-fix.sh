#!/usr/bin/env bash
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
cd -- "$(dirname -- "$0")"
exec /usr/bin/python3 -I -B ./kvm_fix.py "$@"
