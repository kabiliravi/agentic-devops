# terraform-opentofu remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Review module and state markers** and B for **Check formatting without changing files**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- Check resource health and application behavior with read-only service-specific commands.
- Run `terraform plan -input=false -detailed-exitcode` in the protected workspace: exit 0 means no diff, 2 means changes remain, and 1 means an error.
- Investigate differences rather than repeatedly applying. Confirm expected access restrictions, costs, and retained data; clean up sensitive plan artifacts using the approved retention policy.

## Rollback

Revert configuration, not state, and create a fresh reviewed plan. Obtain confirmation for destructive or production-affecting recovery. A previous configuration may replace resources or fail after schema/provider changes; persistent data needs tested backup/restore and cutover procedures. State restoration is an expert recovery action requiring exclusive access and reconciliation with real resources, not infrastructure rollback. Never blindly use `state rm`, `state push`, force-unlock, or destroy.

## Safety notes

- Never print, log, or commit secrets. Avoid `terraform show -json`, full state dumps, `output -raw` on secrets, shell tracing, and debug logs in shared channels.
- Sensitive markings hide some display values but do not remove secrets from state or plans.
- Import, backend migration, unlocks, and destroy require a separate scoped review; production-affecting or destructive operations always require explicit user confirmation.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
