# SPDX-License-Identifier: GPL-3.0-only
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import Mock, patch
import cli
from runtime import Jump


class RepositoryMenuTests(TestCase):
    def test_back_before_owner(self):
        ui=Mock()
        ui.menu.return_value='B'
        self.assertEqual(cli.second(ui),[])
        ui.ask.assert_not_called()
        self.assertIn('No repositories scanned',ui.menu.call_args.args[0])

    def test_template_before_owner(self):
        ui=Mock(data={})
        ui.menu.return_value='A'
        ui.ask.side_effect=['sample','demo','Example','']
        with patch.object(cli,'output',return_value='preview') as out:
            with self.assertRaises(Jump):
                cli.second(ui)
            self.assertIn('agent-skills',out.call_args.args)
            self.assertIn('--dry-run',out.call_args.args)

    def test_history_source(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
            ui=Mock(home=Path(tmp)/'github')
            cli.saved_repositories(ui)
            self.assertIn('No saved',out.getvalue())
            path=Path(tmp)/'git-operations'
            path.mkdir()
            (path/'defaults.json').write_text(json.dumps({'repos':[
                ['git@github.com:team/demo.git','/projects/demo'],
                ['https://user:secret@github.com/team/private','/private']]}))
            cli.saved_repositories(ui)
            self.assertIn('git@github.com:team/demo.git',out.getvalue())
            self.assertIn('/projects/demo',out.getvalue())
            self.assertNotIn('secret',out.getvalue())
