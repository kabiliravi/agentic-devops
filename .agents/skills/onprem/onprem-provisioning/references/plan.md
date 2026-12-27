# onprem-provisioning remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Estimate VM capacity with a reserved margin** and B for **Review host CPU and storage capacity**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- Confirm host/VM identity, unique addressing, DNS/NTP, VLAN isolation, storage mapping, and console access.
- Verify patch level, SSH access policy, service health, monitoring enrollment, and backup enrollment.
- Test guest reboot and recovery only within the approved window; check application acceptance and capacity on the surrounding cluster.
- Confirm PXE no longer reimages the installed host and bootstrap credentials are revoked.

## Rollback

- Before changes, record original network/firmware/VM settings and verify off-host backups.
- For a failed new guest, disconnect it and remove only its confirmed resources after explicit confirmation; preserve diagnostic data without credentials.
- Restore network or boot settings through the console using the recorded configuration.
- Reimaging, RAID initialization, and disk destruction cannot be undone by reverting automation. Recovery requires tested backups and may still lose data since the last recovery point.
- Hypervisor snapshots are not substitutes for backups and may not cover external disks or application consistency.

## Safety notes

- Never print, log, or commit secrets, BMC passwords, cloud-init credentials, or unattended-install tokens.
- Use scoped management roles and isolated management networks; never place passwords in CLI arguments or URLs.
- No universal provisioning dry-run exists. Read-only inventory and tool-specific previews precede all real changes.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
