# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import target  # Load this local Unix SSH receiver before runtime adds common to sys.path.
from operations import launch, require, field, location, read, document, run, output, data, count_rows

from unix_admin import ACTIONS
import platform
import shutil
from pathlib import Path


def first(ui):
    require(platform.system()=='Linux','Select a Linux machine.')
    usage = shutil.disk_usage(location(ui,'Directory on filesystem to check'))
    result = [f'Free disk: {usage.free/2**30:.1f} GiB ({usage.free*100/usage.total:.1f}%).']
    for line in read(Path('/proc/meminfo')).splitlines():
        if line.startswith('MemAvailable:'):
            result.append(f'Available memory: {int(line.split()[1])/2**20:.1f} GiB.')
    return result


def second(ui):
    require(platform.system()=='Linux','Select a Linux machine.')
    unit = field(ui,'Unit name ending in .service',r'[a-zA-Z0-9][a-zA-Z0-9_.@-]*\.service')
    state = output('systemctl','show',unit,'--property=LoadState,ActiveState,SubState','--no-pager')
    import re
    values = [line for line in state.splitlines() if re.fullmatch(r'(LoadState|ActiveState|SubState)=[a-z-]+',line)]
    require(len(values)==3,'Could not verify the systemd unit.')
    return values


if __name__ == '__main__':
    launch(__file__, {'A': ('Check Linux disk and memory headroom', first), 'B': ('Check a systemd service', second), **ACTIONS})
