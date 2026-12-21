---
name: java
description: Check a local Java development environment, identify Maven or Gradle project markers and verify compilation. Use for JDK troubleshooting and project onboarding.
---

# Java development checks

SPDX-License-Identifier: GPL-3.0-or-later

## When to use

Check a workstation before building Java code. The CLI neither installs tools nor runs project scripts.

## Prerequisites

Use Python 3.10+ and a writable temporary directory on Windows, macOS or Linux.
For compiler checks use a trusted JDK with java and javac on PATH.

## Inputs to gather

Confirm the local host, expected JDK release and project root. Use an absolute path without quotes.

## Steps

1. From this directory run `python -B scripts/cli.py`, `.\start.bat`, `.\start.ps1` or `sh start.sh`.
2. Verify the displayed host. Choose H to compare the runtime and compiler with JAVA_HOME.
3. Choose P to inspect one project directory. Compare its declared toolchain manually with H.
4. Choose T to compile and run a fixed temporary program. See the [test plan](references/plan.md).
5. R repeats an action, F forgets it, Z shows events and X exits.

## Verification

Expect matching major versions and JAVA_OK. Resolve PATH warnings before relying on build tools.
Project markers alone cannot verify a build or dependency compatibility.

## Rollback

Temporary probe files are removed on exit. After a forced stop inspect the java-check- temporary
directory and confirm ownership before cleanup. F clears saved action history.

## Safety notes

Start with read-only checks. Use trusted executables and never enter credentials.
Obtain explicit confirmation before any destructive or production-affecting action.
