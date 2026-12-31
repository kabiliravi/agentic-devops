---
name: mongodb
description: "Install and verify MongoDB Community Server on Debian 13 x86-64 or Windows for development"
---

# mongodb

## When to use

Use for one trusted Windows x64 or Debian 13 amd64 development host. Exclude clusters and production.

## Prerequisites

Python 3.10+ and trusted executables. Linux setup requires systemd, APT, AVX and root or sudo. Windows uses WinGet and administrator access. Use mongosh or legacy mongo for ping.

## Inputs to gather

Confirm host, role, target version and intended changes.

## Steps

Review [the plan](references/plan.md) and run `python scripts/cli.py` from this skill with Python 3.10+.
Choose S for Linux SSH, W for Windows SSH or L for local. WinGet setup may require an interactive desktop.
Use H for inventory and M to review reuse, service start or installation. Read the
[plan](references/plan.md) before typing APPLY. Repeat after refreshing PATH for shell setup.

## Verification

Run H again. Require a successful ping and confirm the process owning port 27017,
server version and data directory match the intended host. I opens history and L the latest report.

## Rollback

With approval stop only a newly started service with `sudo systemctl stop mongod` on Debian or `sc.exe stop MongoDB` on Windows. Follow the [Debian rollback steps](references/plan.md).
Uninstall only newly installed packages through Windows Apps. Preserve data and configuration.
Verify the original listener and service state. Uninstall cannot reverse data writes.

## Safety notes

Verify backups and loopback binding first. Never include credentials in command arguments.
Require explicit confirmation before destructive or production-affecting actions.
Avoid production changes with this development workflow.
