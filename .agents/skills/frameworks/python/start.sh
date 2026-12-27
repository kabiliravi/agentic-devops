#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
set -eu
cd "$(dirname "$0")"
ask() {
    printf "%s" "$1"
    IFS= read -r answer || exit 1
}
run_ssh() {
    set -- -p "$port" "$1" "$account@$target" "$2"
    if [ -n "$identity" ]; then set -- -i "$identity" -o IdentitiesOnly=yes "$@"; fi
    ssh -o StrictHostKeyChecking=yes -o ForwardAgent=no -o ClearAllForwardings=yes \
        -o ConnectTimeout=12 "$@"
}
remote() {
    command -v ssh >/dev/null || { echo "Install OpenSSH client first."; return 1; }
    ask "Trusted SSH alias, DNS name or IP (blank goes back): "
    target=$answer
    case "$target" in ""|-*|*[!A-Za-z0-9_.:-]*) echo "Invalid host."; return 1 ;; esac
    ask "SSH port [22]: "
    port=${answer:-22}
    case "$port" in *[!0-9]*|??????*) echo "Invalid port."; return 1 ;; esac
    if [ "$port" -lt 1 ] || [ "$port" -gt 65535 ]; then echo "Invalid port."; return 1; fi
    ask "Local SSH login key file (absolute path, Enter for normal SSH): "
    identity=$answer
    case "$identity" in "") ;; *.pub) echo "Expected a private key file."; return 1 ;; *) [ -f "$identity" ] || return 1 ;; esac
    while :; do
        ask "SSH username (blank goes back): "
        account=$answer
        case "$account" in ""|-*|*[!A-Za-z0-9_.-]*) echo "Invalid user."; return 1 ;; esac
        printf "Checking operating system on %s@%s port %s ...\n" "$account" "$target" "$port"
        if system=$(run_ssh -T "uname -s"); then
            case "$system" in
                Linux|Darwin|FreeBSD|OpenBSD|NetBSD)
                    payload=$(cat scripts/unix.sh) || return 1
                    case "$payload" in *"'"*) echo "Unexpected shell quoting."; return 1 ;; esac
                    cmd="sh -c '$payload'" ;;
                *) echo "Unrecognized uname response. Check login shell."; return 1 ;;
            esac
        else
            status=$?
            if [ "$status" = 255 ]; then echo "SSH failed. Check keys, host trust and connectivity."; return 1; fi
            run_ssh -T "cmd.exe /d /c ver" || return 1
            system=Windows
            if ! command -v iconv >/dev/null || ! command -v base64 >/dev/null; then
                echo "Windows SSH requires iconv and base64 on this client."; return 1; fi
            data=$(iconv -f UTF-8 -t UTF-16LE < scripts/windows.ps1 | base64 | tr -d "\r\n")
            [ -n "$data" ] || return 1
            cmd="powershell.exe -NoLogo -NoProfile -EncodedCommand $data"
        fi
        printf "Detected %s. Opening interactive setup with a terminal.\n" "$system"
        status=0
        run_ssh -tt "$cmd" || status=$?
        if [ "$status" != 42 ]; then return "$status"; fi
        echo "Reconnect with an authorized administrator account. Identity checks will repeat."
    done
}
if [ "${1:-}" = remote ]; then remote; exit 0; fi
if [ -t 0 ]; then
    for interpreter in python python3; do
        if "$interpreter" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
            exec "$interpreter" -B scripts/cli.py
        fi
    done
fi
while :; do
    printf "\nPYTHON  /  Runtime setup\n  > [1] This machine\n  > [2] Remote host over SSH\n  > [0] Exit\n"
    ask "Choose > "
    case "$answer" in
        1)
            status=0
            case "$(uname -s)" in
                MINGW*|MSYS*|CYGWIN*) ./scripts/local.cmd || status=$? ;;
                *) sh scripts/unix.sh local || status=$? ;;
            esac
            if [ "$status" = 42 ]; then echo "Sign in locally as an administrator or choose SSH."; fi ;;
        2) status=0; remote || status=$? ;;
        0|"") exit 0 ;;
        *) echo "Select 1, 2 or 0."; continue ;;
    esac
    if [ "$status" != 0 ]; then echo "Setup incomplete. Check current state before retrying."; fi
done
