---
name: linux-server-admin
description: Administer Linux and Unix-like hosts through Webmin modules, Unix inventory, systemd service controls and Webmin configuration backups. Use for incident triage and planned maintenance with explicit access and recovery safeguards.
---

# Linux server administration

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)


## Webmin and Unix administration

Use the [administration menu](README.md#webmin-and-unix-administration) for Linux or other Unix-like hosts. Confirm the OS, hostname, environment, privileges and intended change. Choose local HTTPS access or an authorized SSH session. The browser and SSH identities can have different permissions.

1. Use H and U for inventory. Test the intended Webmin endpoint with T. Verify the certificate and the host shown after sign-in.
2. Select M to find a module or W for the dashboard. Treat module metadata as untrusted labels. Review the server's actual capabilities, affected objects, dependencies and current settings.
3. For a change, record the prior state and check a restorable backup. K covers Webmin configuration only. Preserve separate data and service backups. Confirm impact, outage, cost and recovery access with the operator before submission.
4. Use S for a reviewed service operation or apply the authorized change in the selected Webmin module. Stop on unexpected differences. Browser actions require their own approval and verification.
5. Reopen the module, compare effective state, inspect logs and test the affected application from a client. Reconcile interrupted service operations through S before retrying.
6. To recover, restore the prior settings and service state with console access. Validate configuration before restart. Test archive extraction in isolation and restore only reviewed files with original ownership and permissions.

## Prepare a deployment service account

In Jenkins choose **J**, the failed Pipeline, then **B** for missing credential repair. At the deployment key menu choose **L**. For standalone setup choose **A** at the first Linux Server Administration menu. Enter the destination host and port, then accept `runsys-worker-sa` or specify your service account. Confirm the application slug for RunSys or enter `-` for account only.

Use an **existing administrator on the destination** with SSH and sudo. Verify the host fingerprint. Review CREATE before proceeding. The shared helper requires Linux, Python 3, useradd and Bash. It creates a home and a password-locked account without sudo grants. RunSys mode checks for conflicting system services, prepares new application and log directories, and uses loginctl to keep user services available. Existing unmanaged accounts, system units or incompatible permissions require administrator review. Rerun after resolving conflicts. Partial changes may remain.

Jenkins resumes key selection for the new account. Choose **G** to create a dedicated key or **I** to test a recognized one. Use the existing administrator when installing the public key. Review TEST and STORE separately. Verify the Pipeline SSH username and trusted host keys on the build agent before release. No application is deployed by account setup.

## SSH enrollment

1. For Jenkins deployments, start in Jenkins diagnostics **J**, select the job, then **S** or **W** for source and **B** to repair missing credentials. Jenkins owns key selection, generation, credential storage and the agent probe. No preliminary Linux setup is needed.
2. For independent account maintenance only, choose **E** in Linux Server Administration on the workstation. Select **A** to authorize an existing key or **T** to test it without changing access.
3. Enter the host, account, port and existing private key path. Verify host fingerprints independently. Approve AUTHORIZE only for the intended account. Only the public key is appended.
4. Approve TEST to check noninteractive SSH. This menu never generates a key or asks for a deployment credential ID.

See [the access guide](README.md#ssh-access-without-deployment). Keep private keys outside Git. Never trigger deployment during enrollment.

## When to use

Investigate unhealthy services, network failures, disk pressure, or patching needs on an authorized Linux server.

## Prerequisites

- Approved SSH/sudo access, distribution-specific runbooks, maintenance authorization, and console access for risky changes.
- Verified backups and application owners for stateful systems.
- Identify the cloud account if applicable, cluster role, host/FQDN, and environment first. Compare host identity and network addresses to inventory before running commands.

## Inputs to gather

- Symptoms, timestamps, recent changes, distribution/version, affected services, and availability requirements.
- Systemd unit name, network manager, filesystem/LVM/RAID layout, package repositories, and reboot constraints.
- Known-good configuration, backup recovery point, redundancy/failover status, and rollback owner.

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Check Linux disk and memory headroom** and B for **Check a systemd service**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Steps

Commands in this skill are illustrative and unverified against your environment. Review targets and installed-version support before use.

1. **Start with read-only inspection or a genuine supported dry run:**

   ```sh
   hostnamectl
   uptime
   systemctl --failed
   ip -brief address
   ip route
   df -hT
   df -i
   lsblk -f
   ```

   Gather only relevant output. Hostnames, mounts, and logs can be sensitive; redact before sharing.
2. For **systemd**, set `UNIT` to the confirmed service name, then inspect `systemctl status "$UNIT" --no-pager` and `journalctl -u "$UNIT" --since "-30 min" --no-pager`. Review logs locally; services may have logged credentials. Inspect the unit configuration privately if necessary because environment settings can contain secrets. Use the application's own configuration validator before restart.
3. For **networking**, inspect `ss -lnt`, route selection, resolver status, and the active manager (NetworkManager, systemd-networkd, or another approved tool). Diagnose DNS versus routing versus firewall problems separately. Keep console access and a second session before changing SSH, interfaces, routes, or firewall rules.
4. For **storage**, distinguish exhausted blocks from inodes and deleted-but-open files. Use `du -xhd1 /var` only if its I/O cost is acceptable. Identify files by ownership and retention policy; do not delete database files or truncate active logs blindly. Verify disk serials and mount dependencies before storage operations.
5. For **patching**, review configured repositories, pending changes, available disk space, kernel compatibility, and application constraints. Use `apt-get -s upgrade` on Debian-family systems; on supported DNF systems, use `dnf upgrade --assumeno` to inspect the proposed transaction. These previews are not permission to proceed and may need repository access. Do not assume package changes can always be downgraded.
6. Present the exact target, commands, downtime, and recovery plan. Obtain explicit user confirmation before any destructive or production-affecting action, including service restarts, package installation, reboot, network/firewall changes, storage edits, and file removal.
7. Back up affected configuration with the existing secure backup mechanism. Apply one bounded change at a time using the distribution's supported tools. Avoid a combined patch/reboot/storage change that obscures cause and recovery.
8. Reload systemd only when unit definitions changed; restart or reload the service only if approved and supported. Coordinate drain/failover before rebooting cluster members, and respect quorum.

See [guided review and run history](README.md#guided-review-and-run-history) for action review, local evidence and AI assistance. Verify pending operations before retrying.

## Verification

- Re-run the relevant read-only checks and verify service readiness, not just process existence.
- Confirm application health, listener availability, DNS/routes, filesystem headroom, and error rates from an independent client.
- After a reboot, verify the expected kernel, required mounts, systemd failures, cluster membership, and scheduled jobs.
- Record changed package/config versions without collecting secrets or full environment dumps.

## Rollback

- Restore known-good service/network configuration and validate syntax before applying it, with explicit confirmation for production impact.
- Recover network access via console if remote connectivity fails; do not repeatedly apply speculative firewall changes.
- Use the previous kernel or distribution-supported package recovery only after compatibility review. Database and package migrations may prevent a safe downgrade.
- Restore lost files/data from tested backups. Filesystem formatting, destructive partition edits, and deletion are not undone by reverting a config file.

## Safety notes

- Never print, log, or commit secrets. Avoid shell tracing, environment dumps, credential-bearing process arguments, and public raw journal output.
- Do not disable SSH authentication safeguards, SELinux/AppArmor, or firewalls as a blanket diagnostic step.
- There is no universal dry run for `systemctl`, network changes, or disk operations. Inspect first and use only documented tool-specific preview modes.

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
