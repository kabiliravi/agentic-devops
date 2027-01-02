# SPDX-License-Identifier: GPL-3.0-only
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import assistant as agent


class AssistantTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(contextlib.chdir(tmp.name))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))

    def test_review_edit_and_cancel(self):
        ui = agent.ai.help_ui()
        with (patch.object(ui,'VT',True),patch.object(ui,'screen'),
              patch.object(ui,'reader',side_effect=['E','S',None]) as view,
              patch('text_editor.edit',return_value='edited') as edit):
            self.assertEqual(agent.review_send('openai','model','first\nsecond'),'edited')
            self.assertEqual(edit.call_args.args[1],'first\nsecond')
            self.assertEqual(view.call_args.args[1],['edited'])
            self.assertIsNone(agent.review_send('openai','model','cancel'))

    def test_session_reuse_and_expiry(self):
        from datetime import date
        target = ('O','')
        runtime = {'profile':'O',('resource','O'):'','O':'python'}
        with (patch.dict(agent.ai._sessions,{target:('OpenAI','cached-secret')},clear=True),
              patch.dict(agent.ai._session_expiry,{},clear=True),
              patch.dict(agent.os.environ,{'ASSISTANT_O_KEY':''}),
              patch.object(agent.ai,'request',return_value='answer') as send,
              patch.object(agent.getpass,'getpass',return_value='') as hidden):
            agent.reply('openai','model','go',True,runtime)
            self.assertEqual(send.call_args.args[3],'cached-secret')
            hidden.assert_not_called()
            agent.ai._session_expiry[target] = date.today()
            with self.assertRaises(ValueError):
                agent.reply('openai','model','go',True,runtime)
            self.assertIn('OpenAI API key',hidden.call_args.args[0])
            send.assert_called_once()

    def test_guided_fullscreen(self):
        ui = agent.ai.help_ui()
        with (patch.object(ui,'VT',True),patch.object(ui,'screen'),
              patch.object(ui,'reader',return_value='S') as review,
              patch.object(ui,'show_help') as show,
              patch.object(agent,'reply',return_value='answer'),
              patch('text_editor.edit',side_effect=['.','/exit']),
              patch('builtins.input',side_effect=AssertionError)):
            agent.handoff('first\nsecond',{'provider':'O','model':'demo'},initial='check')
            self.assertIn('first',review.call_args.args[1])
            self.assertIn('second',review.call_args.args[1])
            self.assertEqual(show.call_args.args[1],'answer')

    def test_scope(self):
        for name in ("../outside", ".git/config", ".env.local", "token.txt"):
            with self.assertRaises(ValueError):
                agent.safe(name)

    def test_review(self):
        file = Path("file")
        file.write_bytes(b"old\r\n")
        with patch("assistant.approve", side_effect=[False, True]):
            agent.edit("file","new","old")
            self.assertEqual(file.read_bytes(), b"old\r\n")
            agent.edit("file","new","old")
            self.assertEqual(file.read_bytes(), b"new\r\n")
        with self.assertRaises(ValueError):
            agent.edit("file","overwrite")

    def test_headless(self):
        with patch("assistant.reply", return_value='{"tool":"run_command"}'), \
             patch("assistant.execute") as execute, patch("assistant.checkpoint") as save:
            self.assertEqual(agent.main(["-p","review"]), 0)
            execute.assert_not_called()
            save.assert_not_called()

    @patch("sys.stdin.isatty",return_value=True)
    @patch("sys.stdout.isatty",return_value=True)
    def test_route_change(self,*_):
        with patch("builtins.input",side_effect=["start","/provider copilot","next","/exit"]), \
             patch("assistant.approve",return_value=True), \
             patch("assistant.reply",side_effect=['{"tool":"list_files","args":{}}',"first","second"]) as reply:
            self.assertEqual(agent.main(["--no-save"]),0)
            self.assertEqual(reply.call_args.args[0],"copilot")
            self.assertIn("first",reply.call_args.args[2])
            self.assertIn("tool",reply.call_args.args[2])

    def test_resume(self):
        with patch("assistant.ai.chat_folder",return_value=Path.cwd()), \
             patch("skill_vault.crypt",side_effect=lambda raw,*args:raw[::-1]):
            agent.checkpoint([["user","resume this"]])
            self.assertEqual(agent.checkpoint(),[["user","resume this"]])
            self.assertNotIn(b"resume this",next(Path.cwd().glob("*.bin")).read_bytes())

    def test_deny_command(self):
        with patch("assistant.approve",return_value=False), patch("subprocess.run") as run:
            self.assertEqual(agent.execute("run_tests",{"argv":["test"]},None),"Denied")
            run.assert_not_called()


    def test_loopback(self):
        with patch("http.client.HTTPConnection") as http:
            res = http.return_value.getresponse.return_value
            res.status = 200
            res.read.return_value = b'{"choices":[{"message":{"content":"ok"}}]}'
            self.assertEqual(agent.local("demo","ping","11434",False),"ok")
            http.assert_called_once_with("127.0.0.1",11434,timeout=120)
            res.status = 302
            with self.assertRaises(ValueError):
                agent.local("demo","ping","11434",False)

    def test_repair_from_chat(self):
        import json
        import sys
        root = Path.cwd()
        project = root / "project"
        project.mkdir()
        sample = project / "sample.py"
        sample.write_text("assert 2 + 2 == 5", encoding="utf8")
        check = json.dumps({"tool":"run_tests","args":{"argv":[sys.executable,"sample.py"]}})
        change = json.dumps({"tool":"edit_file","args":{"path":"sample.py","old":"== 5","new":"== 4"}})
        answers = [check, "\x60\x60\x60json\n"+change+"\n\x60\x60\x60", check, "Verified sample"]
        profile = {"provider":"O","model":"demo","resource":""}
        with patch("text_editor.edit",side_effect=[("AGENT","inspect sample"),None]) as editor, \
             patch.object(agent.ai,"active_profile",return_value=profile), \
             patch("builtins.input",side_effect=[str(project),"fix sample"]+["YES"]*7+["/exit"]), \
             patch("assistant.reply",side_effect=answers) as reply:
            agent.ai.conversation("jenkins",root,"missing mount fixture")
        self.assertEqual(Path.cwd(),root)
        self.assertEqual(sample.read_text(),"assert 2 + 2 == 4")
        self.assertEqual(reply.call_args.args[:2],("openai","demo"))
        self.assertIn("missing mount fixture",reply.call_args.args[2])
        report = editor.call_args.kwargs["assistant"]["reply"]
        for text in ("exit 1","Applied sample.py","exit 0","Verified sample"):
            self.assertIn(text,report)
