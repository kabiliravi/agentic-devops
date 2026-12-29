# SPDX-License-Identifier: GPL-3.0-only
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch, Mock
import ai_sources as sources
import skill_ai
import skill_ui


class Sources(TestCase):
    def test_local_snapshot_ranking_and_explicit_part(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"build.txt"
            path.write_text("x " * 15000 + "fatal: missing fixture\npassword=hidden\n" + "y "*15000)
            item = sources.load(str(path))
        selection = sources.context([item],"diagnose")
        self.assertIn("missing fixture",selection)
        self.assertNotIn("hidden",selection)
        self.assertLess(len(selection),12500)
        item.page = 1
        self.assertIn("Part 1/",sources.context([item],""))
        self.assertNotIn("fixture",sources.context([item],""))

    def test_reject_private_links_and_secrets(self):
        for url in ["http://example.org","https://user:pass@example.org","https://example.org/?token=x"]:
            with self.assertRaises(ValueError):
                sources.load(url)
        with patch("socket.getaddrinfo",return_value=[(None,None,None,None,("127.0.0.1",443))]), \
                patch("socket.create_connection") as connect:
            with self.assertRaises(ValueError):
                sources.load("https://example.org/")
            connect.assert_not_called()

    def test_log_draft_is_bounded_and_has_path(self):
        with patch.object(skill_ai,"help_session") as show:
            skill_ai.log_session("jenkins",Path("build.log"),["line"*100]*500,120)
        kw = show.call_args.kwargs
        self.assertIn(str(Path("build.log").resolve()),kw["evidence"])
        self.assertLess(len(kw["evidence"]),2400)
        self.assertGreater(kw["attachment"].pages,30)

    def test_viewer_ai_returns_to_cursor(self):
        action = Mock()
        with patch.object(skill_ui,"frame"):
            skill_ui.reader("test",["one","two"],iter(["DOWN","A","Q"]).__next__,assistant=action)
        action.assert_called_once_with(1)

    def test_viewer_menu_opens_ai(self):
        action = Mock()
        with patch.object(skill_ui,"frame"), patch.object(skill_ui.MenuBar,"overlay"):
            skill_ui.reader("test",["one"],iter(["F10","A","ENTER","Q"]).__next__,assistant=action)
        action.assert_called_once_with(0)

    def test_sources_insert_before_review(self):
        with patch("text_editor.edit", side_effect=[("SOURCES","draft"),"https://example.org/log","question",None]), \
                patch.object(sources,"public_text",return_value=b"unique source"), \
                patch.object(skill_ai,"run",return_value=("done","turn")) as run, \
                patch.object(skill_ai,"help_ui",return_value=Mock(VT=True)):
            skill_ai.conversation("demo",Path.cwd(),"fixture")
        self.assertIn("unique source",run.call_args.kwargs["prepared"][2])
