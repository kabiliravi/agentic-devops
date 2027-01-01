# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock,patch

import working_tree as tree
import text_editor as ed


class WorkTests(unittest.TestCase):
    def git(self,*args):
        return subprocess.run(['git',*args],cwd=self.root,capture_output=True,text=True,check=True).stdout

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.git('init','-b','main')
        self.git('config','user.name','Local Test')
        self.git('config','user.email','test@example.invalid')
        self.git('config','commit.gpgsign','false')
        url = 'https://github.com/team/demo.git'
        self.git('remote','add','origin',url)
        self.app = Mock(data={'repos':[[url,str(self.root)]]},slug='git-operations')
        self.app.remember.side_effect = self.app.data.__setitem__
        self.app.ask.return_value = 'APPLY'
        self.app.edit.return_value = 'test: selected paths'
        log = patch.object(tree.git.run_history,'record')
        log.start()
        self.addCleanup(log.stop)

    def test_selection(self):
        for name in ('remove','keep','edit'):
            (self.root/name).write_bytes(b'a\n')
        self.git('add','.')
        self.git('commit','-m','base')
        (self.root/'remove').unlink()
        (self.root/'keep').write_bytes(b'other\n')
        self.git('add','keep')
        selected = ['edit','remove','new space.py']
        (self.root/'edit').write_bytes(b'changed\n')
        (self.root/'new space.py').write_bytes(b'new\n')
        self.assertEqual(tree.inventory(self.root),{'edit':' M','keep':'M ','remove':' D','new space.py':'??'})
        tree.operate(self.app,self.root,selected,'D')
        tree.operate(self.app,self.root,selected,'M')
        self.assertEqual(self.git('diff','--cached','--name-only').strip(),'keep')
        self.assertEqual(set(self.git('diff','HEAD~','HEAD','--name-only').splitlines()),set(selected))

    def test_lossless_save_and_conflict(self):
        f = self.root/'test.py'
        raw = b'\xef\xbb\xbfif True:\r\n    pass\r\n'
        f.write_bytes(raw)
        text,encode = tree.decode(raw)
        tree.save(self.root,f.name,raw,encode(text.replace('True','False')))
        self.assertEqual(f.read_bytes(),raw.replace(b'True',b'False'))
        with self.assertRaises(ValueError):
            tree.save(self.root,f.name,raw,b'')
        with self.assertRaises(ValueError):
            tree.checked(self.root,'../test.py')
        with self.assertRaises(ValueError):
            tree.decode(b'abc\x00')

    def test_readonly(self):
        buf = ed.Buffer('def main():')
        buf.readonly = buf.editable = buf.git = True
        buf.working = False
        self.assertEqual(ed.code_key(buf,'x'),'')
        self.assertEqual(ed.code_key(buf,('PASTE','more')),'')
        ed.code_key(buf,'e')
        self.assertFalse(buf.readonly)
        ed.code_key(buf,'\r')
        self.assertEqual(buf.text,'def main():\n    ')
        self.assertEqual(ed.language('test.py'),'Python')
        self.assertEqual(ed.language('.gitattributes'),'Git attributes')
        self.assertEqual(ed.colors('def main():','Python')[0],'95')

    def test_review_race(self):
        f = self.root/'demo.py'
        f.write_bytes(b'initial\n')
        self.git('add',f.name)
        def change(prompt):
            f.write_bytes(b'external\n')
            return 'APPLY'
        self.app.ask.side_effect = change
        with self.assertRaisesRegex(ValueError,'since review'):
            tree.operate(self.app,self.root,[f.name],'M')
        self.assertEqual(self.git('show',':demo.py'),'initial\n')

    def test_real_editor_loop(self):
        from contextlib import nullcontext
        import sys
        import io
        self.app.ask.return_value = 'Y'
        keys = iter(['z','e','END','!','\x13','q'])
        f = self.root/'demo.py'
        f.write_bytes(b'# demo\n')
        output = io.StringIO()
        output.isatty = lambda: True
        with patch.object(tree.console,'VT',True), patch.object(tree.console,'preferences',return_value={}), \
                patch.object(ed,'keyboard',side_effect=lambda:nullcontext(lambda:next(keys))), \
                patch.object(sys.stdin,'isatty',return_value=True), patch('sys.stdout',output):
            tree.open_file(self.app,self.root,f.name,set())
        self.assertEqual(f.read_bytes(),b'# demo!\n')
        self.assertIn('READ ONLY | Python',output.getvalue())
        self.assertIn('EDIT | Python',output.getvalue())
        self.assertIn('\x1b[90m',output.getvalue())

    def test_unstage_preserves_work(self):
        file = self.root/'one.py'
        file.write_bytes(b'x = 1\n')
        self.git('add',file.name)
        self.git('commit','-m','base')
        file.write_bytes(b'x = 2\n')
        tree.operate(self.app,self.root,[file.name],'D')
        tree.operate(self.app,self.root,[file.name],'U')
        self.assertEqual(tree.inventory(self.root)[file.name],' M')
        self.assertEqual(file.read_bytes(),b'x = 2\n')

    def test_select_from_editor(self):
        for name in ('a','b','c'):
            (self.root/name).write_bytes(b'new\n')
        marks = set()
        with patch.object(tree.console,'key',side_effect=[' ','DOWN','DOWN',' ','ENTER']):
            tree.browse(self.app,str(self.root),marks,selecting=True)
        self.assertEqual(marks,{'a','c'})

    def test_new_in_subfolder(self):
        scripts = self.root/'scripts'
        scripts.mkdir()
        (scripts/'old.py').write_text('old')
        self.app.ask.side_effect = ['new file.py','y']
        with patch.object(tree.console,'VT',False), patch.object(tree.console,'key',side_effect=['ENTER','N','Q']), \
                patch('builtins.input',side_effect=['print(42)','.','Q']):
            tree.browse(self.app,str(self.root))
        self.assertEqual((scripts/'new file.py').read_bytes(),b'print(42)')
        self.assertEqual(tree.inventory(self.root)['scripts/new file.py'],'??')

    def test_new_editor_cancel_or_save_empty(self):
        from contextlib import nullcontext
        import io
        import sys
        output = io.StringIO()
        output.isatty = lambda: True
        self.app.ask.return_value = 'yes'
        keys = iter(['x','\x18','y','\r','\x13','q'])
        with patch.object(tree.console,'VT',True), patch.object(tree.console,'preferences',return_value={}), \
                patch.object(ed,'keyboard',side_effect=lambda:nullcontext(lambda:next(keys))), \
                patch.object(sys.stdin,'isatty',return_value=True), patch('sys.stdout',output):
            tree.open_file(self.app,self.root,'draft.py',set(),new=True)
            self.assertFalse((self.root/'draft.py').exists())
            tree.open_file(self.app,self.root,'empty.py',set(),new=True)
        self.assertEqual((self.root/'empty.py').read_bytes(),b'')
        self.assertIn('EDIT | Python | [New file]',output.getvalue())

    def test_new_never_replaces_existing_files(self):
        tree.new_path(self.root,'','demo.py')
        (self.root/'demo.py').write_bytes(b'original')
        with self.assertRaises(ValueError):
            tree.create_file(self.root,'demo.py',b'other')
        self.assertEqual((self.root/'demo.py').read_bytes(),b'original')
        for leaf in ('../test','sub/test','.git','CON','x:stream','file.'):
            with self.assertRaises(ValueError):
                tree.new_path(self.root,'',leaf)

    def test_save_confirmation_and_focus(self):
        import io
        f = self.root/'demo.py'
        f.write_bytes(b'before')
        (self.root/'aaa').write_bytes(b'other')
        self.app.ask.side_effect = ['demo','n','y']
        def draft(title,name,buf,**kwargs):
            self.assertEqual(f.read_bytes(),b'before')
            if buf.text=='before':
                buf.insert('edited ')
            else:
                self.assertEqual(buf.text,'edited before')
            return 'SAVE'
        output = io.StringIO()
        with patch.object(tree.console,'VT',False), patch.object(tree.console,'preferences',return_value={}), \
                patch.object(tree.console,'key',side_effect=['/','ENTER','Q']), \
                patch.object(ed,'code_view',side_effect=draft) as view, patch('sys.stdout',output):
            tree.browse(self.app,str(self.root))
        self.assertEqual(view.call_count,2)
        self.assertEqual(f.read_bytes(),b'edited before')
        self.assertIn('>[ ] Unstaged ??  demo.py',output.getvalue())

    def test_folder_shortcuts_and_preview(self):
        (self.root/'sub').mkdir()
        for name in ('other','sub/a','sub/b'):
            (self.root/name).write_bytes(b'old')
        self.git('add','.')
        self.git('commit','-m','base')
        for name in ('other','sub/a','sub/b'):
            (self.root/name).write_bytes(b'new')
        with patch.object(tree.console,'VT',False), patch.object(tree.console,'preferences',return_value={}), \
                patch.object(tree.console,'key',side_effect=['S','Q']):
            tree.browse(self.app,str(self.root))
        self.assertEqual(self.git('diff','--cached','--name-only').splitlines(),['sub/a','sub/b'])
        with patch.object(tree.console,'VT',False), patch('builtins.input',side_effect=['U','Q']):
            tree.open_file(self.app,self.root,'sub/b',{'other'})
        self.assertEqual(self.git('diff','--cached','--name-only').strip(),'sub/a')
        tree.quick_action(self.app,self.root,'sub/',set(),'U')
        self.assertEqual(self.git('diff','--cached','--name-only'),'')
        self.assertEqual((self.root/'sub/a').read_bytes(),b'new')

    def test_f10_and_editor_keys(self):
        with patch.object(tree.console,'preferences',return_value={}), patch('builtins.print'):
            keys = iter(['G','DOWN','ENTER'])
            self.assertEqual(tree.browser_bar().dispatch('F10',lambda:next(keys)),'U')
        buf = ed.Buffer()
        buf.working = False
        buf.git = buf.readonly = True
        for key,action in [('s','STAGE'),('u','UNSTAGE'),('v','DIFF')]:
            self.assertEqual(ed.code_key(buf,key),'leave')
            self.assertEqual(buf.action,action)
        buf.readonly = False
        self.assertEqual(ed.code_key(buf,'s'),'s')

    def test_initial_unstage(self):
        f = self.root/'initial.txt'
        f.write_bytes(b'first')
        self.git('add',f.name)
        tree.operate(self.app,self.root,[f.name],'U')
        self.assertEqual(tree.inventory(self.root)[f.name],'??')
        self.assertEqual(f.read_bytes(),b'first')

    def test_review_then_stage_marked_file(self):
        (self.root/'test.txt').write_text('new')
        (self.root/'other').write_text('keep')
        self.app.data['pending'] = ['push',*self.app.data['repos'][0]]
        self.app.ask.side_effect = ['', 'REVIEWED', 'APPLY']
        message = tree.quick_action(self.app,self.root,'other',{'test.txt'},'D')
        self.assertIn('retained',message)
        self.assertEqual(tree.inventory(self.root)['test.txt'],'??')
        self.assertTrue(self.app.data['pending'])
        message = tree.quick_action(self.app,self.root,'other',{'test.txt'},'D')
        self.assertEqual(message,'STAGE | SUCCESS | Z latest log')
        self.assertFalse(self.app.data['pending'])
        self.assertEqual(tree.inventory(self.root),{'test.txt':'A ','other':'??'})

    def test_browser_pending_and_legend(self):
        import io
        (self.root/'test.txt').write_text('new')
        self.app.data['pending'] = ['commit',*self.app.data['repos'][0]]
        self.app.ask.side_effect = ['REVIEWED','APPLY','APPLY']
        output = io.StringIO()
        with patch.object(tree.console,'VT',False), patch.object(tree.console,'preferences',return_value={}), \
                patch.object(tree.console,'size',return_value=(150,10)), \
                patch.object(tree.console,'key',side_effect=[' ','Q','S','U','X']), patch('sys.stdout',output):
            tree.browse(self.app,str(self.root))
        text = output.getvalue()
        self.assertIn('[x] Staged   A   test.txt',text)
        self.assertIn('Q Review pending',text)
        self.assertIn('UNSTAGE | SUCCESS',text)
        self.assertEqual(text.count('?? untracked'),5)
        self.assertIn('Modified (local)',text)
        self.assertIn('Last Git author',text)
        self.assertIn('File owner',text)
        self.assertEqual(tree.inventory(self.root)['test.txt'],'??')

    def test_file_details(self):
        f = self.root/'notes.md'
        f.write_text('hello')
        info = tree.Details(self.root)
        info.refresh()
        self.assertEqual(info.rows([f.name])[f.name][2],'-')
        self.git('add',f.name)
        self.git('commit','-m','save')
        info.refresh()
        stamp,owner,author = info.rows([f.name])[f.name]
        self.assertEqual(author,'Local Test')
        self.assertEqual(len(stamp),19)
        self.assertTrue(owner)
        f.unlink()
        self.assertEqual(info.rows([f.name])[f.name],('-','-','Local Test'))

    def test_inline_index_prompts_without_screen_clears(self):
        import io
        import re
        (self.root/'test.txt').write_bytes(b'new')
        (self.root/'zzz').write_bytes(b'zzz')
        self.app.data['pending'] = ['commit',*self.app.data['repos'][0]]
        output = io.StringIO()
        keys = [' ',' ',' ','S','PGUP','PGDN','r','TAB','ENTER',
                'y','U','BACK','U','Y','X']
        with patch.object(tree.console,'VT',True), patch.object(tree.console,'preferences',return_value={}), \
                patch.object(tree.console,'size',return_value=(150,14)), \
                patch.object(tree.console,'key',side_effect=keys), patch('sys.stdout',output):
            tree.browse(self.app,str(self.root))
        text = output.getvalue()
        self.assertEqual(text.count('\x1b[?1049h'),1)
        self.assertEqual(text.count('\x1b[?1049l'),1)
        self.assertNotIn('\x1b[2J',text)
        self.assertEqual(text.count('XY  File / folder'),1)
        self.assertLess(text.index('Last Git author'),text.index('File owner'))
        self.assertIn('[x] Staged   A   test.txt',text)
        self.assertIn('UNSTAGE | SUCCESS',text)
        self.assertIn('Type REVIEWED',text)
        prompts = re.findall(r'\x1b\[(\d+);1H(?:Stage|Unstage) selected',text)
        self.assertTrue(prompts)
        self.assertEqual(set(prompts),{'19'})
        self.assertEqual(tree.inventory(self.root),{'test.txt':'??','zzz':'??'})
        self.assertFalse(self.app.data['pending'])
        self.assertEqual(self.app.ask('restored'),'APPLY')

    def test_browser_commit_pull_push_and_status(self):
        import io
        with tempfile.TemporaryDirectory() as tmp:
            remote = Path(tmp).resolve()/'receiver.git'
            self.git('init','--bare','-b','main',str(remote))
            self.git('remote','set-url','origin',str(remote))
            (self.root/'a').write_bytes(b'first\n')
            (self.root/'b').write_bytes(b'second\n')
            self.git('add','a','b')
            real_call = tree.git.call
            def local_transport(args,folder=None,**kwargs):
                if any(op in args for op in ('pull','push','ls-remote')):
                    self.assertEqual(self.git('remote','get-url','origin').strip(),str(remote))
                    return subprocess.run(args,cwd=folder,capture_output=True,text=True,timeout=20)
                return real_call(args,folder,**kwargs)
            output = io.StringIO()
            with patch.object(tree.console,'VT',False), patch.object(tree.console,'preferences',return_value={}), \
                    patch.object(tree.git,'origin',return_value=self.app.data['repos'][0][0]), \
                    patch.object(tree.git,'call',side_effect=local_transport), \
                    patch.object(tree.console,'key',side_effect=[' ','M','L','A','T','P','L','X']),patch('sys.stdout',output):
                tree.browse(self.app,str(self.root))
            self.assertEqual(self.git('show','--format=','--name-only','HEAD~').strip(),'a')
            self.assertEqual(self.git('show','--format=','--name-only','HEAD').strip(),'b')
            self.assertEqual(self.git('rev-parse','HEAD'),self.git('--git-dir',str(remote),'rev-parse','main'))
            for label in ('M Commit','L Pull','P Push','Git status','Pull requires a clean worktree',
                          'PUSH | SUCCESS','PULL | SUCCESS'):
                self.assertIn(label,output.getvalue())

    def test_browser_extra_git_routes(self):
        with patch.object(tree.console,'VT',False), patch.object(tree.console,'preferences',return_value={}), \
                patch.object(tree.console,'key',side_effect=['E','J','O','X']), patch.object(tree.git,'dispatch') as dispatch:
            tree.browse(self.app,str(self.root))
        self.assertEqual([item.args[1] for item in dispatch.call_args_list],['E','J','O'])

    def test_tree_and_bulk_selection(self):
        import io
        nested = self.root/'app'/'sub'
        nested.mkdir(parents=True)
        for name in ('clean','app/change','app/sub/gone'):
            (self.root/name).write_text('old')
        self.git('add','.')
        self.git('commit','-m','base')
        (nested/'gone').unlink()
        (nested/'new').write_text('new')
        (self.root/'app/change').write_text('modified')
        (self.root/'added').write_text('staged')
        self.git('add','added')
        def browse(keys):
            marked = set()
            output = io.StringIO()
            with patch.object(tree.console,'VT',False), patch.object(tree.console,'preferences',return_value={}), \
                    patch.object(tree.console,'size',return_value=(140,10)), \
                    patch.object(tree.console,'key',side_effect=keys+['X']), patch('sys.stdout',output):
                tree.browse(self.app,str(self.root),marked)
            return marked,output.getvalue()
        paths = {'app/change','app/sub/new','app/sub/gone','added'}
        self.assertEqual(browse(['+'])[0],paths|{'clean'})
        self.assertEqual(browse(['+','-'])[0],set())
        self.assertEqual(browse(['ENTER','+'])[0],paths-{'added'})
        marks,display = browse(['C','+'])
        self.assertEqual(marks,paths)
        for label in ('[-] app/','  [-] sub/',' D      gone','??      new',' M    change','A   added'):
            self.assertIn(label,display)
        self.assertEqual(browse(['C','ENTER','+','-'])[0],set())
        self.app.ask.return_value = 'sub'
        self.assertEqual(browse(['C','/','+'])[0],{'app/sub/gone','app/sub/new'})
        self.app.ask.return_value = 'APPLY'
        browse(['+','S','U','S','M'])
        self.assertEqual(set(self.git('diff','HEAD~','HEAD','--name-only').splitlines()),paths)

    def test_fetch_preview_and_fast_forward(self):
        with tempfile.TemporaryDirectory() as tmp:
            remote = Path(tmp).resolve()/'receiver.git'
            self.git('init','--bare','-b','main',str(remote))
            self.git('remote','set-url','origin',str(remote))
            self.git('commit','--allow-empty','-m','start')
            self.git('switch','-c','producer')
            self.git('commit','--allow-empty','-m','incoming')
            expected = self.git('rev-parse','HEAD')
            self.git('push',str(remote),'HEAD:refs/heads/main')
            self.git('switch','main')
            real_call = tree.git.call
            def local_fetch(args,folder=None,**kwargs):
                if 'fetch' in args:
                    self.assertEqual(self.git('remote','get-url','origin').strip(),str(remote))
                    return subprocess.run(args,cwd=folder,capture_output=True,text=True,timeout=20)
                return real_call(args,folder,**kwargs)
            with patch.object(tree.git,'origin',return_value=self.app.data['repos'][0][0]), \
                    patch.object(tree.git,'call',side_effect=local_fetch), patch.object(tree.console,'show_help') as help_view:
                def action(key):
                    tree.operate(self.app,self.root,[],key)
                action('F')
                self.assertNotEqual(self.git('rev-parse','HEAD'),expected)
                action('I')
                action('K')
                self.assertIn('incoming',help_view.call_args.args[1])
                dirty = self.root/'local'
                dirty.touch()
                with self.assertRaisesRegex(ValueError,'clean checkout'):
                    action('Y')
                dirty.unlink()
                action('Y')
                self.assertEqual(self.git('rev-parse','HEAD'),expected)

    def inline_session(self,keys):
        import io
        output = io.StringIO()
        with patch.object(tree.console,'VT',True), patch.object(tree.console,'preferences',return_value={}), \
                patch.object(tree.console,'size',return_value=(150,18)), \
                patch.object(tree.console,'key',side_effect=keys),patch('sys.stdout',output):
            tree.browse(self.app,str(self.root))
        text = output.getvalue()
        self.assertEqual(text.count('\x1b[?1049h'),1)
        self.assertEqual(text.count('\x1b[?1049l'),1)
        self.assertNotIn('\x1b[2J',text)
        return text

    def test_delete_review_and_stage(self):
        path = self.root/'tracked'
        path.write_bytes(b'base\n')
        self.git('add','.')
        self.git('commit','-m','base')
        self.inline_session(['DEL','ENTER','X'])
        self.assertTrue(path.exists())
        path.write_bytes(b'edit\n')
        extra = self.root/'extra'
        extra.write_bytes(b'new')
        text = self.inline_session(['C','+','DEL','y','X'])
        self.assertIn('Permanently delete 2',text)
        self.assertFalse(extra.exists())
        self.assertEqual(tree.inventory(self.root),{'tracked':' D'})
        self.inline_session(['C',' ','S','Y','X'])
        self.assertEqual(tree.inventory(self.root),{'tracked':'D '})

    def test_delete_rechecks_file_after_confirmation(self):
        path = self.root/'new'
        path.write_bytes(b'old')
        def change(*args,**kwargs):
            path.write_bytes(b'changed after review')
            return 'APPLY'
        self.app.ask.side_effect = change
        with patch.object(tree.console,'VT',True):
            result = tree.delete_files(self.app,self.root,{'new'})
        self.assertIn('Selection changed',result)
        self.assertTrue(path.exists())

    def test_parent_row_only_in_subfolders(self):
        folder = self.root/'scripts'/'nested'
        folder.mkdir(parents=True)
        (folder/'file').write_text('keep')
        self.assertNotIn('(Parent folder)',self.inline_session(['X']))
        with patch.object(tree,'delete_files') as delete:
            text = self.inline_session(['ENTER','DOWN','ENTER','SPACE','DEL','ENTER','ENTER','X'])
        delete.assert_not_called()
        self.assertIn('..  (Parent folder)',text)
        self.assertIn('scripts/nested/',text)
        self.assertNotIn('1 marked',text)
        self.assertGreater(text.rfind(' /  | 0 marked'),text.rfind('scripts/ | 0 marked'))

    def test_browser_sign_in_without_changes(self):
        url = 'https://bitbucket.org/team/demo.git'
        self.git('remote','set-url','origin',url)
        self.app.data['repos'][0][0] = url
        with (patch('provider_access.menu',return_value=None) as menu,
              patch.object(tree.console,'VT',False),
              patch.object(tree.console,'preferences',return_value={}),
              patch.object(tree.console,'key',side_effect=['C','D','X'])):
            tree.browse(self.app,str(self.root))
        menu.assert_called_once_with(self.app,'Bitbucket',url,str(self.root))

    def test_changes_confirmation_and_whitespace(self):
        (self.root/'new').write_bytes(b'trailing  \n')
        text = self.inline_session(['C','+','S','ENTER','S','n','X'])
        self.assertIn('Stage selected changes? [y/N]',text)
        self.assertEqual(tree.inventory(self.root)['new'],'??')
        text = self.inline_session(['C','+','S','Y','M','ENTER','X'])
        self.assertIn('new:1: trailing whitespace.',text)
        self.assertNotIn('+trailing',text)
        self.assertIn('COMMIT | CANCELLED',text)
        self.assertEqual(tree.inventory(self.root)['new'],'A ')
        text = self.inline_session(['C','+','M','y',*'Keep spacing','ENTER','Y','X'])
        self.assertIn('COMMIT | SUCCESS',text)
        self.assertEqual(self.git('show','HEAD:new'),'trailing  \n')

    def test_checking_is_independent_of_staging(self):
        path = self.root/'DEPLOYMENT.md'
        path.write_bytes(b'old\n')
        self.git('add','.')
        self.git('commit','-m','base')
        path.write_bytes(b'new\n')
        text = self.inline_session([' ','M','S','y','X'])
        self.assertIn('Checked files are unstaged',text)
        self.assertIn('[x] Unstaged  M  DEPLOYMENT.md',text)
        self.assertIn('[x] Staged   M   DEPLOYMENT.md',text)
        path.write_bytes(b'later\n')
        self.assertIn('Partial  MM  DEPLOYMENT.md',self.inline_session(['C','X']))
        self.assertEqual(self.git('show',':DEPLOYMENT.md').strip(),'new')

    def test_mixed_selection_and_manual_comment(self):
        (self.root/'DEPLOYMENT.md').write_bytes(b'old\n')
        self.git('add','.')
        self.git('commit','-m','base')
        (self.root/'DEPLOYMENT.md').write_bytes(b'new\n')
        (self.root/'test.txt').write_bytes(b'test\n')
        self.git('add','test.txt')
        out = self.inline_session(['+','M',*'test: Add case','TAB',*'Reason for test','ENTER','Y','X'])
        self.assertIn('1 included | 1 skipped',out)
        self.assertIn('Unstaged  DEPLOYMENT.md',out)
        self.assertIn('Commit message',out)
        self.assertIn('Comment (optional)',out)
        self.assertEqual(self.git('log','-1','--format=%B').strip(),'test: Add case\n\nReason for test')
        self.assertEqual(tree.inventory(self.root)['DEPLOYMENT.md'],' M')
        self.inline_session(['+','S','y','M',*'docs: explain','ENTER','Y','X'])
        self.assertFalse(self.git('status','--porcelain'))

    def test_inline_ai_draft_selected_and_editable(self):
        import skill_ai
        (self.root/'a').write_text('example\npassword=private_value\n')
        (self.root/'b').write_text('outside_selection')
        self.git('add','a','b')
        with patch.object(skill_ai,'run',return_value='Add example\n\nDetails') as ai:
            self.inline_session([' ','M',*'/ai','ENTER','!','TAB','!','ENTER','Y','X'])
        patch_text = ai.call_args.kwargs['composition'][1]
        self.assertIn('example',patch_text)
        self.assertNotIn('private_value',patch_text)
        self.assertNotIn('outside_selection',patch_text)
        self.assertEqual(self.git('log','-1','--format=%B').strip(),'Add example!\n\nDetails!')
        self.assertEqual(self.git('diff','--cached','--name-only').strip(),'b')

    def test_inline_all_staged_push_pull(self):
        with tempfile.TemporaryDirectory() as tmp:
            remote = Path(tmp).resolve()/'receiver.git'
            self.git('init','--bare','-b','main',str(remote))
            self.git('remote','set-url','origin',str(remote))
            (self.root/'demo').write_bytes(b'first\n')
            self.git('add','demo')
            real_call = tree.git.call
            def local_transport(args,folder=None,**kwargs):
                if any(op in args for op in ('pull','push','ls-remote')):
                    self.assertEqual(self.git('remote','get-url','origin').strip(),str(remote))
                    return subprocess.run(args,cwd=folder,capture_output=True,text=True,timeout=20)
                return real_call(args,folder,**kwargs)
            with patch.object(tree.git,'origin',return_value=self.app.data['repos'][0][0]), \
                    patch.object(tree.git,'call',side_effect=local_transport):
                out = self.inline_session(['A',*'Initial','ENTER','Y',
                    'P','TAB','ENTER','L',*'APPLY','ENTER','X'])
            self.assertIn('PUSH | SUCCESS',out)
            self.assertIn('PULL | SUCCESS',out)
            self.assertEqual(self.git('rev-parse','HEAD'),self.git('--git-dir',str(remote),'rev-parse','main'))

    def test_commit_empty_selection_and_logs(self):
        (self.root/'note').write_text('ready')
        self.git('add','note')
        with patch.object(tree.git.run_history,'browse',return_value='No Git run logs yet.') as logs:
            text = self.inline_session(['M','Z','LOG','X'])
        self.assertIn('Nothing checked',text)
        self.assertEqual([c.kwargs['latest'] for c in logs.call_args_list],[True,False])
        self.assertEqual(self.git('diff','--cached','--name-only').strip(),'note')

    def test_commit_cancel_reasons(self):
        (self.root/'note').write_text('ready')
        self.git('add','note')
        text = self.inline_session([' ','M','ENTER','BACK','M',*'draft','ENTER','ENTER','N','X'])
        self.assertIn('Type a commit message first',text)
        self.assertIn('Left the commit message form',text)
        self.assertIn('Commit declined at final review',text)
        self.assertIn('Z latest log',text)
        self.assertEqual(self.git('diff','--cached','--name-only').strip(),'note')

    def test_boxed_ai_draft_command_and_multiline_comment(self):
        import skill_ai
        (self.root/'test.txt').write_bytes(b'new first\nsecond\n')
        self.git('add','test.txt')
        with patch.object(skill_ai,'run',return_value='Add sample input\n\nFirst line\nSecond line') as ai:
            out = self.inline_session([' ','M',*'/ai draft','ENTER','TAB','\x0e',*'Extra','ENTER','Y','X'])
        self.assertIn('+ COMMIT | 1 included',out)
        self.assertIn('+ Commit message ',out)
        self.assertIn('+ Comment (optional)',out)
        self.assertIn('F4 AI draft',out)
        self.assertIn('+2 -0  test.txt',out)
        self.assertIn('new first',ai.call_args.kwargs['composition'][1])
        self.assertEqual(self.git('log','-1','--format=%B').strip(),
                         'Add sample input\n\nFirst line\nSecond line\nExtra')

    def test_f4_cancel_and_draft_in_comment(self):
        import skill_ai
        (self.root/'note').write_bytes(b'hello\n')
        self.git('add','note')
        with patch.object(skill_ai,'run',side_effect=[None,'Describe note\n\nNew note']) as ai:
            out = self.inline_session([' ','M',*'Manual','F4','TAB',*'/ai draft','ENTER','ENTER','Y','X'])
        self.assertEqual(ai.call_count,2)
        self.assertIn('AI unavailable or cancelled',out)
        self.assertEqual(self.git('log','-1','--format=%B').strip(),'Describe note\n\nNew note')

    def test_guided_commit_preview_sends_only_on_s(self):
        import io
        import skill_ai
        profile = dict(provider='O',model='example',resource='',login='token')
        (self.root/'test.txt').write_bytes(b'This is a test file')
        self.git('add','test.txt')
        with patch.object(skill_ai,'active_profile',return_value=profile), \
                patch.object(skill_ai,'remember'),patch.object(skill_ai,'interpreter',return_value='stub'), \
                patch.object(skill_ai,'_sessions',{('O',''):('OpenAI','fake-key')}), \
                patch.object(skill_ai,'request',return_value='Add test fixture') as send, \
                patch.object(tree.console,'VT',True),patch.object(tree.console,'preferences',return_value={}), \
                patch.object(tree.console,'size',return_value=(150,22)), \
                patch.object(tree.console,'key',side_effect=[' ','M','F4','Q','F4','E','F4','BACK','F4','S','ENTER','N','X']), \
                patch.object(tree.console,'menu_key',side_effect=AssertionError('Unexpected second approval menu')), \
                patch('sys.stdout',new_callable=io.StringIO) as output:
            tree.browse(self.app,str(self.root))
        send.assert_called_once()
        self.assertIn('This is a test file',send.call_args.args[4])
        self.assertNotIn('Press S to send',send.call_args.args[4])
        self.assertIn('S Send for draft',output.getvalue())
        self.assertIn('Generating your commit message',output.getvalue())
        self.assertIn('Add test fixture',output.getvalue())
        self.assertEqual(self.git('diff','--cached','--name-only').strip(),'test.txt')
