# SPDX-License-Identifier: GPL-3.0-or-later
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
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
        expected = ("![diagram](https://github.com/test/demo/raw/main/docs/images/flow.png) "
                    "[file](https://github.com/test/demo/blob/main/docs/images/flow.png) ![local](local.png)")
        self.assertEqual(renderer.rewrite(text, "Home.md"), expected)
        self.assertFalse(renderer.errors)

    def test_repository_images_use_raw_urls(self):
        image = self.root / "docs/images/flow.png"
        image.parent.mkdir(parents=True)
        image.write_bytes(b"image")
        renderer = self.renderer()
        text = "![diagram](../images/flow.png) [source](../images/flow.png)"
        expected = (
            "![diagram](https://raw.githubusercontent.com/test/demo/main/docs/images/flow.png) "
            "[source](https://github.com/test/demo/blob/main/docs/images/flow.png)"
        )
        self.assertEqual(renderer.rewrite(text, "Home.md"), expected)
        self.assertFalse(renderer.errors)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def publish(self, *flags, expected=0):
        result = subprocess.run(
            ["bash", str(SCRIPTS / "publish_wiki.sh"), "--owner", "test", "--repo", "demo",
             "--wiki-url", str(self.remote), *flags], cwd=self.root, capture_output=True,
            text=True, env=dict(os.environ, GIT_ALLOW_PROTOCOL="file"))
        self.assertEqual(result.returncode, expected, result.stderr)

    def test_local_publish(self):
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.org")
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
