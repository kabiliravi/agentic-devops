# kubernetes-ops remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Verify context, namespace and permissions** and B for **Summarize deployment readiness**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- For a Deployment, run `kubectl --context "$CTX" -n "$NS" rollout status deployment/app --timeout=180s`; check replicas, readiness, service endpoints, and real application health.
- Inspect scoped events and selected pod status fields. For debugging, fetch only necessary container logs in a protected channel after considering secret exposure; redact before sharing. Do not dump pod environment, Secrets, or full chart values.
- Check probe failures, scheduling/resource constraints, image pulls, DNS/network policy, and ingress routing. `exec` and debug containers can affect production: obtain explicit confirmation before production use.

## Rollback

For compatible stateless changes, preview the known-good manifest or inspect available Helm/Deployment revisions, then obtain confirmation for destructive or production-affecting recovery. Use a reviewed `helm rollback` or Deployment rollback scoped to context and namespace; verify rollout and health again. Deployment rollback does not revert Services or ConfigMaps; Helm rollback may run hooks and does not restore persistent data or undo CRD/schema changes. Restore stateful services through tested backup/cutover procedures. Never delete PVCs or namespaces as default recovery.

## Safety notes

- Never print, log, or commit secrets; avoid raw kubeconfig, `get secret -o yaml`, unredacted logs, and debug output.
- Always start read-only/dry-run. Dry-run cannot prove capacity, application correctness, or migration safety.
- Treat drains, CRD updates, RBAC/network changes, and namespace deletion as high-impact operations requiring explicit confirmation when destructive or production-affecting.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
