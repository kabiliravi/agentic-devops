# secrets-management remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Check Vault KV v2 rotation metadata** and B for **Review SOPS encryption markers**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- Confirm authorized consumers authenticate using their own identities and can perform the intended operation without displaying the credential.
- Confirm an unauthorized identity is denied through a controlled non-production access test; review audit metadata for the expected principal/path.
- Verify workloads refresh before lease expiry and no plaintext appears in repository changes, artifacts, deployment output, or logs.
- After rotation, verify all consumers use the new version before revoking the old one; then confirm the old credential no longer authenticates.

## Rollback

- Before revocation, an approved version/alias rollback may restore the previous still-valid credential. Require explicit confirmation for production changes.
- After revocation or expiry, issue a replacement credential; do not assume restoring secret-manager text reactivates the upstream credential.
- For SOPS recipient changes, retain an authorized recovery recipient and tested key recovery path. Restore the encrypted revision only if its keys remain available and approved.
- Deleted secrets or destroyed encryption keys may be unrecoverable after provider recovery windows. Git history of ciphertext is not a substitute for key recovery.

## Safety notes

- Never print, log, or commit secrets. Only policy-approved encrypted SOPS artifacts may be committed; plaintext, private keys, tokens, and recovery material must never be committed.
- Avoid `vault kv get`, `sops decrypt` to stdout, environment dumps, and secret-reading CLI examples in diagnostics.
- No universal secret-rotation dry run exists. Inspect metadata/policy first and use non-production lifecycle tests.
- If a secret was exposed, rotate/revoke it and follow incident procedures; deleting a file or rewriting history alone does not invalidate it.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
