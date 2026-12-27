# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows


def identity(ui):
    project = field(ui,'Google Cloud project ID',r'[a-z][a-z0-9-]{4,28}[a-z0-9]')
    info = data('gcloud','projects','describe',project,'--format=json','--quiet')
    require(info['projectId']==project and info['lifecycleState']=='ACTIVE',
            'Project mismatch or inactive project. Review access.')
    return project


def first(ui):
    identity(ui)
    return ['Requested Google Cloud project verified and active.']


def second(ui):
    project = identity(ui)
    services = data('gcloud','services','list','--enabled','--project='+project,'--format=json','--quiet')
    return [f'Enabled services: {count_rows(services)}']


if __name__ == '__main__':
    launch(__file__, {'A': ('Verify Google Cloud project', first), 'B': ('Count enabled project services', second)})
