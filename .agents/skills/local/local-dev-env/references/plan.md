# local-dev-env remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Inventory project manifests** and B for **Check Compose and cluster tools**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- Confirm container/Kubernetes context remains local; verify ports, service health, and a representative application request.
- For kind, inspect `kubectl --context kind-dev-sandbox get pods -A`; for minikube, use the verified profile's actual context.
- Confirm hot reload, volume ownership, DNS between services, and expected architecture.
- Check `git status --short` and ensure secrets, generated credentials, and local data are not staged.

## Rollback

- Stop the reviewed Compose project with `docker compose stop`; `docker compose down` removes its containers/networks but normally preserves named volumes. Review external resources and scripts separately.
- Preserve databases with the project's tested backup method before resets. Never use `down -v`, volume pruning, or cluster deletion without explicit confirmation and a data-retention decision.
- Remove only the confirmed local cluster when appropriate, for example `kind delete cluster --name dev-sandbox` or `minikube delete -p dev-sandbox`. Cluster-local data can be lost permanently.
- Restore the previous context and configuration; deleting containers does not undo remote calls or migrations.

## Safety notes

- Never print, log, or commit secrets. Avoid `docker inspect`, rendered Compose output, or Kubernetes Secret output when collecting diagnostics.
- There is no universal safe dry-run for startup scripts. Inspect them and their endpoint configuration first.
- Do not use broad prune/reset commands on a shared daemon or disable TLS verification to make connectivity work.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
