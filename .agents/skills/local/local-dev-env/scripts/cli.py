# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

import shutil


def first(ui):
    root = location(ui)
    known = ('compose.yaml','compose.yml','docker-compose.yaml','docker-compose.yml','Dockerfile',
             'pyproject.toml','requirements.txt','package.json','package-lock.json','pnpm-lock.yaml',
             'pom.xml','build.gradle','build.gradle.kts','go.mod','.devcontainer/devcontainer.json')
    hits = [name for name in known if (root/name).is_file()]
    return ['Recognized project files: '+(', '.join(hits) or 'none'),
            'Check the project setup guide before starting services.']


def second(ui):
    result = [tool+(' present' if shutil.which(tool) else ' missing')
              for tool in ('docker','kind','minikube','kubectl','git')]
    if shutil.which('docker'):
        status,_ = run('docker','compose','version',allowed=(0,1,125))
        result.append('Compose check failed.' if status else 'Compose plugin available.')
    return result


if __name__ == '__main__':
    launch(__file__, {'A': ('Inventory project manifests', first), 'B': ('Check Compose and cluster tools', second)})
