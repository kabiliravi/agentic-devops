# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Shared helpers for the github scripts (standard library only)."""

import fnmatch
import os
import stat
import json
import posixpath
import re
import subprocess
from pathlib import Path

CONFIG_NAME = ".wiki-sync.json"
DEFAULT_SOURCE = "docs/wiki"
DEFAULT_EXCLUDE = ["README.md", "**/README.md", "templates/**"]
SPECIAL_PAGES = {"Home", "_Sidebar", "_Footer"}
INVALID_NAME = re.compile(r'[\\/:*?"<>|#%\s]')
INDEX_START = "<!-- wiki-index:start -->"
INDEX_END = "<!-- wiki-index:end -->"


class WikiError(Exception):
    """A problem the user has to fix in the wiki source."""


def load_config(repo_dir):
    """Return the .wiki-sync.json settings with defaults filled in."""
    path = Path(repo_dir) / CONFIG_NAME
    data = {}
    if path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("source", DEFAULT_SOURCE)
    data.setdefault("exclude", list(DEFAULT_EXCLUDE))
    data.setdefault("branch", "main")
    data.setdefault("map", [])
    data.setdefault("reviewed_through", None)
    data["source"] = data["source"].strip("/")
    return data


def save_config(repo_dir, data):
    path = Path(repo_dir) / CONFIG_NAME
    write_text(path, json.dumps(data, indent=2) + "\n")


def write_text(path, text):
    """Write UTF-8 with LF line endings on every platform."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def is_excluded(rel, patterns):
    return any(fnmatch.fnmatchcase(rel, pattern) for pattern in patterns)


def page_title(path):
    """First '# ' heading of a page, or its file name with hyphens as spaces."""
    try:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    except OSError:
        pass
    return Path(path).stem.replace("-", " ")


def linked(path):
    if path.is_symlink():
        return True
    return os.name == "nt" and path.exists() and bool(
        path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def collect(repo_dir, config):
    """Map the source folder into wiki pages and assets.

    Returns (pages, assets): pages maps source-relative path -> wiki page name,
    assets maps source-relative path -> same path in the wiki.
    """
    source = Path(repo_dir) / config["source"]
    # rglob only visits descendants, so check the source path itself too.
    current = Path(repo_dir)
    for part in Path(config["source"]).parts:
        current = current / part
        if linked(current):
            raise WikiError(f"{current}: symlinks cannot be published")
    if not source.is_dir():
        raise WikiError(f"wiki source folder '{config['source']}' does not exist")
    pages, assets, names, errors = {}, {}, {}, []
    for path in sorted(source.rglob("*")):
        if linked(path):
            raise WikiError(f"{path.relative_to(source).as_posix()}: symlinks cannot be published")
        if not path.is_file():
            continue
        rel = path.relative_to(source).as_posix()
        if any(part.startswith(".") for part in rel.split("/")):
            continue
        if is_excluded(rel, config["exclude"]):
            continue
        if path.suffix.lower() != ".md":
            assets[rel] = rel
            continue
        name = path.stem
        if INVALID_NAME.search(name):
            errors.append(f"{rel}: page names may not contain spaces or any of \\ / : * ? \" < > | # %; use hyphens")
            continue
        if name in SPECIAL_PAGES and "/" in rel:
            errors.append(f"{rel}: {name}.md must be at the top of '{config['source']}'")
            continue
        key = name.lower()
        if key in names:
            errors.append(f"{rel}: page name '{name}' is also used by {names[key]}; wiki page names must be unique across folders")
            continue
        names[key] = rel
        pages[rel] = name
    if "Home.md" not in pages:
        errors.append(f"{config['source']}/Home.md is missing; every wiki needs a Home page")
    if errors:
        raise WikiError("\n".join(errors))
    return pages, assets


def git(repo_dir, *args, check=True):
    result = subprocess.run(
        ["git", "-C", str(repo_dir), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if check and result.returncode != 0:
        raise WikiError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def github_slug(repo_dir):
    """Return (owner, repo) from the origin remote, or (None, None)."""
    url = git(repo_dir, "remote", "get-url", "origin", check=False)
    match = re.search(r"github\.com[:/]+([^/]+)/([^/]+?)(?:\.git)?/?$", url or "")
    if not match:
        return None, None
    return match.group(1), match.group(2)


def split_target(target):
    """Split a link target into (path, '#anchor' or '')."""
    if "#" in target:
        path, anchor = target.split("#", 1)
        return path, "#" + anchor
    return target, ""


def is_external(target):
    return bool(re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target)) or target.startswith("//")


def normalize(path):
    return posixpath.normpath(path) if path else path
