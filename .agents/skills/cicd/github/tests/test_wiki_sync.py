# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile
import textwrap
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
BASH = shutil.which("bash") or "bash"
import wiki_index
import wiki_sync
import wikilib


class WikiTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "docs/wiki"
        self.source.mkdir(parents=True)
        (self.source / "Home.md").write_text("# Home\n")
        self.remote = self.root / "remote.git"

    def renderer(self):
        return wiki_sync.Renderer(self.root, wikilib.load_config(self.root), "test", "demo", "main")

    def test_index_and_nested_destinations(self):
        (self.source / "Topic(v2).md").write_text("# Topic v2\n")
        renderer = self.renderer()
        index = wiki_index.build_index(self.source, renderer.pages, 2)
        self.assertEqual(renderer.rewrite(index, "Home.md"), "- [Topic v2](Topic(v2))")
        line = '[a](https://example.org/a(b(c)) "title") [b](Topic(v2).md#intro)'
        self.assertEqual(renderer.rewrite(line, "Home.md"), line.replace(".md", ""))
        self.assertFalse(renderer.errors)

    def test_indented_code(self):
        renderer = self.renderer()
        code = "    [a](missing.md)\n    [b](Home.md)\n\n\t[[missing]]\n"
        prose = "Paragraph\n    [live](Home.md)"
        self.assertEqual(renderer.rewrite(code + prose, "Home.md"), code + prose.replace(".md", ""))
        after_rule = "---\n    [example](does-not-exist.md)\n    [home](Home.md)"
        self.assertEqual(renderer.rewrite(after_rule, "Home.md"), after_rule)
        self.assertFalse(renderer.errors)

    def test_repository_images_use_raw_urls(self):
        images = self.root / "docs/images"
        images.mkdir()
        (images / "flow.png").write_bytes(b"image")
        (self.source / "local.png").write_bytes(b"image")
        renderer = self.renderer()
        text = "![diagram](../images/flow.png) [file](../images/flow.png) ![local](local.png)"
        expected = (
            "![diagram](https://raw.githubusercontent.com/test/demo/main/docs/images/flow.png) "
            "[file](https://github.com/test/demo/blob/main/docs/images/flow.png) ![local](local.png)"
        )
        self.assertEqual(renderer.rewrite(text, "Home.md"), expected)
        self.assertFalse(renderer.errors)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def publish(self, *flags, expected=0):
        result = subprocess.run(
            [BASH, str(SCRIPTS / "publish_wiki.sh"), "--owner", "test", "--repo", "demo",
             "--wiki-url", str(self.remote), *flags], cwd=self.root, capture_output=True,
            text=True, env=dict(os.environ, GIT_ALLOW_PROTOCOL="file"))
        self.assertEqual(result.returncode, expected, result.stderr)

    def test_repository_images(self):
        (self.root / "plot (1).png").touch()
        (self.source / "local.png").touch()
        renderer = self.renderer()
        path = "../../plot%20(1).png"
        raw = "https://raw.githubusercontent.com/test/demo/main/plot%20%281%29.png"
        blob = "https://github.com/test/demo/blob/main/plot%20%281%29.png"
        text = f'[Fig]: {path} "title"\n![a][fig] ![b]({path}) [c]({path}) ![d](local.png)'
        expected = f'[Fig]: {raw} "title"\n![a][fig] ![b]({raw}) [c]({blob}) ![d](local.png)'
        self.assertEqual(renderer.rewrite(text, "Home.md"), expected)
        self.assertFalse(renderer.errors)

    def test_symlinked_source_parent(self):
        docs = self.root / "docs"
        docs.rename(self.root / "original")
        if os.name == "nt":
            # Directory junctions work on Windows without the symlink privilege.
            subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(docs),
                            str(self.root / "original")], check=True, capture_output=True)
        else:
            docs.symlink_to(self.root / "original", target_is_directory=True)
        with self.assertRaisesRegex(wikilib.WikiError, "symlinks"):
            self.renderer()

    def init_git(self):
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.org")

    def test_historical_head(self):
        self.init_git()
        wikilib.save_config(self.root, {"map": [{"code": "src/{topic}/**", "page": "{topic}.md"}]})
        topic = self.root / "src/item"
        topic.mkdir(parents=True)
        for name in ("a", "b"):
            (topic / name).touch()
        page = self.source / "item.md"
        page.touch()
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        (topic / "a").unlink()
        self.git("commit", "-qam", "partial removal")
        (topic / "b").unlink()
        page.unlink()
        self.git("commit", "-qam", "later removal")
        report = subprocess.check_output(
            [sys.executable, str(SCRIPTS / "wiki_changes.py"), "--base", "HEAD~2",
             "--head", "HEAD~1", "--json"], cwd=self.root, text=True)
        self.assertEqual(json.loads(report)["pages"][0]["action"], "update page")

    def test_installed_publish_credentials(self):
        subprocess.run([sys.executable, str(SCRIPTS / "init_wiki.py"), "--repo-dir", str(self.root)],
                       check=True, capture_output=True)
        workflow = (self.root / ".github/workflows/wiki-sync.yml").read_text()
        checks, publish = workflow.split("  publish:\n")
        self.assertNotIn("WIKI_TOKEN", checks)
        self.assertNotIn("contents: write", workflow)
        self.assertNotIn("github.token", workflow)
        self.assertIn("GH_TOKEN: ${{ secrets.WIKI_TOKEN }}", publish)
        # Exercise only the guard, without invoking gh or publishing.
        guard = publish.split("run: |", 1)[1].split("gh auth setup-git", 1)[0]
        for token, expected in [("", 1), ("github_pat_example", 1), ("ghp_example", 0)]:
            result = subprocess.run([BASH, "-ec", textwrap.dedent(guard)],
                                    env={"GH_TOKEN": token}, capture_output=True, text=True)
            self.assertEqual(result.returncode, expected)
            if expected:
                self.assertIn("WIKI_TOKEN", result.stdout)

    def test_local_publish(self):
        self.init_git()
        self.git("add", "docs")
        self.git("commit", "-qm", "source")
        self.publish(expected=1)
        self.git("init", "-q", "--bare", str(self.remote))
        self.publish(expected=3)
        # Seed the wiki with just the page at its root.
        self.git("clone", "-q", ".", "website")
        self.git("-C", "website", "mv", "docs/wiki/Home.md", "Home.md")

        def website_commit(message):
            self.git("-C", "website", "-c", "user.name=Test", "-c", "user.email=test@example.org",
                     "commit", "-qam", message)
            self.git("-C", "website", "push", "-q", str(self.remote), "HEAD")

        def head():
            return self.git("-C", str(self.remote), "rev-parse", "HEAD")

        website_commit("first page")
        first = head()
        self.publish()
        self.assertEqual(head(), first)
        self.publish("--yes")
        self.assertNotEqual(head(), first)
        self.git("-C", "website", "fetch", "-q", str(self.remote), "HEAD")
        self.git("-C", "website", "merge", "--ff-only", "FETCH_HEAD")
        for folder in (self.root / "website", self.source):
            (folder / "Home.md").write_text("# Updated\n")
        website_commit("web edit")
        edited = head()
        self.publish(expected=4)
        self.publish("--force")
        self.assertEqual(head(), edited)
        self.publish("--force", "--yes")
        synced = head()
        self.assertNotEqual(synced, edited)
        self.publish("--yes")
        self.assertEqual(head(), synced)
