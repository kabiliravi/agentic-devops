#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Set up a repository to keep its GitHub wiki in a source folder.

Creates (never overwrites without --force):
  <source>/Home.md, _Sidebar.md, _Footer.md, README.md   wiki source
  docs/templates/wiki-page.md                            page template
  .wiki-sync.json                                        settings and page map
  .github/wiki-sync/*.py, publish_wiki.sh                vendored sync scripts
  .github/workflows/wiki-sync.yml                        publish on merge
  .github/workflows/wiki-drift.yml                       report stale pages

  init_wiki.py --repo-dir . --title "Learning Algorithms" --template algorithms
  init_wiki.py --repo-dir . --migrate-from wiki   # move an old wiki/ folder in
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib  # noqa: E402

SKILL_DIR = Path(__file__).resolve().parent.parent
VENDORED = ["wikilib.py", "wiki_sync.py", "wiki_index.py", "wiki_changes.py", "publish_wiki.sh"]

MAPS = {
    "generic": [],
    "algorithms": [
        {"code": "algorithms/{category}/{topic}/**", "page": "algorithms/{category}/{Topic}.md"},
        {"code": "data-structures/{category}/{topic}/**", "page": "data-structures/{category}/{Topic}.md"},
    ],
}

TEMPLATES = {"generic": "page-template.md", "algorithms": "algorithm-page-template.md"}


def home(title, description, source, template):
    extra = ""
    if template == "algorithms":
        extra = (
            "\n## How pages are organized\n\n"
            "Each algorithm or data structure has one page explaining how it works, its\n"
            "complexity, and where its implementations and tests live in each language.\n"
        )
    return f"""# {title}

{description}
{extra}
## Pages

{wikilib.INDEX_START}
{wikilib.INDEX_END}

## Editing this wiki

Pages are written in [`{source}`]({_up(source)}{source}) in the repository and published here
automatically when changes are merged. Edits made on the wiki website are
overwritten, so open a pull request instead.
"""


def _up(source):
    # Home.md lives at <source>/Home.md; climb back to the repository root.
    return "../" * len(source.split("/"))


def sidebar(title):
    return f"""**[{title}](Home.md)**

{wikilib.INDEX_START}
{wikilib.INDEX_END}
"""


def footer(source):
    return f"Source: [`{source}`]({_up(source)}{source}) in the repository. Edit by pull request.\n"


def readme(source):
    return f"""# Wiki source

This folder is the source of the repository's GitHub wiki. It is published by
`.github/workflows/wiki-sync.yml` when changes are merged; this README is not
published.

Set the repository Actions secret `WIKI_TOKEN` to a classic personal access token from an account with wiki write access. Use `public_repo` for public repositories or `repo` for private repositories.

Rules:

- One page per `.md` file. The file name is the page name: use hyphens, not
  spaces (`Binary-Search.md` becomes the page "Binary Search").
- Page names must be unique across all folders; folders are only for
  organizing the source.
- `Home.md` is the start page. `_Sidebar.md` and `_Footer.md` appear on every
  page. Keep these three at the top of this folder.
- Link to other pages and to code with relative paths, as you would anywhere
  in the repository, for example `[Quick Sort](algorithms/sorting/Quick-Sort.md)`
  or `[source](../../algorithms/sorting/quick-sort/python)`. The sync turns them
  into wiki links and absolute code links.
- Put images in this folder (for example `images/`) and link them relatively.
- Start new pages from [`docs/templates/wiki-page.md`](../templates/wiki-page.md).

Check pages and links locally:

```bash
python .github/wiki-sync/wiki_sync.py --repo-dir .
python .github/wiki-sync/wiki_index.py --repo-dir .
```
"""


def write(path, text, force, created, skipped):
    if path.exists() and not force:
        skipped.append(path)
        return
    wikilib.write_text(path, text)
    created.append(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-dir", default=".")
    parser.add_argument("--title", help="wiki title (default: repository folder name)")
    parser.add_argument("--description", default="Documentation for this project.")
    parser.add_argument("--template", choices=sorted(MAPS), default="generic")
    parser.add_argument("--source", default=wikilib.DEFAULT_SOURCE, help="wiki source folder (default docs/wiki)")
    parser.add_argument("--branch", default="main", help="branch that publishes the wiki (default main)")
    parser.add_argument("--migrate-from", help="existing folder of wiki pages to move into the source folder")
    parser.add_argument("--no-drift", action="store_true", help="skip the wiki-drift workflow")
    parser.add_argument("--force", action="store_true", help="overwrite existing files")
    args = parser.parse_args()

    repo = Path(args.repo_dir).resolve()
    source = args.source.strip("/")
    src = repo / source
    title = args.title or repo.name.replace("-", " ").replace("_", " ").title()
    created, skipped = [], []

    if args.migrate_from:
        old = (repo / args.migrate_from).resolve()
        if not old.is_dir():
            print(f"error: {args.migrate_from} is not a folder", file=sys.stderr)
            return 1
        if old == src:
            print("error: --migrate-from is already the source folder", file=sys.stderr)
            return 1
        for item in sorted(old.rglob("*")):
            if item.is_dir():
                continue
            rel = item.relative_to(old)
            target = src / rel
            if target.exists() and not args.force:
                skipped.append(target)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            tracked = subprocess.run(
                ["git", "-C", str(repo), "ls-files", "--error-unmatch", str(item)],
                capture_output=True,
            ).returncode == 0
            if tracked:
                subprocess.run(["git", "-C", str(repo), "mv", "-f", str(item), str(target)], check=True)
            else:
                shutil.move(str(item), str(target))
            print(f"moved {item.relative_to(repo)} -> {target.relative_to(repo)}")
        if old.exists() and not any(old.rglob("*")):
            shutil.rmtree(old)

    scaffold_force = args.force and not args.migrate_from
    write(src / "Home.md", home(title, args.description, source, args.template), scaffold_force, created, skipped)
    write(src / "_Sidebar.md", sidebar(title), scaffold_force, created, skipped)
    write(src / "_Footer.md", footer(source), scaffold_force, created, skipped)
    write(src / "README.md", readme(source), scaffold_force, created, skipped)
    template_text = (SKILL_DIR / "assets" / TEMPLATES[args.template]).read_text(encoding="utf-8")
    write(repo / "docs" / "templates" / "wiki-page.md", template_text, args.force, created, skipped)

    config_path = repo / wikilib.CONFIG_NAME
    if config_path.exists() and not args.force:
        skipped.append(config_path)
    else:
        config = {
            "source": source,
            "branch": args.branch,
            "exclude": list(wikilib.DEFAULT_EXCLUDE),
            "map": MAPS[args.template],
            "reviewed_through": None,
        }
        wikilib.save_config(repo, config)
        created.append(config_path)

    vendor = repo / ".github" / "wiki-sync"
    for name in VENDORED:
        write(vendor / name, (SKILL_DIR / "scripts" / name).read_text(encoding="utf-8"), args.force, created, skipped)
    workflows = ["wiki-sync.yml"] + ([] if args.no_drift else ["wiki-drift.yml"])
    for name in workflows:
        text = (SKILL_DIR / "assets" / name).read_text(encoding="utf-8")
        text = text.replace("__WIKI_SOURCE__", source).replace("__BRANCH__", args.branch)
        write(repo / ".github" / "workflows" / name, text, args.force, created, skipped)

    # Drop placeholder .gitkeep files from folders that now have content.
    for keep in [repo / "docs" / ".gitkeep", src / ".gitkeep"]:
        if keep.is_file() and any(p.name != ".gitkeep" for p in keep.parent.iterdir()):
            keep.unlink()

    # Fill the page index now that the pages exist.
    subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "wiki_index.py"), "--repo-dir", str(repo)],
                   check=False, stdout=subprocess.DEVNULL)

    for path in created:
        print(f"wrote   {path.relative_to(repo).as_posix()}")
    for path in skipped:
        print(f"kept    {path.relative_to(repo).as_posix()} (exists; --force to replace)")
    print("Before publishing: set WIKI_TOKEN in repository Actions secrets to a classic PAT with wiki write access.")
    print(f"\nNext: python .github/wiki-sync/wiki_sync.py --repo-dir {args.repo_dir}  (check pages and links)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
