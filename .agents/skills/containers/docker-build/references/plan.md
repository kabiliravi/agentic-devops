# docker-build remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Review Dockerfile and ignore rules** and B for **Inspect local image runtime settings**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- Probe the documented health endpoint, for example `curl --fail http://127.0.0.1:18080/health`, and run application smoke tests.
- Confirm non-root execution, intended architecture, minimal contents, resource limits, and required writable paths. Inspect only non-sensitive metadata; do not dump image environment variables or raw application logs.
- Verify no credentials entered the context, image layers, logs, or cache using the project's existing checks. Confirm the published digest before rollout.

## Rollback

Redeploy the prior verified digest through the approved deployment workflow, with explicit confirmation if production-affecting or destructive. Image rollback does not revert database migrations, volume writes, queues, or external side effects; use a compatibility and data-recovery plan. Remove only the uniquely identified test container after inspecting it; never run global prune or delete volumes as routine cleanup.

## Safety notes

- Never print, log, or commit secrets; disable shell tracing and do not pass registry passwords as arguments.
- Read-only inspection comes first; local builds/runs still consume resources and execute code.
- Docker daemon access is highly privileged. Avoid `--privileged`, host networking, and broad host mounts.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
