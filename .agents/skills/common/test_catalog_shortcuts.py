"""Offline tests for provider metadata, terminal menus and nonsecret preferences."""
import asyncio
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch
from urllib.error import HTTPError
import skill_ai as ai
import skill_ui as ui
import text_editor as editor


class Access(unittest.TestCase):
    def setUp(self):
        self.out=self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def test_rejected_before_selection(self):
        with patch('urllib.request.build_opener') as opener, patch('builtins.input') as ask:
            opener.return_value.open.side_effect=HTTPError('https://example.invalid',401,'fixture',{},None)
            self.assertIsNone(ai.choose_model('O','','private-fixture',None))
            ask.assert_not_called()
            self.assertIn('401',self.out.getvalue())
            self.assertNotIn('private-fixture',self.out.getvalue())

    def test_auth_first_and_pages(self):
        for code,page,next_key in [('C',dict(has_more=True,last_id='x/y'),'after_id'),
                                   ('G',dict(nextPageToken='x/y'),'pageToken')]:
            with patch.object(ai,'catalog_get',side_effect=[dict(({'data':[{'id':'b'}]} if code=='C' else {'models':[{'name':'models/b'}]}),**page),
                    {'data':[{'id':'a'}]} if code=='C' else {'models':[{'name':'models/a'}]}]) as get:
                self.assertEqual([r['id'] for r in ai.discover(code,'','fixture')],['b','a'])
                self.assertIn(next_key+'=x%2Fy',get.call_args.args[0])
                self.assertNotIn('fixture',get.call_args.args[0])

    def test_endpoint_matrix(self):
        for code in 'ZFVLTMOCGQA':
            with patch.object(ai,'catalog_get',return_value={'data':[{'id':'one'}]}) as get:
                self.assertEqual(ai.discover(code,'11434' if code=='L' else 'resource','fixture')[0]['id'],'one')
                url,headers=get.call_args.args
                self.assertNotIn('fixture',url)
                self.assertIn('fixture',str(headers))
                self.assertTrue(url.startswith('https://' if code!='L' else 'http://127.0.0.1:'))

    def test_sdk_denial_prevents_listing(self):
        client=AsyncMock()
        client.get_auth_status.return_value=Mock(isAuthenticated=False)
        module=Mock()
        module.CopilotClient.return_value=client
        with patch.dict(sys.modules,{'copilot':module}),self.assertRaises(PermissionError):
            asyncio.run(ai.copilot_catalog('fixture'))
        client.list_models.assert_not_called()
        client.stop.assert_awaited_once()

    def test_recommendations(self):
        self.assertEqual(ai.suggest({'image-mini':{},'gpt-5':{},'gpt-5-mini':{}}),'gpt-5-mini')
        self.assertEqual(ai.suggest({'gpt-5-mini':{'rate':1},'gpt-5':{'rate':0}}),'gpt-5')
        self.assertFalse(ai.suggest({'unknown':{},'embedding':{}}))

    def test_no_token_or_prompt_leak(self):
        with patch.object(ai,'discover',return_value=[dict(id='gpt-5-mini'),dict(id='gpt-5')]),patch(
                'builtins.input',return_value=''),patch.object(ai,'request') as request:
            self.assertEqual(ai.choose_model('O','','private-fixture',None),('gpt-5-mini',True))
            self.assertNotIn('private-fixture',self.out.getvalue())
            request.assert_not_called()


class Keyboard(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.path=Path(self.enterContext(tempfile.TemporaryDirectory()))/'config'/'shortcuts.json'
        self.enterContext(patch.object(ui,'shortcut_file',return_value=self.path))

    def test_terminal_codes(self):
        self.assertEqual(ui.escape_key('[21~'),'F10')
        self.assertEqual(ui.escape_key('OS'),'F4')
        self.assertEqual(ui.escape_key('h'),'ALT+H')
        self.assertEqual(ui.win_key(chr(68)),'F10')
        self.assertEqual(ui.win_key(chr(35)),'ALT+H')

    def test_dropdown_restores_clean_frame(self):
        for scope in ("editor","logs","viewer","picker"):
            bar=ui.MenuBar(scope)
            bar.background="original document and selection"
            stream=io.StringIO()
            with contextlib.redirect_stdout(stream):
                result=bar.dispatch("F10",iter(["RIGHT","LEFT","ESC"]).__next__)
            self.assertEqual(result,"")
            self.assertEqual(stream.getvalue().count(bar.background),4)
            self.assertIn(bar.background,stream.getvalue()[-50:])

    def test_menu_actions(self):
        for scope,trigger,keys,expected in [
                ('editor','F4',[],'\x05'),('editor','ALT+A',['\r'],'\x05'),
                ('editor','F10',['RIGHT','DOWN','ENTER'],'\x12'),
                ('logs','ALT+F',['ENTER'],'F'),('viewer','\x1d',['S','ENTER'],'/'),
                ('picker','ALT+S',['DOWN','ENTER'],'C')]:
            self.assertEqual(ui.MenuBar(scope).dispatch(trigger,iter(keys).__next__),expected)

    def test_custom_and_reset(self):
        bar=ui.MenuBar('editor')
        bar.dispatch('ALT+H',iter(['DOWN','ENTER','ENTER','DOWN','ENTER',' ']).__next__)
        config=json.loads(self.path.read_text())
        self.assertEqual(list(config['editor']),['Accept'])
        new=ui.MenuBar('editor')
        self.assertEqual(new.dispatch(config['editor']['Accept'],None),'\x0f')
        self.assertEqual(new.dispatch('\x0f',None),'')
        new.dispatch('ALT+H',iter(['UP','ENTER','DOWN','ENTER',' ']).__next__)
        self.assertEqual(ui.MenuBar('editor').custom,{})

    def test_reserved_duplicates_and_invalid_file(self):
        for change in [{'Back':'ALT+H'},{'Back':'F10'},{'Back':'F1','Next':'F1'},{'token':'fixture'}]:
            with self.assertRaises(ValueError):
                ui.save_shortcuts('viewer',change)
        self.path.parent.mkdir()
        self.path.write_text('{broken')
        self.assertEqual(ui.MenuBar('logs').custom,{})

    def test_editor_reopens_after_assistance(self):
        keys=iter(['a','F4','b','\x0f'])
        with patch.object(ui,'VT',True),patch('sys.stdin.isatty',return_value=True),patch(
                'sys.stdout.isatty',return_value=True),patch.object(editor,'keyboard',side_effect=lambda:
                contextlib.nullcontext(keys.__next__)),patch.object(editor,'assist') as assist:
            self.assertEqual(editor.edit('Title'),'ab')
            assist.assert_called_once()

    def test_viewer_back(self):
        for islog in (False,True):
            keys=iter(['ALT+F']+(['DOWN','DOWN'] if islog else [])+['ENTER'])
            self.assertIsNone(ui.reader('Title',['row'],keys.__next__,islog))


if __name__=='__main__':
    unittest.main()
