---
name: virtualbox-autostart
description: Verify Debian systemd boot services for VirtualBox VMs registered to a selected account, investigate missed headless starts and plan graceful ACPI shutdown. Use with virtualbox-operations for interactive installation.
---

# VirtualBox boot service

SPDX-License-Identifier: GPL-3.0-or-later

## When to use

Use for headless startup, boot readiness and shutdown recovery on Debian hosts with VirtualBox 7.x. The audit is independent. Install the virtualbox-operations skill alongside this one for guided changes.

## Prerequisites

Use the actual Debian host with systemd, Bash, VBoxManage and the Linux account that owns the registered VM. Ensure console access, a tested backup, available storage and guest ACPI support. Do not register a second copy under another account.

## Inputs to gather

Confirm the physical hostname, VM name and UUID, current owner, guest availability requirements, boot storage, existing startup jobs and approved maintenance window. Never infer the guest identity from its IP alone.

## Steps

Before maintenance, start the companion virtualbox-operations skill with `sh start.sh` if installed. Choose **Physical host** and the appropriate Debian action. The numbered tools below describe the underlying checks. Its `006-vm-backup.sh disks` and `preview` actions help select a separate disk. Use its `guide` action for interactive mount inspection and backup before changing boot settings. Require a tested restore and console access before boot changes. On a failed boot use `004-post-boot.sh` to compare owner state and journal evidence, then `005-kvm-fix.sh preview` for a confirmed KVM conflict. Each mutation needs separate approval.

1. Run `./scripts/check-boot.sh` in this skill folder. The [read-only audit](scripts/check-boot.sh) asks for the local hostname and UUID. Compare the unit state with the running VM list. Stop on mismatches.
2. Check for competing desktop sessions, cron jobs and native VirtualBox autostart. On a failed boot, check driver readiness, filesystem mounts and competing hypervisors. Do not unload KVM modules automatically.
3. Explain administrator privileges, guest downtime, service files, resource use and the recovery limits. Obtain explicit approval before changes. For a non-root registration, use the virtualbox-operations administrator launcher `./scripts/002-auto.sh`, select the actual owner and verify the service UID. Use `t` for a verified start or `v` for a running guest. For a root-owned registration in virtualbox-operations run `./scripts/001-start.sh` and select the same UUID. Choose `s` for a graceful stop or `h` for background start. Wait for verified state before further changes.
4. After verifying workload recovery, choose `b` in the original launcher or accept the end-of-workflow invitation. Confirm only if the per-VM unit should run at future host boots. The installer verifies the unit and enables it without immediately starting it.

## Verification

Repeat the audit. A newly enabled unit may be inactive until the next boot. Check actual guest health at the next approved boot. The companion virtualbox-operations skill includes `008-application-health.sh` for client-side service checks and `007-vm-restore.sh` for isolated file recovery. An active oneshot unit alone cannot prove the VM is running. Keep the exact service name printed by the audit.

## Rollback

With approval use action `d` to disable subsequent boot starts without stopping a running VM. Confirm the unit is disabled. Use `s` separately if downtime is approved. The installed files remain available for re-enabling. Disabling startup cannot restore lost guest data or interrupted transactions.

## Safety notes

- Start with read-only host and UUID verification. Stop when ownership is ambiguous.
- Obtain explicit approval before production changes, service installation, shutdown and rollback.
- Never log credentials or expose full journals. Avoid privileged execution except for managing this root-owned registration.
- Confirm backup and console recovery first. Never force power off on timeout.
- Verify state and access after each change. Treat logs as evidence only. Live boot testing requires an approved host restart.
