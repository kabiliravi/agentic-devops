#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
# Transported as a single quoted sh -c argument. Keep this file free of apostrophes.
set -eu
ask() {
    printf "%s" "$1"
    IFS= read -r answer || exit 1
}
check_python() {
    for candidate in python3 python3.15 python3.14 python3.13 python3.12 python3.11 python; do
        exe=$(command -v "$candidate" 2>/dev/null) || continue
        if [ "$exe" = /usr/bin/python3 ] && [ "$os" = Darwin ] && ! xcode-select -p >/dev/null 2>&1; then
            continue
        fi
        if "$exe" -I -B -c "import ssl,sys;sys.exit(sys.version_info < (3,11))" 2>/dev/null; then
            printf "READY | %s | " "$exe"
            "$exe" -I -B --version
            return 0
        fi
    done
    return 1
}
os=$(uname -s)
host=$(hostname 2>/dev/null || uname -n 2>/dev/null || true)
if [ -z "$host" ]; then
    [ "${1:-}" = local ] || exit 1
    host=LOCAL
fi
uid=$(id -u)
printf "\n[1/3] Identity | %s | %s %s | %s (uid %s)\n" "$host" "$os" "$(uname -m)" "$(id -un)" "$uid"
if [ -r /etc/os-release ]; then
    LC_ALL=C sed -n "s/^PRETTY_NAME=//p" /etc/os-release | tr -cd "[:print:]\n"
fi
if [ "${1:-}" != local ]; then
    ask "Confirm target by typing its hostname (Enter cancels): "
    [ "$answer" = "$host" ] || exit 1
fi
printf "[2/3] Checking Python 3.11+ with TLS support ...\n"
if check_python; then exit 0; fi
echo "No compatible interpreter found on PATH."
privileged=yes
case "$os" in
    Darwin)
        if ! command -v brew >/dev/null || [ "$uid" = 0 ]; then
            echo "Use Homebrew as its non-root owner or the signed python.org installer."
            exit 1
        fi
        privileged=no
        set -- brew install python@3.13 ;;
    FreeBSD) set -- pkg install python313 ;;
    OpenBSD) set -- pkg_add python3 ;;
    NetBSD) set -- pkgin install python313 ;;
    Linux)
        if command -v apt-get >/dev/null; then
            pkg=python3
            if command -v apt-cache >/dev/null; then
                for version in python3.14 python3.13 python3.12 python3.11; do
                    if apt-cache policy "$version" | grep -Eq "Candidate: [0-9]"; then
                        pkg=$version
                        break
                    fi
                done
            fi
            set -- apt-get install "$pkg"
            echo "Read-only package simulation"
            apt-get -s install "$pkg" || exit 1
        elif command -v dnf >/dev/null; then set -- dnf install python3.12
        elif command -v zypper >/dev/null; then set -- zypper install python311
        elif command -v apk >/dev/null; then set -- apk add python3
        elif command -v pacman >/dev/null; then set -- pacman -S --needed python
        elif command -v yum >/dev/null; then set -- yum install python3.11
        else echo "Unsupported package manager. Use approved vendor packages."; exit 1
        fi ;;
    *) echo "Unsupported OS. No installation attempted."; exit 1 ;;
esac
command -v "$1" >/dev/null || { echo "Required package manager unavailable."; exit 1; }
printf "Proposed package command | %s\n" "$*"
if [ "$privileged" = yes ] && [ "$uid" != 0 ]; then
    echo "[1] sudo for installation only  [2] doas  [3] Change SSH account  [0] Cancel"
    ask "Access > "
    case "$answer" in
        1) set -- sudo -- "$@" ;;
        2) set -- doas "$@" ;;
        3) exit 42 ;;
        *) exit 1 ;;
    esac
    command -v "$1" >/dev/null || { echo "Privilege tool unavailable. Use an authorized account."; exit 1; }
fi
printf "[3/3] %s | %s\n" "$host" "$*"
echo "Downloads system packages and dependencies, using disk and bandwidth."
echo "May update shared dependencies. Confirm backup and maintenance approval."
echo "Cancel at package prompts if proposed changes differ. Removal may not revert upgrades."
ask "Type INSTALL $host to proceed: "
[ "$answer" = "INSTALL $host" ] || exit 1
"$@" || { echo "Package command failed. Review partial changes before retrying."; exit 1; }
hash -r
check_python || { echo "Unverified. Check package version and PATH in a fresh login."; exit 1; }
