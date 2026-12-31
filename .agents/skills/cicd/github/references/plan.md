# github remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Select a provider, then C to clone, L to open an existing repository, or H for history. Choose GitHub then T for GitHub tools. In that menu use A for
**Review workflow permissions and triggers** and B for **Choose a built-in project template (local preview)**.
N checks owner and name with gh. W opens wiki checks. Choose GitLab then T for GitLab CI. E opens GitHub API browsing.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- Bootstrap: `gh repo view <owner>/<name>` shows the expected visibility, description and default branch `main`, and the README renders with the purpose explained.
- Bootstrap with a wiki: `bash scripts/wiki_status.sh <owner>/<name>` shows `wiki_initialized: yes` after the first page is saved, and the **Wiki sync** run publishes `Home` and the sidebar.
- Bootstrap: the pushed tree matches the scaffold (`gh api repos/<owner>/<name>/contents`), and no secrets, `.env` files or credentials were committed.
- Confirm PR checks execute without write tokens or deployment secrets, including fork behavior.
- Inspect the effective job permissions and verify cloud audit events show the expected federated identity and target.
- Confirm locked dependency installation, expected artifact digest, and required checks pass.
- Check deployment rollout, application health endpoint, error rate, and environment-specific smoke tests. Ensure logs and artifacts contain no credentials.

## Rollback

- Bootstrap: the local scaffold is a plain folder; delete it if unwanted. If the remote was created by mistake, prefer `gh repo archive <owner>/<name>` or rename it. Deleting is irreversible, needs the `delete_repo` token scope, and requires explicit user confirmation: `gh repo delete <owner>/<name>`.

- Disable or revert the faulty workflow change through the normal review process; cancel only jobs whose interruption is safe.
- After explicit confirmation for production changes, redeploy the recorded known-good immutable artifact.
- Review database compatibility before reverting an application. Restore data only from a tested backup plan; destructive migrations and lost data are not automatically reversible.
- Revoke unexpected cloud sessions where supported and tighten OIDC trust if an unintended identity was accepted.

## Safety notes

- Bootstrap: creating a repository is visible to the owner's members (and to everyone if public). Default to `private`; never create a public repo or one under an organization without the user confirming that exact owner, name and visibility.
- Bootstrap: never pass tokens on the command line or write them into the scaffold. `gh` uses its own credential store or `GH_TOKEN` from a secret.

- Never print, log, or commit secrets, OIDC tokens, or credential-bearing configuration. Masking is a secondary defense, not permission to emit secrets.
- No universal workflow deployment dry-run exists. Use read-only inspection, project-specific plan modes, and isolated non-production validation instead.
- Treat third-party actions and self-hosted runners as code execution boundaries. Isolate runners from production credentials and avoid persistent shared runners for untrusted PRs.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[GPL v3 only](../../../../../LICENSE)
