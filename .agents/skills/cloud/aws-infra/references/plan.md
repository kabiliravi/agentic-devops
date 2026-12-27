# aws-infra remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Verify AWS account and region** and B for **Check CloudFormation stack status**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- Inspect stack status and narrowly selected resource statuses; use `stack-create-complete` or `stack-update-complete` waiters as appropriate.
- Run application health checks from the expected network; verify denied public access, workload IAM permissions, encryption, tags, and budget coverage.
- Check service metrics and billing estimates after deployment. Record resource IDs and the approved change, not sensitive outputs.

## Rollback

Before execution, discard an unneeded change set. After execution, inspect CloudFormation events and rollback state; stop further changes if recovery is uncertain. Re-plan the previous template and obtain confirmation for destructive or production-affecting recovery. Replacement databases, deleted storage, and external side effects may not be recoverable through stack rollback: use tested backups and a reviewed restore/cutover procedure. Never blindly delete a failed stack or skip rollback resources.

## Safety notes

- Never print, log, or commit secrets; do not use shell tracing, credential dumps, or CLI debug output. Redact diagnostics before sharing.
- There is no universal AWS dry-run flag. Start with read-only inspection and supported service-specific validation/change sets.
- Budget alerts are not spending caps. Do not delete shared networking, persistent data, or IAM roles without dependency and retention review.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
