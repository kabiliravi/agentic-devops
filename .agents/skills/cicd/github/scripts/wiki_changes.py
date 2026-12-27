#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""List code changes merged since the wiki was last reviewed, and the pages
they affect.

The last reviewed commit is "reviewed_through" in .wiki-sync.json. Code paths
map to pages with "map" rules, for example:

    {"code": "algorithms/{category}/{topic}/**", "page": "{category}/{Topic}.md"}

{name} captures one path segment; ** matches anything; * matches within a
segment. In "page", {topic} inserts the captured text as is and {Topic}
inserts it title-cased with hyphens (binary_search -> Binary-Search).

  wiki_changes.py --repo-dir .                  # since reviewed_through
  wiki_changes.py --repo-dir . --base v1.0      # since a given ref
  wiki_changes.py --repo-dir . --json
  wiki_changes.py --repo-dir . --mark-reviewed  # set reviewed_through to HEAD
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib  # noqa: E402


def compile_rule(pattern):
    regex, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**", i):
            regex += ".*"
            i += 2
        elif pattern[i] == "*":
            regex += "[^/]*"
            i += 1
        elif pattern[i] == "{":
            end = pattern.index("}", i)
            regex += f"(?P<{pattern[i + 1:end]}>[^/]+)"
            i = end + 1
        else:
            regex += re.escape(pattern[i])
            i += 1
    return re.compile(f"^{regex}$")


def title_case(value):
    stem = value.rsplit(".", 1)[0] if "." in value else value
    return "-".join(word.capitalize() for word in re.split(r"[-_\s]+", stem) if word)


def render_page(template, captures):
    def substitute(match):
        key = match.group(1)
        if key in captures:
            return captures[key]
        lower = key[0].lower() + key[1:]
        if lower in captures:
            return title_case(captures[lower])
        raise wikilib.WikiError(f"page template uses {{{key}}} but the code pattern has no {{{lower}}}")

    return re.sub(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", substitute, template)


def changed_files(repo_dir, base, head, tree):
    if base:
        check = wikilib.git(repo_dir, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}", check=False)
        if not check:
            raise wikilib.WikiError(
                f"commit {base} is not in this clone; fetch more history "
                "(git fetch --unshallow, or git fetch --depth=500 origin main)"
            )
        out = wikilib.git(repo_dir, "diff", "--name-status", "--no-renames", f"{base}..{head}")
        commits = wikilib.git(repo_dir, "log", "--format=%h %s", f"{base}..{head}")
    else:
        out = "\n".join(f"A\t{path}" for path in tree)
        commits = "(first review: every tracked file)"
    changes = []
    for line in out.splitlines():
        if not line.strip():
            continue
        status, path = line.split("\t", 1)
        changes.append((status[0], path))
    return changes, commits


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-dir", default=".")
    parser.add_argument("--base", help="compare from this ref instead of reviewed_through")
    parser.add_argument("--head", default="HEAD", help="compare to this ref (default HEAD)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--mark-reviewed", action="store_true", help="set reviewed_through to --head and exit")
    args = parser.parse_args()

    try:
        config = wikilib.load_config(args.repo_dir)
        head_sha = wikilib.git(args.repo_dir, "rev-parse", args.head)
        if args.mark_reviewed:
            config["reviewed_through"] = head_sha
            wikilib.save_config(args.repo_dir, config)
            print(f"reviewed_through set to {head_sha}")
            return 0
        base = args.base or config.get("reviewed_through")
        tree = wikilib.git(args.repo_dir, "ls-tree", "-r", "--name-only", head_sha).splitlines()
        changes, commits = changed_files(args.repo_dir, base, head_sha, tree)
        rules = [(compile_rule(rule["code"]), rule["page"]) for rule in config["map"]]
    except (wikilib.WikiError, KeyError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    source = config["source"]
    ignored = (source + "/", wikilib.CONFIG_NAME, ".github/")
    tracked = set(tree)
    pages, unmapped = {}, []
    for status, path in changes:
        if path.startswith(ignored) or path == wikilib.CONFIG_NAME:
            continue
        for regex, template in rules:
            match = regex.match(path)
            if match:
                try:
                    page = render_page(template, match.groupdict())
                except wikilib.WikiError as error:
                    print(f"error: {error}", file=sys.stderr)
                    return 1
                entry = pages.setdefault(page, {"page": f"{source}/{page}", "exists": f"{source}/{page}" in tracked, "files": []})
                entry["files"].append({"status": status, "path": path})
                break
        else:
            unmapped.append({"status": status, "path": path})

    still_mapped = set()
    for path in tree:
        for regex, template in rules:
            match = regex.match(path)
            if match:
                still_mapped.add(render_page(template, match.groupdict()))
                break
    for page, entry in pages.items():
        statuses = {f["status"] for f in entry["files"]}
        remaining = page in still_mapped
        if statuses == {"D"} and not remaining:
            entry["action"] = "remove page (code removed)"
        elif entry["exists"]:
            entry["action"] = "update page"
        else:
            entry["action"] = "create page"

    result = {
        "base": base,
        "head": head_sha,
        "commits": commits.splitlines(),
        "pages": sorted(pages.values(), key=lambda e: e["page"]),
        "unmapped": unmapped,
    }
    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    print(f"Range: {base or '(start)'}..{head_sha[:12]}")
    print("Commits:")
    for line in result["commits"] or ["(none)"]:
        print(f"  {line}")
    print("\nPages affected:")
    if not result["pages"]:
        print("  (none)")
    for entry in result["pages"]:
        print(f"  {entry['action']:<26} {entry['page']}")
        for f in entry["files"]:
            print(f"      {f['status']} {f['path']}")
    if unmapped:
        print("\nChanged files with no page rule (check whether docs mention them):")
        for f in unmapped:
            print(f"  {f['status']} {f['path']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
