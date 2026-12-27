# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

import re


def first(ui):
    root = location(ui,'Build context directory')
    lines = read(root/'Dockerfile').splitlines()
    bases = [i for i,v in enumerate(lines) if re.match(r'(?i)^\s*FROM\s+',v)]
    require(bases,'No FROM directives found.')
    users = [v.split()[1] for v in lines[bases[-1]:] if re.match(r'(?i)^\s*USER\s+\S+',v)]
    pinned = sum(bool(re.search(r'@sha256:[a-fA-F0-9]{64}\b',lines[i])) for i in bases)
    return [f'Stages: {len(bases)}. Digest references: {pinned}.',
            'Review final USER.' if not users or users[-1].split(':')[0] in ('root','0') else 'Check final USER against base image.',
            'Ignore file present.' if (root/'.dockerignore').is_file() else 'Missing .dockerignore.',
            'Static hints only. No build performed.']


def second(ui):
    expected = field(ui,'Expected Docker context')
    image = field(ui,'Existing image name and tag or digest',r'[A-Za-z0-9][A-Za-z0-9_./:@-]{0,255}')
    require(output('docker','context','show')==expected,'Docker context mismatch.')
    info = data('docker','--context',expected,'image','inspect','--format','{{json .Config.User}}',image)
    require(isinstance(info,str),'Unknown image user.')
    return ['Default or root user. Review before running.' if info.split(':')[0] in ('','root','0')
            else 'Explicit runtime user. Confirm its UID inside the image.']


if __name__ == '__main__':
    launch(__file__, {'A': ('Review Dockerfile and ignore rules', first), 'B': ('Inspect local image runtime settings', second)})
