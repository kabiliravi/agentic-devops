# SPDX-License-Identifier: GPL-3.0-only
import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch,Mock
import skill_ai as ai
import skill_ui as ui
import text_editor as editor


class Live(unittest.TestCase):
    def setUp(self):
        stack=contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.root=Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.out=stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        stack.enter_context(patch.object(ui,"shortcut_file",return_value=self.root/"config"/"shortcuts.json"))
        self.view=ai.LiveResponse("demo","Demo","test")
        self.view.start("Question")

    def test_follow_scroll_and_jump(self):
        v=self.view
        v.update("\n".join(str(i) for i in range(25)))
        self.assertEqual(v.layout(32,5),(20,20))
        v.navigate("PGUP",5,20)
        v.update(v.text+"\nnew\npartial")
        self.assertEqual(v.layout(32,5),(15,22))
        with patch.object(ui,"size",return_value=(60,6)):
            v.render("streaming")
        self.assertIn("Back to bottom",self.out.getvalue())
        v.navigate("DOWN",5,22)
        self.assertEqual(v.layout(32,5),(22,22))
        self.assertIn("partial",v.path.read_text("utf8"))

    def test_cancel_and_default_resume(self):
        v=self.view
        marker=self.root/"pause"
        with patch.object(v,"ready",return_value=True):
            for choice in ("N","\r","ESC"):
                v.poll("test",iter(["ESC",choice]).__next__,marker)
                self.assertFalse(marker.exists())
            with self.assertRaises(KeyboardInterrupt):
                v.poll("test",iter(["ESC","y"]).__next__,marker)
        self.assertFalse(marker.exists())
        self.assertIn("[y/N]",self.out.getvalue())

    def test_save_as_and_clipboard(self):
        v=self.view
        v.update("one\ntwo")
        original=v.path
        copy=self.root/"saved.md"
        with patch.object(editor,"edit",return_value=str(copy)), patch.object(ui,"copy_system",return_value="Copied") as cp, \
             patch.object(ui,"key",side_effect=["S","F9","F8","Q"]):
            v.finish("Complete")
        self.assertEqual(cp.call_args_list[0].args[0],str(copy))
        self.assertEqual(cp.call_args_list[1].args[0],"one\ntwo")
        self.assertEqual(original.read_text("utf8"),copy.read_text("utf8"))
        self.assertIn("## Request status",copy.read_text("utf8"))
        self.assertNotIn(str(original),copy.read_text("utf8"))
        with patch.object(editor,"edit",return_value=str(copy)):
            self.assertIn("exists",v.save_as())

    def test_editor_and_reader_copy_entire_text(self):
        text="line 1\nlast line"
        with patch.object(ui,"copy_system",return_value="Copied") as cp, \
             patch.object(ui,"VT",True),patch.object(sys.stdin,"isatty",return_value=True), \
             patch.object(sys.stdout,"isatty",return_value=True), \
             patch.object(editor,"keyboard",return_value=contextlib.nullcontext(iter(["F8","\x0f"]).__next__)):
            editor.edit("Buffer",text)
            ui.reader("Log",text.splitlines(),iter(["F8","Q"]).__next__)
        self.assertEqual([c.args[0] for c in cp.call_args_list],[text,text])

    def test_native_mouse_and_ctrl_c(self):
        with (patch.dict(ui.os.environ,{'SKILL_MOUSE_CAPTURE':'0'}),
              patch.object(ui,'VT',True),patch.object(ui,'TTY',True),
              patch.object(ui,'copy_system',return_value='Copied') as cp,
              patch.object(sys.stdin,'isatty',return_value=True),
              patch.object(sys.stdout,'isatty',return_value=True),
              patch.object(editor,'keyboard',return_value=contextlib.nullcontext(
                  iter(['HOME','F6','RIGHT','RIGHT','\x03','\x0f']).__next__))):
            ui.reader('Log',['abcd'],iter(['F6','RIGHT','\x03','Q']).__next__)
            self.assertEqual(editor.edit('Buffer','abcd'),'abcd')
            self.assertNotIn('\033[?1002h',self.out.getvalue())
            self.assertEqual([c.args[0] for c in cp.call_args_list],['a','ab'])
            self.assertEqual(ui.text_key(Mock(side_effect=KeyboardInterrupt)),'\x03')

    def test_wrapped_copy(self):
        text = 'first\ncommand --flag\nlast'
        self.assertEqual(ui.selection_text(['first','command',' --flag','last'],(1,0),(2,7),text),'command --flag')

    def test_reader_selection(self):
        drag = [ui.escape_key(s) for s in ('[<0;3;4M','[<32;4;5M','[<0;4;5m')]
        with patch.object(ui,'copy_system',return_value='Copied') as cp:
            ui.reader('Log',['abc','def'],iter([*drag,'F7','Q']).__next__,path=Path('run.log'))
            ui.reader('Reply',['abc','def'],iter(['RIGHT','F6','DOWN','RIGHT','F7','Q']).__next__)
            ui.reader('Reply',['abc'],iter([ui.escape_key('[1;2C'),'F7','Q']).__next__)
        self.assertEqual([c.args[0] for c in cp.call_args_list],['bc\nde','bc\nde','a'])

    def test_editor_drag_and_readonly_selection(self):
        drag = [ui.escape_key(s) for s in ('[<0;8;3M','[<32;10;3M','[<0;10;3m')]
        with (patch.object(ui,'copy_system',return_value='Copied') as cp,
              patch.object(ui,'VT',True),patch.object(sys.stdin,'isatty',return_value=True),
              patch.object(sys.stdout,'isatty',return_value=True),
              patch.object(editor,'keyboard',side_effect=[
                  contextlib.nullcontext(iter([*drag,'F7','\x0f']).__next__),
                  contextlib.nullcontext(iter(['HOME','SHIFT+RIGHT','F7','Q']).__next__)])):
            self.assertEqual(editor.edit('Buffer','abcd'),'abcd')
            buf = editor.Buffer('abcd')
            editor.code_view('Read','sample.py',buf)
            self.assertEqual(buf.text,'abcd')
        self.assertEqual([c.args[0] for c in cp.call_args_list],['bc','a'])

    def test_manual_and_guided_choices(self):
        for mode in ('M','G','B'):
            with (patch.object(ui,'VT',True),patch.object(ui,'menu_key',return_value=mode),
                  patch.object(ui,'reader') as reader,patch('builtins.input',return_value='Option B'),
                  patch.object(editor,'edit',side_effect=['question','Option B',None] if mode=='G' else ['question',None]),
                  patch.object(ai,'run',return_value=('1. Check\n2. Verify','turn')),
                  patch('assistant.handoff',return_value='') as agent):
                ai.conversation('demo',self.root,'issue')
                self.assertEqual(reader.called,mode=='M')
                self.assertEqual(agent.called,mode=='G')
                if mode=='G':
                    self.assertIn('Option B',agent.call_args.args[0])
                    self.assertIn('one step at a time',agent.call_args.kwargs['initial'])

    def test_worker_with_live_view(self):
        worker=self.root/"mock.py"
        worker.write_text("""import json,sys,time
data=json.load(sys.stdin)
with open("events","w") as f:
    for s in ["First ","response."," More ","words."]:
        print(json.dumps(s),file=f,flush=True)
        time.sleep(.1)
print(json.dumps({"reply":"First response. More words."}))
""",encoding="utf8")
        frames=[]
        def poll(*args):
            frames.append(self.view.path.read_text("utf8"))
            return 0
        with patch.object(ai,"__file__",str(worker)),patch.object(self.view,"poll",side_effect=poll), \
             patch.object(editor,"keyboard",return_value=contextlib.nullcontext(lambda:None)):
            result=ai.request(sys.executable,"O","demo","sample-token","Question",stream=True,viewer=self.view)
        self.assertTrue(any("First " in frame for frame in frames))
        self.assertEqual(result,"First response. More words.")
        self.assertNotIn("sample-token",self.view.path.read_text("utf8"))

    def test_header_outside_box(self):
        long_path="/first/"+"longname"*22+"/report.md"
        bar=ui.MenuBar("viewer")
        off=ui.path_header(bar,long_path,40,500)
        self.assertGreater(off,0)
        self.assertIn("report.md",bar.path_header)
        ui.frame("Log",["body"],"status",[],0,1,bar)
        frame=self.out.getvalue()
        self.assertLess(frame.index("report.md"),frame.index("body"))
