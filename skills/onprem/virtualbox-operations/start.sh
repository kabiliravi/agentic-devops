#!/bin/sh
# Python-independent bootstrap for macOS, Linux and BSD.
set -eu
cd "$(dirname "$0")"
system=$(uname -s)
setup_step() {
    if [ -t 1 ] && [ "${TERM:-}" != dumb ] && [ -z "${NO_COLOR:-}${VBOX_PLAIN:-}" ]; then
        printf '\033[1;36m%s\033[0m\n' "$1"
    fi
}
find_python() {
    for candidate in python3 python3.15 python3.14 python3.13 python3.12 python3.11 python3.10 python3.9 python3.8 python; do
        exe=$(command -v "$candidate" 2>/dev/null) || continue
        if [ "$system" = Darwin ] && [ "$exe" = /usr/bin/python3 ] && ! /usr/bin/xcode-select -p >/dev/null 2>&1; then
            continue
        fi
        if "$exe" -B -E -s -c 'import sys,ssl;sys.exit(sys.version_info < (3,8))' 2>/dev/null; then
            return 0
        fi
    done
    return 1
}
privileged() {
    if [ "$(id -u)" = 0 ]; then "$@"
    elif command -v sudo >/dev/null; then sudo "$@"
    elif command -v doas >/dev/null; then doas "$@"
    else echo "Administrator access is required. Ask an administrator to rerun setup." >&2; return 1
    fi
}
bootstrap() {
    method=
    case "$system" in
        Darwin)
            if command -v brew >/dev/null; then set -- brew install python; method=user
            else set -- "Python.org 3.13.17 signed macOS installer (system-wide)"; method=mac
            fi ;;
        FreeBSD) set -- pkg install python3 ;;
        OpenBSD) set -- pkg_add python3 ;;
        NetBSD) set -- pkgin install python313 ;;
        Linux)
            if command -v apt-get >/dev/null; then set -- apt-get install python3
            elif command -v dnf >/dev/null; then set -- dnf install python3
            elif command -v yum >/dev/null; then set -- yum install python3
            elif command -v zypper >/dev/null; then set -- zypper install python3
            elif command -v pacman >/dev/null; then set -- pacman -S --needed python
            elif command -v apk >/dev/null; then set -- apk add python3
            else return 1
            fi ;;
        *) return 1 ;;
    esac
    command -v "$1" >/dev/null 2>&1 || [ "$method" = mac ] || return 1
    printf 'Proposed on this machine: %s\nType INSTALL to continue or Enter to cancel: ' "$*"
    IFS= read -r reply || exit 2
    [ "$reply" = INSTALL ] || exit 0
    setup_step '[#--] 1/3  Installing Python. Follow the installer prompts.'
    case "$method" in
        user) "$@" ;;
        mac)
            tmp=$(mktemp -d) || return 1
            trap 'rm -f "$tmp/python.pkg"; rmdir "$tmp"' EXIT
            curl_status=-sS
            if [ -t 2 ] && [ -z "${NO_COLOR:-}${VBOX_PLAIN:-}${VBOX_NO_SPINNER:-}" ] && [ "${TERM:-}" != dumb ]; then
                curl_status=--progress-bar
            fi
            /usr/bin/curl -fL "$curl_status" --proto '=https' --proto-redir '=https' -o "$tmp/python.pkg" \
                https://www.python.org/ftp/python/3.13.17/python-3.13.17-macos11.pkg || return 1
            printf '%s  %s\n' 3053592af66128269efab37fe7851a4894920b27c442aeec99ce4d34d17c07e3 "$tmp/python.pkg" |
                /usr/bin/shasum -a 256 -c - || return 1
            /usr/sbin/pkgutil --check-signature "$tmp/python.pkg" || return 1
            privileged /usr/sbin/installer -pkg "$tmp/python.pkg" -target / || return 1
            PATH="/Library/Frameworks/Python.framework/Versions/3.13/bin:$PATH"
            export PATH
            rm -f "$tmp/python.pkg"; rmdir "$tmp"; trap - EXIT ;;
        *) privileged "$@" ;;
    esac
}
while ! find_python; do
    setup_step 'VirtualBox Operations  |  Python setup'
    printf '\nPython 3.8+ with TLS is required on this %s machine.\n' "$system"
    if [ -t 1 ] && [ "${TERM:-}" != dumb ] && [ -z "${VBOX_ASCII:-}${NO_COLOR:-}${VBOX_PLAIN:-}" ]; then
        case "${LC_ALL:-${LC_CTYPE:-${LANG:-}}}" in
            *UTF-8*|*utf8*|*utf-8*|*UTF8*) icons=yes ;;
            *) icons=no ;;
        esac
    else
        icons=no
    fi
    if [ "$icons" = yes ]; then
        printf '1  📥  Download and install Python\n2  🔄  Check again\n3  📖  Show setup help\n0  🚪  Exit\nChoose: '
    else
        printf '1  Download and install Python\n2  Check again\n3  Show setup help\n0  Exit\nChoose: '
    fi
    IFS= read -r answer || exit 2
    case "$answer" in
        1) if bootstrap; then
               setup_step '[##-] 2/3  Checking Python and TLS'
               if find_python; then setup_step '[###] 3/3  Python ready'; fi
           else
               echo 'Setup incomplete. Check permissions, internet connectivity and package sources.'
           fi ;;
        2) continue ;;
        3) echo 'Use a maintained Python 3 from your OS repository or https://www.python.org/downloads/'
           echo 'If this machine has no supported package manager, ask its administrator to provision Python on PATH, then choose 2.' ;;
        0|'') exit 0 ;;
    esac
done
exec "$exe" -B -E -s scripts/workflow.py "$@"
