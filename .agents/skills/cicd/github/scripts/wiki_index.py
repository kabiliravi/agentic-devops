#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Regenerate the page index in Home.md and _Sidebar.md.

Only the text between these markers is replaced, so the rest of each page
stays hand-written:

    <!-- wiki-index:start -->
    <!-- wiki-index:end -->

Pages are grouped by their folder inside the wiki source and linked with
source-relative .md paths, which work on the Code tab and are converted to
wiki links by wiki_sync.py.

  wiki_index.py --repo-dir .          # update in place
  wiki_index.py --repo-dir . --check  # exit 1 if an index is out of date
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib  # noqa: E402


def heading(folder):
    return " / ".join(part.replace("-", " ").replace("_", " ").title() for part in folder.split("/"))


def build_index(source_dir, pages, level):
    groups = {}
    for rel, name in pages.items():
        if name in wikilib.SPECIAL_PAGES:
            continue
        folder = rel.rsplit("/", 1)[0] if "/" in rel else ""
        groups.setdefault(folder, []).append(rel)
    lines = []
    for folder in sorted(groups, key=lambda f: (f != "", f.lower())):
        entries = sorted(groups[folder], key=lambda rel: wikilib.page_title(source_dir / rel).lower())
        if folder:
            if lines:
                lines.append("")
            lines.append(f"{'#' * level} {heading(folder)}")
            lines.append("")
        for rel in entries:
            lines.append(f"- [{wikilib.page_title(source_dir / rel)}]({rel})")
    if not lines:
        lines.append("_No pages yet._")
    return "\n".join(lines)


def replace_block(text, block):
    start = text.find(wikilib.INDEX_START)
    end = text.find(wikilib.INDEX_END)
    if start == -1 or end == -1 or end < start:
        return None
    return text[: start + len(wikilib.INDEX_START)] + "\n\n" + block + "\n\n" + text[end:]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-dir", default=".")
    parser.add_argument("--check", action="store_true", help="report out-of-date indexes without writing")
    args = parser.parse_args()

    try:
        config = wikilib.load_config(args.repo_dir)
        pages, _ = wikilib.collect(args.repo_dir, config)
    except wikilib.WikiError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    source_dir = Path(args.repo_dir) / config["source"]
    stale = []
    for page, level in (("Home.md", 3), ("_Sidebar.md", 4)):
        path = source_dir / page
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        updated = replace_block(text, build_index(source_dir, pages, level))
        if updated is None:
            print(f"{config['source']}/{page}: no wiki-index markers, left unchanged")
            continue
        if updated != text:
            stale.append(page)
            if not args.check:
                wikilib.write_text(path, updated)
    if args.check:
        if stale:
            print(f"Out of date: {', '.join(stale)}. Run wiki_index.py to update.", file=sys.stderr)
            return 1
        print("Indexes are up to date.")
        return 0
    print(f"Updated: {', '.join(stale)}" if stale else "Indexes already up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
