---
name: ansible-config
description: Apply repeatable host configuration with explicit Ansible inventories, scoped privilege escalation, and check-mode review. Verify idempotence and service health while protecting credentials and planning recovery.
---

# Ansible configuration

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

All commands below are illustrative and unverified; adapt them to the approved target before use.

## Provision Jenkins Docker prerequisites

On the approved Ansible control node select **J**. Supply a trusted inventory with a single intended alias in `jenkins_docker`, the approved public known_hosts file, and its independently approved SHA256 file digest (64 hexadecimal characters). This digest differs from a host-key fingerprint. Check all entries before system-wide use. Use a trusted inventory directory and confirm the resolved host and privilege scope. See the [operating guide](README.md) for approvals, verification and rollback.

## When to use

Use for host configuration, package/service management, application configuration, and controlled rolling changes.

## Prerequisites

- The project's supported Ansible installation and existing roles/collections.
- Approved SSH access, verified host keys, and least-privilege escalation where needed.
- A versioned inventory/playbook, approved secret source, and tested recovery access.

## Inputs to gather

- Inventory path, environment, group/host limit, expected host identities, SSH user, and escalation scope.
- Playbook, role versions, tags, package versions, service health checks, and maintenance window.
- Secret handling, configuration backups, rollout batches, and recovery requirements for persistent data.

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Count static INI inventory groups and hosts** and B for **Review playbook task and rollout markers**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Steps

1. **Identify the host target first; begin read-only.** Verify inventory source and selected hosts before connecting:

   ```sh
   ansible-playbook -i inventories/dev/hosts.yml site.yml --limit app --list-hosts
   ansible-playbook -i inventories/dev/hosts.yml site.yml --limit app --list-tasks
   ansible-playbook -i inventories/dev/hosts.yml site.yml --limit app --syntax-check
   ```

   Check inventory addresses against approved host identities and environment. Dynamic inventories can execute code or contact APIs; review their configuration first. Do not dump all inventory variables, which may contain secrets.
2. Prefer idempotent modules (`package`, `template`, `service`, `user`) to shell commands. For unavoidable commands, define accurate `changed_when`/`failed_when` and safe guards; never label a mutating command unchanged just to pass idempotence checks. Validate templates before replacing live configuration, use handlers for restarts, narrow `become` to necessary tasks, and use `serial` with health gates for rolling deployments.
3. Keep credentials in the approved vault/secret source, not inventory or command-line extra variables. Use `no_log: true` and `diff: false` on secret-bearing tasks; protect controller logs and backups. Never debug secret variables or registered results.
4. **Run check mode before applying:**

   ```sh
   ansible-playbook -i inventories/dev/hosts.yml site.yml --limit app --check
   ```

   Check mode is not a sandbox: some modules cannot predict changes, lookups still execute, and `check_mode: false` tasks can write. Audit those tasks first and exclude or redesign unsafe ones. Use `--diff` only for confirmed non-sensitive files; never enable it globally over secrets. Inspect service restarts, removals, privileges, and unsupported/skipped checks.
5. **Obtain explicit user confirmation before any destructive or production-affecting action**, including restarts and check-mode exceptions that could write to production. Approve an exact inventory/limit and batch; then apply to a canary:

   ```sh
   ansible-playbook -i inventories/dev/hosts.yml site.yml --limit app_canary
   ```

   Confirm `app_canary` resolves to the intended subset of `app`. Verify health before explicitly approved expansion to the remaining hosts; do not casually override limits or rerun only failed tasks without dependency review.

See [guided review and run history](README.md#guided-review-and-run-history) for action review, local evidence and AI assistance. Verify pending operations before retrying.

## Verification

- Inspect recap for unreachable/failed hosts and expected changes.
- Run approved read-only service checks on each changed host, including availability and configuration validity.
- Rerun check mode against the same scope: configuration tasks should report no changes unless documented as inherently non-idempotent. Inspect exceptions instead of hiding them.

## Rollback

Restore reviewed previous configuration or run a dedicated recovery playbook first in check mode, then obtain confirmation for destructive or production-affecting recovery. Use protected backups, validate restored configuration, and restart only affected services. Package downgrades and database/schema changes may not be reversible; restore persistent data only through a tested recovery plan. Do not assume rerunning an older playbook undoes all changes.

## Safety notes

- Never print, log, or commit secrets; avoid verbose/debug output, shell tracing, secret diffs, and plaintext vault passwords.
- Never disable SSH host-key checking as a shortcut. Keep broad groups such as `all` out of routine write operations.
- Configuration backups can contain credentials and need encryption, restricted access, and retention controls.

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
