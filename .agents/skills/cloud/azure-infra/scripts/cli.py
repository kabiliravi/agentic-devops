# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

import re

GUID = r'[a-fA-F0-9]{8}-(?:[a-fA-F0-9]{4}-){3}[a-fA-F0-9]{12}'


def identity(ui):
    sub = field(ui,'Subscription UUID',GUID)
    tenant = field(ui,'Expected tenant UUID',GUID)
    record = data('az','account','show','--subscription',sub,'-o','json')
    require(record['id'].lower()==sub.lower() and record['tenantId'].lower()==tenant.lower(),
            'Subscription or tenant mismatch. Select the correct session.')
    require(record['state']=='Enabled','Subscription is not enabled.')
    return sub


def first(ui):
    identity(ui)
    return ['Tenant and subscription match. Subscription enabled.']


def second(ui):
    sub = identity(ui)
    group = field(ui,'Resource group name',r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,89}')
    state = output('az','group','show','--subscription',sub,'--name',group,
                   '--query','properties.provisioningState','-o','tsv')
    require(re.fullmatch('[A-Za-z]+',state),'Unrecognized group status.')
    return ['Verified tenant and subscription. Group state: '+state]


if __name__ == '__main__':
    launch(__file__, {'A': ('Verify Azure subscription and tenant', first), 'B': ('Check resource group state', second)})
