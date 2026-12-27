#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
"""Render the repository's wiki source folder into a GitHub wiki checkout.

The source folder (default docs/wiki) is written for the repository's Code
tab: pages may sit in subfolders and link to each other and to code with
relative paths ending in .md. GitHub wikis need something different: page
names are flat and unique, links to pages have no .md, and links to code must
be absolute URLs. This script converts one into the other and checks links.

  wiki_sync.py --repo-dir .                      # check only (default)
  wiki_sync.py --repo-dir . --wiki-dir ../x.wiki # replace the checkout's content
"""

import argparse
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import quote, unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wikilib  # noqa: E402

LINK_START = re.compile(r"!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(")
LINK_END = re.compile(r"""(?:\s+(?:"[^"]*"|'[^']*'))?\s*\)""")
IMAGE_REF = re.compile(r"!\[([^\]]*)\](?:\[([^\]]*)\]|(?!\())")
REFERENCE_DEF = re.compile(r"^(\s{0,3}\[(?P<label>(?!\^)[^\]]+)\]:\s*)(?P<target><[^>]+>|\S+)(?P<suffix>.*)$")
WIKI_LINK = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
THEMATIC_BREAK = re.compile(r"^ {0,3}(?:(?:\* *){3,}|(?:- *){3,}|(?:_ *){3,})$")
CODE_SPAN = re.compile(r"(`+)(?:.+?)\1")


def inline_targets(text):
    """Yield destination spans and whether each link embeds an image."""
    cursor = 0
    while True:
        match = LINK_START.search(text, cursor)
        if not match:
            return
        start = cursor = match.end()
        if text.startswith("<", start):
            end = text.find(">", start) + 1
            if not end:
                continue
        else:
            end = start
            depth = 0
            while end < len(text) and not text[end].isspace():
                if text[end] == "(":
                    depth += 1
                elif text[end] == ")":
                    if not depth:
                        break
                    depth -= 1
                end += 1
            if depth:
                continue
        close = LINK_END.match(text, end)
        if close and end > start:
            yield start, end, match.group(0).startswith("!")
            cursor = close.end()


class Renderer:
    def __init__(self, repo_dir, config, owner, repo, branch):
        self.repo_dir = Path(repo_dir).resolve()
        self.config = config
        self.source = config["source"]
        self.owner, self.repo, self.branch = owner, repo, branch
        self.pages, self.assets = wikilib.collect(self.repo_dir, config)
        self.page_names = {name.lower(): name for name in self.pages.values()}
        self.errors = []

    def repo_url(self, path, is_dir, is_image=False):
        if not (self.owner and self.repo):
            return None
        if is_image and not is_dir:
            return f"https://raw.githubusercontent.com/{self.owner}/{self.repo}/{self.branch}/{quote(path)}"
        kind = "tree" if is_dir else "blob"
        return f"https://github.com/{self.owner}/{self.repo}/{kind}/{self.branch}/{quote(path)}"

    def resolve(self, target, page_rel, where, is_image=False):
        """Return the wiki form of one link target, recording broken links."""
        bracketed = target.startswith("<") and target.endswith(">")
        raw = target[1:-1] if bracketed else target
        if not raw or raw.startswith("#") or wikilib.is_external(raw):
            return target
        path, anchor = wikilib.split_target(raw)
        if path.startswith("/"):
            repo_path = wikilib.normalize(unquote(path.lstrip("/")))
        else:
            base = f"{self.source}/{page_rel}".rsplit("/", 1)[0]
            repo_path = wikilib.normalize(f"{base}/{unquote(path)}")
        if repo_path == ".." or repo_path.startswith("../"):
            self.errors.append(f"{where}: link '{raw}' points outside the repository")
            return target
        if repo_path == self.source or repo_path.startswith(self.source + "/"):
            inner = repo_path[len(self.source) + 1:] if repo_path != self.source else ""
            if inner in self.pages:
                result = self.pages[inner] + anchor
                return f"<{result}>" if bracketed else result
            if inner in self.assets:
                result = quote(inner) + anchor
                return result
        full = self.repo_dir / repo_path
        if full.exists():
            url = self.repo_url(repo_path, full.is_dir(), is_image)
            if url is None:
                return target
            return url + anchor
        self.errors.append(f"{where}: broken link '{raw}' ({repo_path} does not exist)")
        return target

    def rewrite_segment(self, text, page_rel, where):
        def wiki_link(match):
            target = (match.group(2) or match.group(1)).strip()
            page, _ = wikilib.split_target(target)
            if page.replace(" ", "-").lower() not in self.page_names:
                self.errors.append(f"{where}: wiki link [[{match.group(0)[2:-2]}]] names no page")
            return match.group(0)

        parts = []
        cursor = 0
        for start, end, is_image in inline_targets(text):
            parts.append(text[cursor:start])
            parts.append(self.resolve(text[start:end], page_rel, where, is_image))
            cursor = end
        parts.append(text[cursor:])
        text = "".join(parts)
        return WIKI_LINK.sub(wiki_link, text)

    def rewrite(self, text, page_rel):
        out, fence = [], None
        paragraph = False
        definitions = []
        image_labels = set()
        for number, line in enumerate(text.split("\n"), 1):
            where = f"{self.source}/{page_rel}:{number}"
            marker = FENCE.match(line)
            if fence:
                if marker and marker.group(1)[0] == fence[0] and len(marker.group(1)) >= len(fence):
                    fence = None
                out.append(line)
                continue
            # Indented code cannot interrupt a paragraph. Blank lines and
            # block boundaries allow a new code block, including tab indents.
            if not paragraph and line.expandtabs(4).startswith("    "):
                out.append(line)
                continue
            if marker:
                paragraph = False
                fence = marker.group(1)
                out.append(line)
                continue
            ref = REFERENCE_DEF.match(line)
            if ref:
                paragraph = False
                definitions.append((len(out), ref, where))
                out.append(line)
                continue
            paragraph = bool(line.strip()) and not (
                re.match(r"^ {0,3}#{1,6}(?:\s|$)", line) or THEMATIC_BREAK.match(line)
            )
            # Hide code spans so links inside them are left alone, while links
            # whose text contains a code span are still rewritten.
            spans = []

            def hide(match):
                spans.append(match.group(0))
                return f"\x00{len(spans) - 1}\x00"

            masked = CODE_SPAN.sub(hide, line)
            for alt, label in IMAGE_REF.findall(masked):
                image_labels.add(" ".join((label or alt).casefold().split()))
            rewritten = self.rewrite_segment(masked, page_rel, where)
            out.append(re.sub("\x00(\\d+)\x00", lambda m: spans[int(m.group(1))], rewritten))
        # A reference definition may precede the image that uses it.
        for index, ref, where in definitions:
            label = ref.group("label")
            is_image = " ".join(label.casefold().split()) in image_labels
            out[index] = ref.group(1) + self.resolve(ref.group("target"), page_rel, where, is_image) + ref.group("suffix")
        return "\n".join(out)

    def render(self):
        """Return {wiki path: text or source Path} for every file of the wiki."""
        files = {}
        source_dir = self.repo_dir / self.source
        for rel, name in self.pages.items():
            text = (source_dir / rel).read_text(encoding="utf-8")
            files[f"{name}.md"] = self.rewrite(text, rel)
        for rel, out in self.assets.items():
            files[out] = source_dir / rel
        return files


