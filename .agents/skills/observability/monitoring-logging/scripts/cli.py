# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

from decimal import Decimal


def first(ui):
    total = int(field(ui,'Total requests for one window',r'[1-9][0-9]{0,14}'))
    errors = int(field(ui,'Failed requests in that window',r'[0-9]{1,15}'))
    goal = Decimal(field(ui,'Success SLO percent',r'[0-9]{1,3}(?:\.[0-9]{1,6})?'))
    require(0 < goal <= 100 and errors <= total,'Check the SLO and request counts.')
    allowed = int(total*(100-goal)/100)
    return [f'Success: {100*(total-errors)/total:.6f}%. Allowed failures: {allowed}.',
            f'Remaining failure budget: {allowed-errors}.',
            'Over budget.' if errors>allowed else 'Within budget for this window.']


def second(ui):
    path = location(ui,'Reviewed Prometheus rules file',file=True)
    output('promtool','check','rules',str(path))
    return ['promtool accepted this rule file. No service reload performed.']


if __name__ == '__main__':
    launch(__file__, {'A': ('Evaluate request error budget', first), 'B': ('Check Prometheus rule files with promtool', second)})
