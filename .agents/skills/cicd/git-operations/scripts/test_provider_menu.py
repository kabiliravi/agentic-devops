# SPDX-License-Identifier: GPL-3.0-only
"""Test the provider-first flow without a network connection."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import provider_menu as menu

URL = 'https://github.com/team/project.git'


class ProviderMenuTests(unittest.TestCase):
    def test_portable_modules(self):
        here = Path(__file__).resolve().parent
        other = here.parents[1]/'github'/'scripts'
        if not (other/'github_tools.py').exists():
            self.skipTest('Standalone copy')
        for name in ('git_ops','provider_menu','repo_browser','forge_providers','run_history','provider_access','git_credentials','git_check','repository_history','working_tree','commit_editor','file_details','text_editor'):
            self.assertEqual((here/(name+'.py')).read_text('utf8'), (other/(name+'.py')).read_text('utf8'))

    def test_clone_targets_selected_provider(self):
        ui = Mock(data={})
        ui.menu.side_effect = ['C','B']
        ui.ask.return_value = URL
        with patch.object(menu.browser,'checkout') as clone, patch.object(menu,'repository') as actions:
            menu.intent(ui,menu.PROVIDERS[0],None)
            clone.assert_called_once_with(ui,URL)
            actions.assert_called_once_with(ui,'GitHub',None)

    def test_wrong_provider(self):
        ui = Mock(data={})
        ui.menu.side_effect = ['C','B']
        ui.ask.return_value = URL
        with patch.object(menu.browser,'checkout') as clone:
            menu.intent(ui,menu.PROVIDERS[1],None)
            clone.assert_not_called()

    def test_history_filter(self):
        ui = Mock(data={'repos':[['https://gitlab.com/group/project.git',''],[URL,'']]})
        ui.data['history_initialized']=True
        with patch('repository_history.console.key',return_value='ENTER'):
            menu.history(ui,'GitHub')
            self.assertEqual(ui.remember.call_args.args[1][0],[URL,''])

    def test_both_cli_routes(self):
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'work'
            subprocess.run(['git','init','-q',str(path)],check=True)
            subprocess.run(['git','-C',str(path),'remote','add','origin',URL],check=True)
            for skill in ('github','git-operations'):
                script = root/skill/'scripts/cli.py'
                if not script.exists():
                    continue
                result = subprocess.run([sys.executable,'-B',str(script),'--on-target'],
                    input='1\nL\nE\n'+str(path)+'\nS\nB\nB\n2\nB\nX\n',
                    text=True,capture_output=True,timeout=20,
                    env=dict(os.environ,USERPROFILE=tmp,HOME=tmp,PYTHONUTF8='1'))
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertNotIn('Feedback to issue wizard',result.stdout)
                self.assertIn('Choose Git provider',result.stdout)
                self.assertIn('Already cloned',result.stdout)
                self.assertIn(URL,result.stdout)
                self.assertIn('GitLab / Choose a repository',result.stdout)

    def test_switch_provider_inside_history(self):
        ui = Mock(data={'history_initialized':True,'repos':[[URL,''],['https://gitlab.com/team/demo','']]})
        ui.remember.side_effect = ui.data.__setitem__
        ui.menu.side_effect = ['H','B']
        ui.ask.return_value = 'LaB'
        with patch('repository_history.console.key',side_effect=['P','ENTER']), patch.object(menu,'repository') as actions:
            menu.intent(ui,menu.PROVIDERS[0],None)
            actions.assert_called_once_with(ui,'GitLab',None)
            self.assertEqual(ui.data['repos'][0][0],'https://gitlab.com/team/demo')

    def test_first_menu_lists_local_clones(self):
        ui = Mock()
        ui.menu.side_effect = ['L',SystemExit]
        with patch.object(menu,'UI',return_value=ui), patch.object(menu,'grid',return_value='GitHub') as grid, patch.object(menu,'repository'):
            with self.assertRaises(SystemExit):
                menu.start()
            self.assertEqual(ui.menu.call_args_list[0].args[1][0][0],'L')
            grid.assert_called_once_with(ui,local=True,manual=menu.existing)
