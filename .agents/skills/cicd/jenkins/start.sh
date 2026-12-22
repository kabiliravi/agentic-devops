#!/bin/sh
set -eu
cd "$(dirname "$0")"
launch() {
    for exe in python3 python3.15 python3.14 python3.13 python3.12 python3.11 python; do
        command -v "$exe" >/dev/null || continue
        if [ "$(uname -s)" = Darwin ] && [ "$(command -v "$exe")" = /usr/bin/python3 ] && ! xcode-select -p >/dev/null 2>&1; then
            continue
        fi
        if "$exe" -I -B -c 'import sys,ssl;sys.exit(sys.version_info < (3,11))' 2>/dev/null; then
            if [ -t 0 ] && [ -t 1 ] && [ -n "${MSYSTEM:-}" ] && command -v winpty >/dev/null &&
                ! "$exe" -I -B -c 'import sys;sys.exit(not sys.stdin.isatty())'; then
                exec winpty "$exe" -B scripts/workflow.py
            fi
            exec "$exe" -B scripts/workflow.py
        fi
    done
}
launch
echo "Jenkins CLI requires Python 3.11+ with TLS."
setup=../../frameworks/python/start.sh
[ -f "$setup" ] || setup=../python/start.sh
if [ -f "$setup" ]; then
    printf "Open the Python setup menu? [y/N] "
    read -r choice
    case "$choice" in
        y|Y) sh "$setup"
             hash -r
             launch ;;
    esac
fi
echo "Install Python 3.11+ locally and retry from a fresh terminal."
exit 1