def write_wiki(wiki_dir, files):
    wiki_dir = Path(wiki_dir)
    if not (wiki_dir / ".git").exists():
        raise wikilib.WikiError(f"{wiki_dir} is not a git checkout of the wiki")
    for child in wiki_dir.iterdir():
        if child.name == ".git":
            continue
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()
    for rel, content in files.items():
        target = wiki_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, Path):
            shutil.copyfile(content, target)
        else:
            wikilib.write_text(target, content)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-dir", default=".", help="repository checkout (default: .)")
    parser.add_argument("--wiki-dir", help="wiki checkout to overwrite; omit to only check")
    parser.add_argument("--owner", help="GitHub owner (default: from the origin remote)")
    parser.add_argument("--repo", help="repository name (default: from the origin remote)")
    parser.add_argument("--branch", help="branch for links to code (default: config branch or main)")
    parser.add_argument("--list", action="store_true", help="print the page mapping")
    args = parser.parse_args()

    try:
        config = wikilib.load_config(args.repo_dir)
        owner, repo = wikilib.github_slug(args.repo_dir)
        owner, repo = args.owner or owner, args.repo or repo
        if args.wiki_dir and not (owner and repo):
            raise wikilib.WikiError("cannot tell the GitHub owner/repo; pass --owner and --repo")
        renderer = Renderer(args.repo_dir, config, owner, repo, args.branch or config["branch"])
        files = renderer.render()
    except wikilib.WikiError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1

    if renderer.errors:
        print("Broken links:", file=sys.stderr)
        for error in renderer.errors:
            print(f"  {error}", file=sys.stderr)
        return 1

    if args.list or not args.wiki_dir:
        for rel, name in sorted(renderer.pages.items(), key=lambda item: item[1].lower()):
            print(f"{config['source']}/{rel} -> {name}")
        for rel in sorted(renderer.assets):
            print(f"{config['source']}/{rel} -> {rel} (file)")
    if not args.wiki_dir:
        print(f"OK: {len(renderer.pages)} pages, {len(renderer.assets)} files, links valid")
        return 0
    try:
        write_wiki(args.wiki_dir, files)
    except wikilib.WikiError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"Rendered {len(renderer.pages)} pages and {len(renderer.assets)} files into {args.wiki_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
