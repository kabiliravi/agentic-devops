# infra-security-scanning remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Summarize an existing Trivy JSON report** and B for **Summarize Checkov JSON gate counts**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- Verify scanner version, rules/configuration, advisory-database freshness, target revision/digest, and exit status.
- Confirm the targeted finding is fixed rather than hidden by a broad exclusion; check that required CI jobs still run and fail on policy violations.
- Re-run existing IaC/application tests and review the deployment plan for unintended resource replacement or broader access.
- After separately approved deployment, verify the actual target configuration and application health using read-only checks. Passing static scans does not prove an environment is secure.

## Rollback

- Revert the focused configuration/image change through review and restore the known-good immutable revision after required production confirmation.
- Assess whether reverting reintroduces a vulnerability; use an approved temporary compensating control instead where appropriate.
- Remove only newly introduced exceptions that are no longer needed, preserving audit history.
- Scanner runs do not undo live infrastructure changes. Resource destruction, key deletion, or data loss requires the deployment's tested recovery plan and may not be reversible.

## Safety notes

- Never print, log, or commit secrets, registry credentials, raw secret findings, or secret-bearing Terraform plans/state.
- Do not claim universal dry-run support or auto-fix live infrastructure based solely on a scanner finding.
- Use least-privilege read-only identities for authorized remote assessment; never broaden access simply to make a scan pass.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
