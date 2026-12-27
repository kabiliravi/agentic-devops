# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

import os
import re
from urllib.parse import urlsplit


def first(ui):
    expected = field(ui,'Expected Vault hostname',r'[a-zA-Z0-9][a-zA-Z0-9.-]*')
    address = urlsplit(os.environ.get('VAULT_ADDR',''))
    require(address.scheme=='https' and address.hostname==expected.lower() and not address.username
            and not os.getenv('VAULT_SKIP_VERIFY'), 'Check verified HTTPS VAULT_ADDR and certificate settings.')
    mount = field(ui,'KV v2 mount',r'[a-zA-Z0-9_][a-zA-Z0-9_.-]*')
    path = field(ui,'Metadata path only (never enter secret values)',r'[a-zA-Z0-9_][a-zA-Z0-9_./-]*')
    require('..' not in path.split('/'),'Invalid metadata path.')
    record = data('vault','kv','metadata','get','-format=json','-mount='+mount,path)['data']
    current = record['current_version']
    require(type(current) is int and current>0,'No current version verified.')
    version = record['versions'][str(current)]
    return [f'Current version: {current}.',
            'Deleted or destroyed.' if version.get('destroyed') or version.get('deletion_time') else 'No deletion marker on current version.',
            'Metadata only. Verify application access separately.']


def second(ui):
    text = document(ui,'SOPS YAML or JSON file (values will not be displayed)')
    count = text.count('ENC[AES256_GCM,')
    marker = bool(re.search(r'(?m)^\s*"?sops"?\s*:',text))
    return [f'SOPS metadata marker: {marker}. Encrypted value markers: {count}.',
            'Markers do not establish coverage or integrity. No decryption performed.']


if __name__ == '__main__':
    launch(__file__, {'A': ('Check Vault KV v2 rotation metadata', first), 'B': ('Review SOPS encryption markers', second)})
