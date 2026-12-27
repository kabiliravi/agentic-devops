# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

import os
import shutil


def first(ui):
    limits = {}
    for item in ('vCPU','memory GiB','storage GiB'):
        free = int(field(ui,'Free '+item,r'[0-9]{1,10}'))
        need = int(field(ui,item+' per VM',r'[1-9][0-9]{0,9}'))
        limits[item] = free,need
    reserve = int(field(ui,'Reserve percent (0-99)',r'[0-9]{1,2}'))
    counts = {item:free*(100-reserve)//(100*need) for item,(free,need) in limits.items()}
    return [f'Estimated maximum: {min(counts.values())} VMs. Limiting resource: {min(counts,key=counts.get)}.',
            'No overcommit assumed. Verify placement, redundancy and quotas.']


def second(ui):
    disk = shutil.disk_usage(location(ui,'Existing datastore mount directory'))
    return [f'Logical CPUs visible: {os.cpu_count()}. Free storage: {disk.free/2**30:.1f} GiB.',
            'Host view only. Check hypervisor reservations and shared storage separately.']


if __name__ == '__main__':
    launch(__file__, {'A': ('Estimate VM capacity with a reserved margin', first), 'B': ('Review host CPU and storage capacity', second)})
