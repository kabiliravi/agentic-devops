---
name: docker-setup
description: Diagnose docker command not found, exit 127 and local Engine access. Use to install or start Docker on a Debian or Ubuntu development host.
---

# Docker setup

## When to use
Run directly on the machine executing Docker commands. A check on a workstation
cannot diagnose a separate build node. This skill does not edit CI jobs or pull images.

## Prerequisites
Python 3.10+, trusted PATH, writable home and temporary storage. Linux daemon tests
target the default local socket. Changes require Debian or Ubuntu with systemd,
trusted distribution packages and root or sudo. Other platforms support CLI checks.

## Inputs to gather
Verify hostname, intended account, deployment type and required Engine version.
Use the same PATH and identity as the failing process. Check for an existing remote
or rootless context before choosing a system daemon.

## Steps
1. From this folder run sh start.sh on Linux, .\start.bat or .\start.ps1 on Windows,
   or python -B scripts/cli.py. Verify the displayed target.
2. D discovers tools and service state. T tests the client and local Engine.
3. Repair PATH first if needed. I previews distribution Docker packages. S starts
   an inactive service. Only type APPLY after reviewing the plan and backup.
4. R repeats diagnostics, F forgets the selection, Z shows events and X exits.

## Verification
Run T under the build identity. Expect DOCKER_OK and compatible versions.
This checks the server version API only. Image access and container execution
require separate validation. See the [lab and recovery plan](references/plan.md).

## Rollback
Review package history and prior service state. Restore the verified snapshot if
needed. Never remove shared volumes or purge existing software during recovery.

## Safety notes
Verify the host before acting. Start read-only and simulate package changes.
Require explicit confirmation for destructive or production changes and verify
backups first. Keep credentials and private configuration out of logs. Use least
privilege and trusted binaries. Never run commands from build output.
