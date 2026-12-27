# linux-server-admin remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Check Linux disk and memory headroom** and B for **Check a systemd service**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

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

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
