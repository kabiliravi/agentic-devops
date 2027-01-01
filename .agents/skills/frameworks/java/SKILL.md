---
name: java
description: Discover and install a Java JDK locally or over SSH, identify Maven or Gradle project markers and verify compilation. Use for JDK troubleshooting and project onboarding.
---

# Java development checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

SPDX-License-Identifier: GPL-3.0-only

## When to use

Check a workstation before building Java code. Install a missing JDK on a development host. No project scripts are executed.

## Prerequisites

Use Python 3.10+ and a writable temporary directory on Windows, macOS or Linux.
For compiler checks use a trusted JDK with java and javac on PATH.

## Inputs to gather

Confirm the intended host, expected JDK release and project root. Use an absolute path without quotes.

## Steps

1. From this directory run `python -B scripts/cli.py`, `.\start.bat`, `.\start.ps1` or `sh start.sh`.
   Choose S for Linux SSH or W for Windows SSH, L for this machine or X to return.
   SSH requires an authorized account, an independently verified host key and
   a running SSH server. Verify the hostname before temporary staging. If needed,
   run the offered Python bootstrap on the same host. Check package status and
   the displayed temporary archive after interruptions.
2. Verify the host. Choose D for installed runtimes, compiler locations, package managers and build tools.
3. Choose P to inspect one project directory. Compare its declared toolchain manually with H.
4. Choose I to review installation of JDK 17, 21 or 25. Check availability with WinGet on Windows,
   Homebrew on macOS, or APT or DNF on Linux. Review the command and type INSTALL only if approved.
   Admin privileges may be required. If interrupted, check package status and running installers before retrying.
5. Choose H to compare PATH with JAVA_HOME. Choose T to compile and run a fixed temporary program. See the [test plan](references/plan.md).
6. R repeats a diagnostic action, F forgets it, Z shows events and X exits.

See [guided review and run history](README.md#guided-review-and-run-history) for action review, local evidence and AI assistance. Verify pending operations before retrying.

## Verification

Expect matching major versions and JAVA_OK. Resolve PATH warnings before relying on build tools.
Project markers alone cannot verify a build or dependency compatibility.

## Rollback

Record the original JAVA_HOME, PATH and platform Java selection before installation.
Restore those settings and verify the previous compiler first. After checking dependent applications
and obtaining approval, remove only the newly added package with the same package manager.
Dependencies and configuration changes may remain. F does not uninstall software.

Temporary probe files are removed on exit. After a forced stop inspect the java-check- temporary
directory and confirm ownership before cleanup. F clears saved action history.

## Safety notes

Start with read-only checks. Use trusted executables and never enter credentials.
Obtain explicit confirmation before any destructive or production-affecting action.

## Guided operation reference

[Follow the walkthrough and trace LangChain and LangGraph](README.md#guided-operations-and-ai). Use **!** on this skill in the parent launcher. Keep operational approvals separate from AI suggestions.

---

[GPL v3 only](../../../../LICENSE)

## Login expiry

When offered, **SAVE** keeps a verified API or AI login in the current user's
encrypted vault. Enter accepts one month, **Y** selects one year maximum,
**C** opens a calendar, or type **YYYY-MM-DD**. Local reuse ends at the start
of that date. Rotate or revoke credentials separately at the provider.

For a trusted direct SSH host, opt in with **Y** after confirming the account.
On return, Enter reuses the login, **O** uses normal SSH, **N** replaces it and
**F** at the password menu forgets it across skills. Use normal SSH for first
contact, aliases or MFA. Verify the host key separately.
