"""SSH options for a guest comparison. Do not record identity paths."""
from pathlib import Path


def login_options(raw):
    value = raw.strip().strip('"')
    if not value:
        return []
    path = Path(value).expanduser().resolve()
    if not path.is_file() or path.suffix.lower() == '.pub':
        raise ValueError('Expected a private login key file')
    return ['-i', str(path), '-o', 'IdentitiesOnly=yes']
