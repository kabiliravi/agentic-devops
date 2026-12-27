# gcp-infra remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Verify Google Cloud project** and B for **Count enabled project services**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- Re-list the specific resources using explicit project and region/zone flags and non-sensitive field selections.
- Test application health, authorized workload access, blocked unintended ingress, private DNS, encryption, labels, and budget alerts.
- Run another infrastructure plan to detect drift and inspect service metrics for errors. Record IDs and outcomes without sensitive state or application payloads.

## Rollback

Revert configuration to the known-good version and produce a fresh plan; obtain confirmation for destructive or production-affecting recovery before applying. This is not a guaranteed inverse: disks, databases, object retention, and IAM propagation can prevent safe restoration. Use tested backups and reviewed restore/cutover steps for persistent data. Never use project deletion, blanket IAM replacement, or `terraform destroy` as a default rollback.

## Safety notes

- Never print, log, or commit secrets; do not print access tokens, secret versions, service-account keys, or full state. Disable shell tracing.
- Begin read-only or with a supported plan. `gcloud` has no universal dry-run flag; `--quiet` suppresses prompts and is not a preview.
- Budget alerts do not cap spending. Avoid enabling services or weakening organization policy without approval.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
