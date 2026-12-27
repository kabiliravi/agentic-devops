"""Offline license consistency check and optional file provenance inventory."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest', action='store_true', help='Write tracked file inventory to stdout')
    args = parser.parse_args()
    license_data = (ROOT/'LICENSE').read_bytes().replace(b'\r\n', b'\n')
    if hashlib.sha256(license_data).hexdigest() != '3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986':
        raise SystemExit('Review LICENSE against the approved GNU GPL v3 text.')
    if (ROOT/'COPYING').read_bytes().replace(b'\r\n', b'\n') != license_data:
        raise SystemExit('COPYING must match LICENSE.')
    for name in ('COPYRIGHT','GENERATED-OUTPUTS.md','COMMERCIAL-LICENSING.md','THIRD-PARTY-NOTICES.md',
                 'CONTRIBUTING.md','legal/INDIVIDUAL-CLA.md','legal/CORPORATE-CLA.md',
                 'legal/CONTRIBUTION-POLICY.md','legal/LICENSING-FAQ.md','TRADEMARKS.md'):
        if not (ROOT/name).is_file():
            raise SystemExit('Missing '+name)
    paths = subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0')
    revision = subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    records = []
    for name in filter(None, paths):
        path = ROOT/name
        if path.is_symlink() or not path.is_file():
            raise SystemExit('Review link, submodule or missing file: '+name)
        raw = path.read_bytes()
        if b'SPDX-License-Identifier: '+b'LGPL-3.0-or-later' in raw:
            raise SystemExit('Review outdated project header: '+name)
        if args.manifest:
            records.append(dict(path=name,sha256=hashlib.sha256(raw).hexdigest(),
                                review='Verify origin, license, modifications and notices'))
    if 'GPL-3.0-only' not in (ROOT/'README.md').read_text(encoding='utf8'):
        raise SystemExit('Missing community license declaration.')
    if args.manifest:
        print(json.dumps(dict(base_revision=revision,working_tree=records),indent=2))
    else:
        print('License files checked. Ownership and third-party clearance require human review.')


if __name__=='__main__':
    main()
