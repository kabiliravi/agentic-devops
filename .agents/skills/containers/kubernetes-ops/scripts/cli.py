# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows


def scope(ui):
    context = field(ui,'Expected active context',r'[a-zA-Z0-9_][a-zA-Z0-9_./:@-]{0,255}')
    namespace = field(ui,'Namespace',r'[a-z0-9][a-z0-9-]{0,62}')
    require(output('kubectl','config','current-context')==context,'Current context mismatch. No cluster request made.')
    cmd = ['kubectl','--context',context,'--request-timeout=15s']
    require(output(*cmd,'get','namespace',namespace,'-o','name')=='namespace/'+namespace,
            'Namespace not verified.')
    return [*cmd,'-n',namespace]


def first(ui):
    _, result = run(*scope(ui),'auth','can-i','patch','deployments.apps',allowed=(0,1))
    require(result in ('yes','no'),'Permission unknown. Check cluster access.')
    return ['Context and namespace verified. Patch permission: '+result]


def second(ui):
    rows = output(*scope(ui),'get','deployments','-o',
                  'custom-columns=DESIRED:.spec.replicas,READY:.status.readyReplicas','--no-headers')
    states = [line.split() for line in rows.splitlines()]
    require(all(len(r)==2 and r[0].isdigit() and (r[1].isdigit() or r[1]=='<none>') for r in states),
            'Unexpected deployment summary.')
    pending = sum(int(d)!=int(r.replace('<none>','0')) for d,r in states)
    return [f'Deployments: {len(states)}',f'Ready count differs from desired: {pending}']


if __name__ == '__main__':
    launch(__file__, {'A': ('Verify context, namespace and permissions', first), 'B': ('Summarize deployment readiness', second)})
