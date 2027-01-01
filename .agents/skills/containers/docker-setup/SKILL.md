---
name: docker-setup
description: Diagnose docker command not found, exit 127 and local Engine access. Use locally or over SSH for Debian or Ubuntu Engine setup and Windows Docker CLI installation.
---

# Docker setup

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Jenkins Docker SSH trust

Use one SSH session for guided repair on Linux with python3 3.10+.
Show the detected hostname and support Tab completion before confirmation.
Do not store passwords or combine SSH sign-in and sudo approvals.

**G** in Jenkins suggests settings from a unique job-named Jenkinsfile in
a sibling Git checkout. Confirm the exact deployment host. Choose **C** to verify later if unsure. **P** on the settings review compares
a previously verified workstation fingerprint. **LOCAL** at the fingerprint
prompt reads the daemon's Ed25519 public key only when it is also the
deployment server. Both options automate retrieval for a missing file.
With neither source, supply an independently verified fingerprint. A network
response alone never authorizes installation.

From Jenkins use **M** then **G**. After SSH target selection the wizard opens
automatically on Linux. Confirm all suggestions against the failed revision.
When the system file is missing, choose **F** for a single verified key,
**P** for an approved file, **H** for help or **B** to cancel. Opening Docker
setup independently also supports typing **FETCH** inside the K workflow.
Verify the fingerprint with the destination owner before requesting a key.
Use a trusted console on the destination to run
`ssh-keygen -E sha256 -lf /etc/ssh/ssh_host_ed25519_key.pub` for an Ed25519 key.
Do not use a fingerprint learned only from the network connection under repair.

Choose the actual Linux daemon host using **S** for SSH, **K** for an SSH login key or **L** when already on that host. In the Docker menu choose **K** for Jenkins bind checks. The two K choices belong to different screens. See the [operating guide](README.md) for approvals, verification and rollback.

## When to use

Choose the machine executing Docker commands locally or via SSH. A check on a workstation
cannot diagnose a separate build node. This skill leaves CI jobs unchanged. The optional container test may pull hello-world.

## Prerequisites

Python 3.10+, trusted PATH, writable home and temporary storage. SSH requires a
verified host key, Linux sshd or Windows OpenSSH Server. The companion Python
skill can bootstrap a missing remote runtime. Linux Engine installation needs
Debian or Ubuntu with systemd, trusted distribution packages and root or sudo.
Windows needs an administrator and WinGet for machine-wide Docker.DockerCLI.
Supply an approved Engine separately. CLI installation alone cannot run builds.

## Inputs to gather

Verify hostname, intended account, deployment type and required Engine version.
Use the same PATH and identity as the failing process. Check for an existing remote
or rootless context before choosing a system daemon.

## Steps

1. From this folder run sh start.sh on Linux, .\start.bat or .\start.ps1 on Windows,
   or python -B scripts/cli.py. Choose S for Linux SSH, W for Windows SSH, L for this machine or X to return.
   Verify the host, port and account. Type the detected hostname to approve
   staging temporary skill files. Package installation needs separate approval.
2. D discovers tools and service state. T tests the client and local Engine.
3. Repair PATH first if needed. I previews Docker packages. S inside the Linux menu starts
   an inactive service. Only type APPLY after reviewing the plan and backup.
4. On Linux choose A for guided socket and account troubleshooting. Confirm the
   local build account, or enter - to skip it. CHECK authorizes read-only sudo
   probes. GRANT approves one account at a time. IDLE approves a Jenkins restart
   only after verifying no builds are running. RUN approves the hello-world test.
   Enter skips any approval. Use only on a trusted host with a verified backup.
5. R repeats diagnostics, F forgets the selection, Z shows events and X exits.

See [guided review and run history](README.md#guided-review-and-run-history) for action review, local evidence and AI assistance. Verify pending operations before retrying.

## Verification

On Windows reopen SSH after PATH changes. DOCKER_CLI_OK confirms only the client.
Run T under the build identity using the default Linux socket or Windows named pipe. Expect DOCKER_OK and compatible versions.
T checks the version API. A checks fresh account credentials and offers a
container test. A running agent may have different groups, PATH or endpoints.
Verify with the actual job before declaring the pipeline repaired. See the [lab and recovery plan](references/plan.md).

## Rollback

Docker group access is root-equivalent. Remove only newly granted memberships
with an authorized administrator and refresh affected sessions and services.
Revocation cannot undo actions already taken. Review package history and prior service state. Restore the verified snapshot if
needed. Never remove shared volumes or purge existing software during recovery.

## Safety notes

Verify the host before acting. Start read-only and simulate package changes.
Require explicit confirmation for destructive or production changes and verify
backups first. Keep credentials and private configuration out of logs. Use least
privilege and trusted binaries. Never run commands from build output.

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
