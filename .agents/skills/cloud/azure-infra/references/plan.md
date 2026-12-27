# azure-infra remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Verify Azure subscription and tenant** and B for **Check resource group state**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- Check deployment provisioning state and specific resource health without dumping outputs or credentials.
- Test application health, private DNS resolution, intended allowed/denied network paths, managed identity access, encryption, tags, and budget alerts.
- Inspect relevant Azure Monitor metrics and compare actual resource SKUs with the reviewed plan.

## Rollback

Re-preview and redeploy a known-good template only after reviewing live drift and obtaining confirmation for destructive or production-affecting changes. Incremental deployment does not automatically remove newly added resources or restore deleted data. For stateful services, use tested backups and a separately reviewed restore/cutover plan. Do not delete the resource group as a general rollback technique; it can contain shared infrastructure and retained data.

## Safety notes

- Never print, log, or commit secrets. Avoid `az account get-access-token`, storage-key listing, secret-value reads, shell tracing, and debug logs in shared diagnostics.
- Start read-only and use supported `what-if`/validation, not invented universal dry-run flags.
- RBAC changes may propagate slowly; do not widen permissions to work around transient authorization errors. Cost budgets alert rather than enforce a hard limit.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
