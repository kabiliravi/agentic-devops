# SPDX-License-Identifier: GPL-3.0-only
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import skill_ai as ai
import skill_ui as ui
import text_editor as editor


class Interactive(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.out = stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def test_windows_vt_sequence_and_dropdown(self):
        console = Mock()
        console.getwch.side_effect = list("[21~[B")
        self.assertEqual(ui.windows_escape(console,"BACK"), "F10")
        self.assertEqual(ui.windows_escape(console,"BACK"), "DOWN")
        with patch.object(ui,"VT",True), patch.object(sys.stdin,"isatty",return_value=True), \
             patch.object(sys.stdout,"isatty",return_value=True), \
             patch.object(editor,"keyboard",return_value=contextlib.nullcontext(
                 iter(["F10","A","DOWN","ENTER"]).__next__)):
            self.assertEqual(editor.edit("Draft","original",assistant={"reply":"answer"}),("APPLY","original"))
        self.assertIn("Apply recommendation",self.out.getvalue())

    def test_review_decision(self):
        for key, expected in (("S","S"),("e","E"),("BACK",None)):
            with patch.object(ui,"frame"):
                self.assertEqual(ui.reader("preview",["text"],lambda:key,review=True),expected)

    def test_cursor_after_edit(self):
        state = {"reply":""}
        with patch.object(ui,"VT",True),patch.object(sys.stdin,"isatty",return_value=True), \
             patch.object(sys.stdout,"isatty",return_value=True), \
             patch.object(editor,"keyboard",side_effect=[contextlib.nullcontext(iter(keys).__next__)
                            for keys in (["LEFT","\x0f"],["!","\x0f"])]):
            self.assertEqual(editor.edit("test","abc",assistant=state),"abc")
            self.assertEqual(editor.edit("test","abc",assistant=state),"ab!c")

    def test_latest_report_stays_local(self):
        with patch.object(ai,'chat_folder',return_value=self.root/'chat'),patch.object(ui,'show_help') as view,patch.object(ai,'log_session') as ask:
            path = ai.save_report('mongodb','restore-listCollections denied')
            ai.save_report('mysql','other skill')
            ai.latest_report(ui,'mongodb')
            self.assertEqual(view.call_args.kwargs['path'],path)
            ask.assert_not_called()
            view.call_args.kwargs['assistant'](0)
            self.assertEqual(ask.call_args.args[1],path)

    def test_report(self):
        with patch.object(ui,"shortcut_file",return_value=self.root/"config"/"shortcuts.json"):
            path = ai.save_report("test","Prompt\npassword=privatevalue\nResponse\nManual steps")
            self.assertEqual(path.suffix,".md")
            self.assertIn("Manual steps",path.read_text("utf8"))
            self.assertNotIn("privatevalue",path.read_text("utf8"))

    def test_isolated_streaming(self):
        worker = self.root/"mock.py"
        worker.write_text('''import json,sys,time
data=json.load(sys.stdin)
assert data["stream"]
with open("events","w") as out:
    for part in [{"phase":"Loading provider SDK"},"sample","-token\\\\n","hello\\\\n"]:
        print(json.dumps(part),file=out,flush=True)
        time.sleep(.06)
print(json.dumps({"reply":"hello"}))
'''.replace("\\\\n","\\n"),encoding="utf8")
        with patch.object(ai,"__file__",str(worker)):
            self.assertEqual(ai.request(sys.executable,"O","demo","sample-token","test",stream=True),"hello")
        self.assertIn("Receiving response",self.out.getvalue())
        self.assertNotIn("sample-token",self.out.getvalue())

    def test_cancel_and_timeout_stop_worker(self):
        for error in (KeyboardInterrupt, ai.subprocess.TimeoutExpired):
            process = Mock()
            process.poll.return_value = None
            process.__enter__ = Mock(return_value=process)
            process.__exit__ = Mock(return_value=False)
            process.communicate.return_value = (b"{}",None)
            with patch.object(ai.subprocess,"Popen",return_value=process), \
                 patch("time.monotonic",side_effect=[0,KeyboardInterrupt() if error is KeyboardInterrupt else 2000]), \
                 self.assertRaises(error):
                ai.live_request("exe",self.root,"O","demo","dummy",{"prompt":"test"})
            process.kill.assert_called_once()

    def test_apply_request_and_report(self):
        with patch("text_editor.edit",side_effect=["question",("APPLY",""),("REPORT",""),None]), \
             patch.object(ai,"run",return_value=("recommendation","question and recommendation")), \
             patch.object(ai,"help_ui",return_value=Mock(VT=True)), \
             patch("assistant.handoff",return_value="observations and manual steps") as agent, \
             patch.object(ai,"export_report") as export:
            ai.conversation("demo",self.root,"context")
        self.assertIn("recommendation",agent.call_args.args[0])
        self.assertIn("manual steps",agent.call_args.kwargs["initial"])
        self.assertIn("observations and manual steps",export.call_args.args[2])
