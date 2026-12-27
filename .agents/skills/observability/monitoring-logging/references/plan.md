# monitoring-logging remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Use A for
**Evaluate request error budget** and B for **Check Prometheus rule files with promtool**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- Confirm expected Prometheus targets are up and a bounded query returns fresh samples.
- Verify Grafana dashboards resolve the correct data source and honor access restrictions.
- Find the synthetic request's sanitized logs in Loki and trace in the intended OTel backend; check timestamps and cross-signal correlation.
- Check scrape duration, dropped telemetry, queue depth, cardinality, storage growth, and application overhead.
- Confirm alert state transitions and recovery notifications without exposing payloads or credentials.

## Rollback

- Preserve the previous configuration/dashboard revision and restore it using the same reviewed deployment mechanism.
- With required production confirmation, revert rollout or sampling/label changes and confirm ingestion recovers.
- Restore prior alert routing after a test; remove only test-specific silences.
- Retention reductions and telemetry deletion can permanently remove history; configuration rollback does not recover it. Use existing backups where supported and document gaps.

## Safety notes

- Never print, log, or commit secrets, exporter tokens, or credential-bearing telemetry. Keep incident examples redacted.
- Restrict monitoring endpoints and dashboards; they can expose infrastructure inventory and application data.
- Do not solve volume issues by silently dropping security/audit logs or disabling critical alerts.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
