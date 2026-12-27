# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

import re


def first(ui):
    content = document(ui,'Static INI inventory path')
    groups,hosts = set(),set()
    section = ''
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith(('#',';')):
            continue
        if line.startswith('['):
            require(line.endswith(']'),'Check INI group syntax.')
            section = line[1:-1]
            groups.add(section.split(':')[0])
        elif ':' not in section:
            hosts.add(line.split()[0])
    return [f'Groups: {len(groups)}. Host entries: {len(hosts)}.',
            'Ranges are not expanded. No inventory plugin or host contacted.']


def second(ui):
    text = document(ui,'Playbook YAML path')
    tasks = re.findall(r'(?m)^\s*-?\s*(?:ansible\.builtin\.)?(shell|command|raw)\s*:',text)
    return [f'Imperative module references: {len(tasks)}. Review idempotence.',
            'Rolling batch marker detected.' if 'serial:' in text else 'Review missing serial limit.',
            'Privilege escalation mentioned.' if 'become:' in text else 'No become marker.',
            'Static hints only. No playbook executed.']


if __name__ == '__main__':
    launch(__file__, {'A': ('Count static INI inventory groups and hosts', first), 'B': ('Review playbook task and rollout markers', second)})
