# SPDX-License-Identifier: GPL-3.0-only
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import repository_history as history


class RepositoryHistoryTests(unittest.TestCase):
    def test_import_select_remove_and_restart(self):
        with TemporaryDirectory() as tmp, patch.object(Path,'home',return_value=Path(tmp)), \
                patch.object(history,'workspace',return_value=Path(tmp).resolve()):
            root = Path(tmp).resolve()
            url = 'git@ssh.bitbucket.org:team/demo.git'
            for folder,origin in [('demo',url),('nested/other','https://github.com/team/other'),
                                  ('unsafe','https://token@example.org/team/repo')]:
                subprocess.run(['git','init','-q',str(root/folder)],check=True)
                subprocess.run(['git','remote','add','origin',origin],cwd=root/folder,check=True)
            app = history.console.Defaults('git-operations')
            history.git.remember(app,'https://gitlab.com/team/repo')
            history.initial_import(app)
            self.assertEqual(history.entries(app,local=True),[('Bitbucket',str(root/'demo'),url)])
            with patch.object(history.console,'key',return_value='ENTER'):
                self.assertEqual(history.grid(app,'Bitbucket',True),'Bitbucket')
            app.ask = Mock(side_effect=[str(root),'IMPORT','REMOVE','cancel'])
            with patch.object(history.console,'key',side_effect=['R','D','C','B']), self.assertRaises(history.Jump):
                history.grid(app)
            app = history.console.Defaults('git-operations')
            history.initial_import(app)
            self.assertEqual([r[0] for r in history.entries(app)],['GitLab','GitHub'])
            app.ask = Mock(return_value='CLEAR')
            with patch.object(history.console,'key',side_effect=['C','B']), self.assertRaises(history.Jump):
                history.grid(app,'GitHub')
            app = history.console.Defaults('git-operations')
            history.initial_import(app)
            self.assertEqual(app.data['repos'],[])
            self.assertTrue((root/'demo/.git').exists())

    def test_large_history(self):
        app = Mock(data={})
        app.remember.side_effect = app.data.__setitem__
        rows = [['https://github.com/team/repo'+str(i),''] for i in range(120)]
        self.assertEqual(history.merge(app,rows+rows),120)
        history.git.remember(app,rows[-1][0])
        self.assertEqual(len(history.entries(app)),120)

    def test_combined_filters_and_reset(self):
        app = Mock(data={'history_initialized':True,'repos':[
            ['https://github.com/team/demo','/projects/api'],
            ['https://github.com/team/demo','/projects/ui'],
            ['https://github.com/other/demo','/projects/api'],
            ['https://gitlab.com/team/demo','/projects/api'],
            ['https://github.com/team/demo','']]})
        app.ask.side_effect = ['HUB','API','TEAm','Dem']
        with patch.object(history.console,'key',side_effect=['P','L','U','/','F','B']), \
                patch.object(history,'paint',return_value=10) as paint, self.assertRaises(history.Jump):
            history.grid(app,'GitLab',local=True)
        self.assertEqual([len(call.args[0]) for call in paint.call_args_list],[1,3,2,1,1,4])
