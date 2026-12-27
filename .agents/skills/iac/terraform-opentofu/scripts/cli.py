# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

import re


def first(ui):
    root = location(ui,'Terraform or OpenTofu directory')
    files = list(root.glob('*.tf'))
    require(files,'No .tf files found at this level.')
    text = '\n'.join(read(p) for p in files)
    return [f'Configuration files: {len(files)}',
            'Backend block detected.' if re.search(r'\bbackend\s+"',text) else 'Verify where state is stored.',
            'Provider lock file present.' if (root/'.terraform.lock.hcl').is_file() else 'Review missing provider lock file.',
            'Local state files present. Protect them.' if any(root.glob('*.tfstate*')) else 'No local state markers.']


def second(ui):
    tool = field(ui,'Engine (terraform or tofu)','terraform|tofu')
    folder = location(ui,'Configuration directory')
    require(any(folder.glob('*.tf')), 'No .tf files found.')
    status,_ = run(tool,'fmt','-check','-no-color',str(folder),allowed=(0,3))
    return ['Formatting changes needed.' if status else 'Formatting check passed. No state or plan accessed.']


if __name__ == '__main__':
    launch(__file__, {'A': ('Review module and state markers', first), 'B': ('Check formatting without changing files', second)})
