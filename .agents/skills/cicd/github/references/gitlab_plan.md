# github remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Then choose L in the GitHub menu. Use A for
**Review pipeline triggers and templates** and B for **Check deployment safeguards**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- Confirm CI Lint accepts the expanded configuration, then verify the expected jobs for representative MR, branch, tag, and schedule events.
- Run existing tests and confirm artifacts are scoped, immutable, and expire according to policy.
- Verify unprotected/fork pipelines cannot access protected variables, deployment runners, or cloud deployment roles.
- Inspect federated identity audit records, deployment health, rollout status, and application smoke tests at the identified target.

## Rollback

- Revert the CI configuration or include pin through review; stop queued deployments and assess whether interrupting active jobs is safe.
- With explicit confirmation for production, deploy the previous known-good artifact using the same protected path.
- Handle database/schema changes separately using tested backups and compatibility checks. Reverting YAML does not recover deleted data.
- Revoke compromised credentials and repair trust policy if a job obtained unintended access.

## Safety notes

- Never print, log, or commit secrets. Do not use `env`, `printenv`, shell tracing, or verbose HTTP output in credential-bearing jobs.
- Masked variables can still be exfiltrated by malicious scripts; do not expose them to untrusted pipeline code.
- CI Lint and pipeline previews are not universal dry runs. Review scripts and validate in non-production before applying changes.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
