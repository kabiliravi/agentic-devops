# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

import json
from collections import Counter


def first(ui):
    report = json.loads(document(ui,'Existing Trivy JSON report'))
    results = report.get('Results')
    count_rows(results)
    counts = Counter()
    for item in results:
        for kind in ('Vulnerabilities','Misconfigurations','Secrets'):
            entries = item.get(kind) or []
            count_rows(entries)
            for entry in entries:
                if kind == 'Misconfigurations' and entry.get('Status') in ('PASS','EXCEPTION'):
                    continue
                severity = entry.get('Severity','UNKNOWN')
                counts[severity if severity in ('LOW','MEDIUM','HIGH','CRITICAL') else 'UNKNOWN'] += 1
    return ['Reported entries by severity (no raw findings):',
            *[f'{k}: {counts[k]}' for k in ('CRITICAL','HIGH','MEDIUM','LOW','UNKNOWN')],
            'Review scan coverage, exclusions and freshness before deciding a gate.']


def second(ui):
    report = json.loads(document(ui,'Existing Checkov JSON report'))
    reports = report if isinstance(report,list) else [report]
    require(reports,'No report sections.')
    totals = Counter()
    for section in reports:
        for key in ('passed','failed','skipped','parsing_errors'):
            value = section['summary'][key]
            require(type(value) is int and value>=0,'Unexpected summary counts.')
            totals[key] += value
    return [f'{key}: {value}' for key,value in totals.items()] + ['Confirm policy exceptions and parsing completeness.']


if __name__ == '__main__':
    launch(__file__, {'A': ('Summarize an existing Trivy JSON report', first), 'B': ('Summarize Checkov JSON gate counts', second)})
