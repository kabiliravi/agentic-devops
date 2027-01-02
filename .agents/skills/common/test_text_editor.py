import io
import os
from contextlib import contextmanager, redirect_stdout
from unittest import TestCase
from unittest.mock import patch

import skill_ui
import text_editor as editor


class EditorTests(TestCase):
    def test_rtl_display_and_logical_json(self):
        import json
        title = '\u0641\u0631\u0645 \u0645\u062f\u062f\u06a9\u0627\u0631'
        value = title+' \u0645\u06cc\u200c\u0631\u0648\u0645 123 ABC'
        buf = editor.Buffer('{"title": "')
        for key in value+'"}':
            buf.press(key)
        original = buf.text
        with redirect_stdout(io.StringIO()) as out:
            editor.draw(buf,'JSON',0,0)
        self.assertEqual(json.loads(buf.text),{'title':value})
        self.assertEqual(buf.text,original)
        self.assertIn('123',out.getvalue())
        self.assertIn('ABC',out.getvalue())
        with patch.dict(os.environ,SKILL_CLI_RTL='native'):
            self.assertEqual(skill_ui.visual(original),original)
        if not skill_ui._icu_layout():
            self.skipTest('System ICU unavailable')
        with patch.dict(os.environ,SKILL_CLI_RTL='auto'):
            shaped,order = skill_ui.visual_layout(title)
            self.assertEqual(order,list(reversed(range(len(title)))))
            self.assertNotEqual(shaped,title[::-1])
            self.assertEqual(skill_ui.visual_caret(title,order,len(title)),0)
            self.assertEqual(skill_ui.visual_caret(title,order,0),len(title))
            self.assertEqual(skill_ui.visual('\u05d0\u05d1 | \u05d2\u05d3'),'\u05d1\u05d0 | \u05d3\u05d2')
            line = '["\u05d0\u05d1", "\u05d2\u05d3", "ID 123"]'
            with patch.object(skill_ui,'COLOR',False):
                self.assertEqual(skill_ui.highlight(line,[(2,4)],0,len(line),True),
                                 '["\u05d1\u05d0", "\u05d3\u05d2", "ID 123"]')
            keys = iter([*value,'LEFT','RIGHT','ENTER'])
            with redirect_stdout(io.StringIO()):
                self.assertEqual(skill_ui.input_line('> ',keys.__next__)[0],value)

    def test_navigation(self):
        buf = editor.Buffer("12345\nx\nabcde")
        buf.press("UP")
        self.assertEqual(buf.pos, 7)
        buf.press("UP")
        self.assertEqual(buf.pos, 5)
        buf.press("HOME")
        buf.press("PGDN", 2)
        self.assertEqual(buf.pos, 8)
        buf.press("BS")
        self.assertEqual(buf.text, "12345\nxabcde")
        buf.press("ENTER")
        buf.press("DEL")
        self.assertEqual(buf.text, "12345\nx\nbcde")

    def test_selection_search_undo(self):
        buf = editor.Buffer("sample\ntest")
        buf.find("sample")
        buf.press("\x19")
        self.assertEqual(buf.clip, "sample")
        buf.press("DOWN")
        buf.press("\x15")
        self.assertEqual(buf.text, "sample\ntestsample")
        buf.press("\x1a")
        self.assertEqual(buf.text, "sample\ntest")
        buf.press("\x12")
        buf.press("\x01")
        buf.press("\x0b")
        self.assertEqual(buf.text, "")
        buf.press("\x15")
        self.assertEqual(buf.text, "sample\ntestsample")

    def test_redraw_scroll_and_limits(self):
        buf = editor.Buffer("first\n" + "a"*80 + "\n"*18 + "b"*90, 200)
        buf.insert("z"*200)
        self.assertIn("Limit", buf.message)
        with patch("shutil.get_terminal_size", return_value=os.terminal_size((45, 12))), redirect_stdout(io.StringIO()):
            top,left,h = editor.draw(buf, "test", 0, 0)
        self.assertGreater(top, 0)
        self.assertGreater(left, 0)
        self.assertEqual(h, 7)

    def test_edit_and_cancel(self):
        @contextmanager
        def fake():
            yield keys.__next__
        with patch.object(skill_ui, "VT", True), patch("sys.stdin.isatty", return_value=True), patch.object(
                editor, "keyboard", fake), redirect_stdout(io.StringIO()) as out, patch.object(out, "isatty", return_value=True):
            keys = iter([("paste","one\r\ntwo\x0f"), "HOME", "!", "\x0f"])
            self.assertEqual(editor.edit("Test"), "one\n!two")
            keys = iter(["a", "\x18", "y", "\r"])
            self.assertIsNone(editor.edit("Test"))
            self.assertIn("\x1b[?1049l", out.getvalue())
