#!/bin/sh
# Run as the Jenkins executor before entering the Docker agent.
set -eu
fail() { printf 'FAIL | %s\n' "$1" >&2; exit 1; }
path=/etc/ssh/ssh_known_hosts
[ -z "${DOCKER_HOST:-}${DOCKER_CONTEXT:-}${DOCKER_CONFIG:-}" ] || fail "Review the configured Docker endpoint"
[ "$(docker context show)" = default ] || fail "Expected the default Docker context"
[ "$(docker context inspect default --format '{{.Endpoints.docker.Host}}')" = unix:///var/run/docker.sock ] || fail "Nonlocal Docker endpoint"
[ "$(docker info --format '{{.Name}}')" = "$(hostname)" ] || fail "Daemon unavailable or unexpected host"
[ -d /etc/ssh ] && [ ! -L /etc/ssh ] || fail "Check SSH configuration directory"
[ -f "$path" ] && [ ! -L "$path" ] || fail "Docker bind source missing or linked: $path"
[ -s "$path" ] && [ -r "$path" ] || fail "Empty or unreadable trust file"
[ "$(stat -c '%u:%g:%a' "$path")" = 0:0:644 ] || fail "Review trust file ownership and mode"
ssh-keygen -lf "$path" >/dev/null 2>&1 || fail "Invalid SSH host key file"
if [ "$#" -gt 0 ]; then
    ssh-keygen -F "$1" -f "$path" >/dev/null 2>&1 || fail "Expected SSH host entry missing"
fi
if [ "$#" -gt 1 ]; then
    docker image inspect -- "$2" >/dev/null 2>&1 || fail "Pipeline image unavailable locally"
fi
printf 'PASS | Local Docker and bind mount prerequisites checked\n'
